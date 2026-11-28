"""Load a trusted local Keras artifact and interpret a cell-level output."""

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from src.preprocessing import IMAGE_SIZE, model_pixels

MODEL_FILENAME = "malariaguard.keras"
MANIFEST_FILENAME = "manifest.json"
UNTRAINED = "Model not yet trained or evaluated."
CELL_LIMITATION = "An uninfected cell classification does not exclude malaria in a patient."


class ModelError(RuntimeError):
    """The local model bundle cannot provide a valid prediction."""


def file_digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def model_metadata(directory: Path) -> dict:
    try:
        model_path = directory / MODEL_FILENAME
        metadata = json.loads((directory / MANIFEST_FILENAME).read_text(encoding="utf-8"))
        threshold = metadata["threshold"]
        if isinstance(threshold, bool) or not isinstance(threshold, (float, int)) or not 0 < threshold < 1:
            raise ValueError("Invalid threshold")
        if metadata["class_order"] != ["Uninfected", "Parasitized"]:
            raise ValueError("Invalid class order")
        if file_digest(model_path) != metadata["model_sha256"]:
            raise ValueError("Model checksum differs from its manifest")
        return metadata
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ModelError("The local model and its manifest are missing or incompatible.") from exc


def load_model(directory: Path):
    metadata = model_metadata(directory)
    try:
        import tensorflow as tf

        model = tf.keras.models.load_model(directory / MODEL_FILENAME, compile=False, safe_mode=True)
        if tuple(model.input_shape[1:]) != (*IMAGE_SIZE, 3) or tuple(model.output_shape[1:]) != (1,):
            raise ValueError("Incorrect input or output shape")
    except (ImportError, OSError, ValueError, RuntimeError, TypeError, AttributeError) as exc:
        raise ModelError("The model could not be loaded. Check the TensorFlow installation and model files.") from exc
    return model, float(metadata["threshold"])


def predict_cell(model, image, threshold: float) -> tuple[str, float]:
    try:
        output = np.asarray(model(model_pixels(image)[None, ...], training=False))
        if output.shape != (1, 1):
            raise ValueError("Expected a single cell score")
        score = float(output[0, 0])
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("Expected a finite score between zero and one")
    except (ValueError, TypeError, RuntimeError) as exc:
        raise ModelError("The model did not return a valid cell score.") from exc
    return ("Potentially parasitized" if score >= threshold else "Uninfected"), score
