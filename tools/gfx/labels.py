# Redraw text graphics in English: each image in src/gfx/labels.json starts from the disc's own picture (file, offset),
# clears each text region and draws the English centred in it.
#   /usr/bin/python3 tools/gfx/labels.py      -> build/gfx/<out> for every entry (listed in src/gfx/images.json)
# A region is [x, y, w, h, text]; "grid": [cols, rows] with "labels" fills equal cells instead. "bg" is the clear
# colour (or "transparent"); "ink" the text colour; "aa": false draws 1-bit text (for 2-colour sheets). "swap" is a
# pair of same-size boxes [x, y, w, h] that change places before the text is drawn.
import json
import sys
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, 'tools/rom')
import font  # noqa: E402  (the game's English font, as bitmaps)
sys.path.insert(0, 'tools/gfx')
import orig  # noqa: E402
import tiny  # noqa: E402  (its narrow cut)

spec = json.load(open('src/gfx/labels.json'))


def pixel_text(im, box, text, ink, always_narrow=False):
    """`text` in the game's own glyphs, centred in box (x, y, w, h); a line too wide for it takes the narrow cut."""
    x0, y0, w, h = box
    lines = text.split('\n')
    y = y0 + (h - font.ROWS * len(lines)) // 2
    for line in lines:
        narrow = always_narrow or font.width(line) - 1 > w - 2
        glyphs = []
        for ch in line:
            if narrow and ch != ' ':
                rows, n = tiny._MADE[ch]
                glyphs.append((rows, n + 1))
            else:
                i = ord(ch) - 0x21
                rows = font.GLYPHS[i * font.ROWS:(i + 1) * font.ROWS] if ch != ' ' else bytes(font.ROWS)
                glyphs.append((rows, font.WIDTHS[ord(ch) - 0x20] if not (narrow and ch == ' ') else 3))
        x = x0 + (w - sum(n for _, n in glyphs) + 1) // 2
        for rows, n in glyphs:
            for j, bits in enumerate(rows):
                for i in range(8):
                    if bits & 0x80 >> i:
                        im.putpixel((x + i, y + j), ink)
            x += n
        y += font.ROWS


def colour(s):
    if s == 'transparent':
        return (0, 0, 0, 0)
    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5)) + (255,)


for img in spec['images']:
    im = orig.image(img['file'], img['offset'])
    if 'swap' in img:
        (ax, ay, w, h), (bx, by, _, _) = img['swap']
        a, b = im.crop((ax, ay, ax + w, ay + h)), im.crop((bx, by, bx + w, by + h))
        im.paste(b, (ax, ay))
        im.paste(a, (bx, by))
    regions = list(img.get('regions', []))
    if 'grid' in img:
        cols, rows = img['grid']
        cw, ch = im.width // cols, im.height // rows
        for k, text in enumerate(img['labels']):
            regions.append([k % cols * cw, k // cols * ch, cw, ch, text])
    name = fontfile = img['font']  # a .ttf path, or 'pixel' for the game's own glyphs
    ink, bg, aa = colour(img['ink']), colour(img['bg']), img.get('aa', True)
    d = ImageDraw.Draw(im)
    for x, y, w, h, text in regions:
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=bg)
        if name == 'pixel':
            pixel_text(im, (x, y, w, h), text, ink, img.get('narrow', False))
            continue
        size = img.get('size', 14)
        while size > 6:
            f = ImageFont.truetype(fontfile, size)
            l, t, r, b = d.multiline_textbbox((0, 0), text, font=f, align='center', spacing=1)
            if r - l <= w - 2 and b - t <= h - 2:
                break
            size -= 1
        layer = Image.new('L', im.size, 0)
        ImageDraw.Draw(layer).multiline_text((x + (w - (r + l)) / 2, y + (h - (b + t)) / 2), text, font=f, fill=255,
                                             align='center', spacing=1)
        px = im.load()
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                m = layer.getpixel((xx, yy))
                if not aa:
                    m = 255 if m >= 128 else 0
                if m:
                    p = px[xx, yy]
                    px[xx, yy] = tuple(round(p[k] * (1 - m / 255) + ink[k] * m / 255) for k in range(3)) + (255,)
    orig.save(im, img['out'])
