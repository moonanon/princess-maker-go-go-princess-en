# The board's remaining Japanese pictures in English: the season card ("1年目 春" -> "Year 1 Spring"), the small
# in-game logo (its "Go!Go!" kept) and the "キッス" effect. build.py calls apply(), which draws straight into each
# TIM's palette indices (the logo's palettes are a ramp the game cycles, so colours cannot be matched from a PNG).
#   /usr/bin/python3 tools/gfx/boardgfx.py        a preview in build/boardgfx.png
# Needs Pillow and the Nunito font (as tools/gfx/title.py).
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "rom"))
import font as pixelfont  # noqa: E402
import tim  # noqa: E402

SPEC = os.path.join(HERE, "..", "..", "src", "gfx", "boardgfx.json")
S = 4  # supersampling

# the card's palette: a grey ramp, 8 transparent, 4 black
CARD_CLEAR, CARD_BLACK = 8, 4
CARD_RAMP = [0, 1, 2, 3, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15]
# the logo lettering's palettes (gold, silver): index = brightness, 9 transparent
LOGO_CLEAR = 9


def nunito(px):
    f = ImageFont.truetype("src/font/nunito.ttf", px)
    f.set_variation_by_axes([1000])
    return f


def text_mask(parts, w, h):
    """parts: [(text, size px)] on one baseline, squeezed to fit w x h: an L mask of that size, supersampled x S."""
    fonts = [nunito(size * S) for _, size in parts]
    ascent = max(-f.getbbox(t, anchor="ls")[1] for (t, _), f in zip(parts, fonts))
    descent = max(f.getbbox(t, anchor="ls")[3] for (t, _), f in zip(parts, fonts))
    width = sum(f.getlength(t) for (t, _), f in zip(parts, fonts))
    big = Image.new("L", (int(width) + 2 * S, ascent + descent), 0)
    x = S
    for (t, _), f in zip(parts, fonts):
        ImageDraw.Draw(big).text((x, ascent), t, font=f, fill=255, anchor="ls")
        x += f.getlength(t)
    big = big.crop(big.getbbox())
    size = min(big.width, w * S), min(big.height, h * S)
    return big.resize(size, Image.LANCZOS)


def layers(mask, w, h, at, outline, shadow):
    """(face, edge, shade) coverage lists at w x h: the lettering, its outline and its drop shadow."""
    full = Image.new("L", (w * S, h * S), 0)
    full.paste(mask, (at[0] * S, at[1] * S))
    edge = full.filter(ImageFilter.MaxFilter(2 * outline * S + 1))
    shade = Image.new("L", full.size, 0)
    shade.paste(edge, (shadow * S, shadow * S))
    return [list(m.resize((w, h), Image.BOX).getdata()) for m in (full, edge, shade)]


def card(w, h, parts):
    mask = text_mask(parts, w - 6, h - 12)
    at = ((w - 4 - mask.width // S) // 2, h - 6 - mask.height // S)
    face, edge, shade = layers(mask, w, h, at, 1, 2)
    px = []
    for f, e, s in zip(face, edge, shade):
        if f > 40:
            px.append(CARD_RAMP[round(f / 255 * (len(CARD_RAMP) - 1))])
        elif e > 100 or s > 128:
            px.append(CARD_BLACK)
        else:
            px.append(CARD_CLEAR)
    return [px[y * w:(y + 1) * w] for y in range(h)]


def gold(px, box, text, size, left=1):
    """The logo lettering into px[y][x] inside box = (x0, y0, x1, y1), which is cleared first."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    mask = text_mask([(text, size)], w - 2 - left, h - 3)
    face, edge, shade = layers(mask, w, h, (left, max(0, (h - 2 - mask.height // S) // 2) + 1), 1, 1)
    for i, (f, e, s) in enumerate(zip(face, edge, shade)):
        x, y = i % w, i // w
        if f > 110:
            v = 15 - round(7 * y / h)  # lighter at the top
            v = 8 if v == LOGO_CLEAR else v
        elif f > 40 or e > 90:
            v = 3 if f > 40 else 1
        elif s > 128:
            v = 0
        else:
            v = LOGO_CLEAR
        px[y0 + y][x0 + x] = v


# the subtitle's letters, 3 px wide: the sprite is 56 px, too narrow for any of the game's fonts
SMALL = {"P": "##.|#.#|#.#|##.|#..|#..|#..", "r": "...|...|#.#|##.|#..|#..|#..", "i": "#|.|#|#|#|#|#",
         "n": "...|...|##.|#.#|#.#|#.#|#.#", "c": "...|...|.##|#..|#..|#..|.##", "e": "...|...|.#.|#.#|###|#..|.##",
         "s": "...|...|.##|#..|.#.|..#|##.", "M": "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#",
         "a": "...|...|##.|..#|.##|#.#|.##", "k": "#..|#..|#.#|##.|##.|#.#|#.#"}


def small(px, box, text):
    """The subtitle in hard pixels: light ink, dark outline."""
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        px[y][x0:x1] = [LOGO_CLEAR] * (x1 - x0)
    ink, x = set(), 0
    for ch in text:
        if ch == " ":
            x += 2
            continue
        rows = SMALL[ch].split("|")
        ink |= {(x + i, y) for y, row in enumerate(rows) for i, c in enumerate(row) if c == "#"}
        x += len(rows[0]) + 1
    assert x + 1 <= x1 - x0, (text, x)
    left, top = x0 + (x1 - x0 - x + 1) // 2, y0 + (y1 - y0 - 7) // 2
    for dx, dy in ink:
        for ex in (-1, 0, 1):
            for ey in (-1, 0, 1):
                px[top + dy + ey][left + dx + ex] = 1
    for dx, dy in ink:
        px[top + dy][left + dx] = 15 - dy


def kiss(w, h):
    """The pixel effect: the English font, 1 = ink, 2 = its soft edge."""
    px = [[0] * w for _ in range(h)]
    text = "Kiss!"
    x = (w - pixelfont.width(text)) // 2
    for ch in text:
        rows = pixelfont.GLYPHS[(ord(ch) - 0x21) * pixelfont.ROWS:(ord(ch) - 0x20) * pixelfont.ROWS]
        for y in range(pixelfont.ROWS):
            for i in range(8):
                if rows[y] & 0x80 >> i and 0 <= y + 2 < h:
                    px[y + 2][x + i] = 1
                    if x + i + 1 < w and not px[y + 2][x + i + 1]:
                        px[y + 2][x + i + 1] = 2
        x += pixelfont.WIDTHS[ord(ch) - 0x20]
    return px


def draw(name, px):
    h, w = len(px), len(px[0])
    if name.startswith("season-"):
        return card(w, h, [(name[7:].title(), 19)])
    if name.startswith("year"):
        return card(w, h, [("Year ", 20), (name[4:], 32)])
    if name == "kiss":
        return kiss(w, h)
    px = [row[:] for row in px]
    small(px, (128, 49, 184, 63), "Princess Maker")
    gold(px, (185, 65, 248, 87), "Princess", 19, left=2)
    return px


def pixels(data, off):
    t = tim.parse(data, off)
    assert t and t["bpp"] == 4, hex(off)
    w = t["w"]
    raw = data[t["pix"]:t["end"]]
    return t, [[v for b in raw[y * w // 2:(y + 1) * w // 2] for v in (b & 15, b >> 4)] for y in range(t["h"])]


def apply(get):
    """get(path) -> that file's bytearray. Every listed copy of a picture must hold the same pixels. Returns the
    number of TIMs rewritten."""
    n = 0
    for name, places in json.load(open(SPEC)).items():
        if name.startswith("_"):
            continue
        old = new = None
        for path, off in places:
            data = get(path)
            t, px = pixels(data, off)
            if old is None:
                old, new = px, draw(name, px)
            assert px == old, (name, path, off)
            data[t["pix"]:t["end"]] = bytes(r[x] | r[x + 1] << 4 for r in new for x in range(0, len(r), 2))
            n += 1
    return n


def preview():
    files = {}

    def get(path):
        if path not in files:
            files[path] = bytearray(open("build/disc/" + path, "rb").read())
        return files[path]
    apply(get)
    sheet = Image.new("RGBA", (520, 190), (70, 120, 90, 255))
    spec = json.load(open(SPEC))
    at = {f"season-{s}": (i * 44, 0) for i, s in enumerate(("spring", "summer", "autumn", "winter"))}
    at.update({f"year{n}": (((n - 1) % 4) * 84, 44 + (n - 1) // 4 * 42) for n in range(1, 9)})
    at.update({"kiss": (360, 10), "logo": (264, 90)})
    for name, xy in at.items():
        path, off = spec[name][0]
        d = files[path]
        rows = tim.to_rgba(d, tim.parse(d, off), 2 if name == "logo" else 0)
        im = Image.new("RGBA", (len(rows[0]), len(rows)))
        im.putdata([p for r in rows for p in r])
        if name == "logo":
            im = im.crop((126, 46, 256, 90))
            clear = Image.new("RGBA", im.size)
            clear.putdata([(0, 0, 0, 0) if p[3] == 0 else p for p in im.getdata()])
            im = clear
        sheet.alpha_composite(im, xy)
    sheet.resize((1560, 570), Image.NEAREST).save("build/boardgfx.png")


if __name__ == "__main__":
    preview()
