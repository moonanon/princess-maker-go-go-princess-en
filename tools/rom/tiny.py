# A narrow cut of the English font (Abaddon), for labels too long for their cell: same height and shapes, with columns
# taken out until a letter is 4 px (capitals and m/w 5). Used for the stat labels (bytes F0 nn, nn indexing LETTERS,
# drawn by a hook in mainpatch) and stamped into 8 px pieces for PSX.EXE's fixed-pitch text (psxpatch).
import string

import font

ROWS = font.ROWS
LEAD = 0xF0
# the letters MAIN.EXE stores; "_": a blank 1 px advance
LETTERS = sorted(string.ascii_letters + "_'-.")
# a letter's second byte is FIRST + its index: never NUL, never "%" (labels pass through the game's sprintf)
FIRST = 0x40
WIDE = set("mwMW")
# letters the column rule draws badly (diagonals mostly), by hand: rows from the top of the cell, "#" ink
HAND = {
    "'": "#|#|#",
    "-": "...|...|...|...|...|...|...|###",
    "B": "....|###.|#..#|#..#|#..#|###.|#..#|#..#|#..#|#..#|###.",
    "k": "#...|#...|#...|#...|#..#|#..#|#.#.|##..|#.#.|#..#|#..#",
    "K": "....|#..#|#..#|#.#.|#.#.|##..|##..|#.#.|#.#.|#..#|#..#",
    "w": ".....|.....|.....|.....|#...#|#...#|#.#.#|#.#.#|#.#.#|#.#.#|.#.#.",
    "W": ".....|#...#|#...#|#...#|#...#|#.#.#|#.#.#|#.#.#|#.#.#|.#.#.|.#.#.",
    "z": "....|....|....|....|####|...#|..#.|.##.|.#..|#...|####",
    "Z": "....|####|...#|...#|..#.|..#.|.#..|.#..|#...|#...|####",
    "A": "....|.##.|#..#|#..#|#..#|#..#|####|#..#|#..#|#..#|#..#",
    "M": ".....|#...#|##.##|##.##|#.#.#|#.#.#|#...#|#...#|#...#|#...#|#...#",
    "N": "....|#..#|##.#|##.#|##.#|##.#|#.##|#.##|#.##|#.##|#..#",
    "V": "....|#..#|#..#|#..#|#..#|#..#|#..#|.##.|.##.|.##.|.##.",
    "X": "....|#..#|#..#|#..#|.##.|.##.|.##.|.##.|#..#|#..#|#..#",
    "Y": "...|#.#|#.#|#.#|#.#|.#.|.#.|.#.|.#.|.#.|.#.",
    "v": "....|....|....|....|#..#|#..#|#..#|#..#|.##.|.##.|.##.",
    "x": "....|....|....|....|#..#|#..#|.##.|.##.|.##.|#..#|#..#",
    "y": "....|....|....|....|#..#|#..#|#..#|#..#|#..#|#..#|.###|...#|...#|###.",
}


def _columns(ch):
    i = ord(ch) - 0x21
    rows = font.GLYPHS[i * ROWS:(i + 1) * ROWS]
    width = font.WIDTHS[ord(ch) - 0x20] - 1
    return [tuple(r >> (7 - x) & 1 for r in rows) for x in range(width)]


def _narrow(ch):
    cols = _columns(ch)
    target = 5 if ch in WIDE else 4
    while len(cols) > target:
        # drop the column that differs least from a neighbour (a repeated one costs nothing), the outer ones last
        def cost(i):
            near = [cols[j] for j in (i - 1, i + 1) if 0 <= j < len(cols)]
            return min(sum(a != b for a, b in zip(cols[i], n)) for n in near) + (3 if i in (0, len(cols) - 1) else 0)
        del cols[min(range(len(cols)), key=lambda i: (cost(i), abs(i - len(cols) // 2)))]
    return cols


def _glyph(ch):
    """(rows, ink width)"""
    if ch in "_|":  # "|": stands for a space while encoding
        return bytes(ROWS), 0
    if ch in HAND:
        pat = HAND[ch].split("|")
        rows = bytes(sum(0x80 >> x for x, p in enumerate(r) if p == "#") for r in pat)
        return rows.ljust(ROWS, b"\0"), len(pat[0])
    cols = _narrow(ch)
    return bytes(sum(0x80 >> x for x, c in enumerate(cols) if c[y]) for y in range(ROWS)), len(cols)


_MADE = {c: _glyph(c) for c in string.ascii_letters + "._|'-"}
GLYPHS = b"".join(_MADE[c][0] for c in LETTERS)
WIDTHS = bytes(1 if c == "_" else _MADE[c][1] + 1 for c in LETTERS)  # advance in px


def encode(text):
    return b"".join(bytes([LEAD, FIRST + LETTERS.index(c)]) for c in text)


def width(text):
    return sum(WIDTHS[LETTERS.index(c)] for c in text)


def strip(text, cell=8):
    """`text` in the narrow letters, cut into cells for a fixed-pitch drawer: each ROWS one-byte rows."""
    span = (sum(3 if c == " " else _MADE[c][1] + 1 for c in text) + cell - 2) // cell * cell
    lines, x = [0] * ROWS, 0
    for ch in text:
        if ch == " ":
            x += 3
            continue
        rows, w = _MADE[ch]
        for y in range(ROWS):
            for i in range(w):
                if rows[y] & 0x80 >> i:
                    lines[y] |= 1 << (span - 1 - x - i)
        x += w + 1
    return [bytes(v >> (span - cell - c) & 0xFF for v in lines) for c in range(0, span, cell)]
