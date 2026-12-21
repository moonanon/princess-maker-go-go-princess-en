#!/usr/bin/env python3
"""src/font/abaddon.ttf (Nathan Scott, CC0) -> src/font/abaddon.json: for each of U+0020..U+007E, 14 one-byte rows
(MSB = left, left-aligned) and the advance in pixels. Needs Pillow: /usr/bin/python3 tools/font/mk_abaddon.py"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).resolve().parents[2] / "src" / "font"
ROWS, BASELINE = 14, 11  # rows above the baseline
SPACE = 4


def glyph(font, ch):
    im = Image.new("1", (32, 40))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    d.text((8, 20), ch, font=font, fill=1, anchor="ls")
    x0, y0, x1, y1 = im.getbbox()
    # a glyph reaching past the cell (brackets, quotes) moves inside it
    top = 20 - BASELINE
    top = min(top, y0) if y1 - min(top, y0) <= ROWS else max(top, y1 - ROWS)
    cols = list(range(x0, x1))
    while len(cols) > 8:  # # % @: drop inner columns to fit one byte
        del cols[len(cols) // 2]
    rows = [sum(0x80 >> i for i, x in enumerate(cols) if im.getpixel((x, top + y))) for y in range(ROWS)]
    return {"rows": bytes(rows).hex(), "width": len(cols) + 1}


def main():
    font = ImageFont.truetype(str(FONT / "abaddon.ttf"), 16)
    out = {" ": {"rows": "00" * ROWS, "width": SPACE}}
    for code in range(0x21, 0x7F):
        out[chr(code)] = glyph(font, chr(code))
    (FONT / "abaddon.json").write_text(json.dumps(out, indent=0))


if __name__ == "__main__":
    main()
