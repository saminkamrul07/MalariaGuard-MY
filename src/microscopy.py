"""Technical image screening and explicitly scoped cell-model analysis."""

from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter

import numpy as np
from PIL import Image

from src.classifier import CELL_LIMITATION, ModelError, predict_cell
from src.preprocessing import model_pixels

SINGLE_CELL = "Single cropped red blood cell from a thin film"
TYPES = ("Unknown or other", SINGLE_CELL, "Thin-film field", "Thick-film field", "Non-microscopy image")
REFERENCES = {
    "WHO parasite counting SOP": "https://www.who.int/publications/i/item/HTM-GMP-MM-SOP-09",
    "NLM malaria dataset": "https://data.lhncbc.nlm.nih.gov/public/Malaria/index.html",
    "Malaysian Ministry of Health knowlesi guideline": "https://www.moh.gov.my/en/publications-and-reports/policies-act-policies-guide-lines/garis-panduan-umum-kkm/senarai-garis-panduan-umum-awam/garis-panduan-pengurusan-malaria-knowlesi-di-malaysia-edisi-1-2025",
}
DISCLAIMER = "AI-generated research output. This report cannot confirm or exclude malaria in a patient."


@dataclass(frozen=True)
class Quality:
    status: str
    focus_proxy: float
    contrast_span: float
    median_brightness: float


def technical_quality(image: Image.Image) -> Quality:
    """Use deterministic engineering checks for gross failures, without clinical quality claims."""
    preview = image.convert("L")
    preview.thumbnail((256, 256), Image.Resampling.BILINEAR)
    pixels = np.asarray(preview, dtype=np.float32)
    low, high = np.percentile(pixels, (5, 95))
    median = float(np.median(pixels))
    focus = 0.0
    if min(pixels.shape) >= 3:
        center = pixels[1:-1, 1:-1]
        laplacian = pixels[1:-1, :-2] + pixels[1:-1, 2:] + pixels[:-2, 1:-1] + pixels[2:, 1:-1] - 4 * center
        focus = float(np.var(laplacian))
    span = float(high - low)
    if min(image.size) < 32 or span < 8 or focus < 1:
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
