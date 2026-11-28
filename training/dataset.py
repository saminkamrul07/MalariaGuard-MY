"""Acquire the official NLM files, reconcile mappings and create patient splits."""

import argparse
import ast
import hashlib
import re
import shutil
import tempfile
from pathlib import Path, PurePosixPath
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

BASE_URL = "https://data.lhncbc.nlm.nih.gov/public/Malaria/"
ARCHIVE = "cell_images.zip"
MAPPINGS = {
    "Uninfected": "patientid_cellmapping_uninfected.csv",
    "Parasitized": "patientid_cellmapping_parasitized.csv",
}
POSITIVE_CODE = re.compile(r"^C\d+[A-Z]?P(\d+)", re.IGNORECASE)
COLLECTION_CODE = re.compile(r"^C(\d+)", re.IGNORECASE)


def acquire(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for name in (ARCHIVE, *MAPPINGS.values()):
        target = root / name
        if target.exists():
            continue
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as handle:
            temporary = Path(handle.name)
        try:
            print(f"Downloading {name}", flush=True)
            with urlopen(BASE_URL + name, timeout=90) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)

    images = root / "cell_images"
    if images.exists():
        return
    with tempfile.TemporaryDirectory(dir=root) as scratch, ZipFile(root / ARCHIVE) as archive:
        destination = Path(scratch) / "cell_images"
        for label in MAPPINGS:
            (destination / label).mkdir(parents=True)
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            if len(path.parts) != 3 or path.parts[0] != "cell_images" or path.suffix.lower() != ".png":
                continue
            if path.parts[1] not in MAPPINGS or "\\" in path.name or not path.name.endswith(".png"):
                raise ValueError(f"Unexpected archive member {entry.filename}")
            with archive.open(entry) as source, (destination / path.parts[1] / path.name).open("xb") as output:
                shutil.copyfileobj(source, output)
        if any(len(list((destination / label).glob("*.png"))) != 13_779 for label in MAPPINGS):
            raise ValueError("The official archive should contain 13,779 PNG files in each class.")
        destination.replace(images)


def patient_id(mapping_id: str) -> str:
    positive = POSITIVE_CODE.match(mapping_id)
    if positive:
        return f"P{int(positive[1])}"
    collection = COLLECTION_CODE.match(mapping_id)
    if collection:
        return f"N{int(collection[1])}"
    raise ValueError(f"Unrecognised NLM patient identifier {mapping_id}")


def build_manifest(root: Path) -> tuple[pd.DataFrame, dict]:
    rows = []
    for label, (class_name, mapping) in enumerate(MAPPINGS.items()):
        directory = root / "cell_images" / class_name
        mapped = set()
        for line in (root / mapping).read_text(encoding="utf-8-sig").splitlines():
            identifier, _, cells = line.partition(",")
            if not line.strip():
                continue
            for name in ast.literal_eval(cells.rstrip(", ")):
                if name in mapped or Path(name).name != name or "\\" in name:
                    raise ValueError(f"Invalid or duplicate mapping entry {name}")
                mapped.add(name)
                relative = f"cell_images/{class_name}/{name}"
                digest = hashlib.sha256((root / relative).read_bytes()).hexdigest()
                rows.append((relative, label, patient_id(identifier), digest))
        if mapped != {path.name for path in directory.glob("*.png")}:
            raise ValueError(f"Image files and official patient mapping disagree for {class_name}.")

    frame = pd.DataFrame(rows, columns=["path", "label", "patient", "sha256"])
    if frame.empty:
        raise ValueError("No mapped images were found.")
    cross_group = frame.groupby("sha256")["patient"].transform("nunique").gt(1)
    conflicts = frame.groupby("sha256")["label"].transform("nunique").gt(1)
    excluded = cross_group | conflicts
    unique = frame.loc[~excluded].sort_values("path").drop_duplicates("sha256").reset_index(drop=True)
    audit = {
        "mapped_images": int(len(frame)),
        "mapped_patients": int(frame["patient"].nunique()),
        "mapped_class_counts": {str(key): int(value) for key, value in frame["label"].value_counts().items()},
        "cross_patient_or_conflicting_rows_excluded": int(excluded.sum()),
        "same_patient_duplicates_removed": int(len(frame) - excluded.sum() - len(unique)),
    }
    return unique, audit


def split_patients(frame: pd.DataFrame, seed: int) -> pd.DataFrame:
    groups = frame.groupby("patient", sort=True)["label"].max()
    training, held = train_test_split(groups, test_size=0.30, random_state=seed, stratify=groups)
    validation, test = train_test_split(held, test_size=0.50, random_state=seed, stratify=held)
    split = {patient: name for name, patients in (
        ("train", training), ("validation", validation), ("test", test)
    ) for patient in patients.index}
    return frame.assign(split=frame["patient"].map(split)).sort_values("path").reset_index(drop=True)


def cap_development_cells(frame: pd.DataFrame, maximum: int, seed: int) -> pd.DataFrame:
    if maximum == 0:
        return frame
    rng = np.random.default_rng(seed)
    development = frame.loc[frame["split"].ne("test")]
    selected = [rng.choice(group.index, min(maximum, len(group)), replace=False)
                for _, group in development.groupby(["split", "patient", "label"])]
    indices = np.concatenate([*selected, frame.index[frame["split"].eq("test")]])
    return frame.loc[np.sort(indices)].reset_index(drop=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw/nih"))
    acquire(parser.parse_args().data_dir)
