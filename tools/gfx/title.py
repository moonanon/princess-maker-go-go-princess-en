#!/usr/bin/env python3
"""English title logo (MM/CUT0.DAT+80288): build/gfx/title.png, drawn over the disc's own logo.
    /usr/bin/python3 tools/gfx/title.py
The 256x256 texture holds the logo in two halves: x 0-136 at the top, the rest from row 112 + 6 down, placed beside it.
"Go!Go!" and all of the flag that can be seen stay the disc's own. Where the Japanese lay, the flag is filled in along its
traced edges, each part (cloth, border, shadow) from its own kind (OpenCV)."""

import os
import sys

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orig
from lettering import S, down, ell, grow, lay, letters, shift

SPLIT, DY, RIGHT_W, H = 136, 112, 150, 112
# the flag's edges, (x, y) as they show between the letters: outer top, cloth's top, cloth's bottom, outer bottom
TOP = [
    (0, 19),
    (16, 20),
    (30, 23),
    (40, 21),
    (56, 18),
    (74, 19),
    (92, 18),
    (104, 19.5),
    (116, 21),
    (130, 19.5),
    (140, 18),
    (160, 16),
    (170, 16),
    (180, 17),
    (190, 18.5),
    (198, 19),
    (208, 18.5),
    (216, 17),
    (224, 14),
    (232, 13),
    (246, 13),
    (256, 15),
    (272, 14),
]
TOPRED = [
    (74, 26),
    (92, 24.5),
    (100, 25.5),
    (108, 27),
    (116, 28.5),
    (124, 28),
    (130, 26.5),
    (140, 24.5),
    (160, 23),
    (166, 22.5),
    (180, 23.5),
    (190, 25.5),
    (200, 26),
    (206, 25.5),
    (212, 24),
    (218, 22),
    (224, 20),
    (232, 20),
    (233, 99),
]
BOTRED = [
    (116, 73.5),
    (122, 71.5),
    (126, 67.5),
    (132, 66),
    (138, 64),
    (144, 60),
    (148, 55.5),
    (152, 52.5),
    (164, 50.5),
    (180, 47),
    (192, 41.5),
    (198, 38),
    (206, 34),
    (216, 30),
    (220, 27.5),
    (224, 25.5),
    (228, 22),
    (232, 20),
]
BOT = [
    (116, 82.5),
    (120, 80.5),
    (126, 76.5),
    (130, 73.5),
    (134, 70.5),
    (138, 67.5),
    (140, 66),
    (143, 64.5),
    (150, 62.5),
    (156, 60),
    (162, 57),
    (172, 54.5),
    (184, 50.5),
    (192, 47.5),
    (204, 43),
    (214, 39.5),
    (222, 36.5),
    (226, 34),
    (234, 28.5),
    (242, 26.5),
    (250, 24.5),
    (260, 20.5),
    (270, 15),
]
NONE, BLUE, RED, EDGE, SHADE = range(5)


def geometry(h, w):
    x = np.arange(w)
    top = np.interp(x, *zip(*TOP))
    bot = np.interp(x, *zip(*BOT))
    y = np.arange(h)[:, None]
    st, sb = np.interp(x - 8, *zip(*TOP)) + 5, np.interp(x - 8, *zip(*BOT)) + 5
    c = np.full((h, w), NONE)
    c[(y >= st) & (y <= sb)] = SHADE
    f = (y >= top) & (y <= bot)
    c[f] = BLUE
    c[f & (y >= np.interp(x, *zip(*TOPRED))) & (y <= np.interp(x, *zip(*BOTRED)))] = RED
    c[f & ((y - top < 1) | (bot - y < 1))] = EDGE
    return c


def clear2(a):
    r, g, b = (a[..., i].astype(int) for i in range(3))
    al = a[..., 3] > 0
    h, w = al.shape
    y, x = np.mgrid[:h, :w]
    gold = (r > 140) & (g > 70) & (b < 170) & (r - b > 40) & (g > b - 10)
    white = (r > 140) & (g > 140) & (b > 140) & (abs(r - b) < 45)
    dark = (r < 130) & (g < 50) & (b < 80) & (r - g > 14) & ~((r - g) > 75)
    grey = (abs(r - g) < 8) & (abs(r - b) < 8) & (r < 70)
    big_ = (x >= 124) & (x < 262) & (y >= 28) & (y < 76)
    small = (x >= 78) & (x < 196) & (y < 30)
    keep = cv2.dilate((gold & (x < 125) & (y >= 30)).astype(np.uint8), ell(9)) > 0  # Go!Go! and its outline
    blue = (b > r + 15) & (b > 90) & (g > 60)
    red = (r > 110) & (r - g > 75) & ~gold
    c = geometry(h, w)
    fine = (blue & (c == BLUE)) | (red & (c == RED)) | (grey & (c == SHADE) & al) | ((c == NONE) & ~al)
    fine &= ~grow((gold | dark | white | (b > 205) & (r > 150)) & ~red, 5) | ~al
    m = (big_ | small) & ~fine & ~keep
    # the shadow of the old letters reaches below and right of them
    m |= (x >= 134) & (x < 276) & (y > 30) & (y < 80) & grey & al & (c == NONE)
    out = a[..., :3].copy()
    A = al.copy()
    known = al & ~m & ~grow(m & (gold | dark | white), 3)
    for k, ok in ((BLUE, blue), (RED, red)):
        src = known & ok & ~grow(m, 3) if k == RED else known & ok
        f = cv2.inpaint(
            np.where(src[..., None], a[..., :3], 0).astype(np.uint8),
            (~src).astype(np.uint8) * 255,
            3,
            cv2.INPAINT_TELEA,
        )
        q = m & (c == k)
        out[q] = f[q]
    out[m & (c == EDGE)] = (45, 35, 55)
    out[m & (c == SHADE)] = (48, 48, 48)
    A[m] = (c != NONE)[m]
    return np.dstack([out, (A * 255).astype(np.uint8)]), m


LINES = (
    ("Princess", (131, 31, 253, 64), 1000, 0.35, 3.4, "gold"),
    ("Princess Maker", (83, 7, 189, 23), 900, 0.6, 3, "white"),
)


def princess(base, lines=LINES, shadow=True):
    """The two lines laid over `base`; with a shadow and hard edges for the texture, without for the movie."""
    h, w = base.shape[:2]
    o = base.astype(float)
    for text, box, wt, gap, edge, style in lines:
        s = letters((w, h), text, box, wt, gap, 1)
        rim = cv2.dilate(s, ell(int(edge * 2 * S / 1.25) | 1))
        H = box[3] - box[1]
        sh = shift(rim, 4, 4) if style == "gold" else shift(rim, 1.5, 1.5)
        flagged = (base[..., 3] > 0) & (base[..., :3].max(-1) > 60)
        if shadow:
            o = lay(o, ((down(sh) / 255 > 0.5) & ~flagged) * 1.0, (48, 48, 48))
        o = lay(o, down(rim) / 255, (62, 8, 36))
        t = np.clip((np.arange(h)[:, None, None] - box[1]) / H, 0, 1)
        if style == "gold":
            o = lay(
                o,
                down(s) / 255,
                np.broadcast_to(np.array((255, 234, 165)) * (1 - t) + np.array((244, 186, 104)) * t, (h, w, 3)),
            )
            i = cv2.erode(s, ell(int(3 * S) | 1))
            o = lay(
                o,
                down(i) / 255,
                np.broadcast_to(np.array((226, 158, 84)) * (1 - t) + np.array((176, 98, 44)) * t, (h, w, 3)),
            )
        else:
            o = lay(
                o,
                down(s) / 255,
                np.broadcast_to(np.array((255, 255, 255)) * (1 - t) + np.array((176, 192, 206)) * t, (h, w, 3)),
            )
    if shadow:
        o[..., 3] = np.where(o[..., 3] > 120, 255, 0)
    return o.clip(0, 255).astype(np.uint8)


def main():
    src = orig.image("MM/CUT0.DAT", 80288)
    logo = Image.new("RGBA", (SPLIT + RIGHT_W, H))
    logo.paste(src.crop((0, 0, SPLIT, H)), (0, 0))
    logo.alpha_composite(src.crop((0, DY, RIGHT_W, DY + H)), (SPLIT, 0))
    logo = Image.fromarray(princess(clear2(np.array(logo))[0]))
    out = src.copy()
    out.paste(logo.crop((0, 0, SPLIT, H)), (0, 0))
    out.paste(logo.crop((SPLIT, 0, SPLIT + RIGHT_W, H)), (0, DY))
    orig.save(out, "title.png")


if __name__ == "__main__":
    main()
