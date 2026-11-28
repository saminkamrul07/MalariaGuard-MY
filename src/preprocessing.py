"""Shared image decoding and resizing for training and inference."""

from io import BytesIO

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

IMAGE_SIZE = (224, 224)
FORMATS = {"PNG", "JPEG"}
MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 16_000_000


class ImageValidationError(ValueError):
    """A file cannot be used as a model input."""


def decode_image(data: bytes) -> Image.Image:
    if not data or len(data) > MAX_BYTES:
        raise ImageValidationError("Choose a PNG or JPEG file under 8 MB.")
    try:
        with Image.open(BytesIO(data), formats=sorted(FORMATS)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ImageValidationError("The image exceeds 16 megapixels.")
            if getattr(image, "n_frames", 1) != 1:
                raise ImageValidationError("Choose a single-frame image.")
            image.verify()
        with Image.open(BytesIO(data), formats=sorted(FORMATS)) as image:
            return ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ImageValidationError("This file is not a readable PNG or JPEG image.") from exc


def model_pixels(image: Image.Image) -> np.ndarray:
    """Return RGB pixels in [0, 255]. The saved model scales them to [-1, 1]."""
    return np.asarray(image.convert("RGB").resize(IMAGE_SIZE, Image.Resampling.BILINEAR))
