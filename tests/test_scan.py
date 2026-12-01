"""Borders of pictures generated on the fly and of the repository fixtures"""

import pytest

from enimda import ENIMDA, find_borders

from . import generate
from .conftest import FILES, WIDTH

JPEG = FILES / "fixed" / "bordered.jpg"
JPEG_CLEAR = FILES / "fixed" / "clear.jpg"
GIF = FILES / "anima" / "bordered.gif"
GIF_CLEAR = FILES / "anima" / "clear.gif"
FRAME = generate.FRAME  # frame of JPEG by construction
BARS = tuple(
    generate.BARS[side] for side in ("top", "right", "bottom", "left")
)
GIF_RESIZED = (12, 72, 10, 79)  # BARS after the nearest-neighbour resize

# Pictures generated on the fly: the frame is WIDTH pixels and the pixels
# do not depend on any decoder. A perfectly uniform frame is known to be
# reported one pixel wider, see Known limits in the README.
FRAMED = [
    ("solid", "noise", WIDTH + 1),
    ("solid", "smooth", WIDTH + 1),
    ("dark noise", "noise", WIDTH),
    ("white noise", "noise", WIDTH),
    ("gradient", "noise", WIDTH),
]
CLEAR = ["noise", "smooth"]


def within(borders, truth):
    """Every offset is at most one pixel away from the truth"""
    return all(
        abs(found - exact) <= 1
        for found, exact in zip(borders, truth, strict=True)
    )


@pytest.mark.parametrize(("framing", "content", "expected"), FRAMED)
@pytest.mark.parametrize("fast", [True, False])
def test_generated_frame(generated, framing, content, expected, fast):
    em = ENIMDA(fp=generated(framing, content))

    assert em.scan(fast=fast) == (expected,) * 4


@pytest.mark.parametrize("content", CLEAR)
@pytest.mark.parametrize("fast", [True, False])
@pytest.mark.parametrize("size", [None, 100])
def test_generated_clear(generated, content, fast, size):
    em = ENIMDA(fp=generated(None, content), size=size)

    assert em.scan(fast=fast) == (0, 0, 0, 0)


@pytest.mark.parametrize(("threshold", "expected"), [(0.5, 0), (0.6, WIDTH)])
def test_limit_frame_needs_low_entropy(generated, threshold, expected):
    """Known limit: the frame needs less entropy than the threshold share"""
    em = ENIMDA(fp=generated("gray noise", "noise"))

    assert em.scan(threshold=threshold) == (expected,) * 4


@pytest.mark.parametrize("fast", [True, False])
def test_columns_reproducible(fast):
    """Random columns come from the seed: same call, same offsets"""
    first = ENIMDA(fp=GIF)

    assert first.scan(columns=20, fast=fast) == first.scan(
        columns=20, fast=fast
    )
    assert first.scan(columns=20, fast=fast) == ENIMDA(fp=GIF).scan(
        columns=20, fast=fast
    )


HALF = generate.ANIMA_FRAMES["bordered"] // 2


def test_limit_reproducible():
    first = ENIMDA(fp=GIF, limit=HALF)

    assert first.scan() == ENIMDA(fp=GIF, limit=HALF).scan()
    assert len(first.scan(per_frame=True)) == HALF


def test_limit_never_trims_more_than_all_frames():
    """Fewer frames can only make every offset larger"""
    every = find_borders(GIF)
    limited = find_borders(GIF, limit=HALF)

    assert all(a >= b for a, b in zip(limited, every, strict=True))


@pytest.mark.parametrize("fast", [True, False])
@pytest.mark.parametrize("size", [None, 200])
def test_jpeg_frame(fast, size):
    """JPEG is lossy: the exact offsets depend on the decoder by a pixel"""
    assert within(find_borders(JPEG, size=size, fast=fast), (FRAME,) * 4)


@pytest.mark.parametrize("fast", [True, False])
@pytest.mark.parametrize("size", [None, 200])
def test_jpeg_clear(fast, size):
    assert find_borders(JPEG_CLEAR, size=size, fast=fast) == (0, 0, 0, 0)


@pytest.mark.parametrize("fast", [True, False])
@pytest.mark.parametrize("size", [None, 200])
def test_gif_bars(fast, size):
    """GIF is lossless: the bars are known by construction"""
    borders = find_borders(GIF, size=size, fast=fast)

    assert within(borders, BARS)


@pytest.mark.parametrize("fast", [True, False])
@pytest.mark.parametrize(
    ("size", "expected"), [(None, BARS), (200, GIF_RESIZED)]
)
def test_gif_values_are_stable(fast, size, expected):
    assert find_borders(GIF, size=size, fast=fast) == expected


@pytest.mark.parametrize("fast", [True, False])
@pytest.mark.parametrize("limit", [None, HALF])
def test_gif_clear(fast, limit):
    assert find_borders(GIF_CLEAR, limit=limit, fast=fast) == (0, 0, 0, 0)
