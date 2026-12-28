# Cross confirms and Circle cancels: the three programs that read the pads swap the two buttons' bits (0x20 Circle,
# 0x40 Cross) where they turn the raw pad bytes into a button word, so every screen after that needs no change.
import struct

import asm

LOAD = 0x80010300 - 0x800  # RAM address of file offset 0, all three programs


def swap(w, t):
    """Instructions that swap bits 5 and 6 of register w, with t as scratch."""
    return f"srl {t},{w},1\nxor {t},{t},{w}\nandi {t},{t},0x20\nxor {w},{w},{t}\nsll {t},{t},1\nxor {w},{w},{t}\n"


# MAIN.EXE: the decoder fills eight button words (two ports, four pads each) and ends by calling TAIL; ours comes first
MAIN_HOOK, MAIN_TAIL = 0x80052E84, 0x8007B34C
MAIN_WORDS = 0x80138950
MAIN = f"""
        lui a0,{MAIN_WORDS + 0x8000 >> 16}
        addiu a0,a0,{(MAIN_WORDS & 0xFFFF) - 0x10000}
        addiu a1,a0,16
loop:   lhu v0,0(a0)
        addiu a0,a0,2
        {swap("v0", "v1")}
        bne a0,a1,loop
        sh v0,-2(a0)
        j {MAIN_TAIL}
        nop
"""

# PSX.EXE (the board): the button word from bytes 2 and 3 of the pad's buffer, over the same 15 instructions;
# then the bit an analog I button sets (neGcon, where Cross is)
PSX = (0x8002D440, 0x8002D47C, "2000c38f", f"""
        lw v1,0x20(fp)
        nop
        lbu v0,3(v1)
        lbu a0,2(v1)
        nop
        sll a0,a0,8
        addu v0,v0,a0
        nor v1,zero,v0
        {swap("v1", "v0")}
        sh v1,0x10(fp)
""")
PSX_ANALOG = (0x8002D4B8, 0x8002D4BC, "40004334", "ori v1,v0,0x20")


# END.EXE: a0 = the pad's offset in the buffers, v0 = its offset in the button words
def end(lo, hi):
    return f"""
        lui at,0x800f
        addu at,at,a0
        lbu v1,{lo}(at)
        lbu a1,{hi}(at)
        nop
        sll a1,a1,8
        or v1,v1,a1
        nor v1,zero,v1
        {swap("v1", "a0")}
        lui at,0x800f
        addu at,at,v0
        sh v1,0x3808(at)
"""


END = [(0x8002A21C, 0x8002A278, "0f80013c", end(0x37C3, 0x37C2)),
       (0x8002A50C, 0x8002A580, "0f80013c", end(0x37C0, 0x37BF))]


def over(exe, start, stop, first, text):
    """Our code over the instructions start..stop (whose first one is checked), the rest filled with nops."""
    code, _ = asm.assemble(text, start)
    assert len(code) <= stop - start, hex(start)
    o = start - LOAD
    assert exe[o:o + 4].hex() == first, (hex(start), exe[o:o + 4].hex())
    exe[o:o + stop - start] = code.ljust(stop - start, b"\0")


def apply(main, free, psx, end_exe):
    """The three programs (bytearrays, in place); free: MAIN.EXE's free space (mainpatch.Free)."""
    size = len(asm.assemble(MAIN, 0)[0])
    at = free.take(size, prefer_big=True)
    main[at:at + size] = asm.assemble(MAIN, LOAD + at)[0]
    o = MAIN_HOOK - LOAD
    assert main[o:o + 4] == struct.pack("<I", 3 << 26 | MAIN_TAIL >> 2 & 0x3FFFFFF)
    main[o:o + 4] = struct.pack("<I", 3 << 26 | LOAD + at >> 2 & 0x3FFFFFF)
    for site in (PSX, PSX_ANALOG):
        over(psx, *site)
    for site in END:
        over(end_exe, *site)


# The button icons beside the choices: the Circle and Cross pictures change places, as 4bpp pixels (each picture has
# one palette for both); the setup's Yes/No strip is swapped by tools/gfx/labels.py.
# (file, offset of the first pixel row, bytes a row, Circle's x, y, Cross's x, y, a row of each to check); 16 px wide.
# Row 0 is blank and left alone: PSX.EXE's Circle is stored without it, and the 8 bytes in its place are the end of the
# table (0x80072038) that makes the speech bubble swell.
ICON_ROWS = range(1, 15)
CIRCLE_ROW, CROSS_ROW = "67c6666666c65617", "6766d666d6665517"  # Circle's 8th row, Cross's 7th
FONT_CIRCLE_ROW, FONT_CROSS_ROW = "2132222222324201", "2122622262224401"
ICONS = [
    ("PSX.EXE", 402748, 8, (0, 0), (0, 16), CIRCLE_ROW, CROSS_ROW),
    ("SAVE.BIN", 162364 + 64, 8, (0, 0), (0, 16), CIRCLE_ROW, CROSS_ROW),
    ("SAVE.BIN", 139132 + 64, 64, (96, 96), (112, 96), FONT_CIRCLE_ROW, FONT_CROSS_ROW),  # in the font sheet
    ("END.EXE", 427620 + 64, 64, (96, 96), (112, 96), FONT_CIRCLE_ROW, FONT_CROSS_ROW),
]


def icons(get):
    """Swap the icons in every file that holds them; get(path) is the file's bytearray. Returns the number of pictures."""
    for path, pixels, stride, (cx, cy), (xx, xy), circle, cross in ICONS:
        data = get(path)

        def row(x, y):
            o = pixels + y * stride + x // 2
            return slice(o, o + 8)
        found = data[row(cx, cy + 7)].hex(), data[row(xx, xy + 6)].hex()
        assert found == (circle, cross), (path, pixels, found)
        for y in ICON_ROWS:
            a, b = row(cx, cy + y), row(xx, xy + y)
            data[a], data[b] = data[b], data[a]
    return len(ICONS)
