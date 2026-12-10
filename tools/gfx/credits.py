# The staff credits (eight 256x256 4bpp pages of white lettering, in MM/STFR2.DAT for the title's Staff Credit and
# again, as bare pixel blocks, in END.EXE for the ending) in English. Rows listed in
# src/gfx/credits.json are erased and redrawn centred in the English font; every other row keeps the game's own
# pixels (the names whose readings are unknown). build.py calls apply(), so no picture of the game is kept in the repo.
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "rom"))
import font  # noqa: E402
import tim  # noqa: E402

SPEC = os.path.join(HERE, "..", "..", "src", "gfx", "credits.json")
INK = {"name": 15, "role": 12}  # palette indices: white, light grey
SHADOW = 1  # near-black, opaque
INK_TOP = min(y for c in "ABDEFHIKL" for y in range(font.ROWS) if font.GLYPHS[(ord(c) - 0x21) * font.ROWS + y])


def draw(px, text, top, ink):
    """px: 256 rows of 256 palette indices; the line's capitals start at row `top`."""
    x = (256 - font.width(text)) // 2
    assert x >= 0, text
    dots = []
    for ch in text:
        if ch != " ":
            rows = font.GLYPHS[(ord(ch) - 0x21) * font.ROWS:(ord(ch) - 0x20) * font.ROWS]
            dots += [(x + i, top - INK_TOP + y) for y in range(font.ROWS) for i in range(8) if rows[y] & 0x80 >> i]
        x += font.WIDTHS[ord(ch) - 0x20]
    for dx, dy in dots:
        if dx < 255 and 0 <= dy < 255 and not px[dy + 1][dx + 1]:
            px[dy + 1][dx + 1] = SHADOW
    for dx, dy in dots:
        if 0 <= dy < 256:
            px[dy][dx] = ink


END_PIXELS = 478436  # END.EXE: the pages' pixels, one after another
PAGE = 128 * 256


def apply(data, end_exe):
    """data: MM/STFR2.DAT, end_exe: END.EXE (bytearrays), rewritten in place. Returns the number of rows redrawn."""
    n = 0
    for k, page in enumerate(json.load(open(SPEC))["pages"]):
        t = tim.parse(data, page["offset"])
        assert t and t["bpp"] == 4 and (t["w"], t["h"]) == (256, 256), page["offset"]
        raw = data[t["pix"]:t["end"]]
        copy = slice(END_PIXELS + k * PAGE, END_PIXELS + (k + 1) * PAGE)
        assert end_exe[copy] == raw, page["offset"]
        px = [[v for b in raw[y * 128:(y + 1) * 128] for v in (b & 15, b >> 4)] for y in range(256)]
        for y0, y1, *_ in page["rows"]:
            for y in range(y0, y1 + 1):
                px[y] = [0] * 256
        for y0, y1, kind, text in page["rows"]:
            draw(px, text, y0 + 1, INK[kind])
            n += 1
        new = bytes(r[x] | r[x + 1] << 4 for r in px for x in range(0, 256, 2))
        data[t["pix"]:t["end"]] = end_exe[copy] = new
    return n
