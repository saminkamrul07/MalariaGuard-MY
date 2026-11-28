"""Verify result boundaries, research exports, manual calculations and map data."""

import json
from pathlib import Path

from PIL import Image
import numpy as np
import pytest

from src.epidemiology import CASE_FIELDS, COMBINED_CAPITAL, DATA_DIR, load_boundaries, read_observations
from src.exposure_assessment import Answers, EMERGENCY, LAB_POSITIVE, assess
from src.geospatial import case_scene
from src.microscopy import (
    PATIENT_RISK_STATUS, SINGLE_CELL, analyze_image, explain_image_result, occlusion_effects,
    reference_evidence, score_band_index, technical_quality,
)
from src.quantification import thick_density, thin_parasitaemia
from src.reporting import report_pdf, results_csv


def pixels():
    return Image.fromarray(np.random.default_rng(42).integers(0, 256, (100, 100, 3), dtype=np.uint8))


def metadata():
    return {"stain": "Giemsa", "magnification": "1000×", "model_version": "test"}


def model_score(value):
    return lambda images, training: np.full((len(images), 1), value)


def test_quality_gate_and_unsupported_images_never_call_model():
    blank = Image.new("RGB", (120, 120), "gray")
    quality = technical_quality(blank)
    assert quality.status == "Insufficient image quality"
    bad = analyze_image(blank, quality, SINGLE_CELL, "test", 1, (None, .5), metadata())
    assert bad["model_score"] is None
    image = pixels()
    result = analyze_image(image, technical_quality(image), "Thick-film field", "test", 2, (None, .5), metadata())
    assert result["result"] == "Unsupported specimen"
    assert result["model_score"] is None
    assert result["model_id"] is None


def test_abstention_report_and_occlusion():
    image = pixels()
    quality = technical_quality(image)
    result = analyze_image(image, quality, SINGLE_CELL, "test", 1, (model_score(.51), .5), metadata())
    assert result["result"] == "Indeterminate · review band"
    for key in ("species", "developmental_stage", "parasite_count", "parasite_density", "parasitaemia"):
        assert result[key] is None
    assert report_pdf([result], [image]).startswith(b"%PDF")
    assert "Indeterminate" in results_csv([result])
    assert np.allclose(occlusion_effects(model_score(.51), image, .51), 0)


def test_expert_counts_are_gated():
    assert thick_density(100, 200, 8000, protocol_complete=True) == 4000
    assert thick_density(25, 500, 4000, protocol_complete=True) == 200
    with pytest.raises(ValueError, match="Insufficient"):
        thick_density(99, 200, 8000, protocol_complete=True)
    with pytest.raises(ValueError, match="Insufficient"):
        thick_density(100, 200, 8000, protocol_complete=False)
    assert thin_parasitaemia(10, 1000, protocol_complete=True) == 1
    with pytest.raises(ValueError, match="exceed"):
        thin_parasitaemia(12, 10, protocol_complete=True)


def test_3d_map_counts_once_and_preserves_missingness():
    data = read_observations(DATA_DIR / "malaysia_cases.csv", CASE_FIELDS)
    boundaries = load_boundaries()
    scene = case_scene(data, boundaries, 2024)
    assert [trace.name for trace in scene.data].count(COMBINED_CAPITAL) == 1
    assert next(trace for trace in scene.data if trace.name == "Sabah").z[-1] == 1254
    scene = case_scene(data, boundaries, 2025)
    assert "Putrajaya" not in [trace.name for trace in scene.data]
    assert any(trace.z[-1] == 0 for trace in scene.data[1:])


def test_warning_signs_override_low_exposure_and_reported_laboratory_results():
    result = assess(Answers(reported_positive_lab=True))
    assert result.urgent and result.clinical_message == LAB_POSITIVE
    result = assess(Answers(reported_positive_lab=True, warning_signs=("Difficulty breathing",)))
    assert result.urgent and result.clinical_message == EMERGENCY


@pytest.mark.parametrize(("kind", "score", "headline", "detail"), [
    (SINGLE_CELL, .85, "Potentially parasitized cell", "one cell"),
    (SINGLE_CELL, .12, "Cell classified as uninfected", "cannot rule out malaria"),
    (SINGLE_CELL, .51, "Inconclusive AI result", "close to the classification threshold"),
    ("Non-microscopy image", None, "Non-microscopy image", "You marked this"),
    ("Thick-film field", None, "Full microscopy field", "did not produce an AI result"),
    ("Unknown or other", None, "Image type unconfirmed", "confirmed single-cell crop"),
])
def test_image_result_explains_the_actual_model_or_file_outcome(kind, score, headline, detail):
    image = pixels()
    bundle = (model_score(score), .5) if score is not None else (None, .5)
    result = analyze_image(image, technical_quality(image), kind, "test", 1, bundle, metadata())
    title, description = explain_image_result(result)
    assert title == headline
    assert detail in description
    assert result["model_score"] == score



def test_reference_counts_are_from_the_matching_cell_benchmark():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "models" / "manifest.json").read_text())
    evaluation = json.loads((root / "results" / "metrics" / "evaluation.json").read_text())
    evidence = reference_evidence(manifest, evaluation, .5)
    assert evidence["training_images"] == 18685
    assert evidence["held_out_images"] == 4962
    band = evidence["score_band"]
    assert (band["lower"], band["upper"], band["upper_inclusive"]) == (.5, .6, False)
    assert (band["uninfected_total"], band["parasitized_total"]) == (2045, 2917)
    assert score_band_index(0) == 0 and score_band_index(1) == 9
    assert reference_evidence(manifest, {**evaluation, "model_sha256": "different"}, .5) is None
    assert reference_evidence(manifest, evaluation, None) is None


def test_cell_status_and_reference_data_do_not_assign_patient_risk():
    image = pixels()
    result = analyze_image(image, technical_quality(image), SINGLE_CELL, "test", 1, (model_score(.85), .5), metadata())
    assert explain_image_result(result)[0] == "Potentially parasitized cell"
    assert result["patient_infection_risk_status"] == PATIENT_RISK_STATUS
    assert "appropriate laboratory testing" in result["patient_infection_risk_explanation"]
    assert PATIENT_RISK_STATUS in results_csv([result])
