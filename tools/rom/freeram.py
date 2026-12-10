# The RAM that PSX.EXE leaves zero while it runs, where psxpatch.py may put code and data: -> src/psx-free-ram.json.
#   python3 -I tools/rom/freeram.py DUMP.bin [DUMP.bin ...]
# DUMPs are 2 MB RAM dumps taken at different points of PSX.EXE (opening, setup screens). The result is the file-offset
# ranges that were zero in every one of them. Only needed again if more screens are dumped.
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mainpatch import LOAD, MIN_RUN  # noqa: E402

OUT = "src/psx-free-ram.json"


def main(paths):
    at = LOAD - 0x80000000
    used = bytearray(0x800FBB00 - LOAD)
    for p in paths:
        with open(p, "rb") as f:
            dump = f.read()
        for i, b in enumerate(dump[at:at + len(used)]):
            used[i] |= b
    free = [[m.start(), m.end()] for m in re.finditer(rb"\x00{%d,}" % MIN_RUN, bytes(used))]
    with open(OUT, "w") as f:
        json.dump({"_doc": "[start, end] file offsets of PSX.EXE zero in every RAM dump; tools/rom/freeram.py", "free": free}, f)
        f.write("\n")
    print(f"{OUT}: {len(free)} ranges, {sum(b - a for a, b in free)} bytes")


if __name__ == "__main__":
    main(sys.argv[1:])
