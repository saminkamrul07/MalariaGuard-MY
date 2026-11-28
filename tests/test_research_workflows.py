"""Verify result boundaries, research exports, manual calculations and map data."""

from PIL import Image
import numpy as np
import pytest

from src.epidemiology import CASE_FIELDS, COMBINED_CAPITAL, DATA_DIR, load_boundaries, read_observations
from src.exposure_assessment import Answers, EMERGENCY, LAB_POSITIVE, assess
from src.geospatial import case_scene
from src.microscopy import SINGLE_CELL, analyze_image, occlusion_effects, technical_quality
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
