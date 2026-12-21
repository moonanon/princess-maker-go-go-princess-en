# Redraw the board's six menu buttons in English: build/gfx/buttons-dark.png and buttons-lit.png (144x72, 2x3 cells).
#   /usr/bin/python3 tools/gfx/buttons.py         (reads the disc; build.py runs it)
# Each cell's text area ("paint" in src/gfx/buttons.json) is repainted from the cell's own inner left/right columns
# (a horizontal blend, so the capsule's gradient survives), then the English label is centred in it.
import json
from PIL import Image, ImageDraw, ImageFont
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orig  # noqa: E402

cfg = json.load(open('src/gfx/buttons.json'))
cw, ch = cfg['cell']
px, py, pw, ph = cfg['paint']
fontfile = 'src/font/comfortaa-bold.otf'


def hexrgb(s):
    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))


for kind in ('dark', 'lit'):
    im = orig.image('A/P0SPRI.BIN', 12980 if kind == 'dark' else 18228)
    px_ = im.load()
    for r, row in enumerate(cfg['labels']):
        for c, label in enumerate(row):
            x0, y0 = c * cw, r * ch
            for y in range(py, py + ph):
                a, b = px_[x0 + px - 1, y0 + y], px_[x0 + px + pw, y0 + y]
                for x in range(px, px + pw):
                    t = (x - px) / (pw - 1)
                    px_[x0 + x, y0 + y] = tuple(round(a[k] * (1 - t) + b[k] * t) for k in range(3)) + (255,)
            size = 14
            while size > 7:
                f = ImageFont.truetype(fontfile, size)
                l, t_, rr, bb = f.getbbox(label)
                if rr - l <= pw - 4 and bb - t_ <= ph - 1:
                    break
                size -= 1
            layer = Image.new('L', (cw, ch), 0)
            ImageDraw.Draw(layer).text((x0 * 0 + px + pw / 2 - (rr + l) / 2, py + ph / 2 - (bb + t_) / 2), label, font=f, fill=255)
            ink = hexrgb(cfg[kind]['ink'])
            for y in range(ch):
                for x in range(cw):
                    m = layer.getpixel((x, y))
                    if m:
                        p = px_[x0 + x, y0 + y]
                        px_[x0 + x, y0 + y] = tuple(round(p[k] * (1 - m / 255) + ink[k] * m / 255) for k in range(3)) + (255,)
    orig.save(im, f'buttons-{kind}.png')
