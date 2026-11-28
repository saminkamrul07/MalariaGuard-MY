"""Technical image screening and explicitly scoped cell-model analysis."""

from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter

import numpy as np
from PIL import Image

from src.classifier import CELL_LIMITATION, ModelError, predict_cell
from src.preprocessing import model_pixels

SINGLE_CELL = "Single cropped red blood cell from a thin film"
THIN_FIELD = "Thin-film field"
TYPES = ("Unknown or other", SINGLE_CELL, THIN_FIELD, "Thick-film field", "Non-microscopy image")
REFERENCES = {
    "WHO parasite counting SOP": "https://www.who.int/publications/i/item/HTM-GMP-MM-SOP-09",
    "NLM malaria dataset": "https://data.lhncbc.nlm.nih.gov/public/Malaria/index.html",
    "Malaysian Ministry of Health knowlesi guideline": "https://www.moh.gov.my/en/publications-and-reports/policies-act-policies-guide-lines/garis-panduan-umum-kkm/senarai-garis-panduan-umum-awam/garis-panduan-pengurusan-malaria-knowlesi-di-malaysia-edisi-1-2025",
}
DISCLAIMER = "AI-generated research output. This report cannot confirm or exclude malaria in a patient."
PATIENT_RISK_STATUS = "Cannot be estimated from this image"
PATIENT_RISK_EXPLANATION = (
    "These image results cannot establish how likely a person is to have malaria. A clinician considers symptoms, "
    "exposure history and appropriate laboratory testing."
)
SCORE_BAND_COUNT = 10


@dataclass(frozen=True)
class Quality:
    status: str
    focus_proxy: float
    contrast_span: float
    median_brightness: float


def technical_quality(image: Image.Image, *, thin_field=False) -> Quality:
    """Use deterministic engineering checks for gross failures, without clinical quality claims."""
    preview = image.convert("L")
    preview.thumbnail((256, 256), Image.Resampling.BILINEAR)
    pixels = np.asarray(preview, dtype=np.float32)
    visible = pixels > 35 if thin_field else np.ones(pixels.shape, dtype=bool)
    values = pixels[visible]
    if values.size < .15 * pixels.size:
        return Quality("Insufficient image quality", 0.0, 0.0, 0.0)
    low, high = np.percentile(values, (5, 95))
    median = float(np.median(values))
    focus = 0.0
    if min(pixels.shape) >= 3:
        center = pixels[1:-1, 1:-1]
        neighbours = (pixels[1:-1, :-2], pixels[1:-1, 2:], pixels[:-2, 1:-1], pixels[2:, 1:-1])
        laplacian = sum(neighbours) - 4 * center
        focus_area = visible[1:-1, 1:-1]
        if thin_field:
            focus_area = focus_area & np.logical_and.reduce([pixel > 35 for pixel in neighbours])
        if focus_area.any():
            focus = float(np.var(laplacian[focus_area]))
    span = float(high - low)
    min_edge = 440 if thin_field else 32
    if min(image.size) < min_edge or span < 8 or focus < 1:
        status = "Insufficient image quality"
    elif min(image.size) < 64 or span < 24 or focus < 5 or median < 24 or median > 240:
        status = "Limited quality"
    else:
        status = "Passed basic technical checks"
    return Quality(status, round(focus, 2), round(span, 2), round(median, 2))


def analyze_image(image, quality, specimen_type, specimen_id, image_number, model_bundle, metadata):
    started = perf_counter()
    report = {
        "specimen_id": specimen_id,
        "image_number": image_number,
        "analyzed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "supplied_specimen_type": specimen_type,
        "dimensions_px": list(image.size),
        "magnification": metadata["magnification"],
        "stain": metadata["stain"],
        "image_quality": vars(quality),
        "model_id": None,
        "model_version": None,
        "validation_status": "No inference",
        "result": "Unsupported specimen",
        "model_score": None,
        "decision_threshold": None,
        "patient_infection_risk_status": PATIENT_RISK_STATUS,
        "patient_infection_risk_explanation": PATIENT_RISK_EXPLANATION,
        "reference_evidence": None,
        "species": None,
        "developmental_stage": None,
        "parasite_count": None,
        "parasite_density": None,
        "parasitaemia": None,
        "clinical_referral": "Seek professional assessment if you have symptoms or possible malaria exposure.",
        "limitations": [
            DISCLAIMER, CELL_LIMITATION,
            "Technical quality checks cannot verify specimen type, staining, artefacts or diagnostic suitability.",
            "Species, stage, localisation and parasite burden are unavailable for this binary cell model.",
        ],
        "references": REFERENCES,
    }
    if quality.status == "Insufficient image quality":
        report["result"] = quality.status
    elif specimen_type == SINGLE_CELL:
        if quality.status == "Limited quality":
            report["result"] = "Indeterminate · limited image quality"
        elif model_bundle is None:
            report["result"] = "Inference unavailable · model files required"
        else:
            model, threshold = model_bundle
            label, score = predict_cell(model, image, threshold)
            # The symmetric review band is an engineering abstention rule rather than calibrated uncertainty.
            if threshold - 0.05 <= score <= threshold + 0.05:
                result = "Indeterminate · review band"
            else:
                result = f"Cell classified as {label.lower()}"
            report.update(
                result=result, model_score=score, decision_threshold=threshold,
                model_id="MobileNetV2 single-cell classifier", model_version=metadata["model_version"],
                validation_status="Internal Bangladesh cell-level benchmark. Research use only.",
                reference_evidence=reference_evidence(metadata.get("model_manifest", {}),
                                                      metadata.get("evaluation"), score),
            )
    report["processing_ms"] = round((perf_counter() - started) * 1000, 1)
    return report


def explain_image_result(report):
    """Translate a per-image report into a headline and plain-language interpretation."""
    result = report["result"]
    kind = report["supplied_specimen_type"]
    if kind == "Non-microscopy image":
        return ("Non-microscopy image",
                "You marked this as a non-microscopy image. The app checked the file but did not run the AI model.")
    if result == "Unsupported specimen":
        if kind in {"Thin-film field", "Thick-film field"}:
            return ("Full microscopy field",
                    "You marked this as a full microscope field. The model can analyse one cropped red blood cell "
                    "at a time, so it did not produce an AI result for this image.")
        return ("Image type unconfirmed",
                "The app checked the file and image quality. It needs a confirmed single-cell crop "
                "before it can run the AI model.")
    messages = {
        "Thin-smear candidates flagged": (
            "Candidate regions flagged",
            "The field model marked areas for expert review. A flag is a model finding. "
            "Stain, cell overlap and other structures can resemble parasites.",
        ),
        "No thin-smear candidates flagged": (
            "No candidate regions flagged",
            "The model flagged none of the regions it examined. It can miss parasites or miss cells "
            "during region selection. This finding cannot rule out malaria.",
        ),
        "Thin-smear field inconclusive": (
            "No suitable cell regions found",
            "The app could not find regions suitable for field screening. A detailed, focused image "
            "from a stained thin smear is needed for this workflow.",
        ),
        "Thin-smear field model unavailable": (
            "Thin-smear model unavailable",
            "The app checked the image quality. The model for full thin-smear fields could not be loaded.",
        ),
        "Cell classified as potentially parasitized": (
            "Potentially parasitized cell",
            "The model found a pattern in this cell similar to parasitized cells in its training data. "
            "This is a research result for one cell and needs professional confirmation.",
        ),
        "Cell classified as uninfected": (
            "Cell classified as uninfected",
            "The model score was below its threshold for a parasitized cell. "
            "This result applies to the submitted cell only. It cannot rule out malaria in a person.",
        ),
        "Indeterminate · review band": (
            "Inconclusive AI result",
            "The model score was close to the classification threshold. The app did not assign a cell class.",
        ),
        "Indeterminate · limited image quality": (
            "Limited image quality",
            "The image did not meet the app’s checks for cell analysis. "
            "If you have a sharper, well-lit crop of one red blood cell, try that image.",
        ),
        "Insufficient image quality": (
            "Image quality too low",
            "The file opened, but the image was too small or had too little visible detail for the technical checks. "
            "The AI model did not run.",
        ),
        "Inference unavailable · model files required": (
            "AI model unavailable",
            "The image passed the basic checks, but the app could not load the cell model. "
            "Only the image quality checks are available.",
        ),
    }
    return messages[result]


def score_band_index(score):
    """Map scores in [0, 1] to half-open bands, including 1.0 in the last band."""
    return min(int(score * SCORE_BAND_COUNT), SCORE_BAND_COUNT - 1)


def reference_evidence(model_info, evaluation, score):
    """Compare a score with aggregate benchmark counts for the same verified weights."""
    if score is None or not evaluation or model_info.get("model_sha256") != evaluation.get("model_sha256"):
        return None
    try:
        splits = model_info["audit"]["splits"]
        train, test = splits["train"], splits["test"]
        if (test["images"], test["patients"]) != (evaluation["test_images"], evaluation["test_patients"]):
            return None
        evidence = {
            "training_images": train["images"],
            "training_patients": train["patients"],
            "held_out_images": test["images"],
            "held_out_patients": test["patients"],
        }
        bands = evaluation.get("score_band_counts")
        if not isinstance(bands, list) or len(bands) != SCORE_BAND_COUNT:
            return evidence
        for label, totals_key in (("uninfected", "0"), ("parasitized", "1")):
            counts = [band[label] for band in bands]
            if any(type(count) is not int or count < 0 for count in counts):
                return evidence
            if sum(counts) != test["class_counts"][totals_key]:
                return evidence
        index = score_band_index(score)
        evidence["score_band"] = {
            "lower": index / SCORE_BAND_COUNT,
            "upper": (index + 1) / SCORE_BAND_COUNT,
            "upper_inclusive": index == SCORE_BAND_COUNT - 1,
            "uninfected": bands[index]["uninfected"],
            "uninfected_total": test["class_counts"]["0"],
            "parasitized": bands[index]["parasitized"],
            "parasitized_total": test["class_counts"]["1"],
        }
        return evidence
    except (KeyError, TypeError, ValueError):
        return None


def reference_band_description(band):
    lower, upper = band["lower"], band["upper"]
    band_label = f"{lower:.2f} to {'below ' if not band['upper_inclusive'] else ''}{upper:.2f}"
    return (f"Among held-out reference cells, {band['parasitized']:,} of {band['parasitized_total']:,} "
            f"labelled parasitized cells and {band['uninfected']:,} of {band['uninfected_total']:,} labelled "
            f"uninfected cells received a score from {band_label}.")



def occlusion_effects(model, image, original_score, divisions=4):
    """Measure score change after masking tiles in model input space."""
    original = model_pixels(image)
    size = original.shape[0] // divisions
    inputs = np.repeat(original[None], divisions**2, axis=0)
    fill = np.median(original, axis=(0, 1)).astype(np.uint8)
    for index, masked in enumerate(inputs):
        row, column = divmod(index, divisions)
        masked[row*size:(row+1)*size, column*size:(column+1)*size] = fill
    scores = np.concatenate([np.asarray(model(inputs[start:start + 4], training=False))
                             for start in range(0, len(inputs), 4)])
    if scores.shape != (divisions**2, 1) or not np.isfinite(scores).all() or np.any((scores < 0) | (scores > 1)):
        raise ModelError("Occlusion analysis did not return valid scores.")
    return (original_score - scores[:, 0]).reshape(divisions, divisions)
