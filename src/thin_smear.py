"""Research-only thin-smear field analysis with a separately trained candidate model."""

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
import json

import cv2
import numpy as np

from src.classifier import ModelError

BUNDLE_FILENAME = "thin-smear-field.json"
DATASET_URL = "https://data.lhncbc.nlm.nih.gov/public/Malaria/NIH-NLM-ThinBloodSmearsPf/index.html"
DATASET_LABEL = "NIH/NLM Bangladesh thin blood smears (P. falciparum)"
FIELD_MODEL = "Thin-smear Hough proposals and logistic cell scoring"
FEATURE_VERSION = 1
cv2.setNumThreads(1)


@dataclass(frozen=True)
class CandidateField:
    circles: np.ndarray
    features: np.ndarray
    width: int
    height: int
    scale: float

    @property
    def circles_in_original(self):
        return self.circles / self.scale


def patch_features(rgb, x, y, radius):
    side = int(np.ceil(radius * 1.18))
    patch = rgb[y-side:y+side+1, x-side:x+side+1]
    patch = cv2.resize(patch, (48, 48), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    axis = (np.arange(48) + .5 - 24) / 24
    distance = np.hypot(axis[:, None], axis[None, :])
    feature = []
    green = patch[:, :, 1]
    chroma = (patch[:, :, 0] + patch[:, :, 2]) * .5 - green
    fine = cv2.GaussianBlur(green, (0, 0), 2.0) - green
    for zone in (distance < .45, (distance >= .45) & (distance < .78), (distance >= .78) & (distance < 1)):
        for plane in (green, chroma, fine):
            vals = plane[zone]
            feature.extend([vals.mean(), vals.std(), *np.percentile(vals, (2, 10, 90, 98))])
    purple = (chroma > .16) & (green < .50) & (distance < .82)
    feature.append(float(purple.mean()))
    _, _, stats, _ = cv2.connectedComponentsWithStats(purple.astype(np.uint8), connectivity=8)
    feature.extend([len(stats) - 1, max(stats[1:, cv2.CC_STAT_AREA], default=0) / 2304])
    return feature


def extract_candidates(image):
    # Hough detection runs on a bounded working image; output coordinates use the original pixels.
    width, height = image.size
    scale = min(1.0, 760 / min(width, height), 1550 / max(width, height))
    rgb = np.asarray(image)
    if scale < 1:
        rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    edge = min(rgb.shape[:2])
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 1)
    candidates = cv2.HoughCircles(blurred, cv2.HOUGH_GRADIENT, dp=1.25, minDist=max(8, edge * .025),
                                  param1=75, param2=19, minRadius=max(6, round(edge * .013)),
                                  maxRadius=round(edge * .034))
    circles, features = [], []
    if candidates is not None:
        for x, y, radius in np.rint(candidates[0]).astype(int):
            margin = int(np.ceil(radius * 1.18))
            if not (margin <= x < rgb.shape[1] - margin and margin <= y < rgb.shape[0] - margin):
                continue
            box = gray[y-margin:y+margin+1, x-margin:x+margin+1]
            if np.quantile(box, .12) < 37 or np.std(box) < 4:
                continue
            circles.append((x, y, radius))
            features.append(patch_features(rgb, x, y, radius))
    return CandidateField(np.asarray(circles, dtype=float).reshape(-1, 3),
                          np.asarray(features, dtype=float).reshape(-1, 57), width, height, scale)


def predict_candidates(model, features):
    if not len(features):
        return np.empty(0)
    logits = (features - np.asarray(model["mean"])) / np.asarray(model["scale"]) @ np.asarray(model["weights"])
    logits = np.clip(logits + model["intercept"], -80, 80)
    return 1 / (1 + np.exp(-logits))


def load_field_model(path: Path):
    try:
        model = json.loads(path.read_text(encoding="utf-8"))
        if model["feature_version"] != FEATURE_VERSION or not 0 < model["threshold"] < 1:
            raise ValueError("Incorrect version or threshold")
        values = np.asarray([model["mean"], model["scale"], model["weights"]], dtype=float)
        if values.shape != (3, 57) or not np.isfinite(values).all() or np.any(values[1] <= 0):
            raise ValueError("Invalid model parameters")
        held_out = model["held_out"]
        if not all(type(held_out[key]) is int and held_out[key] >= 0 for key in (
            "patients", "fields", "annotated_positive_cells", "matched_positive_cells",
            "unmatched_flagged_regions", "positive_fields", "positive_fields_with_a_matched_flag",
            "other_fields_with_a_flag",
        )) or held_out["fields"] == 0:
            raise ValueError("Invalid field benchmark")
        if not np.isfinite(model["intercept"]):
            raise ValueError("Invalid model intercept")
    except (OSError, TypeError, ValueError, KeyError) as exc:
        raise ModelError("The thin-smear field model is unavailable or incompatible.") from exc
    return model


def inspect_field(image, model):
    field = extract_candidates(image)
    scores = predict_candidates(model, field.features)
    candidates = []
    for (x, y, radius), score in zip(field.circles_in_original, scores, strict=True):
        if score >= model["threshold"]:
            candidates.append({"x": round(float(x), 1), "y": round(float(y), 1),
                               "radius": round(float(radius), 1), "score": round(float(score), 5)})
    candidates.sort(key=lambda item: item["score"], reverse=True)
    return {"assessed": len(scores), "flagged": candidates, "threshold": model["threshold"]}



def add_field_findings(report, image, model, version):
    """Attach separately scored field regions without generating a patient result."""
    if report["image_quality"]["status"] == "Insufficient image quality":
        return
    if model is None:
        report["result"] = "Thin-smear field model unavailable"
        return
    started = perf_counter()
    try:
        findings = inspect_field(image, model)
    except (cv2.error, ValueError) as exc:
        raise ModelError("The thin-smear field model could not read the image regions.") from exc
    if not findings["assessed"]:
        status = "Thin-smear field inconclusive"
    elif findings["flagged"]:
        status = "Thin-smear candidates flagged"
    else:
        status = "No thin-smear candidates flagged"
    report.update(
        result=status, model_id=FIELD_MODEL, model_version=version,
        processing_ms=round(report["processing_ms"] + (perf_counter() - started) * 1000, 1),
        validation_status="Experimental field benchmark with held-out patients. Research use only.",
        field_analysis={**findings, "dataset": DATASET_LABEL, "held_out": model["held_out"]},
        references={**report["references"], DATASET_LABEL: DATASET_URL},
        limitations=[
            report["limitations"][0],
            "Field flags are candidate regions for expert review. The model can miss cells or parasites.",
            "Field coverage, species, parasite density and patient infection risk remain unmeasured.",
        ],
    )
