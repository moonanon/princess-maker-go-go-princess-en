# Read the ISO 9660 filesystem of a raw MODE2/2352 PlayStation track.
#   python3 -I tools/rom/disc.py list  [roms/track1.bin]
#   python3 -I tools/rom/disc.py extract OUTDIR [roms/track1.bin]
# Form 1 sectors only (user data at +24, 2048 bytes); XA/STR files are copied as raw 2352-byte sectors with --raw.
import os
import struct
import sys
from glob import glob

RAW = 2352
DATA_OFF = 24
DATA = 2048


def default_image():
    hits = sorted(glob("roms/*Track 1*.bin")) or sorted(glob("roms/*.bin"))
    if not hits:
        sys.exit("no track 1 .bin in roms/")
    return hits[0]


class Disc:
    def __init__(self, path):
        self.f = open(path, "rb")

    def raw(self, lba):
        self.f.seek(lba * RAW)
        return self.f.read(RAW)

    def sector(self, lba):
        return self.raw(lba)[DATA_OFF:DATA_OFF + DATA]

    def read(self, lba, size):
        out = bytearray()
        n = (size + DATA - 1) // DATA
        for i in range(n):
            out += self.sector(lba + i)
        return bytes(out[:size])

    def walk(self):
        pvd = self.sector(16)
        assert pvd[1:6] == b"CD001", "no ISO 9660 volume descriptor at LBA 16"
        root = pvd[156:156 + 34]
        yield from self._dir(struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0], "")

    def _dir(self, lba, size, prefix):
        data = self.read(lba, size)
        i = 0
        while i < len(data):
            ln = data[i]
            if ln == 0:
                i = (i // DATA + 1) * DATA
                continue
            rec = data[i:i + ln]
            flba, fsize = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
            flags, nlen = rec[25], rec[32]
            name = rec[33:33 + nlen]
            i += ln
            if name in (b"\x00", b"\x01"):
                continue
            name = name.decode("ascii", "replace").split(";")[0]
            path = prefix + "/" + name
            if flags & 2:
                yield from self._dir(flba, fsize, path)
            else:
                yield path, flba, fsize


def main():
    args = sys.argv[1:]
    if not args or args[0] not in ("list", "extract"):
        sys.exit(__doc__ or "usage: disc.py list|extract OUTDIR [image]")
    raw = "--raw" in args
    args = [a for a in args if a != "--raw"]
    if args[0] == "list":
        d = Disc(args[1] if len(args) > 1 else default_image())
        for path, lba, size in d.walk():
            print(f"{lba:7d} {size:10d} {path}")
    else:
        out = args[1]
        d = Disc(args[2] if len(args) > 2 else default_image())
        for path, lba, size in d.walk():
            dst = os.path.join(out, path.lstrip("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as fh:
                if raw:
                    for k in range((size + DATA - 1) // DATA):
                        fh.write(d.raw(lba + k))
                else:
                    fh.write(d.read(lba, size))


if __name__ == "__main__":
    main()
