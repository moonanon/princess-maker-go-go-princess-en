# SAVE.BIN (the save/load screens, an overlay at 0x8014A000) in English. Its own drawers fetch each Shift-JIS code
# from the BIOS ROM font and upload a 16 px cell per character. The hooks below hand whole strings to a line renderer
# in MAIN.EXE's free space (MAIN stays loaded under the overlay) that draws proportionally into a 4bpp buffer, then
# uploads it once: the faery's bubbles in the regular font, the cramped menus in the narrow letters (tiny.py).
# The English replaces the Japanese in place.
# String bytes: 0 end, 1 newline (16 px), 2 = +4 px, 3 = +16 px, 0x20-0x7E a glyph.
import asm
import font
import mainpatch
import tiny

SAVE_LOAD = 0x8014A000
LOAD_IMAGE = 0x80082E44
DRAW_SYNC = 0x80082B98
MSG_UPLOAD = 0x8014DBC4  # jal LoadImage of the cleared message buffer (s4 = the string)
MSG_LOOP = 0x8014DBDC  # the message glyph loop -> return 1
MSG_RET = 0x8014DCA0
MENU_FN = 0x8014F53C  # (str, x, y): menu items, the Yes/No strip
NEWFILE_LOOP = 0x8014E62C  # the file list's "new file" row: s1 string, s0 x, s4 y
NEWFILE_DONE = 0x8014E9E4
SPACE = 3
MSG_WIDTH = 192  # px the message window shows (Japanese: 12 characters)
MSG_LINES = 4
MENU_MAX = 256  # px a menu string's buffer holds
YES_NO = 2544  # "はいいえ": one strip, はい cut from px 0-31 and いいえ from px 16-63 (they share the middle い)


def glyph_table(narrow):
    """15 bytes a character from 0x20: 14 rows (bit 7 = left) and the advance in px."""
    out = bytearray()
    for c in range(0x20, 0x7F):
        ch = chr(c)
        if ch == " ":
            rows, adv = bytes(font.ROWS), SPACE if narrow else font.WIDTHS[0]
        elif ch.isalpha() and narrow:
            rows, ink = tiny._MADE[ch]
            adv = ink + 1
        else:
            i = c - 0x21
            rows, adv = font.GLYPHS[i * font.ROWS:(i + 1) * font.ROWS], font.WIDTHS[c - 0x20]
        out += rows + bytes([adv])
    return bytes(out)


MENU_TABLE, MSG_TABLE = glyph_table(True), glyph_table(False)


def advance(b, table):
    return {2: 4, 3: 16}.get(b, table[(b - 0x20) * 15 + 14] if 0x20 <= b < 0x7F else 0)


def encode(text):
    out = bytearray()
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "{":
            j = text.index("}", i)
            out += bytes.fromhex(text[i + 1:j])
            i = j + 1
            continue
        out.append(1 if ch == "\n" else ord(mainpatch.QUOTES.get(ch, ch)))
        i += 1
    assert all(b in (1, 2, 3) or 0x20 <= b < 0x7F for b in out), text
    return bytes(out)


def yes_no(text):
    """'Yes|No' laid out in 4 px steps: Yes in px 3-15, which only the first cut shows, No centred in the second cut
    (px 16-63) and clear of the first; blank to px 64, so the upload covers the whole strip."""
    yes, no = (w.encode() for w in text.split("|"))
    yes = b" " + yes  # 3 px clear of the button icon
    wy, wn = (sum(advance(b, MENU_TABLE) for b in w) for w in (yes, no))
    n = (16 + (48 - wn) // 2 - wy) // 4
    assert wy <= 17 and wy + n * 4 >= 32, text

    def blank(steps):
        return b"\x03" * (steps // 4) + b"\x02" * (steps % 4)
    return yes + blank(n) + no + blank((64 - wy - n * 4 - wn + 3) // 4)


def widths(data, table):
    return [sum(advance(b, table) for b in line) for line in data.split(b"\x01")]


CODE = """
# svtext(a0 string, a1 4bpp buffer, a2 stride in bytes, a3 colour) -> v0 widest line in px
svtext:
  move t0, zero
  move t1, a1
  move v0, zero
loop:
  lbu t2, 0(a0)
  addiu a0, a0, 1
  beqz t2, done
  addiu t3, zero, 1
  bne t2, t3, notnl
  sll t3, a2, 4
  addu t1, t1, t3
  j loop
  move t0, zero
notnl:
  addiu t3, zero, 2
  bne t2, t3, not2
  addiu t3, zero, 3
  j adv
  addiu t9, zero, 4
not2:
  bne t2, t3, not3
  addiu t2, t2, -32
  j adv
  addiu t9, zero, 16
not3:
  sltiu t3, t2, 95
  beqz t3, loop
  lui t4, IDXH
  ori t4, t4, IDXL
  addu t4, t4, t2
  sltiu t3, a3, 8
  sll t3, t3, 7
  addu t4, t4, t3
  lbu t3, 0(t4)
  nop
  beqz t3, loop
  addiu t3, t3, -1
  sll t3, t3, 2
  lui t4, TABH
  ori t4, t4, TABL
  addu t3, t3, t4
  lw t3, 0(t3)
  nop
  lbu t9, 14(t3)
  addu t5, t1, a2
  addiu t6, zero, 14
rowl:
  lbu t7, 0(t3)
  addiu t3, t3, 1
  move t8, t0
colk:
  beqz t7, rowdone
  andi t2, t7, 128
  beqz t2, nextpx
  sll v1, a2, 1
  sltu v1, t8, v1
  beqz v1, nextpx
  srl t4, t8, 1
  addu t4, t5, t4
  lbu v1, 0(t4)
  andi t2, t8, 1
  bnez t2, odd
  nop
  andi v1, v1, 240
  j store
  or v1, v1, a3
odd:
  andi v1, v1, 15
  sll t2, a3, 4
  or v1, v1, t2
store:
  sb v1, 0(t4)
nextpx:
  sll t7, t7, 1
  andi t7, t7, 255
  j colk
  addiu t8, t8, 1
rowdone:
  addiu t6, t6, -1
  bnez t6, rowl
  addu t5, t5, a2
adv:
  addu t0, t0, t9
  sltu t2, v0, t0
  beqz t2, loop
  nop
  j loop
  move v0, t0
done:
  jr ra
  nop

#PIECE
# svwidth(a0 string) -> v0 widest line in px
svwidth:
  move t0, zero
  move v0, zero
wl:
  lbu t2, 0(a0)
  addiu a0, a0, 1
  beqz t2, wdone
  addiu t3, zero, 1
  bne t2, t3, wn1
  addiu t3, zero, 2
  j wl
  move t0, zero
wn1:
  bne t2, t3, wn2
  addiu t3, zero, 3
  j wadv
  addiu t9, zero, 4
wn2:
  bne t2, t3, wn3
  addiu t2, t2, -32
  j wadv
  addiu t9, zero, 16
wn3:
  sltiu t3, t2, 95
  beqz t3, wl
  lui t4, IDXH
  ori t4, t4, IDXL
  addu t4, t4, t2
  lbu t3, 0(t4)
  nop
  beqz t3, wl
  addiu t3, t3, -1
  sll t3, t3, 2
  lui t4, TABH
  ori t4, t4, TABL
  addu t3, t3, t4
  lw t3, 0(t3)
  nop
  lbu t9, 14(t3)
wadv:
  addu t0, t0, t9
  sltu t2, v0, t0
  beqz t2, wl
  nop
  j wl
  move v0, t0
wdone:
  jr ra
  nop

#PIECE
# in place of the message buffer's upload: draw the string (s4) into it first
msghook:
  addiu sp, sp, -32
  sw ra, 24(sp)
  sw a0, 20(sp)
  sw a1, 16(sp)
  move a0, s4
  addiu a2, zero, 128
  jal svtext
  addiu a3, zero, 2
  lw a0, 20(sp)
  lw a1, 16(sp)
  jal LOADIMG
  nop
  lw ra, 24(sp)
  nop
  jr ra
  addiu sp, sp, 32

#PIECE
# (str, x in halfwords, y): one strip as wide as the text, transparent behind it, colour 8
menuhook:
  addiu sp, sp, -2112
  sw ra, 2096(sp)
  sw s0, 2092(sp)
  sw s1, 2088(sp)
  sw s2, 2084(sp)
  sw s3, 2080(sp)
  move s0, a0
  move s1, a1
  jal svwidth
  move s2, a2
  addiu v0, v0, 7
  srl v0, v0, 3
  beqz v0, mret
  sltiu t0, v0, 33
  bnez t0, wok
  nop
  addiu v0, zero, 32
wok:
  sll s3, v0, 2
  addiu t0, sp, 32
  sll t1, s3, 4
  addu t1, t0, t1
clr:
  sw zero, 0(t0)
  addiu t0, t0, 4
  bne t0, t1, clr
  nop
  move a0, s0
  addiu a1, sp, 32
  move a2, s3
  jal svtext
  addiu a3, zero, 8
  sh s1, 16(sp)
  sh s2, 18(sp)
  srl t0, s3, 1
  sh t0, 20(sp)
  addiu t0, zero, 16
  sh t0, 22(sp)
  addiu a0, sp, 16
  jal LOADIMG
  addiu a1, sp, 32
  jal DRAWSYNC
  move a0, zero
mret:
  lw ra, 2096(sp)
  lw s0, 2092(sp)
  lw s1, 2088(sp)
  lw s2, 2084(sp)
  lw s3, 2080(sp)
  jr ra
  addiu sp, sp, 2112
"""


def jal(to):
    return 3 << 26 | (to >> 2) & 0x3FFFFFF


def j(to):
    return 2 << 26 | (to >> 2) & 0x3FFFFFF


def build(main, save, english, z):
    """main: MAIN.EXE as built (z: its free space, which takes the code); save: SAVE.BIN; english: {offset: text}.
    Returns (main, save, errors)."""
    main, save = bytearray(main), bytearray(save)
    errors = []
    # only the characters the English uses. The index has two halves: 0 the menus' letters, 128 the messages' (colour
    # 2 < 8 picks it); a byte is slot + 1, 0 = none
    def menu(off):
        return off in MENU_OFFSETS or off == YES_NO
    index = bytearray(128 + 95)
    glyphs = []
    for base, table, want in ((0, MENU_TABLE, True), (128, MSG_TABLE, False)):
        used = {b for o, t in english.items() if menu(o) == want
                for b in (yes_no(t) if o == YES_NO else encode(t)) if 0x20 <= b < 0x7F}
        for b in sorted(used):
            g = table[(b - 0x20) * 15:(b - 0x1F) * 15]
            if g not in glyphs:
                glyphs.append(g)
            index[base + b - 0x20] = glyphs.index(g) + 1
    # one glyph a piece (the free runs are small), found through a pointer per slot
    tab_at = z.take(4 * len(glyphs))
    for k, data in enumerate(glyphs):
        g = z.take(15)
        main[g:g + 15] = data
        main[tab_at + 4 * k:tab_at + 4 * k + 4] = (mainpatch.LOAD + g).to_bytes(4, "little")
    idx_at = z.take(len(index))
    main[idx_at:idx_at + len(index)] = index
    tab, idx = mainpatch.LOAD + tab_at, mainpatch.LOAD + idx_at
    text = (CODE.replace("TABH", str(tab >> 16)).replace("TABL", str(tab & 0xFFFF))
            .replace("IDXH", str(idx >> 16)).replace("IDXL", str(idx & 0xFFFF))
            .replace("LOADIMG", str(LOAD_IMAGE)).replace("DRAWSYNC", str(DRAW_SYNC)))
    # the free runs are small: each routine goes where it fits, calls between them by address
    pieces = text.split("#PIECE")
    names = ["svtext", "svwidth", "msghook", "menuhook"]

    def stub(t):
        for n in names:
            t = t.replace(f"jal {n}\n", "jal 0\n")
        return t
    places = {}
    for name, piece in zip(names, pieces):
        size = len(asm.assemble(stub(piece), 0)[0])
        places[name] = mainpatch.LOAD + z.take(size, prefer_big=True)
    lab = {}
    for name, piece in zip(names, pieces):
        for n, a in places.items():
            piece = piece.replace(f"jal {n}\n", f"jal {a}\n")
        code, labs = asm.assemble(piece, places[name])
        o = places[name] - mainpatch.LOAD
        main[o:o + len(code)] = code
        lab.update(labs)

    def word(addr, old, new):
        o = addr - SAVE_LOAD
        cur = int.from_bytes(save[o:o + 4], "little")
        assert cur == old, (hex(addr), hex(cur))
        save[o:o + 4] = (new & 0xFFFFFFFF).to_bytes(4, "little")

    word(MSG_UPLOAD, jal(LOAD_IMAGE), jal(lab["msghook"]))
    word(MSG_LOOP, 0x326200FF, j(MSG_RET))  # andi v0, s3, 0xff
    word(MSG_LOOP + 4, 0x1040002F, 0)  # beqz v0 (its delay slot sets s4, unused on the way out)
    word(MENU_FN, 0x27BDFFD0, j(lab["menuhook"]))
    word(MENU_FN + 4, 0xAFB20020, 0)
    repl = asm.assemble(f"""
  move a0, s1
  move a1, s0
  jal {lab['menuhook']}
  move a2, s4
  j {NEWFILE_DONE}
  nop
""", NEWFILE_LOOP)[0]
    olds = [0x92230000, 0x24020002, 0x10620000 | ((0x8014E664 - NEWFILE_LOOP - 12) >> 2), 0x28620003,
            0x10400000 | ((0x8014E654 - NEWFILE_LOOP - 20) >> 2), 0x24020003]
    for k, old in enumerate(olds):
        word(NEWFILE_LOOP + 4 * k, old, int.from_bytes(repl[4 * k:4 * k + 4], "little"))

    for off, text in english.items():
        data = yes_no(text) if off == YES_NO else encode(text)
        end = save.index(0, off) + 1
        end += -end % 4  # the terminator and the zero padding up to the next aligned string
        assert not any(save[save.index(0, off):end]), off
        if len(data) + 1 > end - off:
            errors.append(f"SAVE.BIN@{off}: {len(data)} bytes, room for {end - off - 1}")
            continue
        w = widths(data, MENU_TABLE if off in MENU_OFFSETS else MSG_TABLE)
        if off == YES_NO:
            pass
        elif off in MENU_OFFSETS:
            if max(w) > MENU_WIDTH:
                errors.append(f"SAVE.BIN@{off}: {max(w)} px, the menu holds {MENU_WIDTH}")
        elif max(w) > MSG_WIDTH or len(w) > MSG_LINES:
            errors.append(f"SAVE.BIN@{off}: {len(w)} lines, widest {max(w)} px (max {MSG_LINES} x {MSG_WIDTH})")
        save[off:end] = data + bytes(end - off - len(data))
    return bytes(main), bytes(save), errors


MENU_OFFSETS = {972, 988, 1004, 3156}
MENU_WIDTH = 144  # px: the Japanese "タイトル画面に戻る"
