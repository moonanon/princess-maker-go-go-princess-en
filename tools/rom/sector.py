# EDC and ECC for CD-ROM Mode 2 Form 1 sectors (2352 bytes), after the algorithm in ECM (Neill Corlett).
#   python3 -I tools/rom/sector.py [image.bin]   # self-test: recompute the first 1000 sectors and compare
import sys

EDC = []
for i in range(256):
    e = i
    for _ in range(8):
        e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    EDC.append(e)

F = [0] * 256
B = [0] * 256
for i in range(256):
    j = ((i << 1) ^ (0x11D if i & 0x80 else 0)) & 0xFF
    F[i] = j
    B[i ^ j] = i


def edc(data):
    e = 0
    for b in data:
        e = (e >> 8) ^ EDC[(e ^ b) & 0xFF]
    return e


def _ecc_block(src, major_count, minor_count, major_mult, minor_inc):
    size = major_count * minor_count
    dest = bytearray(major_count * 2)
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            t = src[index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= t
            b ^= t
            a = F[a]
        a = B[F[a] ^ b]
        dest[major] = a
        dest[major + major_count] = a ^ b
    return dest


def is_form2(sector):
    return bool(sector[18] & 0x20)


def fix_sector(sector):
    """Recompute EDC (and ECC for Form 1) of a Mode 2 sector in place."""
    if is_form2(sector):
        sector[2348:2352] = edc(sector[16:2348]).to_bytes(4, "little")
        return
    sector[2072:2076] = edc(sector[16:2072]).to_bytes(4, "little")
    header = bytes(sector[12:16])
    sector[12:16] = b"\0\0\0\0"
    sector[2076:2248] = _ecc_block(sector[12:2076], 86, 24, 2, 86)
    sector[2248:2352] = _ecc_block(sector[12:2248], 52, 43, 86, 88)
    sector[12:16] = header


if __name__ == "__main__":
    path = sys.argv[1]
    bad = 0
    with open(path, "rb") as f:
        for lba in range(1000):
            s = bytearray(f.read(2352))
            t = bytearray(s)
            fix_sector(t)
            bad += t != s
    print("mismatches:", bad)
