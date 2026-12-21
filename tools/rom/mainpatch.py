# MAIN.EXE: English menu text and the hooks that draw it. Returns the new file bytes (same size).
#   - the window drawer (0x800717e4) asks the glyph cache for ASCII through the half-width class and advances by the
#     letter's width; that class's glyph fetch (0x800555bc) expands ASCII from our own 14-row font (font.py)
#   - the string-to-window converter (0x80072e84) looks its source address up in tables of (Japanese address, English
#     entry) pairs and converts the English string instead, handing back the end of the Japanese one. The Japanese
#     bytes stay where they are, so routines that read a string directly (labels, name boxes) still see Japanese.
# The file cannot grow: the RAM after it (0x800FBB00-) holds state PSX.EXE passes on, and zeroing it crashes the game.
# Everything goes over the kanji font (KANJI, 65 KB, read only by the glyph fetch 0x80055490), which English text never
# needs; a kanji that still gets drawn comes out blank. (The file's zero runs are blank pixels of the walking sprites:
# anything stored there shows on the board.) Entries are: u16 length of the Japanese string with its NUL, English
# bytes, NUL.
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asm  # noqa: E402
import font  # noqa: E402
import tiny  # noqa: E402

LOAD = 0x8000FB00  # RAM address of file offset 0 (the file's 0x800-byte header is mapped below the load address)
MIN_RUN = 64
KANJI = (0x80013144, 0x80023014)  # 2,965 glyphs of 22 bytes, from code 0x889f
KANJI_TEST = 0x800554CC  # bnez v0: the code is a kanji -> fetch it (else return 0, no glyph)
HOOK_CONV = 0x80072E84
HOOK_FETCH = 0x800555C8  # half-width glyph fetch, ASCII branch
HOOK_DRAW = 0x80071CB0  # jal 0x80055A9C
HOOK_GLYPH = (0x80071C7C, 0x80071C98)  # jal 0x800557FC
CONV_TABLE = 0x80024678  # the converter's control-code jump table (codes 0x00-0x1f)
GOTO_CODE = 0x15  # scriptpatch.GOTO
DICT_END = 0x14  # scriptpatch.DICT_END
NAME_LOOPS = [(0x800517FC, 0x80051860), (0x8005193C, 0x800519A0)]  # (byte read, advance) in the name panel loops
# (address, original word hex, new instruction) in the converter: the width count s7 in pixels
WIDTH_PATCHES = [
    (0x80073744, "0100f726", "addiu s7,s7,16"),    # every character: 16 ...
    (0x80073748, "ff008232", "j ASW"),             # ... ASCII: its own width (`asw`)
    (0x8007374c, "dbcd0108", "nop"),
    (0x80073714, "0100f726", "addiu s7,s7,16"),    # code 0x1c: 2 cells
    (0x80073718, "0100f726", "addiu s7,s7,16"),    # codes 0x12-0x14, 0x1a: 1 cell
    (0x80073554, "21108000", "nop"),               # inserted names, numbers, items (a0 codes at s3): the digit loops
    (0x80073558, "21b8e202", "j VARW"),            # ... enter here; each code its own width (`varw`)
    (0x8007355c, "40100200", "nop"),
    (0x8007377c, "2c00ac97", "j WFIX"),            # widest line, rounded up to full cells
]

HOOKS = """
glyph:  sltiu v0,a0,0x80
        beqz v0,g1
        lui v0,3
        or a0,a0,v0
g1:     j 0x800557fc
        nop
draw:   addiu sp,sp,-8
        sw ra,0(sp)
        jal 0x80055a9c
        nop
        lw ra,0(sp)
        sltiu v0,s3,0x80
        beqz v0,d1
        lui v0,WIDH
        ori v0,v0,WIDL
        addu v0,v0,s3
        lbu v0,-32(v0)
        nop
        addiu s2,s2,-16
        addu s2,s2,v0
d1:     jr ra
        addiu sp,sp,8
conv:   lui t4,CH_HI
        ori t4,t4,CH_LO
c0:     lw t0,0(t4)
        nop
        beqz t0,orig
        lw t5,4(t4)
        addiu t4,t4,8
c1:     beq t0,t5,c0
        nop
        lw t1,0(t0)
        nop
        beq t1,a0,found
        addiu t0,t0,8
        j c1
        nop
found:  lw t1,-4(t0)
        nop
        lbu t2,0(t1)
        lbu t3,1(t1)
        nop
        sll t3,t3,8
        or t2,t2,t3
        addu t2,a0,t2
        addiu sp,sp,-16
        sw ra,0(sp)
        sw t2,4(sp)
        addiu a0,t1,2
        jal orig
        nop
        lw ra,0(sp)
        lw v0,4(sp)
        nop
        jr ra
        addiu sp,sp,16
goto:   lbu t0,0(s2)
        lbu t1,1(s2)
        lbu t2,2(s2)
        sll t1,t1,8
        or t0,t0,t1
        sll t2,t2,24
        sra t2,t2,8
        or t0,t0,t2
        addiu s2,s2,-1
        j 0x80073770
        addu s2,s2,t0
dict:   andi t0,s4,0xff
        sltiu t1,t0,0xa0
        bnez t1,sjis
        sltiu t1,t0,0xe0
        bnez t1,one
        sltiu t1,t0,0xf0
        bnez t1,sjis
        sltiu t1,t0,0xfc
        beqz t1,sjis
        nop
        lbu t2,0(s2)
        addiu s2,s2,1
        j enter
        addiu t0,t0,-0xef
one:    addiu t2,t0,-0xa0
        move t0,zero
enter:  lui t1,RETH
        ori t1,t1,RETL
        sw s2,0(t1)
        addiu s7,s7,-16
        lui t1,GRPH
        ori t1,t1,GRPL
        sll t0,t0,2
        addu t1,t1,t0
        lw t1,0(t1)
        nop
        sll t2,t2,2
        addu t1,t1,t2
        lw s2,0(t1)
        j 0x80073770
        nop
sjis:   lbu v1,0(s2)
        j 0x8007375c
        addiu s2,s2,1
dret:   lui t1,RETH
        ori t1,t1,RETL
        lw s2,0(t1)
        j 0x80073770
        nop
name0:  sltiu t0,s0,0x80
        bnez t0,na0
        lui t0,FLAGH
        ori t0,t0,FLAGL
        sw zero,0(t0)
        lbu v0,0(s1)
        addiu s1,s1,1
        sll v1,s0,8
        j 0x8005180c
        or s0,v1,v0
na0:    ori t0,t0,FLAGL
        lui t1,WIDH
        ori t1,t1,WIDL
        addu t1,t1,s0
        lbu t1,-32(t1)
        nop
        sw t1,0(t0)
        lui a0,3
        jal 0x800557fc
        or a0,s0,a0
        j 0x80051824
        nop
adv0:   lui t0,FLAGH
        ori t0,t0,FLAGL
        lw t0,0(t0)
        move t1,s2
        beqz t0,full0
        nop
        move t1,t0
full0:  sll v0,t1,16
        addu s4,s4,v0
        j 0x8005186c
        addu s3,s3,t1
name1:  sltiu t0,s0,0x80
        bnez t0,na1
        lui t0,FLAGH
        ori t0,t0,FLAGL
        sw zero,0(t0)
        lbu v0,0(s1)
        addiu s1,s1,1
        sll v1,s0,8
        j 0x8005194c
        or s0,v1,v0
na1:    ori t0,t0,FLAGL
        lui t1,WIDH
        ori t1,t1,WIDL
        addu t1,t1,s0
        lbu t1,-32(t1)
        nop
        sw t1,0(t0)
        lui a0,3
        jal 0x800557fc
        or a0,s0,a0
        j 0x80051964
        nop
adv1:   lui t0,FLAGH
        ori t0,t0,FLAGL
        lw t0,0(t0)
        move t1,s2
        beqz t0,full1
        nop
        move t1,t0
full1:  sll v0,t1,16
        addu s4,s4,v0
        j 0x800519ac
        addu s3,s3,t1
wfix:   lhu t4,0x2c(sp)
        nop
        addiu t4,t4,15
        j 0x80073784
        srl t4,t4,4
asw:    andi t0,s4,0xff
        lui t1,WIDH
        ori t1,t1,WIDL
        addu t1,t1,t0
        lbu t1,-32(t1)
        addiu s7,s7,-16
        addu s7,s7,t1
        j 0x8007376c
        sh s4,0(s3)
varw:   beqz a0,vwend
        lhu t1,0(s3)
        addiu s3,s3,2
        sltiu t2,t1,0x80
        beqz t2,vwadd
        addiu t3,zero,16
        sltiu t2,t1,0x20
        bnez t2,vwadd
        move t3,zero
        lui t3,WIDH
        ori t3,t3,WIDL
        addu t3,t3,t1
        lbu t3,-32(t3)
        nop
vwadd:  addu s7,s7,t3
        j varw
        addiu a0,a0,-1
vwend:  j 0x80073770
        nop
pcen0:  sltiu t0,s0,0x80
        beqz t0,pe0
        nop
        addiu t0,s1,-1
        move t1,zero
pa0:    lbu t2,0(t0)
        addiu t0,t0,1
        beqz t2,pd0
        sltiu t3,t2,0x80
        beqz t3,pb0
        lui t3,WIDH
        ori t3,t3,WIDL
        addu t3,t3,t2
        lbu t3,-32(t3)
        j pa0
        addu t1,t1,t3
pb0:    addiu t0,t0,1
        j pa0
        addu t1,t1,s2
pd0:    addiu t0,zero,68
        subu t0,t0,t1
        sra t0,t0,1
        addu s3,s7,t0
        addiu s3,s3,6
pe0:    sll v1,s3,16
        lui v0,1
        j 0x800517fc
        addu s4,v1,v0
pcen1:  sltiu t0,s0,0x80
        beqz t0,pe1
        nop
        addiu t0,s1,-1
        move t1,zero
pa1:    lbu t2,0(t0)
        addiu t0,t0,1
        beqz t2,pd1
        sltiu t3,t2,0x80
        beqz t3,pb1
        lui t3,WIDH
        ori t3,t3,WIDL
        addu t3,t3,t2
        lbu t3,-32(t3)
        j pa1
        addu t1,t1,t3
pb1:    addiu t0,t0,1
        j pa1
        addu t1,t1,s2
pd1:    addiu t0,zero,68
        subu t0,t0,t1
        sra t0,t0,1
        addu s3,s7,t0
        addiu s3,s3,6
pe1:    sll v1,s3,16
        lui v0,1
        j 0x8005193c
        addu s4,v1,v0
fdraw:  addiu sp,sp,-24
        sw ra,16(sp)
        jal 0x80055a9c
        nop
        lw ra,16(sp)
        lw t0,0x20(fp)
        nop
        sltiu t1,t0,0x80
        beqz t1,fd1
        lui t1,WIDH
        ori t1,t1,WIDL
        addu t1,t1,t0
        lbu t1,-32(t1)
        lw t2,0x3c(fp)
        addiu t1,t1,-16
        addu t2,t2,t1
        sw t2,0x3c(fp)
fd1:    jr ra
        addiu sp,sp,24
mdraw:  addiu sp,sp,-24
        sw ra,16(sp)
        jal 0x80055a9c
        nop
        lhu t0,-2(s0)
        lw ra,16(sp)
        sltiu t1,t0,0x80
        beqz t1,md1
        lui t1,WIDH
        ori t1,t1,WIDL
        addu t1,t1,t0
        lbu t1,-32(t1)
        addiu s2,s2,-16
        addu s2,s2,t1
md1:    jr ra
        addiu sp,sp,24
qcen:   lw t3,0xcc(fp)
        addiu t0,fp,0x3a
        move t4,zero
        sw t3,0xd0(fp)
q0:     lhu t1,0(t0)
        addiu t0,t0,2
        beqz t1,q2
        sltiu t2,t1,0x80
        beqz t2,q1
        lui t2,WIDH
        ori t2,t2,WIDL
        addu t2,t2,t1
        lbu t2,-32(t2)
        j q0
        addu t4,t4,t2
q1:     j q0
        addu t4,t4,t3
q2:     lw t0,0xc0(fp)
        addiu t1,zero,128
        subu t1,t1,t4
        sra t1,t1,1
        addu t0,t0,t1
        j 0x8005d330
        sw t0,0xc0(fp)
qglyph: sltiu v0,a0,0x80
        beqz v0,qfull
        lw t0,0xd0(fp)
        addiu t1,zero,16
        sw t1,0xcc(fp)
        lui t1,WIDH
        ori t1,t1,WIDL
        addu t1,t1,a0
        lbu t1,-32(t1)
        addiu t0,zero,0x20
        sw t1,0xd4(fp)
        beq a0,t0,qskip
        lui v0,3
        j 0x800557fc
        or a0,a0,v0
qfull:  nop
        sw t0,0xcc(fp)
        j 0x800557fc
        sw t0,0xd4(fp)
qskip:  j 0x8005d4d4
        nop
qone:   jr ra
        nop
orig:   addiu sp,sp,-0x60
        sw s2,0x40(sp)
        j 0x80072e8c
        nop
"""

# the half-width fetch for ASCII; the font is in two halves (no zero run holds it whole)
HALF = """
half:   addiu t0,a0,-0x21
        sltiu t1,t0,94
        beqz t1,hnone
        sll t1,t0,3
        subu t1,t1,t0
        sll t1,t1,1
        lui a3,FNTH
        sltiu t2,t0,47
        bnez t2,hlow
        ori a3,a3,FNTL
        lui a3,FN2H
        ori a3,a3,FN2L
hlow:
        addu a3,a3,t1
        lui a1,0x8009
        ori a1,a1,0xcf3c
        addiu t0,zero,14
hrow:   lbu a0,0(a3)
        addiu a3,a3,1
        addiu a2,zero,1
hhalf:  move v1,zero
        andi v0,a0,0x80
        beqz v0,h1
        andi v0,a0,0x40
        ori v1,v1,0x000f
h1:     beqz v0,h2
        andi v0,a0,0x20
        ori v1,v1,0x00f0
h2:     beqz v0,h3
        andi v0,a0,0x10
        ori v1,v1,0x0f00
h3:     beqz v0,h4
        nop
        ori v1,v1,0xf000
h4:     sh v1,0(a1)
        addiu a1,a1,2
        sll a0,a0,4
        bnez a2,hhalf
        addiu a2,a2,-1
        sh zero,0(a1)
        sh zero,2(a1)
        addiu t0,t0,-1
        bnez t0,hrow
        addiu a1,a1,4
        addiu t0,zero,8
htail:  sh zero,0(a1)
        addiu t0,t0,-1
        bnez t0,htail
        addiu a1,a1,2
        jr ra
        addiu v0,zero,1
hnone:  jr ra
        move v0,zero
"""

# name lists (stats, places, subjects ...) are all read through 0x80073810(list, index): for the lists in LABELS it
# returns our English string; an index past what is translated walks the Japanese list as before
LIST_FN = 0x80073810
# rows of 12 bytes: Japanese list address, u16 first index, u16 count, address of those strings (NUL after each)
LIST_HOOK = """
look:   lui v0,TABH
        ori v0,v0,TABL
l0:     lw v1,0(v0)
        lhu a2,4(v0)
        beqz v1,lorig
        nop
        bne v1,a0,l1
        subu a2,a1,a2
        lhu v1,6(v0)
        nop
        sltu v1,a2,v1
        beqz v1,l1
        nop
        lw v0,8(v0)
w0:     nop
        beqz a2,ldone
        nop
w1:     lbu v1,0(v0)
        addiu v0,v0,1
        bnez v1,w1
        nop
        j w0
        addiu a2,a2,-1
ldone:  jr ra
        nop
l1:     j l0
        addiu v0,v0,12
lorig:  beqz a1,lzero
        addiu a2,a1,-1
        j 0x80073818
        nop
lzero:  j 0x80073870
        nop
# walking a list (v0: a byte, a0 past it): the game takes every letter as two bytes; ASCII and dictionary codes 0xa0-0xdf are one
walk:   sltiu v0,v1,0x1f
        beqz v0,wk1
        nop
        j 0x80073834
        sll v0,v1,2
wk1:    sltiu v0,v1,0x7f
        bnez v0,wk2
        addiu v0,v1,-0x9f
        sltiu v0,v0,0x40
        bnez v0,wk2
        nop
        addiu a0,a0,1
wk2:    j 0x80073850
        nop
"""
CHUNK = 200  # bytes of list strings stored together
# the three loops that pair a list string's bytes into u16 character codes also take single ASCII bytes
STAT_LOOP = 0x80068364
STAT_HOOK = """
slp:    sltiu v1,a2,0x80
        bnez v1,sa
        nop
        lbu v1,0(a0)
        addiu a0,a0,1
        sll v0,a2,8
        or a2,v0,v1
sa:     sh a2,0(a1)
        j 0x8006837c
        addiu s0,s0,1
"""


# the stat change box (0x800659a4: a0 = where to write, after the stat's name; a1 = the change) wrote a particle, full-width
# digits, then the verb; now list entry 0x1b / 0x1c (" rose by " / " fell by "), then ASCII digits and the line break
CHANGE = (0x800659A4, 0x80065AD0)
CHANGE_CODE = """
        addiu sp,sp,-0x30
        sw ra,0x28(sp)
        sw s1,0x24(sp)
        sw s0,0x20(sp)
        move s1,a1
        sra t0,s1,31
        addiu a2,zero,0x1b
        subu a2,a2,t0
        lui a1,0x800f
        jal 0x80073b74
        ori a1,a1,0x4150
        move s0,v0
        sra t0,s1,31
        beqz t0,up
        move a2,s1
        subu a2,zero,s1
up:     move a0,s0
        lui a1,0x800f
        jal 0x8007b37c
        ori a1,a1,0xb748
scan:   lbu v1,0(s0)
        nop
        beqz v1,end
        addiu v0,zero,10
        j scan
        addiu s0,s0,1
end:    sb v0,0(s0)
        addiu v0,s0,1
        lw ra,0x28(sp)
        lw s1,0x24(sp)
        lw s0,0x20(sp)
        jr ra
        addiu sp,sp,0x30
"""

# the board's destination box (0x80068c20) draws 12 px narrow glyphs: ASCII takes the English font instead, and the
# line is centred by its real width. `meas` returns the line's pixels in v0 (s0 characters from s6 + 2*s3)
BOX_HOOK = """
meas:   sll t0,s3,1
        addu t0,t0,s6
        move t1,s0
        move v0,zero
m0:     beqz t1,mdone
        lhu t2,0(t0)
        addiu t1,t1,-1
        sltiu t3,t2,0x80
        beqz t3,m0full
        addiu t0,t0,2
        lui t3,WIDH
        ori t3,t3,WIDL
        addu t3,t3,t2
        lbu t2,-32(t3)
        j m0
        addu v0,v0,t2
m0full: j m0
        addiu v0,v0,12
mdone:  jr ra
        nop
bfetch: andi t0,a0,0xffff
        sltiu t1,t0,0x80
        beqz t1,bf1
        lui t1,3
        or a0,t0,t1
bf1:    j 0x800557fc
        nop
bdraw:  addiu sp,sp,-8
        sw ra,0(sp)
        jal 0x80055a9c
        nop
        lhu t0,-2(s1)
        lw ra,0(sp)
        sltiu t1,t0,0x80
        beqz t1,bd1
        lui t1,WIDH
        ori t1,t1,WIDL
        addu t1,t1,t0
        lbu t1,-32(t1)
        addiu s2,s2,-12
        addu s2,s2,t1
bd1:    jr ra
        addiu sp,sp,8
ndraw:  addiu sp,sp,-24
        sw ra,16(sp)
        jal 0x80055a9c
        nop
        lhu t0,-2(s3)
        lw ra,16(sp)
        sltiu t1,t0,0x80
        beqz t1,nd2
        lui t1,WIDH
        ori t1,t1,WIDL
        addu t1,t1,t0
        lbu t1,-32(t1)
        addiu s0,s0,-6
        j nd1
        addu s0,s0,t1
nd2:    srl t1,t0,8
        addiu t1,t1,-0xf0
        bnez t1,nd1
        andi t0,t0,0xff
        lui t1,TWIH
        ori t1,t1,TWIL
        addu t1,t1,t0
        lbu t1,0(t1)
        addiu s0,s0,-12
        addu s0,s0,t1
nd1:    jr ra
        addiu sp,sp,24
"""


# the full-width glyph fetch (0x80055490): codes F0nn are narrow letters (tiny.py), 14 rows
TINY_FETCH = 0x80055490
TINY_HOOK = """
tf:     srl t0,a0,8
        addiu t0,t0,-0xf0
        bnez t0,torig
        andi t0,a0,0xff
        sll t1,t0,4
        sll t0,t0,1
        subu t1,t1,t0
        lui a3,TGLH
        ori a3,a3,TGLL
        addu a3,a3,t1
        lui a1,0x8009
        ori a1,a1,0xcf3c
        addiu t0,zero,16
tclr:   sh zero,0(a1)
        sh zero,2(a1)
        sh zero,4(a1)
        sh zero,6(a1)
        addiu t0,t0,-1
        bnez t0,tclr
        addiu a1,a1,8
        addiu a1,a1,-128
        addiu t0,zero,14
trow:   lbu a0,0(a3)
        addiu a3,a3,1
        addiu a2,zero,1
thalf:  move v1,zero
        andi v0,a0,0x80
        beqz v0,t1b
        andi v0,a0,0x40
        ori v1,v1,0x000f
t1b:    beqz v0,t2b
        andi v0,a0,0x20
        ori v1,v1,0x00f0
t2b:    beqz v0,t3b
        andi v0,a0,0x10
        ori v1,v1,0x0f00
t3b:    beqz v0,t4b
        nop
        ori v1,v1,0xf000
t4b:    sh v1,0(a1)
        addiu a1,a1,2
        sll a0,a0,4
        bnez a2,thalf
        addiu a2,a2,-1
        addiu t0,t0,-1
        bnez t0,trow
        addiu a1,a1,4
        jr ra
        addiu v0,zero,1
torig:  addiu sp,sp,-0x18
        j 0x80055498
        lui v0,0xffff
"""


# the item card (0x8007145c): its name, 1-2 lines centred in 48 px, in the narrow letters. Codes at s1 (moved past the NUL),
# left edge s5, top s2, draw list s4
CARD = (0x800714E0, 0x800715EC)
CARD_HOOK = """
card:   addiu sp,sp,-40
        sw ra,36(sp)
ca0:    move t0,s1
        move t1,zero
ca1:    lhu a0,0(t0)
        addiu t0,t0,2
        beqz a0,ca2
        addiu t2,zero,10
        beq a0,t2,ca2
        nop
        jal cwid
        nop
        j ca1
        addu t1,t1,v0
ca2:    addiu t2,zero,49
        subu t2,t2,t1
        sra t2,t2,1
        addiu t2,t2,6
        addu s0,s5,t2
ca3:    lhu s3,0(s1)
        addiu s1,s1,2
        beqz s3,cend
        addiu t2,zero,10
        bne s3,t2,ca4
        nop
        j ca0
        addiu s2,s2,12
ca4:    jal cwid
        move a0,s3
        beqz a1,ca5
        sw v0,24(sp)
        jal 0x800557fc
        move a0,a1
        move a0,v0
        sll a1,s0,16
        or a1,a1,s2
        addiu a2,zero,0x7b80
        jal 0x80055a9c
        move a3,s4
ca5:    lw v0,24(sp)
        j ca3
        addu s0,s0,v0
cend:   lw ra,36(sp)
        nop
        jr ra
        addiu sp,sp,40
# ASCII a0 -> v0 px, a1 glyph code (0: a space); another code keeps the 12 px font
cwid:   sltiu v0,a0,0x80
        bnez v0,cw1
        lui v0,5
        or a1,a0,v0
        jr ra
        addiu v0,zero,12
cw1:    lui a1,CMAH
        ori a1,a1,CMAL
        addu a1,a1,a0
        lbu a1,0(a1)
        nop
        beqz a1,cw2
        lui v0,TWIH
        ori v0,v0,TWIL
        addu v0,v0,a1
        lbu v0,0(v0)
        ori a1,a1,0xf000
        lui t2,5
        jr ra
        or a1,a1,t2
cw2:    jr ra
        addiu v0,zero,3
"""


def box(exe, z, wid, put):
    def block(data):
        o = z.take(len(data), prefer_big=len(data) > 64)
        put(o, data)
        return LOAD + o
    # both tables are biased so the letter byte itself indexes them
    glyphs = block(tiny.GLYPHS) - tiny.FIRST * font.ROWS
    widths = block(tiny.WIDTHS) - tiny.FIRST
    tf = TINY_HOOK.replace("TGLH", str(glyphs >> 16)).replace("TGLL", str(glyphs & 0xFFFF))
    at = LOAD + z.take(len(asm.assemble(tf, 0)[0]), prefer_big=True)
    put(at - LOAD, asm.assemble(tf, at)[0])
    assert exe[TINY_FETCH - LOAD:TINY_FETCH - LOAD + 4] == asm.assemble("addiu sp,sp,-0x18", 0)[0]
    put(TINY_FETCH - LOAD, (2 << 26 | (at >> 2) & 0x3FFFFFF).to_bytes(4, "little") + bytes(4))
    cmap = block(bytes(tiny.FIRST + tiny.LETTERS.index(chr(c)) if chr(c) in tiny.LETTERS and c != 0x5F else 0
                       for c in range(128)))
    code = CARD_HOOK
    for k, v in (("CMA", cmap), ("TWI", widths)):
        code = code.replace(k + "H", str(v >> 16)).replace(k + "L", str(v & 0xFFFF))
    at = LOAD + z.take(len(asm.assemble(code, 0)[0]))
    put(at - LOAD, asm.assemble(code, at)[0])
    assert exe[CARD[0] - LOAD:CARD[0] - LOAD + 8].hex() == "2120000000002296", exe[CARD[0] - LOAD:CARD[0] - LOAD + 8].hex()
    put(CARD[0] - LOAD, asm.assemble(f"jal {at}\nnop\nj {CARD[1]}\nnop", CARD[0])[0])
    code = BOX_HOOK.replace("WIDH", str(wid >> 16)).replace("WIDL", str(wid & 0xFFFF))
    code = code.replace("TWIH", str(widths >> 16)).replace("TWIL", str(widths & 0xFFFF))
    probe, _ = asm.assemble(code, 0)
    at = LOAD + z.take(len(probe), prefer_big=True)
    new, lab = asm.assemble(code, at)
    put(at - LOAD, new)
    jal = lambda to: (3 << 26 | (to >> 2) & 0x3FFFFFF).to_bytes(4, "little")
    for a, old, to in ((0x80068CE4, 0x800557FC, "bfetch"), (0x80068D08, 0x80055A9C, "bdraw")):
        assert exe[a - LOAD:a - LOAD + 4] == jal(old), hex(a)
        put(a - LOAD, jal(lab[to]))
    # the stat/profile drawer (0x80073bc8) steps 6 px an ASCII letter and 12 a full-width one
    assert exe[0x80073C90 - LOAD:0x80073C94 - LOAD] == jal(0x80055A9C)
    put(0x80073C90 - LOAD, jal(lab["ndraw"]))
    assert exe[0x80068C9C - LOAD:0x80068CA0 - LOAD] == asm.assemble("sll v0,s0,1", 0)[0]
    put(0x80068C9C - LOAD, jal(lab["meas"]) + bytes(8))


# Names are stored as up to 8 full-width characters (0x80139794 given name, +0x12 surname; 0xA0 bytes a player). Their
# Latin letters become ASCII where they are drawn. nmcpy: a1 name -> u16 codes at a2, a0 = how many (`varw` adds their
# width to the line). nmasc: a1 name -> bytes at a2, zero padded, for the board's panel.
NAME_HOOK = """
nmcpy:  move a0,zero
n0:     lbu v0,0(a1)
        lbu v1,1(a1)
        beqz v0,ndone
        addiu a1,a1,2
        addiu t1,zero,0x82
        bne v0,t1,nst
        sll t2,v0,8
        addiu t1,v1,-0x60
        sltiu t3,t1,26
        bnez t3,nasc
        addiu t1,t1,0x41
        addiu t1,v1,-0x81
        sltiu t3,t1,26
        beqz t3,nst
        addiu t1,t1,0x61
nasc:   j nput
        move t2,t1
nst:    or t2,t2,v1
nput:   sh t2,0(a2)
        addiu a2,a2,2
        addiu a0,a0,1
        sltiu t3,a0,8
        bnez t3,n0
        nop
ndone:  jr ra
        nop
full:   move a1,a3
        jal nmcpy
        move a2,s3
        addiu v1,zero,0x20
        sh v1,0(a2)
        addiu a2,a2,2
        addiu t0,a0,1
        jal nmcpy
        addiu a1,a3,0x12
        sh zero,0(a2)
        j 0x80073554
        addu a0,t0,a0
nmasc:  addiu a3,a2,16
p0:     lbu v0,0(a1)
        lbu v1,1(a1)
        beqz v0,pend
        addiu a1,a1,2
        addiu t1,zero,0x82
        bne v0,t1,ppair
        addiu t1,v1,-0x60
        sltiu t3,t1,26
        bnez t3,pasc
        addiu t1,t1,0x41
        addiu t1,v1,-0x81
        sltiu t3,t1,26
        beqz t3,ppair
        addiu t1,t1,0x61
pasc:   sb t1,0(a2)
        j p1
        addiu a2,a2,1
ppair:  sb v0,0(a2)
        sb v1,1(a2)
        addiu a2,a2,2
p1:     sltu t3,a2,a3
        bnez t3,p0
        nop
pend:   addiu a3,a3,4
pz:     sb zero,0(a2)
        addiu a2,a2,1
        bne a2,a3,pz
        nop
        jr ra
        nop
panel:  addiu sp,sp,-32
        sw ra,28(sp)
        sw a0,24(sp)
        sw a1,20(sp)
        lui a1,0x8013
        ori a1,a1,0x9794
        lui a2,BUFH
        jal nmasc
        ori a2,a2,BUFL
        lui a1,0x8013
        ori a1,a1,0x97a6
        lui a2,BUFH
        ori a2,a2,BUFL
        jal nmasc
        addiu a2,a2,20
        lw a0,24(sp)
        lw a1,20(sp)
        lw ra,28(sp)
        addiu sp,sp,32
        addiu sp,sp,-0x48
        j 0x80051710
        sw s7,0x3c(sp)
"""


def names(exe, z, wid):
    buf = LOAD + z.take(40)
    text = NAME_HOOK
    for k, v in (("WID", wid), ("BUF", buf)):
        text = text.replace(k + "H", str(v >> 16)).replace(k + "L", str(v & 0xFFFF))
    at = LOAD + z.take(len(asm.assemble(text, 0)[0]))
    code, lab = asm.assemble(text, at)
    exe[at - LOAD:at - LOAD + len(code)] = code

    def put(a, text):
        code = asm.assemble(text, a)[0]
        exe[a - LOAD:a - LOAD + len(code)] = code
    for a in (0x80073164, 0x800731B8, 0x8007320C):  # converter codes: given name, surname, rival
        assert exe[a - LOAD:a - LOAD + 4].hex() == "21200000", hex(a)
        put(a, f"jal {lab['nmcpy']}\nmove a2,s3\nj 0x800730c0\nnop")
    assert exe[0x80073284 - LOAD:0x80073288 - LOAD].hex() == "2120e000"
    put(0x80073284, f"j {lab['full']}\nnop")
    # the name panel reads the two converted copies
    assert exe[0x80051708 - LOAD:0x80051710 - LOAD].hex() == "b8ffbd273c00b7af"
    put(0x80051708, f"j {lab['panel']}\nnop")
    for lui, first, old in ((0x8005171C, buf, 0x9794), (0x8005187C, buf + 20, 0x97A6)):
        assert exe[lui - LOAD:lui - LOAD + 4].hex() == "1480023c", hex(lui)
        exe[lui - LOAD:lui - LOAD + 2] = (first + 0x8000 >> 16).to_bytes(2, "little")
        seen = 0
        for o in range(lui - LOAD + 4, lui - LOAD + 48, 4):
            w = int.from_bytes(exe[o:o + 4], "little")
            if w & 0xFFFF == old and w >> 21 & 31 == 2 and w >> 26 in (9, 37):  # addiu / lhu off v0
                exe[o:o + 2] = (first & 0xFFFF).to_bytes(2, "little")
                seen += 1
        assert seen == 2, (hex(lui), seen)


def pad(text, px):
    """text left-aligned in a column px pixels wide (within 2 px): full-width spaces (12 px in the stat and profile windows) and spaces (4)
    after it."""
    n = (max(0, px - font.width(text)) + 2) // 4  # to the nearest space
    return text.encode("ascii") + b"\x81\x40" * (n // 3) + b" " * (n % 3)


def list_extents(exe, labels):
    """[(start, end)] file offsets of the Japanese entries our lists replace: dead bytes once the lookup is hooked."""
    out = {}
    for addr, names in labels["lists"].items():
        start = end = int(addr, 16) - LOAD
        for _ in names:
            end = exe.index(0, end) + 1
        out[addr] = (start, end)
    return out


def label(name, px=52):
    """A stat label in the condensed letters, padded to the column the Japanese one filled."""
    n = max(0, px - tiny.width(name))
    return tiny.encode(name) + b" " * (n // 4) + tiny.encode("_" * (n % 4))


def lists(exe, z, labels, ends, put):
    """Our English name lists and the code that reads them. labels: src/text/main-labels.json."""
    word = lambda a, w: put(a - LOAD, (w & 0xFFFFFFFF).to_bytes(4, "little"))
    jump = lambda to: 2 << 26 | (to >> 2) & 0x3FFFFFF

    def block(data):
        o = z.take(len(data), prefer_big=len(data) > 64)
        put(o, data)
        return LOAD + o
    rows, made = b"", {}
    row = lambda addr, first, count, at: b"".join(v.to_bytes(n, "little") for v, n in ((addr, 4), (first, 2), (count, 2), (at, 4)))
    for addr, names in labels["lists"].items():
        chunks, first = [], 0  # (first index, count, address)
        data = [(label(name) if addr == "800f33be" else name.encode("ascii")) + b"\0" for name in names]
        while first < len(data):
            n, size = 0, 0
            while first + n < len(data) and size + len(data[first + n]) <= CHUNK:
                size += len(data[first + n])
                n += 1
            chunks.append((first, n, block(b"".join(data[first:first + n]))))
            first += n
        made[addr] = chunks
        rows += b"".join(row(int(addr, 16), f, n, at) for f, n, at in chunks)
        # later entries stay Japanese, reached from where they start (the bytes before them are reused)
        rows += row(int(addr, 16), len(names), 0xFFFF - len(names), LOAD + ends[addr])
    for addr, (of, start) in labels["aliases"].items():
        # the alias's index 0 is entry `start` of the other list; that list fits one chunk
        (_, n, at), = made[of]
        at += sum(len(name) + 1 for name in labels["lists"][of][:start])
        rows += row(int(addr, 16), 0, n - start, at)
        rows += row(int(addr, 16), n - start, 0x8000, LOAD + ends[of])
    # format strings read by address: new string, and the lui/addiu pair that loads it
    for addr, (site, fmt) in labels["formats"].items():
        text = (label(fmt[0], fmt[1]) if len(fmt) > 1 else b"") + fmt[-1].encode("ascii") + b"\0"
        new, at = block(text), int(site, 16)
        lo = new & 0xFFFF
        old_lo = int.from_bytes(exe[at - LOAD:at - LOAD + 2], "little")
        assert 0x80010000 + old_lo == int(addr, 16), (site, hex(old_lo))
        assert exe[at - LOAD - 4:at - LOAD].hex() == "0180053c", (site, exe[at - LOAD - 4:at - LOAD].hex())
        put(at - LOAD - 4, ((new + 0x8000) >> 16 & 0xFFFF).to_bytes(2, "little"))
        put(at - LOAD, lo.to_bytes(2, "little"))
    tab = block(rows + bytes(12))
    code = LIST_HOOK.replace("TABH", str(tab >> 16)).replace("TABL", str(tab & 0xFFFF))
    at = LOAD + z.take(len(asm.assemble(code, 0)[0]), prefer_big=True)
    code, lab = asm.assemble(code, at)
    put(at - LOAD, code)
    assert exe[0x80073824 - LOAD:0x8007382C - LOAD].hex() == "ffff43241f00622c"
    put(0x80073824 - LOAD, asm.assemble(f"j {lab['walk']}\naddiu v1,v0,-1", 0x80073824)[0])
    assert exe[LIST_FN - LOAD + 4:LIST_FN - LOAD + 8] == bytes.fromhex("ffffa624"), exe[LIST_FN - LOAD:LIST_FN - LOAD + 8].hex()
    word(LIST_FN, jump(at))
    word(LIST_FN + 4, 0)
    stat = LOAD + z.take(len(asm.assemble(STAT_HOOK, 0)[0]), prefer_big=True)
    put(stat - LOAD, asm.assemble(STAT_HOOK, stat)[0])
    word(STAT_LOOP, jump(stat))
    word(STAT_LOOP + 4, 0)
    # converter code 0x18 (a name inside a line): ASCII bytes go the newline's way, one byte one code
    for a, text in ((0x80073114, "sltiu t3,v0,0x80"), (0x80073118, "beqz t3,0x80073128")):
        put(a - LOAD, asm.assemble(text, a)[0])
    assert exe[CHANGE[0] - LOAD:CHANGE[0] - LOAD + 8].hex() == "d0ffbd272400b1af"
    code = asm.assemble(CHANGE_CODE, CHANGE[0])[0]
    assert len(code) <= CHANGE[1] - CHANGE[0]
    put(CHANGE[0] - LOAD, code)
    # numbers (codes 0x05 ...) are written as ASCII digits, not full-width ones (the offset 0x821f becomes 0)
    for a, reg in ((0x800733C0, "t4"), (0x80073460, "t4"), (0x800734D4, "t4"), (0x80073538, "t4"), (0x80073E88, "a3")):
        assert exe[a - LOAD:a - LOAD + 2].hex() == "1f82", hex(a)
        put(a - LOAD, asm.assemble(f"ori {reg},zero,0", a)[0])
    # converter code 0x03 (an item name from the list): an ASCII byte is its own code (the newline already was)
    assert exe[0x80073080 - LOAD:0x80073084 - LOAD].hex() == "0a000c24"
    for a, text in ((0x80073080, "sltiu t3,v0,0x80"), (0x80073084, "beqz t3,0x80073098"), (0x80073088, "sll v0,v0,8"),
                    (0x8007308C, "srl t3,v0,8")):
        put(a - LOAD, asm.assemble(text, a)[0])
    # the same for 0x80073ed0 (a name in a window): store first (harmless on the two-byte path), then branch
    for a, text in ((0x80073F04, "sltiu a3,v0,0x80"), (0x80073F08, "beqz a3,0x80073f14"), (0x80073F0C, "sh v0,0(a1)"),
                    (0x80073F10, "j 0x80073f28")):
        put(a - LOAD, asm.assemble(text, a)[0])


QUOTES = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...",
          " ": " ", "　": " "}


def encode(text):
    """An English line -> bytes: {xx xx} tags become their bytes, \\n a line break, everything else ASCII."""
    out = bytearray()
    for part in re.split(r"(\{[0-9a-fA-F ]+\})", text):
        if part.startswith("{") and part.endswith("}"):
            out += bytes.fromhex(part[1:-1].replace(" ", ""))
        else:
            for ch in "".join(QUOTES.get(c, c) for c in part):
                if ch == "\n":
                    out.append(0x0A)
                elif 0x20 <= ord(ch) < 0x7F:
                    out.append(ord(ch))
                else:
                    out.append(ord("?"))
    return bytes(out)


class Free:
    """First-fit allocator over [start, end) file offsets."""

    def __init__(self, *runs):
        self.runs = [list(r) for r in runs]

    def take(self, n, prefer_big=False):
        n += -n % 4
        order = sorted(self.runs, key=lambda r: -(r[1] - r[0])) if prefer_big else sorted(self.runs, key=lambda r: r[1] - r[0])
        for r in order:
            if r[1] - r[0] >= n:
                o = r[0]
                r[0] += n
                return o
        raise MemoryError(f"no free run of {n} bytes left")

    def left(self):
        return sum(r[1] - r[0] for r in self.runs)


class Zeros(Free):
    """First-fit allocator over the zero runs of the original file (offsets, 4-byte aligned).
    free: [[start, end]] file offsets that stay zero in RAM while the program runs (src/psx-free-ram.json)."""

    def __init__(self, exe, free):
        self.runs = []
        for m in re.finditer(rb"\x00{%d,}" % MIN_RUN, exe):
            o, e = m.start(), m.end()
            if LOAD + e > 0x800FBB00:
                continue
            if any(a <= o and e <= b for a, b in free):
                o = o + 4 + -(o + 4) % 4  # a margin so a neighbour's off-by-one cannot touch it
                self.runs.append([o, e - 4])


def build(exe, strings, english, dictionary=(), labels=None):
    """exe: the original file bytes; strings: [[offset, byte_len, jp text]]; english: {offset: text};
    dictionary: the script dictionary's entries in code order (scriptpatch.make_dict)."""
    exe = bytearray(exe)
    z = Free((KANJI[0] - LOAD, KANJI[1] - LOAD))
    exe[z.runs[0][0]:z.runs[0][1]] = bytes(KANJI[1] - KANJI[0])
    assert exe[KANJI_TEST - LOAD:KANJI_TEST - LOAD + 4].hex() == "03004014"
    exe[KANJI_TEST - LOAD:KANJI_TEST - LOAD + 4] = bytes(4)
    ends = {}
    if labels:
        extents = list_extents(bytes(exe), labels)
        for addr, (start, end) in extents.items():
            ends[addr] = end
        # English for strings inside those bytes is never looked up
        english = {o: t for o, t in english.items() if not any(s <= o < e for s, e in extents.values())}
    # dictionary: entries ended by DICT_END wherever a zero run has room, a u32 address table by index, and the
    # return-pointer word
    nchunk_max = 16
    dummy = HOOKS
    for k in ("FLAG", "RET", "GRP", "WID"):
        dummy = dummy.replace(k + "H", "0").replace(k + "L", "0")
    probe, _ = asm.assemble(dummy.replace("CH_HI", "0").replace("CH_LO", "0"), 0)
    code_at = z.take(len(probe) + 8 * (nchunk_max + 1), prefer_big=True)
    # group 0 = one-byte codes (64), group 1+k = lead 0xf0+k (256 each); a pointer per group to its address table
    groups = [dictionary[:64]] + [dictionary[64 + 256 * k:64 + 256 * (k + 1)] for k in range(12)]
    grp_at = z.take(4 * len(groups))
    wid_at = z.take(len(font.WIDTHS))
    exe[wid_at:wid_at + len(font.WIDTHS)] = font.WIDTHS
    cut = 47 * font.ROWS
    fnt = []
    for part in (font.GLYPHS[:cut], font.GLYPHS[cut:]):
        fnt.append(z.take(len(part), prefer_big=True))
        exe[fnt[-1]:fnt[-1] + len(part)] = part
    # the second half's base is biased so the same index * 14 reaches it
    places_half = {"FNT": LOAD + fnt[0], "FN2": LOAD + fnt[1] - cut}

    def fill_half():
        text = HALF
        for k, v in places_half.items():
            text = text.replace(k + "H", str(v >> 16)).replace(k + "L", str(v & 0xFFFF))
        return text
    half_len = len(asm.assemble(fill_half(), 0)[0])
    half_at = z.take(half_len, prefer_big=True)
    half_code, _ = asm.assemble(fill_half(), LOAD + half_at)
    exe[half_at:half_at + len(half_code)] = half_code
    for g, entries in enumerate(groups):
        if not entries:
            continue
        tab_at = z.take(4 * len(entries), prefer_big=True)
        exe[grp_at + 4 * g:grp_at + 4 * g + 4] = (LOAD + tab_at).to_bytes(4, "little")
        for i, w in enumerate(entries):
            ent = (w if isinstance(w, bytes) else w.encode("ascii")) + bytes([DICT_END])
            o = z.take(len(ent))
            exe[o:o + len(ent)] = ent
            exe[tab_at + 4 * i:tab_at + 4 * i + 4] = (LOAD + o).to_bytes(4, "little")
    if labels:
        def put(o, data):
            exe[o:o + len(data)] = data
        lists(exe, z, labels, ends, put)
    box(exe, z, LOAD + wid_at, lambda o, data: exe.__setitem__(slice(o, o + len(data)), data))
    ret_at = z.take(4)
    flag_at = z.take(4)
    places = {"FLAG": LOAD + flag_at, "RET": LOAD + ret_at, "GRP": LOAD + grp_at, "WID": LOAD + wid_at}

    def fill(text):
        for k, v in places.items():
            text = text.replace(k + "H", str(v >> 16)).replace(k + "L", str(v & 0xFFFF))
        return text
    wanted = [(off, n) for off, n, jp in strings if english.get(off) is not None and n >= 4]
    pairs = []
    for off, n in wanted:
        ent = (n + 1).to_bytes(2, "little") + encode(english[off]) + b"\x00"
        o = z.take(len(ent))
        exe[o:o + len(ent)] = ent
        pairs.append((LOAD + off, LOAD + o))
    pairs.sort()
    # tables: as many pairs as each run can hold; the chunk list (start, end pairs, 0-terminated) sits with the code
    chunks = []
    i = 0
    while i < len(pairs):
        room = max(r[1] - r[0] for r in z.runs) // 8
        k = min(room, len(pairs) - i)
        if k == 0:
            raise MemoryError("no room for the table")
        o = z.take(8 * k, prefer_big=True)
        for j in range(k):
            a_, e_ = pairs[i + j]
            exe[o + 8 * j:o + 8 * j + 8] = a_.to_bytes(4, "little") + e_.to_bytes(4, "little")
        chunks.append((LOAD + o, LOAD + o + 8 * k))
        i += k
    assert len(chunks) <= nchunk_max
    ch_at = code_at + len(probe)
    code, lab = asm.assemble(fill(HOOKS).replace("CH_HI", str((LOAD + ch_at) >> 16)).replace("CH_LO", str((LOAD + ch_at) & 0xFFFF)), LOAD + code_at)
    exe[code_at:code_at + len(code)] = code
    for j, (s_, e_) in enumerate(chunks):
        exe[ch_at + 8 * j:ch_at + 8 * j + 8] = s_.to_bytes(4, "little") + e_.to_bytes(4, "little")
    entries = len(pairs)

    def word(addr, w):
        o = addr - LOAD
        exe[o:o + 4] = (w & 0xFFFFFFFF).to_bytes(4, "little")

    def jal(to):
        return 3 << 26 | (to >> 2) & 0x3FFFFFF

    for a in HOOK_GLYPH:
        assert exe[a - LOAD:a - LOAD + 4] == jal(0x800557FC).to_bytes(4, "little"), hex(a)
        word(a, jal(lab["glyph"]))
    assert exe[HOOK_DRAW - LOAD:HOOK_DRAW - LOAD + 4] == jal(0x80055A9C).to_bytes(4, "little")
    word(HOOK_DRAW, jal(lab["draw"]))
    # converter control code 0x15 (unused: it fell through to the plain-character case) becomes the script GOTO
    assert exe[CONV_TABLE + 4 * GOTO_CODE - LOAD:CONV_TABLE + 4 * GOTO_CODE - LOAD + 4] == (0x80073718).to_bytes(4, "little")
    word(CONV_TABLE + 4 * GOTO_CODE, lab["goto"])
    # code 0x14 ends a dictionary entry; lead bytes 0xa0-0xdf (one byte) and 0xf0-0xfb (two bytes), unused by the
    # game's Shift-JIS, enter one (the converter's two-byte path at 0x80073754 goes through `dict` first)
    assert exe[CONV_TABLE + 4 * DICT_END - LOAD:CONV_TABLE + 4 * DICT_END - LOAD + 4] == (0x80073718).to_bytes(4, "little")
    word(CONV_TABLE + 4 * DICT_END, lab["dret"])
    assert exe[0x80073754 - LOAD:0x8007375C - LOAD].hex() == "0000439201005226"
    word(0x80073754, 2 << 26 | (lab["dict"] >> 2) & 0x3FFFFFF)
    word(0x80073758, 0)
    # line widths in half-width units (s7): ASCII 1, Shift-JIS 2; halved back to full-width cells at the end
    asm_at = lambda a, text: asm.assemble(text, a)[0]
    for a, old, new in WIDTH_PATCHES:
        cur = exe[a - LOAD:a - LOAD + 4].hex()
        assert cur == old, (hex(a), cur)
        exe[a - LOAD:a - LOAD + 4] = asm_at(a, new.replace("WFIX", str(lab["wfix"])).replace("ASW", str(lab["asw"]))
                                                   .replace("VARW", str(lab["varw"])))
    # drawers besides the window's that take converter output: the battle command menu (0x8005f580), the whole map's
    # square box (0x80069e80), the battle's two name plates (0x8005d208: a stretched quad a glyph, advance at 0xd4(fp))
    def patch(a, old, text):
        o = a - LOAD
        assert exe[o:o + 4].hex() == old, (hex(a), exe[o:o + 4].hex())
        exe[o:o + 4] = asm.assemble(text, a)[0]
    glyph_old = jal(0x800557FC).to_bytes(4, "little").hex()
    draw_old = jal(0x80055A9C).to_bytes(4, "little").hex()
    patch(0x8005F6A0, glyph_old, f"jal {lab['glyph']}")
    patch(0x8005F6D0, draw_old, f"jal {lab['fdraw']}")
    patch(0x8006A01C, glyph_old, f"jal {lab['glyph']}")
    patch(0x8006A040, draw_old, f"jal {lab['mdraw']}")
    patch(0x8005D2F4, "cc00c28f", f"j {lab['qcen']}")
    patch(0x8005D2F8, "bc00c38f", "nop")
    patch(0x8005D380, glyph_old, f"jal {lab['qglyph']}")
    patch(0x8005D4D8, "cc00c38f", "lw v1,0xd4(fp)")
    # the plates blit every glyph twice, the second one 1 px right (the original's bold). At our 1-px tracking
    # that closes the only gap between letters, so skip the duplicate. Only the name plates call 0x80054f08 here.
    patch(0x8005D4CC, jal(0x80054F08).to_bytes(4, "little").hex(), f"jal {lab['qone']}")
    # the board's name panel (0x80051708): ASCII names, one byte a glyph, 8 px font, each its own width, centred
    for a, k in ((0x800517F0, 0), (0x80051930, 1)):
        patch(a, "001c1300", f"j {lab[f'pcen{k}']}")
        patch(a + 4, "0100023c", "nop")
    for k, (rd, adv) in enumerate(NAME_LOOPS):
        assert exe[rd - LOAD:rd - LOAD + 4].hex() == "00002292", hex(rd)
        assert exe[adv - LOAD:adv - LOAD + 4].hex() == "00141200", hex(adv)
        word(rd, 2 << 26 | (lab[f"name{k}"] >> 2) & 0x3FFFFFF)
        word(rd + 4, 0)
        word(adv, 2 << 26 | (lab[f"adv{k}"] >> 2) & 0x3FFFFFF)
        word(adv + 4, 0)
    assert exe[HOOK_FETCH - LOAD:HOOK_FETCH - LOAD + 4].hex() == "21280000", exe[HOOK_FETCH - LOAD:HOOK_FETCH - LOAD + 4].hex()
    word(HOOK_FETCH, 2 << 26 | ((LOAD + half_at) >> 2) & 0x3FFFFFF)
    word(HOOK_FETCH + 4, 0)
    o = HOOK_CONV - LOAD
    assert exe[o:o + 8].hex() == "a0ffbd274000b2af"
    word(HOOK_CONV, 2 << 26 | (lab["conv"] >> 2) & 0x3FFFFFF)
    word(HOOK_CONV + 4, 0)
    names(exe, z, LOAD + wid_at)
    return bytes(exe), entries, z
