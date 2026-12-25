#!/usr/bin/env python3
"""src/font/en-vwf.png + en-vwf.json (the English font shared with the Another World translation: 8x16 cells from U+0020,
black is ink) -> src/font/en-font.json: for each of U+0020..U+007E, 14 one-byte rows (MSB = left, left-aligned) and the
advance in pixels. Signs the sheet lacks are drawn here. Needs Pillow: python3 tools/font/mk_font.py"""
import json
from pathlib import Path

from PIL import Image

FONT = Path(__file__).resolve().parents[2] / "src" / "font"
ROWS, TOP = 14, 2  # the sheet's 16 rows lose their two blank ones at the top: capitals on rows 2-10, tails to 12
SIGNS = {  # rows from row 2, "#" ink
    "#": ".#.#.|.#.#.|#####|.#.#.|.#.#.|.#.#.|#####|.#.#.|.#.#.",
    "$": "..#..|.####|#.#..|#.#..|.###.|..#.#|..#.#|####.|..#..",
    "<": "....|...#|..#.|.#..|#...|.#..|..#.|...#",
    ">": "....|#...|.#..|..#.|...#|..#.|.#..|#...",
    "@": ".###.|#...#|#.###|#.#.#|#.#.#|#.###|#....|#...#|.###.",
    "[": "##|#.|#.|#.|#.|#.|#.|#.|##",
    "\\": "#....|#....|.#...|.#...|..#..|...#.|...#.|....#|....#",
    "]": "##|.#|.#|.#|.#|.#|.#|.#|##",
    "^": "..#..|.#.#.|#...#",
    "_": ".....|.....|.....|.....|.....|.....|.....|.....|#####",
    "`": "#.|.#",
    "{": "..#|.#.|.#.|.#.|#..|.#.|.#.|.#.|..#",
    "|": "#|#|#|#|#|#|#|#|#",
    "}": "#..|.#.|.#.|.#.|..#|.#.|.#.|.#.|#..",
    "~": ".....|.....|.....|.#..#|#.##.",
}


def main():
    meta = json.loads((FONT / "en-vwf.json").read_text())
    w, h = meta["cell"]
    sheet = Image.open(FONT / "en-vwf.png").convert("1")
    out = {}
    for code in range(0x20, 0x7F):
        ch, i = chr(code), code - meta["first"]
        if ch in SIGNS:
            rows = [0] * TOP + [int(r.replace("#", "1").replace(".", "0").ljust(8, "0"), 2) for r in SIGNS[ch].split("|")]
            rows += [0] * (ROWS - len(rows))
            width = SIGNS[ch].index("|") + 1
        else:
            cell = [sum(0x80 >> x for x in range(w) if not sheet.getpixel((i % 16 * w + x, i // 16 * h + y))) for y in range(h)]
            assert not any(cell[:TOP]) and len(cell) == ROWS + TOP, ch
            rows, width = cell[TOP:], meta["widths"][ch]
        out[ch] = {"rows": bytes(rows).hex(), "width": width}
    (FONT / "en-font.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    main()
