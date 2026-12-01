"""Fixtures: generated pictures with a known frame, and the real files.

Generated pictures are built from a seeded generator, so their expected
borders do not depend on an image decoder or on the platform.
"""

import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

FILES = Path(__file__).parent
WIDTH = 7  # frame width of the generated pictures
SIDE = 200  # side of the generated pictures
SEED = 2026


def frame(kind, mask, rng):
    """Pixel values of a frame layer"""
    if kind == "solid":
        return np.zeros(mask.shape, dtype=np.uint8)
    if kind == "dark noise":
        return rng.integers(0, 9, mask.shape).astype(np.uint8)
    if kind == "white noise":
        return rng.integers(247, 256, mask.shape).astype(np.uint8)
    if kind == "gray noise":
        return rng.integers(120, 137, mask.shape).astype(np.uint8)
    raise ValueError(kind)


def body(kind, rng, side):
    """Pixel values of the picture inside the frame"""
    if kind == "noise":
        return rng.integers(0, 256, (side, side), dtype=np.uint8)
    if kind == "smooth":
        base = np.linspace(100, 200, side).astype(np.int64)[:, None]
        return np.clip(
            base + rng.integers(-3, 4, (side, side)), 0, 255
        ).astype(np.uint8)
    raise ValueError(kind)


def picture(framing, content, rng):
    """Grayscale picture with a frame of WIDTH pixels, or without one"""
    if framing is None:
        return body(content, rng, SIDE)

    rows, cols = np.mgrid[0:SIDE, 0:SIDE]
    distance = np.minimum(
        np.minimum(rows, SIDE - 1 - rows),
        np.minimum(cols, SIDE - 1 - cols),
    )
    image = np.zeros((SIDE, SIDE), dtype=np.uint8)
    if framing == "gradient":
        ramp = np.linspace(0, 70, WIDTH).astype(np.uint8)
        image = ramp[np.minimum(distance, WIDTH - 1)]
    else:
        ring = distance < WIDTH
        image[ring] = frame(framing, ring, rng)[ring]
    inner = WIDTH
    image[inner : SIDE - inner, inner : SIDE - inner] = body(
        content, rng, SIDE - 2 * WIDTH
    )
    return image


def stream(image):
    """PNG file object of a grayscale array"""
    buffer = io.BytesIO()
    Image.fromarray(image, "L").save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


@pytest.fixture
def generated():
    """File object of a generated picture"""

    def make(framing="solid", content="noise", seed=SEED):
        return stream(picture(framing, content, np.random.default_rng(seed)))

    return make
