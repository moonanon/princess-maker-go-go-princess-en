# PSX.EXE (opening, new-game setup, options): English text and the code that draws it. Returns the new file bytes.
# PSX.EXE's string drawer (0x8001b060) paints one Shift-JIS character at a time from the BIOS kanji font, a solid 16 px
# cell straight into VRAM, x in halfwords (4 px). The hook replaces that for English: each letter of the English font is
# drawn at its own width into a 16 px cell (keeping the previous letter's pixels in a partly used halfword) and
# uploaded; full-width Latin letters (names) are drawn the same way, except in the name grid; digits and the grid's
# letters take the English font centred in 16 px, so the system font only draws Japanese. The measurer (0x80019f90) counts the same widths. Strings sit
# in fixed-size records reached by base + index, so the English is written in place over the record and its NUL
# padding. 0x01 is this code's line break, 0x02 / 0x03 4 and 16 px of space.
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asm  # noqa: E402
import font  # noqa: E402
import tiny  # noqa: E402
from mainpatch import LOAD, QUOTES, Zeros  # noqa: E402

HOOK_AT = 0x8001B248  # the plain-character path of the string drawer: lw v0,0x1c(fp)
HOOK_OLD = "1c00c28f"
MEASURE_AT = 0x8001A10C  # the measurer's plain byte: lhu v0,2(fp)
# date pieces kept as 2-byte characters in tables (birthday display/entry): 月 -> ／, 日 -> full-width space, so a
# date reads "１２／３１" (file offset, old, new)
BYTE_PATCHES = [(451492, "8c8e", "815e"), (451496, "93fa", "8140"), (451537, "8c8e", "815e"),
                (451540, "93fa", "8140"), (451652, "8c8e", "815e"), (451656, "93fa", "8140"),
                (11300, "8c8e", "815e"), (11305, "93fa", "8140")]
# name entry: the three character pages are (picked codes, drawn rows) at these addresses, page = index, opening on 0.
# They are rotated so page 0 is the Latin one (old 2, 0, 1, which keeps the L/R cycle order); the switch that draws the
# two page labels is retargeted to match.
NAME_PAGES = [(0x80061DD0, 100), (0x80061EFC, 320)]  # (first page, page size)
LABEL_BRANCHES = [(0x800395E8, 0x800396A8, 0x80039620),  # (branch, old target, new target): page 1
                  (0x800395FC, 0x80039620, 0x80039730),  # page 0
                  (0x80039610, 0x80039730, 0x800396A8)]  # page 2

# Job names are drawn in the narrow letters (tiny.py): one code a letter, from 0x05 (unused by the text), at its own
# width. "{=Job}" in an override stands for the codes.
JOBS = ["Merchant", "Performer", "Monk", "Fallen Noble", "Retired Knight", "Wanderer"]
NARROW_BASE, NARROW_MAX = 0x05, 0x20 - 0x05
NARROW = sorted(set("".join(JOBS)))
assert len(NARROW) <= NARROW_MAX, len(NARROW)
NARROW_GLYPHS = b"".join(bytes(font.ROWS) if c == " " else tiny._MADE[c][0] for c in NARROW)
BOLD = 0x1F  # toggles bold ("{1f}Name{1f}", headers): each row | row >> 1, one px wider
assert NARROW_BASE + len(NARROW) <= BOLD
NARROW_WIDTHS = bytes(3 if c == " " else tiny._MADE[c][1] + 1 for c in NARROW).ljust(NARROW_MAX - 1, b"\x08") + b"\0"


# state: +0 expected string pointer, +4 x, +6 y, +8 pixels used in the halfword at x, +9 width, +12 that halfword's 16
# rows, +10 bold, +11 = 1 for a full-width letter (2 bytes). A letter carries on from the last one only when pointer, x and y all match.
HOOK = """
pch:    lw v0,0x1c(fp)
        nop
        lbu v1,0(v0)
        nop
        sltiu t0,v1,0x80
        bnez t0,half
        nop
        j wide
        nop
half:   addiu t2,v1,-0x1f
        bnez t2,narrow
        nop
        lui t9,STAH
        ori t9,t9,STAL
        lbu t3,10(t9)
        addiu v0,v0,1
        sltiu t3,t3,1
        sb t3,10(t9)
        j 0x8001b0a8
        sw v0,0x1c(fp)
narrow: addiu t2,v1,-0x05
        sltiu t3,t2,27
        beqz t3,text
        nop
        lui t4,NAWH
        ori t4,t4,NAWL
        addu t4,t4,t2
        lbu a1,0(t4)
        sll t3,t2,4
        sll t2,t2,1
        subu t3,t3,t2
        lui a0,STMH
        ori a0,a0,STML
        addu a0,a0,t3
        j have
        nop
text:   jal glyph
        nop
have:   lui t9,STAH
        ori t9,t9,STAL
        lbu t3,10(t9)
        nop
        addu a1,a1,t3
        sb a1,9(t9)
        jal same
        nop
        lbu a2,8(t9)
        nop
        jal draw
        move a3,a2
        lui t9,STAH
        ori t9,t9,STAL
        lbu t0,8(t9)
        lbu t1,9(t9)
        nop
        addu t0,t0,t1
        srl t2,t0,2
        andi t0,t0,3
        sb t0,8(t9)
        lui t3,CELH
        ori t3,t3,CELL
        sll t4,t2,1
        addu t3,t3,t4
        addiu t4,t9,12
        addiu t1,zero,16
keepc:  lhu t5,0(t3)
        addiu t3,t3,8
        sh t5,0(t4)
        addiu t1,t1,-1
        bnez t1,keepc
        addiu t4,t4,2
        lhu t6,0x16(fp)
        lw t7,0x1c(fp)
        lhu t8,0x18(fp)
        addu t6,t6,t2
        sh t6,0x16(fp)
        sh t6,4(t9)
        sh t8,6(t9)
        lbu t5,11(t9)
        sb zero,11(t9)
        addiu t7,t7,1
        addu t7,t7,t5
        sw t7,0x1c(fp)
        j 0x8001b0a8
        sw t7,0(t9)
same:   lw t0,0(t9)
        lw t1,0x1c(fp)
        lhu t2,4(t9)
        lhu t3,0x16(fp)
        lhu t4,6(t9)
        lhu t5,0x18(fp)
        bne t0,t1,reset
        nop
        bne t2,t3,reset
        nop
        bne t4,t5,reset
        nop
        jr ra
        nop
reset:  jr ra
        sb zero,8(t9)
glyph:  addiu t2,v1,-0x20
        sltiu t3,t2,96
        beqz t3,blank8
        lui t4,WIDH
        ori t4,t4,WIDL
        addu t4,t4,t2
        lbu a1,0(t4)
        addiu t2,v1,-0x21
        sltiu t3,t2,94
        beqz t3,blank
        sll t3,t2,4
        sll t4,t2,1
        subu t3,t3,t4
        lui a0,FONTH
        sltiu t4,t2,47
        bnez t4,low
        ori a0,a0,FONTL
        lui a0,FNT2H
        ori a0,a0,FNT2L
low:    jr ra
        addu a0,a0,t3
blank8: addiu a1,zero,8
blank:  jr ra
        move a0,zero
wide:   lbu t2,1(v0)
        addiu t3,zero,0x82
        bne v1,t3,cell
        addiu t4,t2,-0x60
        sltiu t5,t4,26
        bnez t5,prop
        addiu t4,t4,0x41
        addiu t4,t2,-0x81
        sltiu t5,t4,26
        beqz t5,cell
        addiu t4,t4,0x61
prop:   lui t5,0x8006
        ori t5,t5,0x1dd0
        subu t5,v0,t5
        sltiu t5,t5,0x4ec
        bnez t5,cell
        lui t9,STAH
        ori t9,t9,STAL
        addiu t5,zero,1
        sb t5,11(t9)
        j text
        move v1,t4
cell:   lui t9,STAH
        ori t9,t9,STAL
        move t8,ra
        jal same
        nop
        move ra,t8
        lbu t0,8(t9)
        nop
        beqz t0,map
        sb zero,8(t9)
        lhu t1,0x16(fp)
        nop
        addiu t1,t1,1
        sh t1,0x16(fp)
map:    lw v0,0x1c(fp)
        nop
        lbu v1,0(v0)
        lbu t2,1(v0)
        addiu t3,zero,0x82
        bne v1,t3,m81
        addiu t3,zero,0x81
        addiu t4,t2,-0x4f
        sltiu t5,t4,10
        bnez t5,mapped
        addiu v1,t4,0x30
        addiu t4,t2,-0x60
        sltiu t5,t4,26
        bnez t5,mapped
        addiu v1,t4,0x41
        addiu t4,t2,-0x81
        sltiu t5,t4,26
        bnez t5,mapped
        addiu v1,t4,0x61
        j orig
        addiu v1,zero,0x82
m81:    bne v1,t3,orig
        addiu t3,zero,0x5e
        beq t2,t3,mapped
        addiu v1,zero,0x2f
        addiu t3,zero,0x46
        beq t2,t3,mapped
        addiu v1,zero,0x3a
        addiu t3,zero,0x49
        beq t2,t3,mapped
        addiu v1,zero,0x21
        addiu t3,zero,0x48
        beq t2,t3,mapped
        addiu v1,zero,0x3f
        addiu t3,zero,0x7c
        beq t2,t3,mapped
        addiu v1,zero,0x2d
        addiu v1,zero,0x81
orig:   j 0x8001b250
        nop
mapped: jal glyph
        nop
        addiu a2,zero,17
        subu a2,a2,a1
        srl a2,a2,1
        jal draw
        move a3,zero
        lhu t6,0x16(fp)
        lw t7,0x1c(fp)
        nop
        addiu t6,t6,4
        sh t6,0x16(fp)
        addiu t7,t7,2
        j 0x8001b0a8
        sw t7,0x1c(fp)
draw:   addiu sp,sp,-24
        sw ra,16(sp)
        lui t0,CELH
        ori t0,t0,CELL
        addiu t1,zero,64
        addiu t2,zero,0x1111
fill:   sh t2,0(t0)
        addiu t1,t1,-1
        bnez t1,fill
        addiu t0,t0,2
        beqz a3,ink
        lui t0,CELH
        ori t0,t0,CELL
        lui t3,STAH
        ori t3,t3,STAL
        addiu t3,t3,12
        addiu t1,zero,16
carry:  lhu t2,0(t3)
        addiu t3,t3,2
        sh t2,0(t0)
        addiu t1,t1,-1
        bnez t1,carry
        addiu t0,t0,8
ink:    lui t5,STAH
        ori t5,t5,STAL
        lbu t5,10(t5)
        addiu v1,zero,16
        beqz t5,plainw
        nop
        addiu v1,zero,1
plainw: beqz a0,up
        lui t5,CELH
        ori t5,t5,CELL
        addiu t5,t5,8
        addiu t3,zero,14
row:    lbu t4,0(a0)
        addiu a0,a0,1
        srlv t6,t4,v1
        or t4,t4,t6
        addiu t6,zero,0x80
        move t0,a2
bit:    and t7,t4,t6
        beqz t7,next
        srl t8,t0,1
        addu t8,t8,t5
        lbu t7,0(t8)
        andi t1,t0,1
        bnez t1,high
        nop
        andi t7,t7,0xf0
        j put
        ori t7,t7,2
high:   andi t7,t7,0x0f
        ori t7,t7,0x20
put:    sb t7,0(t8)
next:   srl t6,t6,1
        bnez t6,bit
        addiu t0,t0,1
        addiu t3,t3,-1
        bnez t3,row
        addiu t5,t5,8
up:     lhu t0,0x16(fp)
        lhu t1,0x18(fp)
        lui a0,RECH
        ori a0,a0,RECL
        sh t0,0(a0)
        sh t1,2(a0)
        addiu t2,zero,4
        sh t2,4(a0)
        addiu t2,zero,16
        sh t2,6(a0)
        lui a1,CELH
        jal 0x8004abbc
        ori a1,a1,CELL
        jal 0x8004a910
        move a0,zero
        lw ra,16(sp)
        nop
        jr ra
        addiu sp,sp,24
meas:   addiu t0,v0,-0x05
        sltiu t1,t0,27
        beqz t1,plain
        nop
        lui t2,NAWH
        ori t2,t2,NAWL
        addu t2,t2,t0
        lbu t2,0(t2)
        j add
        nop
plain:  addiu t0,v0,-0x20
        sltiu t1,t0,96
        beqz t1,add
        addiu t2,zero,8
        lui t2,WIDH
        ori t2,t2,WIDL
        addu t2,t2,t0
        lbu t2,0(t2)
add:    lhu v1,2(fp)
        nop
        addu v1,v1,t2
        j 0x8001a124
        sh v1,2(fp)
"""


def encode(text):
    """English -> PSX bytes: {xx} tags as bytes, {=Job} a job name in narrow letters, \\n -> 0x01, ASCII."""
    for job in JOBS:
        codes = bytes(NARROW_BASE + NARROW.index(c) for c in job)
        text = text.replace("{=%s}" % job, "{%s}" % codes.hex(" "))
    out = bytearray()
    for part in re.split(r"(\{[0-9a-fA-F ]+\})", text):
        if part.startswith("{") and part.endswith("}"):
            out += bytes.fromhex(part[1:-1].replace(" ", ""))
            continue
        for ch in "".join(QUOTES.get(c, c) for c in part):
            if ch == "\n":
                out.append(0x01)
            elif 0x20 <= ord(ch) < 0x7F:
                out.append(ord(ch))
            else:  # kana kept on purpose (name entry grid rows); this drawer still handles Shift-JIS
                try:
                    out += ch.encode("cp932")
                except UnicodeEncodeError:
                    out.append(ord("?"))
    return bytes(out)


def text_strings(exe, strings):
    """The dumped strings that are text records: NUL (after any leading 0x01-0x03 codes) before, NUL after.
    Returns [(offset, capacity in bytes without the final NUL)]."""
    out = []
    for o, n, _ in strings:
        s = o
        while exe[s - 1] in (1, 2, 3):
            s -= 1
        if exe[s - 1] != 0 or exe[o + n] != 0:
            continue
        end = o + n
        while end < len(exe) and exe[end] == 0:
            end += 1
        out.append((o, end - o - 1))
    return out


def capacity(exe, off):
    end = off
    while exe[end] != 0:
        end += 1
    while end < len(exe) and exe[end] == 0:
        end += 1
    return end - off - 1


def latin_page_first(exe):
    for addr, size in NAME_PAGES:
        o = addr - LOAD
        pages = bytes(exe[o:o + 3 * size])
        exe[o:o + 3 * size] = pages[2 * size:] + pages[:2 * size]
    for at, old, new in LABEL_BRANCHES:
        o = at - LOAD
        word = int.from_bytes(exe[o:o + 4], "little")
        assert at + 4 + 4 * (word & 0xFFFF) == old, hex(at)
        exe[o:o + 4] = (word & 0xFFFF0000 | (new - at - 4) >> 2 & 0xFFFF).to_bytes(4, "little")


# The turn-order screen draws each value ("Player 1", "COM1", "------") into a strip that nothing clears; the Japanese
# filled 96 px with solid cells, the shorter English leaves old picture data showing. Clear 128 px x 16 first.
ORDER_DRAW = 0x80024EA8  # jal 0x8001b060 (a0 string, a1 x, a2 y)
CLEAR_RECT = 0x80015458  # (x, y, w, h, [sp+0x10] fill byte)
ORDER_CLEAR = """
clrval: addiu sp,sp,-40
        sw ra,32(sp)
        sw a0,28(sp)
        sw a1,24(sp)
        sw a2,20(sp)
        addiu t0,zero,0x11
        sw t0,16(sp)
        move a0,a1
        move a1,a2
        addiu a2,zero,32
        jal CLEAR_RECT
        addiu a3,zero,16
        lw a0,28(sp)
        lw a1,24(sp)
        lw a2,20(sp)
        lw ra,32(sp)
        j 0x8001b060
        addiu sp,sp,40
"""


def place(exe, z, text, splits):
    """Write HOOK in pieces (no zero run holds it whole), cut before each label in `splits`; jumps between pieces are
    resolved by address. Returns (the first piece's offset, {label: address})."""
    pieces = [text]
    for name in splits:
        head, tail = pieces.pop().split(f"\n{name}:", 1)
        pieces += [head, f"{name}:{tail}"]
    local = [set(re.findall(r"^(\w+):", piece, re.M)) for piece in pieces]

    def resolve(i, addresses):
        def sub(m):
            return m.group(1) + (m.group(2) if m.group(2) in local[i] else str(addresses.get(m.group(2), 0)))
        return re.sub(r"^(\s*(?:\w+:\s*)?(?:j|jal) )([a-z]\w*)", sub, pieces[i], flags=re.M)
    sizes = [len(asm.assemble(resolve(i, {}), 0)[0]) for i in range(len(pieces))]
    at = [z.take(n, prefer_big=True) for n in sizes]
    labels = {}
    for i in range(len(pieces)):
        labels.update(asm.assemble(resolve(i, {}), LOAD + at[i])[1])
    for i in range(len(pieces)):
        code = asm.assemble(resolve(i, labels), LOAD + at[i])[0]
        exe[at[i]:at[i] + len(code)] = code
    return at[0], labels


def build(exe, strings, english, free, hand=None):
    """english: {offset: text} (machine drafts, only at records text_strings accepts); hand: {offset: text}
    written at that offset whatever the filter says (a record start found by hand). Returns (new bytes, lines written,
    lines that did not fit)."""
    exe = bytearray(exe)
    z = Zeros(bytes(exe), free)
    # two halves: no run that stays zero holds the whole font; the second base is biased for the same index * 14
    cut = 47 * font.ROWS
    parts = []
    for part in (font.GLYPHS[:cut], font.GLYPHS[cut:]):
        parts.append(z.take(len(part), prefer_big=True))
        exe[parts[-1]:parts[-1] + len(part)] = part
    stamp_at = z.take(len(NARROW_GLYPHS), prefer_big=True)
    exe[stamp_at:stamp_at + len(NARROW_GLYPHS)] = NARROW_GLYPHS
    narrow_at = z.take(len(NARROW_WIDTHS))
    exe[narrow_at:narrow_at + len(NARROW_WIDTHS)] = NARROW_WIDTHS
    wid_at = z.take(len(font.WIDTHS))
    exe[wid_at:wid_at + len(font.WIDTHS)] = font.WIDTHS
    state_at, cell_at, rect_at = z.take(44), z.take(128), z.take(8)
    exe[state_at:state_at + 44] = bytes(44)
    text = HOOK
    # (CELL is the cell buffer's name: its halves are CELH / CELL)
    for k, v in (("FONT", LOAD + parts[0]), ("FNT2", LOAD + parts[1] - cut), ("STM", LOAD + stamp_at), ("NAW", LOAD + narrow_at),
                 ("STA", LOAD + state_at), ("WID", LOAD + wid_at), ("CEL", LOAD + cell_at), ("REC", LOAD + rect_at)):
        text = text.replace(k + "H", str(v >> 16)).replace(k + "L", str(v & 0xFFFF))
    code_at, lab = place(exe, z, text, ("wide", "draw"))
    o = MEASURE_AT - LOAD
    assert exe[o:o + 4].hex() == "0200c297", exe[o:o + 4].hex()
    exe[o:o + 8] = (2 << 26 | (lab["meas"] >> 2) & 0x3FFFFFF).to_bytes(4, "little") + bytes(4)
    o = HOOK_AT - LOAD
    assert exe[o:o + 4].hex() == HOOK_OLD, exe[o:o + 4].hex()
    exe[o:o + 4] = (2 << 26 | (lab["pch"] >> 2) & 0x3FFFFFF).to_bytes(4, "little")
    exe[o + 4:o + 8] = bytes(4)
    for off, old, new in BYTE_PATCHES:
        assert exe[off:off + len(old) // 2].hex() == old, off
        exe[off:off + len(new) // 2] = bytes.fromhex(new)
    done, too_long = 0, []
    for off, cap in text_strings(bytes(exe), strings):
        en = english.get(off)
        if en is None:
            continue
        b = encode(en)
        if len(b) > cap:
            too_long.append((off, len(b), cap))
            continue
        exe[off:off + cap + 1] = b + bytes(cap + 1 - len(b))
        done += 1
    for off, en in (hand or {}).items():
        cap = capacity(exe, off)
        b = encode(en)
        if len(b) > cap:
            too_long.append((off, len(b), cap))
            continue
        exe[off:off + cap + 1] = b + bytes(cap + 1 - len(b))
        done += 1
    # placed last, in zeros still free once all the text is written (a 16-byte margin keeps it off any string's end)
    z2 = Zeros(bytes(exe), free)
    z2.runs = [[a + 16, e - 16] for a, e in z2.runs if e - a >= 128]
    _, clr = place(exe, z2, ORDER_CLEAR.replace("CLEAR_RECT", str(CLEAR_RECT)), ())
    o = ORDER_DRAW - LOAD
    assert exe[o:o + 4] == (3 << 26 | 0x8001B060 >> 2 & 0x3FFFFFF).to_bytes(4, "little")
    exe[o:o + 4] = (3 << 26 | (clr["clrval"] >> 2) & 0x3FFFFFF).to_bytes(4, "little")
    latin_page_first(exe)  # after the text: the row overrides are keyed by their original offsets
    return bytes(exe), done, too_long
