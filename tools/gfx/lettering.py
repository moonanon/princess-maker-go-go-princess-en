"""Lettering for the title logos: drawn eight times too large, stretched to its box, and laid over the art in layers.

Pixels the English does not cover stay the disc's own; what the Japanese covered is filled by the caller.
"""

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = "src/font/nunito.ttf"


def ell(k):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))


def grow(m, k):
    return cv2.dilate(m.astype(np.uint8), ell(k)) > 0


S = 8


def letters(size, text, box, weight, gap, edge):
    """big mask of the text, stretched to fill the box"""
    w, h = size
    f = ImageFont.truetype(FONT, 200)
    f.set_variation_by_axes([weight])
    n = sum(f.getlength(c) + gap * 20 for c in text)
    im = Image.new("L", (int(n) + 200, 400))
    x = 80
    for c in text:
        ImageDraw.Draw(im).text((x, 300), c, font=f, fill=255, anchor="ls")
        x += f.getlength(c) + gap * 20
    im = im.crop(im.getbbox())
    x0, y0, x1, y1 = [int(v * S) for v in box]
    out = Image.new("L", (w * S, h * S))
    out.paste(im.resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
    return np.asarray(out)


def down(m):
    return cv2.resize(m.astype(np.float32), None, fx=1 / S, fy=1 / S, interpolation=cv2.INTER_AREA)


def lay(base, cover, colour):
    k = cover[..., None]
    A = base[..., 3:] / 255
    c = base[..., :3] * (1 - k) * A + np.asarray(colour, float) * k
    al = k + A * (1 - k)
    return np.dstack([c / np.maximum(al, 1e-6), al * 255])


def shift(m, x, y):
    return np.roll(m, (int(y * S), int(x * S)), (0, 1))
