"""The pictures of the repository come from tests/generate.py"""

import numpy as np
import pytest
from PIL import Image, ImageSequence

from enimda import find_borders

from . import generate
from .conftest import FILES

ROOT = FILES.parent


def frames(path):
    """Palette indices of every frame of a GIF"""
    with Image.open(path) as image:
        return [np.asarray(frame) for frame in ImageSequence.Iterator(image)]


def same_frames(first, second):
    return len(first) == len(second) and all(
        np.array_equal(a, b) for a, b in zip(first, second, strict=True)
    )


@pytest.mark.parametrize("name", sorted(generate.PLACES))
def test_picture_is_regenerated(tmp_path, name):
    path = tmp_path / name

    generate.build(name, path)

    committed = ROOT / generate.PLACES[name] / name
    if name.endswith(".gif"):
        # GIF is lossless and the generator writes palette indices, so
        # the frames come out the same on every encoder
        assert same_frames(frames(path), frames(committed))
    else:
        # JPEG encoding differs between encoders: compare what is found
        truth = (generate.FRAME,) * 4 if name == "bordered.jpg" else (0,) * 4
        for fast in (True, False):
            for borders in (
                find_borders(path, fast=fast),
                find_borders(committed, fast=fast),
            ):
                assert all(
                    abs(found - exact) <= 1
                    for found, exact in zip(borders, truth, strict=True)
                )
