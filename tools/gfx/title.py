#!/usr/bin/env python3
"""English title logo (MM/CUT0.DAT+80288): build/gfx/title.png, drawn over the disc's own logo.
    /usr/bin/python3 tools/gfx/title.py
The 256x256 texture holds the logo in two halves: x 0-136 at the top, the rest from row 112 + 6 down, placed beside it.
The Japanese lettering is painted out column by column from the ribbon around it and the English drawn over; the
"Go!Go!" is kept."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orig  # noqa: E402

SPLIT, DY, RIGHT_W, H = 136, 112, 150, 112
S = 4  # supersampling for the lettering
# the flag behind the big word, repainted between these x (its edges as drawn on each side of the old lettering)
FLAG_X = (126, 262)
TOP = [(126, 25), (140, 27), (160, 25), (180, 23), (200, 20), (220, 16), (234, 14), (248, 13), (262, 13)]
BOTTOM = [(126, 80), (135, 74), (150, 61), (170, 52), (190, 45), (210, 38), (234, 29), (248, 22), (262, 17)]
RED = [(128, (225, 35, 100)), (150, (165, 0, 55)), (172, (200, 0, 78)), (196, (238, 68, 118)), (215, (200, 5, 82)),
       (234, (228, 60, 112)), (262, (228, 60, 112))]
BLUE = [(128, (112, 126, 175)), (150, (78, 90, 145)), (175, (100, 115, 168)), (200, (84, 96, 150)),
        (222, (140, 156, 200)), (240, (128, 142, 190)), (262, (110, 122, 172))]
EDGE, SHADOW, SHADOW_AT = (45, 35, 55), (48, 48, 48), (8, 5)
# (x0, y0, x1, y1) of the Japanese lettering in the assembled logo
AREAS = [(76, 2, 192, 29), (124, 29, 256, 68)]


def lettering(a):
    """Mask of the old letters (gold, white, dark outline) inside AREAS."""
    r, g, b, al = (a[..., i].astype(int) for i in range(4))
    gold = (r > 140) & (g > 70) & (b < 170) & (r - b > 40)
    white = (r > 150) & (g > 150) & (b > 150) & (abs(r - b) < 45)
    dark = (r < 125) & (g < 45) & (b < 75)
    area = np.zeros(al.shape, bool)
    for x0, y0, x1, y1 in AREAS:
        area[y0:y1, x0:x1] = True
    m = (gold | white | dark) & (al > 0) & area
    grown = np.array(Image.fromarray((m * 255).astype("u1")).filter(ImageFilter.MaxFilter(3))) > 0
    return grown & area


def inked(p):
    r, g, b, al = (int(v) for v in p)
    return bool(al) and ((r < 125 and g < 45 and b < 75) or (r > 140 and g > 70 and r - b > 40))


def paint_out(a, mask):
    out = a.copy()
    h, w = mask.shape
    for x in range(w):
        y = 0
        while y < h:
            if not mask[y, x]:
                y += 1
                continue
            end = y
            while end < h and mask[end, x]:
                end += 1
            up = a[y - 1, x] if y else np.zeros(4, "u1")
            down = a[end, x] if end < h else np.zeros(4, "u1")
            # where the span ends on another letter's outline or face, only the ribbon side is copied
            if inked(down) and not inked(up):
                down = up
            for k in range(y, end):
                t = (k - y + 1) / (end - y + 1)
                if up[3] and down[3]:
                    out[k, x] = (up * (1 - t) + down * t).astype("u1")
                else:
                    out[k, x] = up if t < 0.5 else down
            y = end
    return out


def flag(a):
    """Repaint the flag where the old word covered it: outline, blue stripes, red field, and its shadow."""
    def edges(x):
        return (np.interp(x, *zip(*TOP)), np.interp(x, *zip(*BOTTOM)))

    def shade(stops, x):
        xs, cs = zip(*stops)
        return [int(np.interp(x, xs, [c[i] for c in cs])) for i in range(3)] + [255]
    old = a.copy()
    for x in range(*FLAG_X):
        top, bottom = (int(round(v)) for v in edges(x))
        stop, sbottom = (int(round(v)) + SHADOW_AT[1] for v in edges(x - SHADOW_AT[0]))
        for y in range(a.shape[0]):
            if top <= y <= bottom:
                depth = min(y - top, bottom - y)
                a[y, x] = EDGE + (255,) if depth == 0 else shade(BLUE if depth <= 6 else RED, x)
            elif stop <= y <= sbottom:
                a[y, x] = SHADOW + (255,)
            else:
                a[y, x] = 0
    # holes left under the old subtitle: the flag there looks like the column left of it
    for x in range(76, 126):
        hole = a[22:34, x, 3] == 0
        a[22:34, x][hole] = a[22:34, 72][hole]
    # the "!" that ends "Go!Go!" reaches into the repainted strip: keep its pixels
    keep = old[28:70, 126:130]
    r, g, b = (keep[..., i].astype(int) for i in range(3))
    gold = (r > 140) & (r - b > 40) & (g > 70)
    a[28:70, 126:130][gold] = keep[gold]
    return a


def font(size):
    f = ImageFont.truetype("src/font/nunito.ttf", size)
    f.set_variation_by_axes([1000])
    return f


def word(size, text, box, top, bottom, edge, glint):
    """The lettering as an RGBA layer: gradient fill, thin highlight inside, dark outline, drop shadow."""
    x0, y0, x1, y1 = (v * S for v in box)
    px = size * S
    while True:
        f = font(px)
        l, t, r, b = f.getbbox(text, stroke_width=2 * S)
        if r - l <= x1 - x0 and b - t <= y1 - y0:
            break
        px -= 2
    W = (SPLIT + RIGHT_W) * S, H * S
    at = (x0 + (x1 - x0 - r - l) / 2, y0 + (y1 - y0 - b - t) / 2)

    def mask(stroke, shift=0):
        m = Image.new("L", W, 0)
        ImageDraw.Draw(m).text((at[0] + shift, at[1] + shift), text, font=f, fill=255, stroke_width=stroke,
                               stroke_fill=255)
        return m
    layer = Image.new("RGBA", W, (0, 0, 0, 0))
    layer.paste((48, 48, 48, 255), (0, 0), mask(2 * S, 3 * S))
    layer.paste(edge + (255,), (0, 0), mask(2 * S))
    ramp = np.zeros((W[1], W[0], 4), "u1")
    ys = np.clip((np.arange(W[1]) - y0) / (y1 - y0), 0, 1)[:, None]
    ramp[..., :3] = (np.array(top) * (1 - ys) + np.array(bottom) * ys)[:, None, :]
    ramp[..., 3] = 255
    fill = mask(0)
    layer.paste(Image.fromarray(ramp), (0, 0), fill)
    if glint:
        inner = fill.filter(ImageFilter.MinFilter(S + 1))
        core = inner.filter(ImageFilter.MinFilter(S + 1))
        ring = np.array(inner).astype(int) - np.array(core)
        layer.paste(glint + (255,), (0, 0), Image.fromarray(np.clip(ring, 0, 255).astype("u1")))
    return layer.resize((SPLIT + RIGHT_W, H), Image.LANCZOS)


def main():
    src = orig.image("MM/CUT0.DAT", 80288)
    logo = Image.new("RGBA", (SPLIT + RIGHT_W, H))
    logo.paste(src.crop((0, 0, SPLIT, H)), (0, 0))
    right = src.crop((0, DY, RIGHT_W, DY + H))
    logo.alpha_composite(right, (SPLIT, 0))
    a = np.array(logo)
    logo = Image.fromarray(flag(paint_out(a, lettering(a))))
    logo.alpha_composite(word(34, "Princess", (124, 28, 254, 70), (255, 226, 130), (190, 100, 50), (70, 0, 35),
                              (255, 245, 190)))
    logo.alpha_composite(word(20, "Princess Maker", (78, 2, 196, 29), (255, 255, 255), (205, 205, 225), (70, 0, 35),
                              None))
    out = src.copy()
    out.paste(logo.crop((0, 0, SPLIT, H)), (0, 0))
    out.paste(logo.crop((SPLIT, 0, SPLIT + RIGHT_W, H)), (0, DY))
    orig.save(out, "title.png")


if __name__ == "__main__":
    main()
