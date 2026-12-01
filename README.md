# ENIMDA

[![pypi](https://img.shields.io/pypi/v/enimda)](https://pypi.org/project/enimda/)
[![python](https://img.shields.io/pypi/pyversions/enimda)](https://pypi.org/project/enimda/)
[![license](https://img.shields.io/pypi/l/enimda)](https://github.com/neurophant/enimda/blob/master/LICENSE)
[![ci](https://github.com/neurophant/enimda/actions/workflows/ci.yml/badge.svg)](https://github.com/neurophant/enimda/actions/workflows/ci.yml)
[![built with punchtape](https://punchtape.dev/assets/badge.svg)](https://github.com/neurophant/punchtape)

Entropy-based image border detection: finds out if your image has a frame or
whitespace around it and returns the offsets of every side, so the frame can
be trimmed. Uniform, textured and gradient frames are found without a
background colour, animated GIFs are supported.

![ENIMDA: the blocks sliding from the edge to the center](https://raw.githubusercontent.com/neurophant/enimda/master/algorithm.gif)

## Requirements

Python 3.11 or newer, [numpy](https://pypi.org/project/numpy/) 2.4 or
newer and [Pillow](https://pypi.org/project/Pillow/) 13.0 or newer.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install enimda
```

## Usage

Find the borders of an image in one call:

```python
from enimda import find_borders


borders = find_borders("test.gif")

print(borders)  # Borders(top=12, right=72, bottom=9, left=80)
```

`Borders` is a named tuple of the offsets in pixels: top, right, bottom, left,
in the order of the image before any trimming. It compares equal to the plain
tuple that enimda 2.x returned. `as_box()` turns it into a crop box for Pillow:

```python
from PIL import Image

from enimda import find_borders


with Image.open("test.gif") as image:
    image = image.convert("RGB")

borders = find_borders("test.gif")
image.crop(borders.as_box(image.size)).save("trimmed.png")
```

Load an image once to scan it several times or to trim it directly:

```python
from enimda import ENIMDA


em = ENIMDA(fp="test.gif", limit=10)

em.scan(fast=False)  # slower iterations, may over-trim dark edges
em.scan(columns=40)  # only 40 random columns of every side, faster
em.crop(padding=5)  # first frame without the frame, 5 frame pixels kept
em.scan(per_frame=True)  # a Borders for each of the 10 loaded frames
```

## Parameters

| Parameter | Meaning |
|---|---|
| `fp` | Path to the file or a file object opened in binary mode. |
| `limit` | Maximum number of frames analyzed for animated images; the first frame is always among them. The smallest offset of every side wins over the frames. |
| `size` | The image is scaled down to fit this size before the scan; the offsets are given in pixels of the original image. A scan of a 250 px image takes about 10 ms. |
| `seed` | Seed for the frames picked by `limit` and the columns picked by `columns`. The default makes every call with the same parameters return the same offsets; `seed=None` picks at random, as enimda 2.x always did. |
| `rows` | Share of the height analyzed on every side, a quarter by default: no side is reported wider than that. |
| `threshold` | Frame aggressiveness: a block is frame while its entropy is below this share of the entropy of the picture next to it. Raise it for a frame almost as noisy as the picture. |
| `fast` | One iteration per side by default. `fast=False` repeats the search from the found border: it helps thick frames and may over-trim dark edges of the picture. |
| `columns` | Analyze only this many random columns of every side instead of all of them. Faster on large images, less precise. |

## Algorithm

For each side of the image, starting from the top and rotating the image
counterclockwise to keep the side of interest on top:

1. Take the upper block, 25% of the image height.
2. Take the lower block of the same height below it.
3. Calculate the entropy of both blocks and the ratio of the upper to the
   lower.
4. Make the upper block one pixel shorter.
5. Repeat from the second point until the upper block is one pixel high.
6. The border is where the ratio is at its minimum, if the minimum is below
   the threshold.

A frame is uniform or nearly so, so its entropy is far below the entropy of
the picture. That is why a frame is found without knowing its colour, and
why gradient and textured frames are found too, which defeat trimming by
colour difference.

![Sliding from edge to center, searching for minimum entropy ratio](https://raw.githubusercontent.com/neurophant/enimda/master/algorithm.gif)

## Compared to Pillow

A frame of one colour is trimmed by Pillow alone, and orders of magnitude
faster:

```python
from PIL import Image, ImageChops

with Image.open("test.jpg") as image:
    image = image.convert("RGB")

background = Image.new(image.mode, image.size, image.getpixel((0, 0)))
box = ImageChops.difference(image, background).getbbox()
```

Use enimda when the frame is not one colour: a gradient frame (on a 7 px
gradient frame enimda finds 7 px, `getbbox` finds 0 to 4 px with any
threshold), a noisy JPEG frame, or when the frames of an animated image
must share one offset. For a perfectly uniform frame `getbbox` is also
one pixel more exact, see the limits below.

## Known limits

- A perfectly uniform frame is reported one pixel wider than it is: the
  first row of the picture always joins a uniform run.
- A frame is found only while its entropy is below the threshold, a half
  by default, of the entropy of the picture next to it. A frame as noisy
  as the picture is not found; a mid-grey noisy frame needs a higher
  `threshold`.
- The exact offsets of a JPEG differ by a pixel between decoders.

## Tests

```bash
python -m pip install --upgrade pip
python -m pip install --group dev -e .
pytest
```

Every picture of the repository, the fixtures and the animation above,
is generated by `python -m tests.generate`: noise and gradients from
fixed seeds, nothing downloaded.

## Changelog

See [CHANGELOG.md](https://github.com/neurophant/enimda/blob/master/CHANGELOG.md).
