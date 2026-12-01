"""Public API of enimda 3.0"""

import tomllib

import numpy as np
import pytest
from PIL import Image

import enimda
from enimda import ENIMDA, Borders, find_borders

from . import generate
from .conftest import FILES

ROOT = FILES.parent
GIF = FILES / "anima" / "bordered.gif"
JPEG = FILES / "fixed" / "bordered.jpg"
FRAME = Borders(12, 72, 9, 80)  # borders of GIF: top, right, bottom, left
SIZE = (480, 265)
CROPPED = (480 - 80 - 72, 265 - 12 - 9)


def first_frame():
    with Image.open(GIF) as image:
        return image.copy()


def test_version_matches_pyproject():
    with (ROOT / "pyproject.toml").open("rb") as pyproject:
        version = tomllib.load(pyproject)["project"]["version"]

    assert version == enimda.__version__


def test_borders_is_a_tuple():
    assert FRAME == (12, 72, 9, 80)
    assert tuple(FRAME) == (12, 72, 9, 80)
    assert (FRAME.top, FRAME.right, FRAME.bottom, FRAME.left) == FRAME
    assert Borders._make((1, 2, 3, 4)).left == 4


@pytest.mark.parametrize(
    ("padding", "expected"), [(0, (80, 12, 408, 256)), (5, (75, 7, 413, 261))]
)
def test_as_box(padding, expected):
    assert FRAME.as_box(SIZE, padding) == expected


def test_as_box_stays_inside():
    assert Borders(500, 500, 500, 500).as_box((10, 10)) == (10, 10, 10, 10)
    assert Borders(4, 4, 4, 4).as_box((10, 10), padding=10) == (0, 0, 10, 10)


def test_find_borders():
    borders = find_borders(GIF)

    assert isinstance(borders, Borders)
    assert borders == FRAME


@pytest.mark.parametrize("source", ["str", "path", "file"])
def test_sources(source):
    if source == "str":
        assert find_borders(str(GIF)) == FRAME
    elif source == "path":
        assert find_borders(GIF) == FRAME
    else:
        with GIF.open("rb") as fp:
            assert find_borders(fp) == FRAME


def test_per_frame():
    frames = find_borders(GIF, per_frame=True)

    assert len(frames) == generate.ANIMA_FRAMES["bordered"]
    assert all(isinstance(borders, Borders) for borders in frames)
    assert tuple(
        min(borders[side] for borders in frames) for side in range(4)
    ) == find_borders(GIF)


def test_scan_is_repeatable():
    em = ENIMDA(fp=GIF)

    assert em.scan() == em.scan()


def test_class_and_function_agree():
    assert ENIMDA(fp=GIF).scan() == find_borders(GIF)
    assert ENIMDA(fp=GIF, limit=10, size=200).scan(fast=False) == find_borders(
        GIF, limit=10, size=200, fast=False
    )


def test_crop():
    em = ENIMDA(fp=GIF)
    cropped = em.crop()

    assert cropped.size == CROPPED
    assert (
        np.asarray(cropped).tolist()
        == np.asarray(first_frame().crop((80, 12, 408, 256))).tolist()
    )
    assert em.crop(padding=5).size == (CROPPED[0] + 10, CROPPED[1] + 10)
    assert em.crop(borders=Borders(0, 0, 0, 0)).size == SIZE


def test_crop_another_picture():
    em = ENIMDA(fp=GIF)

    assert em.crop(first_frame()).size == CROPPED
    with pytest.raises(ValueError, match="not the loaded size"):
        em.crop(Image.new("L", (10, 10)))


def test_crop_resized():
    em = ENIMDA(fp=JPEG, size=200)

    assert em.crop().size == (188, 188)
    with Image.open(JPEG) as image:
        assert em.crop(image.copy()).size == (234, 234)
