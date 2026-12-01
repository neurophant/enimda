"""Entropy-based image border detection.

enimda finds out if an image has a frame or whitespace around it and returns
the offsets of every side, so the frame can be trimmed. Unlike colour-based
trimming it needs no background colour: a block is frame while its entropy
stays well below the entropy of the picture next to it, which also catches
textured and gradient frames. Animated GIFs are supported: every loaded
frame is scanned and the smallest offset of each side wins.
"""

from __future__ import annotations

import os
import random
from typing import IO, NamedTuple

import numpy as np
from numpy.typing import NDArray
from PIL import Image

__all__ = ["ENIMDA", "Borders", "find_borders"]
__author__ = "Anton Smolin"
__copyright__ = "Copyright (C) 2016-2026 Anton Smolin"
__license__ = "MIT"
__version__ = "3.0.0"

Source = str | os.PathLike[str] | IO[bytes]
Frame = NDArray[np.uint8]
Offsets = tuple[int, int, int, int]

SIDES = 4
BINS = 256


class Borders(NamedTuple):
    """Whitespace offsets of one picture, in pixels

    A tuple of four ints, so it compares equal to the plain tuple that
    enimda 2.x returned.
    """

    top: int
    right: int
    bottom: int
    left: int

    def as_box(
        self, size: tuple[int, int], padding: int = 0
    ) -> tuple[int, int, int, int]:
        """Crop box that removes these borders

        :param size: size of the picture, (width, height)
        :param padding: frame pixels to keep around the picture
        :returns: (left, top, right, bottom) box for Image.Image.crop()"""

        width, height = size
        left = min(max(self.left - padding, 0), width)
        top = min(max(self.top - padding, 0), height)
        return (
            left,
            top,
            max(min(width - max(self.right - padding, 0), width), left),
            max(min(height - max(self.bottom - padding, 0), height), top),
        )


def _side(rot: Frame, *, rows: float, threshold: float, fast: bool) -> int:
    """Find the border of one side, the side of interest on top

    For every candidate offset the entropy of the outer block is divided
    by the entropy of the block of the same height next to it; the offset
    with the smallest ratio below the threshold is the border. Cumulative
    row histograms make every entropy a difference of two histograms, so
    the scan is linear.
    """

    height, width = rot.shape
    limit = round(rows * height)

    # cum[i] is the histogram of rows [0:i]
    cum = np.zeros((height + 1, BINS), dtype=np.int64)
    for index, line in enumerate(rot):
        cum[index + 1] = np.bincount(line, minlength=BINS)
    np.cumsum(cum, axis=0, out=cum)

    def entropy(start: int, stop: int) -> float:
        """Entropy of rows [start:stop]"""
        stop = min(stop, height)
        counts = cum[stop] - cum[start]
        counts = counts[counts > 0]
        probs = counts / ((stop - start) * width)
        return -np.sum(probs * np.log2(probs))

    def ratio(border: int, center: int) -> float | None:
        """Entropy of rows [border:center] over the block next to it"""
        lower = entropy(center, 2 * center - border)
        if lower == 0.0:
            return None
        return entropy(border, center) / lower

    border = 0
    while True:
        # the first block with any entropy: the rows before it are uniform
        # and always count as frame
        start = limit
        for candidate in range(border + 1, limit + 1):
            if entropy(border, candidate) > 0.0:
                start = candidate
                break

        best = 0
        delta = threshold
        for center in reversed(range(start, limit + 1)):
            diff = ratio(border, center)
            if diff is not None and diff < delta and diff < threshold:
                best, delta = center, diff

        if best == 0 or best == border:
            return border

        border = best

        if fast:
            return border


def _scan(
    frame: Frame,
    *,
    rows: float,
    columns: int | None,
    threshold: float,
    fast: bool,
    rng: random.Random,
) -> Offsets:
    """Find borders for one grayscale frame, (top, right, bottom, left)"""

    offsets = []

    for side in range(SIDES):
        rot = np.rot90(frame, k=side) if side else frame

        if columns is not None:
            picks = sorted(
                rng.sample(range(rot.shape[1]), min(columns, rot.shape[1]))
            )
            rot = rot[:, picks]

        offsets.append(_side(rot, rows=rows, threshold=threshold, fast=fast))

    return tuple(offsets)


class ENIMDA:
    """Loaded image ready to be scanned

    Scan one image many times with different parameters through this class;
    for a single call see find_borders().
    """

    __multiplier = None
    __seed = None
    __size = None
    __image = None
    __frames = None

    def __init__(
        self,
        fp: Source,
        *,
        limit: int | None = None,
        size: int | None = None,
        seed: int | None = 0,
    ) -> None:
        """Load image

        :param fp: path to file or file object
        :param limit: max frames to analyze for GIFs, the first frame is
            always among them
        :param size: image will be resized to fit this size, offsets are
            given in pixels of the original image
        :param seed: seed for choosing frames and columns; None makes the
            choice random
        :returns: None"""

        self.__multiplier = 1.0
        self.__seed = seed

        with Image.open(fp) as image:
            count = getattr(image, "n_frames", 1)
            indexes = list(range(count))
            if limit:
                rest = indexes[1:]
                random.Random(seed).shuffle(rest)
                indexes = [0, *sorted(rest[: limit - 1])]
            wanted = set(indexes)

            frames = []
            for index in range(max(indexes) + 1):
                image.seek(index)
                if index in wanted:
                    frames.append(image.copy())

            if size is not None and (
                size < image.width or size < image.height
            ):
                width, height = image.size
                for frame in frames:
                    frame.thumbnail(
                        (size, size), resample=Image.Resampling.NEAREST
                    )
                self.__multiplier = (
                    width / frames[0].width
                    if width > height
                    else height / frames[0].height
                )

            self.__size = image.size
            self.__image = frames[0]
            self.__frames = tuple(
                np.asarray(frame.convert("L")) for frame in frames
            )

    def __scan(
        self,
        *,
        rows: float = 0.25,
        columns: int | None = None,
        threshold: float = 0.5,
        fast: bool = True,
    ) -> list[Offsets]:
        """Find unscaled borders for every loaded frame

        Every call starts the generator anew, so the same parameters give
        the same columns whatever was scanned before.
        """
        rng = random.Random(self.__seed)
        return [
            _scan(
                frame,
                rows=rows,
                columns=columns,
                threshold=threshold,
                fast=fast,
                rng=rng,
            )
            for frame in self.__frames
        ]

    def __scaled(self, borders: Offsets) -> Borders:
        """Bring the offsets of a resized image back to its original size"""
        return Borders(
            *(round(self.__multiplier * value) for value in borders)
        )

    def scan(
        self,
        *,
        rows: float = 0.25,
        columns: int | None = None,
        threshold: float = 0.5,
        fast: bool = True,
        per_frame: bool = False,
    ) -> Borders | tuple[Borders, ...]:
        """Find borders

        :param rows: share of the height analyzed on every side
        :param columns: analyze only this many random columns of every
            side; reproducible through the seed
        :param threshold: frame aggressiveness: a block is frame while its
            entropy is below this share of the entropy of the block next
            to it
        :param fast: only one iteration per side; the slower iterations
            may over-trim dark edges of the picture
        :param per_frame: return a Borders for every loaded frame instead
            of the smallest offsets of them all
        :returns: offsets (top, right, bottom, left) in pixels of the
            original image"""

        found = self.__scan(
            rows=rows, columns=columns, threshold=threshold, fast=fast
        )

        if per_frame:
            return tuple(self.__scaled(borders) for borders in found)

        return self.__scaled(
            tuple(
                min(borders[side] for borders in found)
                for side in range(SIDES)
            )
        )

    def crop(
        self,
        image: Image.Image | None = None,
        *,
        borders: Borders | None = None,
        padding: int = 0,
    ) -> Image.Image:
        """Remove the borders from the first loaded frame or from image

        :param image: picture of the size the image was loaded with;
            default is the first loaded frame
        :param borders: offsets to remove, default is scan()
        :param padding: frame pixels to keep around the picture
        :returns: cropped copy"""

        own = image is None
        if own:
            image = self.__image
        elif image.size != self.__size:
            raise ValueError(
                f"image size {image.size} is not the loaded size {self.__size}"
            )

        if borders is None:
            borders = Borders(
                *(
                    min(borders[side] for borders in self.__scan())
                    for side in range(SIDES)
                )
            )
            if not own:
                borders = self.__scaled(borders)
        elif own and self.__multiplier != 1.0:
            borders = Borders(
                *(round(value / self.__multiplier) for value in borders)
            )

        return image.crop(borders.as_box(image.size, padding))


def find_borders(
    fp: Source,
    *,
    limit: int | None = None,
    size: int | None = None,
    seed: int | None = 0,
    rows: float = 0.25,
    columns: int | None = None,
    threshold: float = 0.5,
    fast: bool = True,
    per_frame: bool = False,
) -> Borders | tuple[Borders, ...]:
    """Find borders of an image in one call

    :param fp: path to file or file object
    :param limit: max frames to analyze for GIFs, the first frame is
        always among them
    :param size: image will be resized to fit this size, offsets are
        given in pixels of the original image
    :param seed: seed for choosing frames and columns; None makes the
        choice random
    :param rows: share of the height analyzed on every side
    :param columns: analyze only this many random columns of every
        side; reproducible through the seed
    :param threshold: frame aggressiveness: a block is frame while its
        entropy is below this share of the entropy of the block next
        to it
    :param fast: only one iteration per side; the slower iterations
        may over-trim dark edges of the picture
    :param per_frame: return a Borders for every loaded frame instead
        of the smallest offsets of them all
    :returns: offsets (top, right, bottom, left) in pixels of the
        original image"""

    return ENIMDA(fp=fp, limit=limit, size=size, seed=seed).scan(
        rows=rows,
        columns=columns,
        threshold=threshold,
        fast=fast,
        per_frame=per_frame,
    )
