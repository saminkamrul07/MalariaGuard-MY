"""Test byte validation, model loading and real NIH cell predictions."""

import io
import os
from pathlib import Path

import pytest
from PIL import Image

from src.classifier import CELL_LIMITATION, ModelError, load_model, model_metadata, predict_cell
from src.preprocessing import MAX_BYTES, ImageValidationError, decode_image, model_pixels
from training.dataset import build_manifest, cap_development_cells, patient_id, split_patients

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("MALARIAGUARD_TEST_DATA", ROOT / "data" / "raw" / "nih"))


def image_bytes(mode="L", image_format="PNG", size=(16, 24)):
    output = io.BytesIO()
    Image.new(mode, size, 96).save(output, format=image_format)
    return output.getvalue()


@pytest.mark.parametrize("format_name", ["PNG", "JPEG", "TIFF", "WEBP"])
def test_preprocessing(format_name):
    image = decode_image(image_bytes(image_format=format_name))
    pixels = model_pixels(image)
    assert image.mode == "RGB"
    assert pixels.shape == (224, 224, 3)
    assert str(pixels.dtype) == "uint8"


@pytest.mark.parametrize("raw", [b"not an image", image_bytes(image_format="GIF"), b"",
                                 image_bytes()[:39], b"x" * (MAX_BYTES + 1)])
def test_rejects_invalid_content(raw):
    with pytest.raises(ImageValidationError):
        decode_image(raw)


def test_decode_respects_orientation_and_removes_metadata():
    output = io.BytesIO()
    image = Image.new("RGB", (60, 80))
    exif = image.getexif()
    exif[274] = 6
    exif[270] = "private description"
    image.save(output, format="JPEG", exif=exif)
    decoded = decode_image(output.getvalue())
    assert decoded.size == (80, 60)
    assert not decoded.info
    assert not decoded.getexif()


def test_multiframe_tiff_is_rejected():
    output = io.BytesIO()
    image = Image.new("RGB", (80, 80))
    image.save(output, format="TIFF", save_all=True, append_images=[image.copy()])
    with pytest.raises(ImageValidationError, match="single-frame"):
        decode_image(output.getvalue())


def test_pixels_limit():
    with pytest.raises(ImageValidationError, match="16 megapixels"):
        decode_image(image_bytes(size=(4_001, 4_001)))


def test_model_missing(tmp_path):
    with pytest.raises(ModelError, match="missing or incompatible"):
        load_model(tmp_path)


def test_model_warning_wording():
    assert "does not exclude malaria" in CELL_LIMITATION


def test_patient_group_aliases():
    assert patient_id("C47P8thinOriginalOlympusCX21") == patient_id("C47P8thin_Original_Motic") == "P8"
    assert patient_id("C51AP12thinF") == "P12"
    assert patient_id("C12NThinF") == "N12"


@pytest.fixture(scope="module")
def audited():
    if not (DATA / "cell_images").is_dir():
        pytest.skip("Acquire the NIH archive with python -m training.dataset to run data integration tests.")
    frame, audit = build_manifest(DATA)
    return split_patients(frame, 42), audit


def test_real_dataset_patient_and_duplicate_isolation(audited):
    frame, audit = audited
    assert audit["mapped_images"] == 27_558
    assert audit["mapped_patients"] == 200
    assert frame.groupby("patient")["split"].nunique().eq(1).all()
    assert frame["sha256"].is_unique
    capped = cap_development_cells(frame, 24, 42)
    assert len(capped[capped["split"].eq("test")]) == len(frame[frame["split"].eq("test")])
    development = capped[capped["split"].ne("test")]
    assert development.groupby(["split", "patient", "label"]).size().max() == 24
    assert frame.groupby("split")["patient"].nunique().to_dict() == {"test": 30, "train": 140, "validation": 30}


@pytest.fixture(scope="module")
def trained():
    if not (ROOT / "models" / "manifest.json").is_file():
        pytest.skip("Install the model bundle to run trained inference tests.")
    assert model_metadata(ROOT / "models")["threshold"] == 0.5
    return load_model(ROOT / "models")


@pytest.mark.parametrize("dataset_label, expected", [(0, "Uninfected"), (1, "Potentially parasitized")])
def test_real_cell_upload_and_inference(dataset_label, expected, audited, trained):
    # These fixed, correctly classified held-out cells are integration examples only.
    import json

    with (ROOT / "tests" / "held_out_cases.json").open(encoding="utf-8") as raw:
        examples = json.load(raw)
    frame, _ = audited
    record = frame.loc[frame["sha256"].eq(examples[str(dataset_label)])].iloc[0]
    assert (record["label"], record["split"]) == (dataset_label, "test")
    model, threshold = trained
    image = decode_image((DATA / record["path"]).read_bytes())
    label, score = predict_cell(model, image, threshold)
    assert 0 <= score <= 1
    assert label == expected
