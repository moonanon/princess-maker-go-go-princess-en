#!/usr/bin/env python3
"""Disassemble a PS-X EXE (default build/disc/SLPS_014.77) by RAM address. Needs capstone (pip install capstone).

    python3 tools/exe/disasm.py 80058E00 0x300 [exe]   (no -I if capstone is a user package)
"""

import struct
import sys
from pathlib import Path

import capstone

REPO = Path(__file__).resolve().parents[2]


def main() -> None:
    start, length = int(sys.argv[1], 16), int(sys.argv[2], 0)
    exe = Path(sys.argv[3]) if len(sys.argv) > 3 else REPO / 'build' / 'disc' / 'SLPS_014.77'
    d = exe.read_bytes()
    load = struct.unpack_from('<I', d, 0x18)[0]
    off = start - load + 0x800
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True  # data between functions would stop the listing
    for ins in md.disasm(d[off:off + length], start):
        print(f'{ins.address:08X}  {ins.mnemonic:8s} {ins.op_str}')


if __name__ == '__main__':
    main()
