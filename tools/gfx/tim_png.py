# Render TIMs to PNG (first palette row), and contact sheets.
#   /usr/bin/python3 tools/gfx/tim_png.py sheet OUT.png FILE:OFF [FILE:OFF ...]     # labelled contact sheet
#   /usr/bin/python3 tools/gfx/tim_png.py one OUT.png FILE OFF                      # one image
import struct, sys
import numpy as np
from PIL import Image, ImageDraw

def load(f, off):
    b = open('build/disc/' + f, 'rb').read(); flag = struct.unpack_from('<I', b, off + 4)[0]; pos = off + 8; pal = None
    if flag & 8:
        bl, cx, cy, cw, ch = struct.unpack_from('<IHHHH', b, pos)
        c = np.frombuffer(b, '<u2', cw, pos + 12)
        pal = np.array([((v & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, ((v >> 10) & 31) * 255 // 31, 0 if v == 0 else 255) for v in c], 'u1')
        pos += bl
    bl, x, y, w, h = struct.unpack_from('<IHHHH', b, pos); pos += 12; bpp = {0: 4, 1: 8, 2: 16, 8: 4, 9: 8}[flag]
    raw = np.frombuffer(b, 'u1', w * h * 2, pos)
    if bpp == 4:
        idx = np.stack([raw & 15, raw >> 4], 1).reshape(h, w * 4)
    elif bpp == 8:
        idx = raw.reshape(h, w * 2)
    else:
        v = np.frombuffer(b, '<u2', w * h, pos).reshape(h, w)
        rgba = np.stack([(v & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, ((v >> 10) & 31) * 255 // 31, np.where(v == 0, 0, 255)], -1).astype('u1')
        return Image.fromarray(rgba, 'RGBA')
    return Image.fromarray(pal[idx.astype(int) % len(pal)], "RGBA")

def sheet(out, items, maxw=1200):
    ims = [(s, load(*s.split(':')[:1], int(s.split(':')[1]))) for s in items]
    x = y = rowh = 0; place = []
    for s, im in ims:
        if x + im.width > maxw: x = 0; y += rowh + 12; rowh = 0
        place.append((s, im, x, y)); x += im.width + 6; rowh = max(rowh, im.height)
    can = Image.new('RGBA', (maxw, y + rowh + 12), (60, 60, 90, 255)); d = ImageDraw.Draw(can)
    for s, im, px, py in place:
        can.paste(im, (px, py + 10), im); d.text((px, py), s.split(':')[1], fill=(255, 255, 0, 255))
    can.convert('RGB').save(out)

if sys.argv[1] == 'sheet': sheet(sys.argv[2], sys.argv[3:])
else: load(sys.argv[3], int(sys.argv[4])).save(sys.argv[2])
