# Find TIM images (PlayStation textures) inside every extracted disc file.
#   python3 -I tools/gfx/tim_scan.py build/disc > reference/text/tims.tsv
# Columns: file, offset, bpp, x, y, w(px), h, clut(count x size), byte length. Only sane headers are listed.
import os, struct, sys
root = sys.argv[1] if len(sys.argv) > 1 else 'build/disc'
SKIP = ('.STR', '.NLF', 'SYSTEM.CNF')
for dp, _, fs in sorted(os.walk(root)):
    for f in sorted(fs):
        if f.endswith(SKIP):
            continue
        p = os.path.join(dp, f); b = open(p, 'rb').read(); n = len(b); i = 0
        while True:
            i = b.find(b'\x10\x00\x00\x00', i)
            if i < 0: break
            flag = struct.unpack_from('<I', b, i + 4)[0] if i + 8 <= n else -1
            if flag in (8, 9, 2, 3, 0, 1):
                pos = i + 8; ok = True; cl = ''
                if flag & 8:
                    if pos + 12 > n: i += 4; continue
                    bl, cx, cy, cw, ch = struct.unpack_from('<IHHHH', b, pos)
                    if bl != 12 + cw * ch * 2 or not (0 < cw <= 256 and 0 < ch <= 256): i += 4; continue
                    cl = f'{ch}x{cw}'; pos += bl
                if pos + 12 <= n:
                    bl, x, y, w, h = struct.unpack_from('<IHHHH', b, pos)
                    bpp = {0: 4, 1: 8, 2: 16, 3: 24, 8: 4, 9: 8}[flag]
                    wp = w * (4 if bpp == 4 else 2 if bpp == 8 else 1 if bpp == 16 else 2 / 3)
                    if bl == 12 + w * h * 2 and 0 < w <= 512 and 0 < h <= 512 and i + (pos - i) + bl <= n:
                        print(f'{os.path.relpath(p, root)}\t{i}\t{bpp}\t{x}\t{y}\t{int(wp)}\t{h}\t{cl}\t{pos - i + bl}')
                        i = pos + bl; continue
            i += 4
