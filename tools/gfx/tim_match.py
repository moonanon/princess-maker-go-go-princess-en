# Which TIMs on the disc are in VRAM right now? Compares each TIM's pixels with a vram.bin (from drive.py --vram).
#   /usr/bin/python3 tools/gfx/tim_match.py build/drive/RUN/vram.bin [OUT.tsv]
# Reads reference/text/tims.tsv (tools/gfx/tim_scan.py). Prints file, offset, bpp, x, y, w, h and the match share.
import struct, sys
import numpy as np
vram = np.frombuffer(open(sys.argv[1], 'rb').read(), dtype='<u2').reshape(-1, 1024)
rows = [l.rstrip('\n').split('\t') for l in open('reference/text/tims.tsv')]
cache = {}
out = []
for f, off, bpp, x, y, w, h, cl, ln in rows:
    off, bpp, x, y, w, h, ln = int(off), int(bpp), int(x), int(y), int(w), int(h), int(ln)
    if bpp not in (4, 8): continue
    wh = w * bpp // 16  # halfwords wide
    if y + h > vram.shape[0] or x + wh > 1024 or wh * h < 64: continue
    b = cache.get(f) or cache.setdefault(f, open('build/disc/' + f, 'rb').read())
    # pixel block: skip header (8), clut block (if any), image block header (12)
    pos = off + 8
    if cl:
        pos += struct.unpack_from('<I', b, pos)[0]
    pos += 12
    img = np.frombuffer(b, dtype='<u2', count=wh * h, offset=pos).reshape(h, wh)
    share = float((img == vram[y:y + h, x:x + wh]).mean())
    if share > 0.97:
        out.append((f, off, bpp, x, y, w, h, round(share, 3)))
for r in out: print('\t'.join(map(str, r)))
print(len(out), 'TIMs match', file=sys.stderr)
