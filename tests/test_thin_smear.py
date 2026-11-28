"""Verify field routing and report safety separately from single-cell inference."""

import csv
import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from src.classifier import ModelError
from src.microscopy import PATIENT_RISK_STATUS, THIN_FIELD, analyze_image, explain_image_result, technical_quality
from src.reporting import report_pdf, results_csv
from src import thin_smear


def model_bundle():
    path = Path(__file__).resolve().parents[1] / "models" / thin_smear.BUNDLE_FILENAME
    return thin_smear.load_field_model(path)


def field_report(image):
    return analyze_image(image, technical_quality(image, thin_field=True), THIN_FIELD, "test", 1, None,
                         {"stain": "Giemsa", "magnification": "Unknown", "model_version": None})


def test_missing_field_model_has_no_score(tmp_path):
    with pytest.raises(ModelError):
        thin_smear.load_field_model(tmp_path / thin_smear.BUNDLE_FILENAME)
    image = Image.fromarray(np.random.default_rng(7).integers(60, 250, (480, 600, 3), dtype=np.uint8))
    report = field_report(image)
    thin_smear.add_field_findings(report, image, None, None)
    assert explain_image_result(report)[0] == "Thin-smear model unavailable"
    assert report["model_score"] is None and "field_analysis" not in report


def test_field_flags_are_coordinates_for_review_and_not_patient_inference(monkeypatch):
    model = model_bundle()
    image = Image.fromarray(np.random.default_rng(7).integers(60, 250, (480, 600, 3), dtype=np.uint8))
    field = thin_smear.CandidateField(np.array([[80., 55., 10.]]), np.zeros((1, 57)), 600, 480, .5)
    monkeypatch.setattr(thin_smear, "extract_candidates", lambda value: field)
    monkeypatch.setattr(thin_smear, "predict_candidates", lambda *args: np.array([.95]))
    report = field_report(image)
    thin_smear.add_field_findings(report, image, model, "field-test")
    assert explain_image_result(report)[0] == "Candidate regions flagged"
    assert report["field_analysis"]["flagged"] == [{"x": 160.0, "y": 110.0, "radius": 20.0, "score": .95}]
    assert report["model_score"] is None
    assert report["parasite_count"] is None and report["parasite_density"] is None
    assert report["patient_infection_risk_status"] == PATIENT_RISK_STATUS
    row = next(csv.DictReader(io.StringIO(results_csv([report]))))
    assert (row["field_regions_screened"], row["field_regions_flagged"]) == ("1", "1")
    assert report_pdf([report], [image]).startswith(b"%PDF")
    monkeypatch.setattr(thin_smear, "predict_candidates", lambda *args: np.array([.2]))
    thin_smear.add_field_findings(report, image, model, "field-test")
    headline, detail = explain_image_result(report)
    assert headline == "No candidate regions flagged"
    assert "cannot rule out malaria" in detail


def test_field_size_gate_prevents_candidate_scoring(monkeypatch):
    image = Image.fromarray(np.random.default_rng(7).integers(50, 250, (300, 440, 3), dtype=np.uint8))
    report = field_report(image)
    monkeypatch.setattr(thin_smear, "inspect_field", lambda *args: pytest.fail("model must not run"))
    thin_smear.add_field_findings(report, image, model_bundle(), "field-test")
    assert explain_image_result(report)[0] == "Image quality too low"
    assert "field_analysis" not in report
