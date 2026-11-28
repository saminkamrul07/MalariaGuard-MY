from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_md5

from src.classifier import UNTRAINED
from src.exposure_assessment import EMERGENCY, FEVER_EXPOSURE
from src import ui

ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    "detection": "AI Detection", "exposure": "Exposure Assessment", "prevention": "Prevention Centre",
    "surveillance": "Epidemiological Dashboard", "research": "Research and Methodology",
    "about": "About the Project", "reports": "Research Reports", "resources": "Scientific Resources",
}


def app():
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()


def open_page(view, route):
    # AppTest.switch_page derives the hash from a filename. These pages declare custom URLs.
    view._page_hash = calc_md5(route)
    return view.run()


@pytest.mark.parametrize("route,title", PAGES.items())
def test_nav_pages_load(route, title):
    view = app()
    assert not view.exception
    assert any("Intelligence for a" in node.proto.body for node in view.get("html"))
    open_page(view, route)
    assert not view.exception
    assert any(f"<h1>{title}</h1>" in node.proto.body for node in view.get("html"))


def test_app_without_weights(tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "MODELS", tmp_path)
    monkeypatch.setattr(ui, "RESULTS", tmp_path)
    view = open_page(app(), "detection")
    assert not view.exception
    assert UNTRAINED in [warning.value for warning in view.warning]
    assert next(button for button in view.button if button.label == "Analyse Image").disabled


def test_exposure_submission_continues_into_prevention():
    view = open_page(app(), "exposure")
    def click(label):
        next(button for button in view.button if button.label == label).click().run()

    view.multiselect(key="screening_symptoms").select("Fever").run()
    click("Next")
    click("Previous")
    assert view.multiselect(key="screening_symptoms").value == ["Fever"]
    for _ in range(4):
        click("Next")
    view.selectbox(key="screening_forest").select("Weekly").run()
    for _ in range(5):
        click("Next")
    click("Review my exposure")
    assert not view.exception
    assert [error.value for error in view.error] == [FEVER_EXPOSURE]
    open_page(view, "prevention")
    assert not view.exception
    assert [error.value for error in view.error] == [FEVER_EXPOSURE]


def test_published_metrics_and_missing_runtime_weights(tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "MODELS", tmp_path)
    view = open_page(app(), "detection")
    assert "The trained model is not installed in this app." in [warning.value for warning in view.warning]
    assert next(button for button in view.button if button.label == "Analyse Image").disabled



def test_exposure_warning_is_shown_before_submission():
    view = open_page(app(), "exposure")
    for _ in range(2):
        next(button for button in view.button if button.label == "Next").click().run()
    view.multiselect(key="screening_signs").select("Difficulty breathing").run()
    assert any(error.value == EMERGENCY for error in view.error)
    assert "malaria_assessment" not in view.session_state
    view.radio[0].set_value("Bahasa Melayu").run()
    assert any("Dapatkan rawatan kecemasan" in error.value for error in view.error)
    assert not view.exception


def test_surveillance_3d_and_year_selectors():
    view = open_page(app(), "surveillance")
    view.select_slider[0].set_value(2024).run()
    view.radio[0].set_value("3D").run()
    assert not view.exception
    assert any("distribution · 2024" in heading.value for heading in view.subheader)
