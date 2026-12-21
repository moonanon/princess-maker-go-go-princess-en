# The English font (src/font/abaddon.json, built by tools/font/mk_abaddon.py): 14 one-byte rows a glyph.
import json
import os

ROWS = 14
_FONT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "font", "abaddon.json")))

GLYPHS = b"".join(bytes.fromhex(_FONT[chr(c)]["rows"]) for c in range(0x21, 0x7F))  # from '!'
WIDTHS = bytes(_FONT[chr(c)]["width"] if c < 0x7F else 8 for c in range(0x20, 0x80))  # advance in px, from ' '
assert len(GLYPHS) == 94 * ROWS


def width(text):
    """Pixels a line takes; an inline {code} (a name, a number) counts as 32."""
    n, i = 0, 0
    while i < len(text):
        if text[i] == "{" and "}" in text[i:]:
            n += 32
            i = text.index("}", i) + 1
            continue
        c = ord(text[i])
        n += WIDTHS[c - 0x20] if 0x20 <= c < 0x80 else 6
        i += 1
    return n
