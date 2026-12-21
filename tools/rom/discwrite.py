# Grow files on the raw MODE2/2352 image: a file that no longer fits its sectors moves to new sectors at the end of the
# disc and its ISO 9660 directory record (extent and size, both byte orders) is updated. Used by build.py.
import struct

from disc import DATA, DATA_OFF, RAW, Disc
from sector import fix_sector


def records(disc):
    """{path: (dir lba, offset of the record in that directory's data, lba, size)} for every file."""
    pvd = disc.sector(16)
    root = pvd[156:156 + 34]
    out = {}

    def walk(lba, size, prefix):
        data = disc.read(lba, size)
        i = 0
        while i < len(data):
            ln = data[i]
            if ln == 0:
                i = (i // DATA + 1) * DATA
                continue
            rec = data[i:i + ln]
            flba, fsize = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
            name = rec[33:33 + rec[32]]
            at = i
            i += ln
            if name in (b"\x00", b"\x01"):
                continue
            path = prefix + "/" + name.decode("ascii", "replace").split(";")[0]
            if rec[25] & 2:
                walk(flba, fsize, path)
            else:
                out[path] = (lba, at, flba, fsize)

    walk(struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0], "")
    return out


def _bcd(n):
    return (n // 10) << 4 | n % 10


def patch_sector_data(f, lba, offset, new):
    f.seek(lba * RAW)
    sec = bytearray(f.read(RAW))
    sec[DATA_OFF + offset:DATA_OFF + offset + len(new)] = new
    fix_sector(sec)
    f.seek(lba * RAW)
    f.write(sec)


def append_sectors(f, data):
    """Write data as new Form 1 sectors at the end of the image; returns the first LBA."""
    f.seek(0, 2)
    first = f.tell() // RAW
    f.seek(first * RAW - RAW)
    prev = f.read(RAW)
    sub = bytes(prev[16:24])
    f.seek(0, 2)
    for k in range((len(data) + DATA - 1) // DATA):
        lba = first + k
        s = bytearray(RAW)
        s[0:12] = b"\x00" + b"\xff" * 10 + b"\x00"
        total = lba + 150
        s[12:16] = bytes([_bcd(total // (75 * 60)), _bcd(total // 75 % 60), _bcd(total % 75), 2])
        s[16:24] = sub
        chunk = data[k * DATA:(k + 1) * DATA]
        s[DATA_OFF:DATA_OFF + len(chunk)] = chunk
        fix_sector(s)
        f.write(s)
    return first


def grow(f, rec, data):
    """Replace a file with data (larger than its sectors): append it and rewrite its directory record."""
    dir_lba, at, lba, size = rec
    new_lba = append_sectors(f, data)
    sector_of_rec, off = divmod(at, DATA)
    ent = struct.pack("<I", new_lba) + struct.pack(">I", new_lba) + struct.pack("<I", len(data)) + struct.pack(">I", len(data))
    patch_sector_data(f, dir_lba + sector_of_rec, off + 2, ent)
    # volume size in the PVD (both byte orders at +80)
    f.seek(0, 2)
    total = f.tell() // RAW
    patch_sector_data(f, 16, 80, struct.pack("<I", total) + struct.pack(">I", total))
    return new_lba
