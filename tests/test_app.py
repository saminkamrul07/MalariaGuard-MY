from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_md5

from src.classifier import UNTRAINED
from src.exposure_assessment import FEVER_EXPOSURE
from src import ui

ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    "detection": "AI Detection", "exposure": "Exposure Assessment", "prevention": "Prevention Centre",
    "surveillance": "Epidemiological Dashboard", "research": "Research and Methodology",
    "about": "About the Project",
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

    next(widget for widget in view.checkbox if "forest" in widget.label).check()
    click("Next")
    click("Previous")
    assert next(widget for widget in view.checkbox if "forest" in widget.label).value
    for _ in range(3):
        click("Next")
    next(widget for widget in view.checkbox if widget.label == "Fever").check()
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
