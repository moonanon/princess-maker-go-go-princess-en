# END.EXE (the endings): English text and the code that draws it. Returns the new file bytes (same size).
# Its text is C strings reached by address (a lui/addiu pair or a pointer table), so the English goes anywhere: over all
# the Japanese strings, the unused 8 px font and the bodies of the routines replaced here. One routine expands "&1" /
# "&2" (the daughter's given name / surname), one measures a box, one draws a string into a 4bpp buffer; ours do the
# same with the proportional English font. Bytes 0x80-0xff are dictionary words (DICT); Shift-JIS only comes out of
# typed names, drawn from the BIOS font as before. 0x0a is a line break; boxes hold 4 lines.

import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asm  # noqa: E402
import font  # noqa: E402
import scriptpatch  # noqa: E402
from mainpatch import LOAD, QUOTES, Free  # noqa: E402

DRAW, EXPAND, MEASURE, LEN, LABEL = 0x8002E720, 0x8002EDEC, 0x8002F100, 0x8002FB5C, 0x8002FBD8
# (start, end) of code and data nothing uses once the entries jump to ours; the first 8 bytes of a routine are the jump
DEAD = [(DRAW + 8, EXPAND), (EXPAND + 8, MEASURE), (MEASURE + 8, 0x8002F38C), (0x8002F65C, 0x8002FA68),
        (LEN + 8, LABEL), (LABEL + 8, 0x800300BC), (0x800781A4, 0x800799A4)]
STRINGS = (0x800106E4, 0x80024060)  # the read-only strings
SHORT = (0x800CA5D0, 0x800CA720)  # strings under 9 bytes (small data)
TABLES = (0x80076EF0, 0x800770C0)  # pointer tables to both
MAX_LINES = 4
SINGLE = ("月", "Ａ", "Ｂ", "Ｏ")  # one-character strings that are text: the Moon, the blood types
# the stats sheet's header copies and centres the stored (full-width) name: it copies "&1" / "&2" instead, which our
# routines expand. (lui offset, original words) for the given name and the surname
NAME_COPIES = ((0x80048250, "44a88424"), (0x800482D0, "8ca88424"))
DEBUG = (3528, 4212)  # the developers' test screens, never shown: left Japanese

CODE = """
exp:    beqz a0,xnull
        lui v0,0x8011
        ori v0,v0,0x2ed0
        move v1,v0
x0:     lbu t0,0(a0)
        addiu a0,a0,1
        beqz t0,xend
        sltiu t1,t0,0x80
        beqz t1,xdict
        addiu t1,zero,0x26
        beq t0,t1,xname
        nop
        sb t0,0(v1)
        j x0
        addiu v1,v1,1
xdict:  addiu t0,t0,-0x80
        sll t0,t0,1
        lui t1,OFFH
        ori t1,t1,OFFL
        addu t1,t1,t0
        lhu t2,0(t1)
        lui t1,DICH
        ori t1,t1,DICL
        addu t1,t1,t2
xd1:    lbu t0,0(t1)
        addiu t1,t1,1
        beqz t0,x0
        nop
        sb t0,0(v1)
        j xd1
        addiu v1,v1,1
xname:  lbu t0,0(a0)
        addiu a0,a0,1
        lui t1,0x800c
        ori t1,t1,0xa836
        lhu t2,0(t1)
        addiu t3,zero,0x31
        sll t4,t2,3
        addu t4,t4,t2
        sll t4,t4,1
        addiu t1,t1,14
        beq t0,t3,xn0
        addu t1,t1,t4
        addiu t3,zero,0x32
        bne t0,t3,x0
        nop
        addiu t1,t1,0x48
xn0:    lbu t0,0(t1)
        lbu t2,1(t1)
        beqz t0,x0
        addiu t1,t1,2
        addiu t3,zero,0x82
        bne t0,t3,xpair
        addiu t4,t2,-0x60
        sltiu t5,t4,26
        bnez t5,xasc
        addiu t4,t4,0x41
        addiu t4,t2,-0x81
        sltiu t5,t4,26
        beqz t5,xpair
        addiu t4,t4,0x61
xasc:   sb t4,0(v1)
        j xn0
        addiu v1,v1,1
xpair:  sb t0,0(v1)
        sb t2,1(v1)
        j xn0
        addiu v1,v1,2
xend:   jr ra
        sb zero,0(v1)
xnull:  jr ra
        move v0,zero
#PIECE
# expanded string a0 -> v0 widest line in px, v1 lines
mea:    move v0,zero
        addiu v1,zero,1
        beqz a0,wend
        move t0,zero
w0:     lbu t1,0(a0)
        addiu a0,a0,1
        beqz t1,wend
        addiu t2,zero,10
        bne t1,t2,w1
        sltiu t2,t1,0x80
        addiu v1,v1,1
        j w0
        move t0,zero
w1:     beqz t2,wwide
        lui t3,WIDH
        ori t3,t3,WIDL
        addu t3,t3,t1
        lbu t3,-32(t3)
        j wadd
        nop
wwide:  addiu a0,a0,1
        addiu t3,zero,16
wadd:   addu t0,t0,t3
        sltu t2,v0,t0
        beqz t2,w0
        nop
        j w0
        move v0,t0
wend:   jr ra
        nop
# string a0 -> v0 width in 8 px columns, v1 lines
len:    addiu sp,sp,-24
        sw ra,20(sp)
        jal exp
        nop
        jal mea
        move a0,v0
        lw ra,20(sp)
        addiu v0,v0,7
        srl v0,v0,3
        jr ra
        addiu sp,sp,24
size:   addiu sp,sp,-32
        sw ra,28(sp)
        sw a1,24(sp)
        sw a2,20(sp)
        jal len
        nop
        lw a1,24(sp)
        lw a2,20(sp)
        sh v0,0(a1)
        sh v1,0(a2)
        lw ra,28(sp)
        nop
        jr ra
        addiu sp,sp,32
# (x px, y, string): one line uploaded at VRAM 0x380 + x/4, y
label:  addiu sp,sp,-48
        sw ra,44(sp)
        srl t0,a0,2
        addiu t0,t0,0x380
        sh t0,24(sp)
        sh a1,26(sp)
        sw a2,36(sp)
        jal len
        move a0,a2
        bnez v0,lb1
        sltiu t0,v0,25
        addiu v0,zero,1
lb1:    bnez t0,lb2
        nop
        addiu v0,zero,24
lb2:    sll t0,v0,1
        sh t0,28(sp)
        addiu t0,zero,16
        sh t0,30(sp)
        lw a0,36(sp)
        lui a1,0x8011
        ori a1,a1,0x1ad0
        sll a2,v0,3
        jal draw
        addiu a3,zero,16
        addiu a0,sp,24
        lui a1,0x8011
        jal 0x80063c18
        ori a1,a1,0x1ad0
        lw ra,44(sp)
        nop
        jr ra
        addiu sp,sp,48
#PIECE
# (string, 4bpp buffer, width px, height px)
draw:   addiu sp,sp,-56
        sw ra,52(sp)
        sw s0,48(sp)
        sw s1,44(sp)
        sw s2,40(sp)
        sw s3,36(sp)
        sw s4,32(sp)
        sw s5,28(sp)
        sw s6,24(sp)
        move s1,a1
        srl s2,a2,3
        sll s2,s2,2
        jal exp
        srl s3,a3,4
        move s0,v0
        move t0,s1
        move t1,s3
        sll t2,s2,4
rc0:    beqz t1,rc2
        addu t3,t0,t2
rc1:    sw zero,0(t0)
        addiu t0,t0,4
        bne t0,t3,rc1
        nop
        j rc0
        addiu t1,t1,-1
rc2:    beqz s0,rdone
        move s4,zero
r0:     lbu t0,0(s0)
        addiu s0,s0,1
        beqz t0,rdone
        addiu t1,zero,10
        bne t0,t1,r1
        sltiu t1,t0,0x80
        addiu s3,s3,-1
        beqz s3,rdone
        sll t1,s2,4
        addu s1,s1,t1
        j r0
        move s4,zero
r1:     beqz t1,rsj
        move s6,zero
        lui t1,WIDH
        ori t1,t1,WIDL
        addu t1,t1,t0
        lbu s5,-32(t1)
        addiu t2,t0,-0x21
        sltiu t3,t2,94
        beqz t3,radv
        sll t3,t2,4
        sll t4,t2,1
        subu t3,t3,t4
        lui a0,FNTH
        ori a0,a0,FNTL
        addu a0,a0,t3
        addu t5,s1,s2
        j rrow
        addiu t6,zero,14
rsj:    lbu t1,0(s0)
        addiu s0,s0,1
        sll a0,t0,8
        jal 0x80064094
        or a0,a0,t1
        move a0,v0
        addiu s5,zero,16
        addiu s6,zero,1
        move t5,s1
        addiu t6,zero,15
rrow:   lbu t7,0(a0)
        addiu a0,a0,1
        beqz s6,rr1
        sll t7,t7,8
        lbu t8,0(a0)
        addiu a0,a0,1
        or t7,t7,t8
        srl t8,t7,1
        or t7,t7,t8
rr1:    move t8,s4
rpx:    beqz t7,rrend
        andi t9,t7,0x8000
        beqz t9,rnx
        sll t9,s2,1
        sltu t9,t8,t9
        beqz t9,rnx
        srl t9,t8,1
        addu t9,t5,t9
        lbu t0,0(t9)
        lbu t2,0x45(gp)
        andi t1,t8,1
        bnez t1,rhi
        nop
        andi t0,t0,0xf0
        j rst
        or t0,t0,t2
rhi:    andi t0,t0,0x0f
        sll t2,t2,4
        or t0,t0,t2
rst:    sb t0,0(t9)
rnx:    sll t7,t7,1
        andi t7,t7,0xffff
        j rpx
        addiu t8,t8,1
rrend:  addiu t6,t6,-1
        bnez t6,rrow
        addu t5,t5,s2
radv:   j r0
        addu s4,s4,s5
rdone:  lw ra,52(sp)
        lw s0,48(sp)
        lw s1,44(sp)
        lw s2,40(sp)
        lw s3,36(sp)
        lw s4,32(sp)
        lw s5,28(sp)
        lw s6,24(sp)
        jr ra
        addiu sp,sp,56
"""


def references(exe):
    """{string address: [("code", lui offset, addiu offset) | ("ptr", offset)]} for the two string areas."""
    words = struct.unpack(f"<{len(exe) // 4}I", exe[:len(exe) // 4 * 4])
    inside = lambda a: STRINGS[0] <= a < STRINGS[1] or SHORT[0] <= a < SHORT[1]
    refs = {}
    for i, w in enumerate(words):
        if w >> 26 != 15 or 4 * i < 0x15000:  # the strings themselves are no code
            continue
        reg = w >> 16 & 31
        for k in range(i + 1, min(i + 12, len(words))):
            x = words[k]
            if x >> 21 & 31 == reg and x >> 26 == 9:
                lo = x & 0xFFFF
                a = ((w & 0xFFFF) << 16) + lo - (lo >> 15 << 16)
                if inside(a):
                    refs.setdefault(a, []).append(("code", 4 * i, 4 * k))
                break
            if x >> 16 & 31 == reg and x >> 26 in (9, 15, 35) or x >> 21 & 31 == reg and 32 <= x >> 26 <= 46:
                break
    for o in range(TABLES[0] - LOAD, TABLES[1] - LOAD, 4):
        if inside(words[o // 4]):
            refs.setdefault(words[o // 4], []).append(("ptr", o))
    return refs


def strings(exe):
    """[(offset, Japanese text with "&1", references)]: every Japanese string something points at."""
    out = []
    for a, r in sorted(references(exe).items()):
        o = a - LOAD
        raw = exe[o:exe.index(0, o)]
        try:
            text = raw.decode("cp932")
        except UnicodeDecodeError:
            continue
        # a string may follow a jump table directly; a table read as text has control characters in it
        if (len(text) > 1 or text in SINGLE) and not DEBUG[0] <= o < DEBUG[1] and re.search("[　-鿿！-ﾟ]", text) and not re.search("[\x01-\x09\x0b-\x1f\ue000-\uf8ff]", text):
            out.append((o, text, r))
    return out


def box(jp):
    """Pixels an English line of this string may take, from the Japanese line lengths."""
    w = max(len(line.replace("&1", "xxxx")) for line in jp.split("\n")) * 16
    return 192 if w <= 192 else 208 if w <= 224 and "　" not in jp else 240


def make_dict(texts):
    """128 words / word pairs that save most over texts."""
    count = {}
    for t in texts:
        if "%" in t:
            continue
        us = scriptpatch.units(t)
        for k, u in enumerate(us):
            for w in (u, u + us[k + 1] if k + 1 < len(us) else ""):
                if len(w) > 1 and "&" not in w:
                    count[w] = count.get(w, 0) + 1
    return sorted(count, key=lambda w: -(count[w] * (len(w) - 1) - len(w)))[:128]


def encode(text, words):
    if "%" in text:  # sprintf expands these before anything is drawn: no dictionary bytes
        return text.encode("ascii")
    out, k = bytearray(), 0
    us = scriptpatch.units(text)
    while k < len(us):
        pair = us[k] + us[k + 1] if k + 1 < len(us) else None
        if pair in words:
            out.append(0x80 + words[pair])
            k += 2
            continue
        out += bytes([0x80 + words[us[k]]]) if us[k] in words else us[k].encode("ascii")
        k += 1
    return bytes(out)


def clean(text):
    return "".join(c if c == "\n" or 0x20 <= ord(c) < 0x7F else "?" for c in "".join(QUOTES.get(c, c) for c in text))


def build(exe, english):
    """english: {string offset: text, "&1" = given name, "&2" = surname}, wrapped here unless it has its own breaks.
    Returns (bytes, lines written, free bytes, errors)."""
    exe = bytearray(exe)
    errors, todo, spans = [], [], []
    for o, jp, refs in strings(bytes(exe)):
        en = english.get(o)
        if en is None:
            errors.append(f"END.EXE@{o}: no English for {jp!r}")
            continue
        en = clean(en)
        if "\n" not in en:
            width = box(jp)
            en = wrap(en, width)
        if en.count("\n") >= MAX_LINES:
            errors.append(f"END.EXE@{o}: {en.count(chr(10)) + 1} lines: {en!r}")
        todo.append((en, refs))
        if o < SHORT[0] - LOAD:
            end = exe.index(0, o) + 1
            spans.append((o, end + -end % 4))
    runs = []
    for s, e in sorted(spans):
        if runs and runs[-1][1] == s:
            runs[-1][1] = e
        else:
            runs.append([s, e])
    for s, e in runs:
        exe[s:e] = bytes(e - s)
    z = Free(*runs, *[(a - LOAD, b - LOAD) for a, b in DEAD])

    def block(data):
        o = z.take(len(data), prefer_big=True)
        exe[o:o + len(data)] = data
        return LOAD + o
    words = make_dict([t for t, _ in todo])
    blob, offs = b"", b""
    for w in words:
        offs += len(blob).to_bytes(2, "little")
        blob += w.encode("ascii") + b"\0"
    text = CODE
    for k, v in (("OFF", block(offs)), ("DIC", block(blob)), ("WID", block(font.WIDTHS)), ("FNT", block(font.GLYPHS))):
        text = text.replace(k + "H", str(v >> 16)).replace(k + "L", str(v & 0xFFFF))
    pieces = text.split("#PIECE")
    far = {}  # routines called between pieces
    for n in ("exp", "mea", "len", "draw"):
        far[n] = 0

    def link(i):
        local = set(re.findall(r"^(\w+):", pieces[i], re.M))
        return re.sub(r"jal (exp|mea|len|draw)\b", lambda m: m.group(0) if m.group(1) in local else f"jal {far[m.group(1)]}",
                      pieces[i])
    at = [LOAD + z.take(len(asm.assemble(link(i), 0)[0]), prefer_big=True) for i in range(len(pieces))]
    lab = {}
    for i in range(len(pieces)):
        lab.update(asm.assemble(link(i), at[i])[1])
    far.update({n: lab[n] for n in far})
    for i in range(len(pieces)):
        code = asm.assemble(link(i), at[i])[0]
        exe[at[i] - LOAD:at[i] - LOAD + len(code)] = code
    for entry, name in ((DRAW, "draw"), (EXPAND, "exp"), (MEASURE, "size"), (LEN, "len"), (LABEL, "label")):
        exe[entry - LOAD:entry - LOAD + 8] = (2 << 26 | lab[name] >> 2 & 0x3FFFFFF).to_bytes(4, "little") + bytes(4)
    for k, (a, old) in enumerate(NAME_COPIES):
        o = a - LOAD
        assert exe[o:o + 4].hex() == old, (hex(a), exe[o:o + 4].hex())
        at_name = block(b"&%d\0\0" % (k + 1))
        code = asm.assemble(f"lui a1,{at_name >> 16}\nori a1,a1,{at_name & 0xFFFF}\nmove a0,v0\nnop", a)[0]
        exe[o:o + 16] = code
    index, placed = {w: i for i, w in enumerate(words)}, {}
    for en, refs in sorted(todo, key=lambda t: -len(t[0])):
        data = encode(en, index) + b"\0"
        if data not in placed:
            o = z.take(len(data))
            exe[o:o + len(data)] = data
            placed[data] = LOAD + o
        a = placed[data]
        for r in refs:
            if r[0] == "ptr":
                exe[r[1]:r[1] + 4] = a.to_bytes(4, "little")
            else:
                exe[r[1]:r[1] + 2] = (a + 0x8000 >> 16).to_bytes(2, "little")
                exe[r[2]:r[2] + 2] = (a & 0xFFFF).to_bytes(2, "little")
    return bytes(exe), len(todo), z.left(), errors


def wrap(text, width):
    """Greedy wrap in pixels; a name counts as 48."""
    px = lambda s: font.width(s.replace("&1", "").replace("&2", "")) + 48 * len(re.findall("&[12]", s))
    lines, cur = [], ""
    for word in text.split():
        if cur and px(f"{cur} {word}") > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    return "\n".join(lines + [cur])


def from_drafts(exe, dumped, draft):
    """The machine drafts cover the pieces between name codes: {string offset: text}, the pieces put back together.
    dumped: [[offset, length, text]]; draft: (offset, text) -> English or None."""
    pieces = {o: (n, draft(o, t)) for o, n, t in dumped}
    out = {}
    for o, jp, _ in strings(exe):
        raw, text, i, ok = exe[o:exe.index(0, o)], "", 0, True
        while i < len(raw):
            if o + i in pieces and pieces[o + i][1]:
                n, en = pieces[o + i]
                text += " " + en.strip()
                i += n
            elif raw[i:i + 1] == b"&":
                text += " " + raw[i:i + 2].decode("ascii")
                i += 2
            elif raw[i] < 0x80:
                text += chr(raw[i])
                i += 1
            else:
                ok = False
                break
        if ok:
            out[o] = re.sub(r" +([,.!?'])", r"\1", " ".join(text.split()))
    return out
