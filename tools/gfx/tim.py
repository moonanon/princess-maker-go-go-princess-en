# Find the TIM images inside the DATA/*.PAC archives, export them as PNG, and put edited PNGs back.
#   python3 -I tools/gfx/tim.py extract [build/disc/DATA] [build/tim]
# Writes <out>/<PAC>_<offset hex>_<bpp>.png (first CLUT row) and <out>/index.json (pac, offset, bpp, w, h, clut).
# import_png() maps an edited PNG (same size) back onto the TIM's own palette (nearest colour, alpha 0 -> colour
# 0x0000 when the palette has it) and rewrites only the pixel block; build.py calls it for src/gfx/*.png.
# A TIM is: u32 0x10, u32 flags (bits 0-1 bpp: 0=4, 1=8, 2=16; bit 3 = has CLUT), then [CLUT block], image block;
# each block is u32 length, u16 x, y, w, h, data. Image width is in 16-bit units.
import json
import os
import struct
import sys
import zlib

BPP = {0: 4, 1: 8, 2: 16}


def parse(d, off):
    if off + 20 > len(d) or struct.unpack_from("<I", d, off)[0] != 0x10:
        return None
    flags = struct.unpack_from("<I", d, off + 4)[0]
    if flags & ~0xB or (flags & 3) not in BPP:
        return None
    bpp, p, clut = BPP[flags & 3], off + 8, None
    if flags & 8:
        ln, x, y, w, h = struct.unpack_from("<I4H", d, p)
        if ln != 12 + w * h * 2 or not 0 < w <= 256 or not 0 < h <= 256:
            return None
        clut = (p + 12, w, h)
        p += ln
    if p + 12 > len(d):
        return None
    ln, x, y, w, h = struct.unpack_from("<I4H", d, p)
    if ln != 12 + w * h * 2 or not 0 < w <= 1024 or not 0 < h <= 512 or p + ln > len(d):
        return None
    pw = w * 16 // bpp
    return {"offset": off, "bpp": bpp, "w": pw, "h": h, "clut": clut, "pix": p + 12, "end": p + ln}


def rgb(v):
    return ((v & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, ((v >> 10) & 31) * 255 // 31,
            0 if v == 0 else 255)


def to_rgba(d, t, row=0):
    w, h, p = t["w"], t["h"], t["pix"]
    pal = None
    if t["clut"]:
        cp, cw, _ = t["clut"]
        pal = [rgb(v) for v in struct.unpack_from(f"<{cw}H", d, cp + row * cw * 2)]
    out = []
    for y in range(h):
        line = []
        if t["bpp"] == 4:
            for b in d[p + y * w // 2:p + (y + 1) * w // 2]:
                line += [pal[b & 15], pal[b >> 4]]
        elif t["bpp"] == 8:
            line = [pal[b] for b in d[p + y * w:p + (y + 1) * w]]
        else:
            line = [rgb(v) for v in struct.unpack_from(f"<{w}H", d, p + y * w * 2)]
        out.append(line)
    return out


def write_png(path, rows):
    h, w = len(rows), len(rows[0])
    raw = b"".join(b"\0" + bytes(c for px in r for c in px) for r in rows)

    def chunk(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def read_rgba(path):
    """(w, h, [(r, g, b, a), ...]) of a PNG."""
    from PIL import Image  # only the builder needs Pillow; the rest of this module runs without it
    im = Image.open(path).convert("RGBA")
    raw = im.tobytes()
    return im.width, im.height, [tuple(raw[i:i + 4]) for i in range(0, len(raw), 4)]


def import_png(d, off, path):
    """Rewrite the pixels of the TIM at d[off] (a bytearray) from a PNG of the same size. 4/8 bpp only."""
    t = parse(d, off)
    if not t or not t["clut"] or t["bpp"] == 16:
        raise ValueError(f"{path}: no paletted TIM at {off:#x}")
    w, h, px = read_rgba(path)
    if (w, h) != (t["w"], t["h"]):
        raise ValueError(f"{path}: {w}x{h}, TIM is {t['w']}x{t['h']}")
    cp, cw, _ = t["clut"]
    pal = [rgb(v) for v in struct.unpack_from(f"<{cw}H", d, cp)]
    clear = next((i for i, c in enumerate(pal) if c[3] == 0), 0)
    solid = [i for i, c in enumerate(pal) if c[3]]

    def nearest(c):
        if c[3] < 128:
            return clear
        return min(solid, key=lambda i: sum((pal[i][k] - c[k]) ** 2 for k in range(3)))
    idx = [nearest(c) for c in px]
    if t["bpp"] == 4:
        data = bytes(idx[i] | idx[i + 1] << 4 for i in range(0, len(idx), 2))
    else:
        data = bytes(idx)
    d[t["pix"]:t["pix"] + len(data)] = data


def scan(d):
    off = 0
    while True:
        off = d.find(b"\x10\0\0\0", off)
        if off < 0:
            return
        t = parse(d, off) if off % 4 == 0 else None
        if t:
            yield t
            off = t["end"]
        else:
            off += 4


def main():
    src = sys.argv[2] if len(sys.argv) > 2 else "build/disc/DATA"
    out = sys.argv[3] if len(sys.argv) > 3 else "build/tim"
    os.makedirs(out, exist_ok=True)
    index = []
    for pac in sorted(f for f in os.listdir(src) if f.endswith(".PAC") and f != "PMVOICE1.PAC"):
        d = open(os.path.join(src, pac), "rb").read()
        n = 0
        for t in scan(d):
            name = f"{pac[:-4]}_{t['offset']:07x}_{t['bpp']}.png"
            write_png(os.path.join(out, name), to_rgba(d, t))
            index.append({"pac": pac, "file": name, "offset": t["offset"], "bpp": t["bpp"], "w": t["w"], "h": t["h"],
                          "clut": list(t["clut"]) if t["clut"] else None})
            n += 1
        print(pac, n, "TIMs")
    json.dump(index, open(os.path.join(out, "index.json"), "w"), indent=1)


if __name__ == "__main__":
    if sys.argv[1:2] != ["extract"]:
        sys.exit(__doc__ if False else "usage: tim.py extract [src] [out]")
    main()
