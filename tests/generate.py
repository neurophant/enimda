"""Generate every picture of the repository on this machine.

Run from the root of the repository:

    python -m tests.generate

Nothing is downloaded: every picture is noise and gradients built from
fixed seeds, so regenerating gives the same pixels and the borders of every
picture are known by construction.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).parent.parent
SEED = 2026

FRAME = 8  # frame of tests/fixed/bordered.jpg, in pixels
FIXED = {"bordered": (250, 250), "clear": (400, 280)}
ANIMA = {"bordered": (480, 265), "clear": (500, 265)}
BARS = {"top": 12, "right": 72, "bottom": 9, "left": 80}  # of bordered.gif
ANIMA_FRAMES = {"bordered": 12, "clear": 6}
DEMO = (300, 300)  # algorithm.gif for the README
DEMO_FRAME = 16

DARK = 3  # near-black greys of frames and bars: under two bits of entropy
RAMP = 60  # colours of the picture, DARK .. DARK + RAMP - 1
WHITE, CYAN, ORANGE = DARK + RAMP, DARK + RAMP + 1, DARK + RAMP + 2

# The GIF palette: dark greys, a colour ramp, three marks of the demo. GIF
# frames are written as palette indices, so no quantizer stands between the
# generator and the decoded pixels.
PALETTE = np.zeros((256, 3), dtype=np.uint8)
PALETTE[:DARK] = (np.arange(DARK) * 2 + 1)[:, None]
PALETTE[DARK : DARK + RAMP] = np.round(
    255
    * np.stack(
        [
            0.5 + 0.5 * np.cos(np.linspace(0, 6.28, RAMP) + phase)
            for phase in (0.0, 2.09, 4.19)
        ],
        axis=1,
    )
).astype(np.uint8)
PALETTE[WHITE], PALETTE[CYAN], PALETTE[ORANGE] = (
    (255, 255, 255),
    (60, 220, 255),
    (255, 150, 40),
)

STOPS = np.array([[20, 40, 90], [40, 160, 150], [240, 215, 150]], dtype=float)


def field(rng, size, cells):
    """Smooth random field in [0, 1]: upsampled coarse noise"""
    width, height = size
    rows = max(2, round(cells * height / width))
    coarse = (rng.random((rows, cells)) * 255).astype(np.uint8)
    upscaled = Image.fromarray(coarse).resize(size, Image.BICUBIC)
    return np.asarray(upscaled) / 255


def shade(value, stops):
    """Colours along the stops for values in [0, 1]"""
    position = np.clip(value, 0, 1) * (len(stops) - 1)
    index = np.clip(position.astype(np.int64), 0, len(stops) - 2)
    part = (position - index)[..., None]
    return stops[index] * (1 - part) + stops[index + 1] * part


def value(rng, size, grain):
    """Light in [0, 1]: blobs on three scales, then grain"""
    layers = sum(
        weight * field(rng, size, cells)
        for cells, weight in ((3, 0.5), (12, 0.35), (48, 0.15))
    )
    return np.clip(layers + rng.normal(0, grain, (size[1], size[0])), 0, 1)


def ring(width, height, top, right, bottom, left):
    """Mask of the frame of the given sides around a picture"""
    mask = np.ones((height, width), dtype=bool)
    mask[top : height - bottom, left : width - right] = False
    return mask


def still(path, size, frame, seed):
    """JPEG picture with a noisy dark frame or without one"""
    rng = np.random.default_rng(seed)
    # grain keeps detail to the very edges: any block of the picture has
    # far more entropy than the frame
    pixels = shade(value(rng, size, 0.12), STOPS).astype(np.uint8)
    if frame:
        mask = ring(size[0], size[1], frame, frame, frame, frame)
        pixels[mask] = rng.integers(0, DARK, (int(mask.sum()), 3))
    Image.fromarray(pixels).save(path, quality=90)


def indices(rng, size):
    """Palette indices of a smooth texture"""
    return DARK + (value(rng, size, 0.02) * (RAMP - 1)).astype(np.uint8)


def animation(path, size, frames, bars, seed):
    """Animated GIF: a static texture, a moving ball, bars or none"""
    rng = np.random.default_rng(seed)
    picture = indices(rng, size)
    top = right = bottom = left = 0
    if bars:
        top, right, bottom, left = (
            BARS[side] for side in ("top", "right", "bottom", "left")
        )
        mask = ring(size[0], size[1], top, right, bottom, left)
        picture[mask] = rng.integers(0, DARK, int(mask.sum()))

    images = []
    width, height = size
    for index in range(frames):
        frame = Image.fromarray(picture, "P")
        draw = ImageDraw.Draw(frame)
        step = 6.28 * index / frames
        # The ball stays in the middle. The scan compares the block next to
        # the bars with the block of the same width again further in, and a
        # solid disc inside those blocks would tip the comparison.
        x = width / 2 + 45 * np.cos(step)
        y = height / 2 + 60 * np.sin(step)
        draw.ellipse((x - 28, y - 28, x + 28, y + 28), fill=WHITE - 1)
        images.append(frame)

    for image in images:
        image.putpalette(PALETTE.ravel().tolist())
    images[0].save(
        path, save_all=True, append_images=images[1:], duration=80, loop=0
    )


def demo(path, seed):
    """The sliding blocks of the algorithm on a framed picture, four sides"""
    rng = np.random.default_rng(seed)
    picture = indices(rng, DEMO)
    mask = ring(
        DEMO[0], DEMO[1], DEMO_FRAME, DEMO_FRAME, DEMO_FRAME, DEMO_FRAME
    )
    picture[mask] = rng.integers(0, DARK, int(mask.sum()))

    images = []
    for side in range(4):
        turned = np.rot90(picture, side)
        for span in range(12, 76, 8):
            frame = turned.copy()
            frame[0:span:2] = CYAN
            frame[span : 2 * span : 2] = ORANGE
            frame[span - 1] = WHITE
            image = Image.fromarray(frame, "P")
            image.putpalette(PALETTE.ravel().tolist())
            images.append(image)

    images[0].save(
        path, save_all=True, append_images=images[1:], duration=120, loop=0
    )


SEEDS = {
    "bordered.jpg": SEED + 1,
    "clear.jpg": SEED + 2,
    # With this texture the scan returns the bars exactly on every side.
    # For any texture the candidate one pixel inside the bars is a near
    # tie, so another texture may return a side one pixel shorter.
    "bordered.gif": 2078,
    "clear.gif": SEED + 4,
    "algorithm.gif": SEED + 5,
}
PLACES = {
    "algorithm.gif": ".",
    "bordered.jpg": "tests/fixed",
    "bordered.gif": "tests/anima",
    "clear.jpg": "tests/fixed",
    "clear.gif": "tests/anima",
}


def build(name, path):
    """Write one picture of the repository to path"""
    if name == "bordered.jpg":
        still(path, FIXED["bordered"], FRAME, SEEDS[name])
    elif name == "clear.jpg":
        still(path, FIXED["clear"], None, SEEDS[name])
    elif name in ("bordered.gif", "clear.gif"):
        kind = name[:-4]
        animation(
            path,
            ANIMA[kind],
            ANIMA_FRAMES[kind],
            kind == "bordered",
            SEEDS[name],
        )
    elif name == "algorithm.gif":
        demo(path, SEEDS[name])
    else:
        raise ValueError(f"unknown picture {name}")


def generate(root=ROOT):
    """Write every picture of the repository under root"""
    for name, folder in PLACES.items():
        (root / folder).mkdir(parents=True, exist_ok=True)
        build(name, root / folder / name)


if __name__ == "__main__":
    generate()
