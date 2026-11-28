"""Train and evaluate a field model from the licensed NIH-NLM-ThinBloodSmearsPf ZIP."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from src.classifier import file_digest
from src.thin_smear import DATASET_URL, FEATURE_VERSION, extract_candidates, predict_candidates

SEED = 20261128


def patient_id(folder):
    match = re.match(r"\d+C(\d+)(?:[A-Z]?P(\d+))?", folder, re.IGNORECASE)
    if not match:
        raise ValueError(f"Unrecognised patient folder: {folder}")
    return f"P{match[2]}" if match[2] else f"C{match[1]}"


def parse_annotations(text):
    items = list(csv.reader(StringIO(text)))
    count, width, height = (int(value) for value in items[0])
    labels, points = [], []
    for row in items[1:]:
        if not row:
            continue
        length = int(row[4])
        coords = np.array(row[5:5 + 2 * length], dtype=float).reshape(-1, 2)
        if len(coords) != length or not np.isfinite(coords).all():
            raise ValueError("Invalid annotation coordinates")
        labels.append(row[1].strip().lower() == "parasitized")
        points.append(coords.mean(axis=0))
    if len(labels) != count or not count:
        raise ValueError("Annotation counts are inconsistent")
    return (width, height), np.asarray(points), np.asarray(labels)


def select_fields(source, per_patient):
    groups = {}
    duplicates = 0
    hashes = set()
    with ZipFile(source) as data:
        names = set(data.namelist())
        for name in sorted(names):
            path = PurePosixPath(name)
            if path.suffix.lower() != ".jpg" or len(path.parts) != 4:
                continue
            annotation = path.parent.parent / "GT" / (path.stem + ".txt")
            if str(annotation) not in names:
                raise ValueError(f"Missing annotation for {path.name}")
            body = data.read(name)
            digest = sha256(body).hexdigest()
            if digest in hashes:
                duplicates += 1
                continue
            hashes.add(digest)
            group = patient_id(path.parts[1])
            dimensions, points, truth = parse_annotations(data.read(str(annotation)).decode("utf-8-sig"))
            groups.setdefault(group, []).append((name, dimensions, points, truth))
    ids = sorted(groups)
    positive = {p: any(field[3].any() for field in groups[p]) for p in ids}
    train, other = train_test_split(ids, test_size=.30, random_state=SEED,
                                    stratify=[positive[key] for key in ids])
    validation, test = train_test_split(other, test_size=.50, random_state=SEED,
                                         stratify=[positive[key] for key in other])
    rng = np.random.default_rng(SEED)
    splits = {}
    for label, patients in (("train", train), ("validation", validation), ("test", test)):
        fields = []
        for patient in sorted(patients):
            for index in sorted(rng.choice(len(groups[patient]), min(per_patient, len(groups[patient])), replace=False)):
                name, dimensions, points, truth = groups[patient][index]
                fields.append((str(source), patient, name, dimensions, points, truth))
        splits[label] = fields
    return splits, duplicates


def extract_training_field(task):
    source, patient, name, dimensions, points, truth = task
    with ZipFile(source) as data, Image.open(BytesIO(data.read(name))) as image:
        if image.size != dimensions:
            raise ValueError(f"Dimensions differ for {name}")
        field = extract_candidates(image.convert("RGB"))
    circles = field.circles_in_original
    distances, closest = cKDTree(points).query(circles[:, :2])
    targets = np.where(distances <= .85 * circles[:, 2], closest, -1)
    positive = (targets >= 0) & truth[np.maximum(targets, 0)]
    return {"patient": patient, "features": field.features, "targets": targets, "positive": positive,
            "truth": truth}


def measure(fields, thresholds):
    stats = {"fields": len(fields), "patients": len({field["patient"] for field in fields}),
             "annotated_positive_cells": int(sum(field["truth"].sum() for field in fields)),
             "positive_fields": int(sum(field["truth"].any() for field in fields)),
             "candidate_regions": sum(len(field["scores"]) for field in fields)}
    results = []
    for threshold in thresholds:
        hits = false_regions = positive_fields_flagged = other_fields_flagged = 0
        for field in fields:
            flags = np.flatnonzero(field["scores"] >= threshold)
            matched_positives = len(set(field["targets"][flags[field["positive"][flags]]]))
            hits += matched_positives
            false_regions += len(flags) - matched_positives
            if field["truth"].any():
                positive_fields_flagged += bool(matched_positives)
            else:
                other_fields_flagged += len(flags) > 0
        results.append({**stats, "threshold": float(threshold), "matched_positive_cells": hits,
                        "unmatched_flagged_regions": false_regions,
                        "positive_fields_with_a_matched_flag": positive_fields_flagged,
                        "other_fields_with_a_flag": other_fields_flagged})
    return results


def train(source, destination, workers, per_patient):
    splits, duplicates = select_fields(source, per_patient)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for label, tasks in splits.items():
            print(f"Extracting {len(tasks)} {label} fields", flush=True)
            fields = []
            for index, item in enumerate(pool.map(extract_training_field, tasks, chunksize=1), 1):
                fields.append(item)
                if index % 50 == 0 or index == len(tasks):
                    print(f"{label} {index}/{len(tasks)}", flush=True)
            splits[label] = fields
    x = np.concatenate([item["features"] for item in splits["train"]])
    y = np.concatenate([item["positive"] for item in splits["train"]])
    scaler = StandardScaler().fit(x)
    linear = LogisticRegression(class_weight="balanced", max_iter=500, random_state=SEED)
    linear.fit(scaler.transform(x), y)
    model = {"feature_version": FEATURE_VERSION, "mean": scaler.mean_.tolist(),
             "scale": scaler.scale_.tolist(), "weights": linear.coef_[0].tolist(),
             "intercept": float(linear.intercept_[0])}
    for key in ("validation", "test"):
        for row in splits[key]:
            row["scores"] = predict_candidates(model, row["features"])
    validation = measure(splits["validation"], [.50, .60, .70, .80, .85, .90, .925, .95, .975, .99, .995, .999])
    eligible = [item for item in validation if item["unmatched_flagged_regions"] <= item["fields"] * 2]
    chosen = max(eligible or validation[-1:], key=lambda item: (item["matched_positive_cells"],
                                                                 -item["unmatched_flagged_regions"]))
    model.update(
        threshold=chosen["threshold"], dataset=DATASET_URL, source_sha256=file_digest(source),
        seed=SEED, max_fields_per_patient=per_patient, exact_duplicates_excluded=duplicates,
        training={"patients": len({item["patient"] for item in splits["train"]}),
                  "fields": len(splits["train"]), "proposals": len(y), "positive_proposals": int(y.sum())},
        validation=chosen, held_out=measure(splits["test"], [chosen["threshold"]])[0],
    )
    if not model["held_out"]["matched_positive_cells"]:
        raise ValueError("No held-out positive annotations were matched at the validation-selected threshold")
    destination.write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: model[key] for key in ("training", "validation", "held_out")}, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, default=Path("models/thin-smear-field.json"))
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--max-fields-per-patient", type=int, default=2)
    args = parser.parse_args()
    if args.workers < 1 or args.max_fields_per_patient < 1:
        parser.error("Workers and maximum fields must be positive")
    train(args.source, args.output, args.workers, args.max_fields_per_patient)
