#!/usr/bin/python3
"""PlayStation movie frames (STR sectors, bitstream version 2, MDEC): read a frame into its coefficients, change some of
its 16x16 blocks, write it back. Every other block keeps its original coefficients, so it decodes to the same pixels.

    /usr/bin/python3 -I tools/movie/mdec.py FILE.str [STEP]     # self-check: every STEPth frame must come back byte for byte

A frame: 32-byte header in each sector, 2016 bytes of data a sector. The data: how many 32-bit words the decoded codes
take (rounded up to 32), 0x3800, quantiser, version; then a bit stream in 16-bit little-endian words, high bit first:
blocks column by column, each Cr Cb Y1 Y2 Y3 Y4, a 10-bit DC and the MPEG-1 AC codes (table B.14), ended by `10`. The
frame ends with 0111111111.
"""

import struct
import sys
from pathlib import Path

RAW, HEAD, DATA = 2352, 24, 2016  # sector size, start of its user data, movie bytes in it (after 32 of header)
EOB = "eob"

# MPEG-1 table B.14: code (without the sign bit) -> run, level
AC = {
    "11": (0, 1),
    "011": (1, 1),
    "0100": (0, 2),
    "0101": (2, 1),
    "00101": (0, 3),
    "00111": (3, 1),
    "00110": (4, 1),
    "000110": (1, 2),
    "000111": (5, 1),
    "000101": (6, 1),
    "000100": (7, 1),
    "0000110": (0, 4),
    "0000100": (2, 2),
    "0000111": (8, 1),
    "0000101": (9, 1),
    "00100110": (0, 5),
    "00100001": (0, 6),
    "00100101": (1, 3),
    "00100100": (3, 2),
    "00100111": (10, 1),
    "00100011": (11, 1),
    "00100010": (12, 1),
    "00100000": (13, 1),
    "0000001010": (0, 7),
    "0000001100": (1, 4),
    "0000001011": (2, 3),
    "0000001111": (4, 2),
    "0000001001": (5, 2),
    "0000001110": (14, 1),
    "0000001101": (15, 1),
    "0000001000": (16, 1),
    "000000011101": (0, 8),
    "000000011000": (0, 9),
    "000000010011": (0, 10),
    "000000010000": (0, 11),
    "000000011011": (1, 5),
    "000000010100": (2, 4),
    "000000011100": (3, 3),
    "000000010010": (4, 3),
    "000000011110": (6, 2),
    "000000010101": (7, 2),
    "000000010001": (8, 2),
    "000000011111": (17, 1),
    "000000011010": (18, 1),
    "000000011001": (19, 1),
    "000000010111": (20, 1),
    "000000010110": (21, 1),
    "0000000011010": (0, 12),
    "0000000011001": (0, 13),
    "0000000011000": (0, 14),
    "0000000010111": (0, 15),
    "0000000010110": (1, 6),
    "0000000010101": (1, 7),
    "0000000010100": (2, 5),
    "0000000010011": (3, 4),
    "0000000010010": (5, 3),
    "0000000010001": (9, 2),
    "0000000010000": (10, 2),
    "0000000011111": (22, 1),
    "0000000011110": (23, 1),
    "0000000011101": (24, 1),
    "0000000011100": (25, 1),
    "0000000011011": (26, 1),
    **{f"{31 - i:014b}": (0, 16 + i) for i in range(16)},
    **{f"{24 - i:015b}": (0, 32 + i) for i in range(9)},
    **{f"{31 - i:015b}": (1, 8 + i) for i in range(7)},
    **{f"{19 - i:016b}": (1, 15 + i) for i in range(4)},
    "0000000000010100": (6, 3),
    "0000000000011010": (11, 2),
    "0000000000011001": (12, 2),
    "0000000000011000": (13, 2),
    "0000000000010111": (14, 2),
    "0000000000010110": (15, 2),
    "0000000000010101": (16, 2),
    "0000000000011111": (27, 1),
    "0000000000011110": (28, 1),
    "0000000000011101": (29, 1),
    "0000000000011100": (30, 1),
    "0000000000011011": (31, 1),
}
CODE = {}  # (run, signed level) -> bits
LOOK = [None] * (1 << 17)  # next 17 bits -> (length, run, level)
for _bits, (_run, _level) in AC.items():
    for _sign, _value in (("0", _level), ("1", -_level)):
        _b = _bits + _sign
        CODE[_run, _value] = _b
        _at = int(_b, 2) << 17 - len(_b)
        LOOK[_at : _at + (1 << 17 - len(_b))] = [(len(_b), _run, _value)] * (1 << 17 - len(_b))
LOOK[0b10 << 15 : 0b11 << 15] = [(2, EOB, 0)] * (1 << 15)
LOOK[0b000001 << 11 : 0b000010 << 11] = [(22, None, 0)] * (1 << 11)

ZIGZAG = [
    0,
    1,
    8,
    16,
    9,
    2,
    3,
    10,
    17,
    24,
    32,
    25,
    18,
    11,
    4,
    5,
    12,
    19,
    26,
    33,
    40,
    48,
    41,
    34,
    27,
    20,
    13,
    6,
    7,
    14,
    21,
    28,
    35,
    42,
    49,
    56,
    57,
    50,
    43,
    36,
    29,
    22,
    15,
    23,
    30,
    37,
    44,
    51,
    58,
    59,
    52,
    45,
    38,
    31,
    39,
    46,
    53,
    60,
    61,
    54,
    47,
    55,
    62,
    63,
]
QUANT = [
    2,
    16,
    19,
    22,
    26,
    27,
    29,
    34,
    16,
    16,
    22,
    24,
    27,
    29,
    34,
    37,
    19,
    22,
    26,
    27,
    29,
    34,
    34,
    38,
    22,
    22,
    26,
    27,
    29,
    34,
    37,
    40,
    22,
    26,
    27,
    29,
    32,
    35,
    40,
    48,
    26,
    27,
    29,
    32,
    35,
    40,
    48,
    58,
    26,
    27,
    29,
    34,
    38,
    46,
    56,
    69,
    27,
    29,
    35,
    38,
    46,
    56,
    69,
    83,
]


class Movie:
    """The sectors of one STR file, raw (2352 bytes each)."""

    def __init__(self, raw: bytes):
        self.raw = bytearray(raw)
        self.frames: dict[int, list[int]] = {}  # frame number -> offsets of its sectors, in order
        for at in range(0, len(raw), RAW):
            if raw[at + HEAD : at + HEAD + 4] == b"\x60\x01\x01\x80":
                chunk, count, number = struct.unpack_from("<HHI", raw, at + HEAD + 4)
                sectors = self.frames.setdefault(number, [])
                assert chunk == len(sectors)
                sectors.append(at)

    def head(self, number: int) -> tuple:
        """size of the data in bytes, width, height."""
        return struct.unpack_from("<IHH", self.raw, self.frames[number][0] + HEAD + 12)

    def room(self, number: int) -> int:
        return len(self.frames[number]) * DATA

    def data(self, number: int) -> bytes:
        return b"".join(self.raw[at + HEAD + 32 : at + HEAD + 32 + DATA] for at in self.frames[number])

    def put(self, number: int, data: bytes) -> list[int]:
        """Same sectors, same count, everything but the size and the frame's own header words as it was."""
        assert len(data) <= self.room(number) and len(data) % 4 == 0
        padded = data.ljust(self.room(number), b"\0")
        for i, at in enumerate(self.frames[number]):
            struct.pack_into("<I", self.raw, at + HEAD + 12, len(data))
            self.raw[at + HEAD + 20 : at + HEAD + 28] = data[:8]
            self.raw[at + HEAD + 32 : at + HEAD + 32 + DATA] = padded[i * DATA : (i + 1) * DATA]
        return self.frames[number]


def parse(data: bytes, blocks: int) -> tuple[int, list[list[tuple[int, int]]]]:
    """(quantiser, the blocks: [(0, DC), (run, level), ...])."""
    _, magic, quant, version = struct.unpack_from("<4H", data)
    if magic not in (0x3800, 0x3000) or version != 2:
        raise ValueError(f"bitstream version {version}, marker {magic:#x}")
    words = struct.unpack_from(f"<{(len(data) - 8) // 2}H", data, 8)
    acc = have = at = 0
    out = []
    look = LOOK
    for _ in range(blocks):
        while have < 32:
            acc = (acc & (1 << have) - 1) << 16 | (words[at] if at < len(words) else 0)
            have, at = have + 16, at + 1
        have -= 10
        dc = acc >> have & 0x3FF
        block = [(0, dc - 0x400 if dc & 0x200 else dc)]
        while True:
            while have < 32:
                acc = (acc & (1 << have) - 1) << 16 | (words[at] if at < len(words) else 0)
                have, at = have + 16, at + 1
            n, run, level = look[acc >> have - 17 & 0x1FFFF]
            if run is None:
                run, level = acc >> have - 12 & 0x3F, acc >> have - 22 & 0x3FF
                level -= (level & 0x200) << 1
            have -= n
            if run == EOB:
                break
            block.append((run, level))
        out.append(block)
    return quant, out


def emit(quant: int, blocks: list[list[tuple[int, int]]]) -> bytes:
    bits, codes = [], 0
    for block in blocks:
        bits.append(f"{block[0][1] & 0x3FF:010b}")
        for pair in block[1:]:
            bits.append(CODE.get(pair) or f"000001{pair[0]:06b}{pair[1] & 0x3FF:010b}")
        bits.append("10")
        codes += len(block) + 1
    text = "".join(bits) + "0111111111"
    text += "0" * (-len(text) % 16)
    raw = int(text, 2).to_bytes(len(text) // 8, "big")
    swapped = bytearray(len(raw))
    swapped[::2], swapped[1::2] = raw[1::2], raw[::2]
    count = (codes + 1) // 2  # 32-bit words the MDEC is fed
    out = struct.pack("<4H", (count + 31) // 32 * 32, 0x3800, quant, 2) + bytes(swapped)
    return out + b"\0" * (-len(out) % 4)


def main() -> int:
    movie, step = Movie(Path(sys.argv[1]).read_bytes()), int(sys.argv[2]) if len(sys.argv) > 2 else 1
    bad = n = 0
    for number in sorted(movie.frames)[::step]:
        size, w, h = movie.head(number)
        data = movie.data(number)
        new = emit(*parse(data, (w + 15) // 16 * ((h + 15) // 16) * 6))
        n += 1
        if new != data[: len(new)] or any(data[max(len(new), size) :]) or len(new) > size:
            bad += 1
            if bad < 4:
                diff = next((i for i in range(len(new)) if new[i] != data[i]), None)
                print(
                    f"frame {number}: header size {size}, written {len(new)}, first difference {diff}",
                    new[:8].hex(),
                    data[:8].hex(),
                    data[len(new) - 4 : len(new) + 12].hex(),
                )
    print(f"{sys.argv[1]}: {n} frames, {bad} different")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
