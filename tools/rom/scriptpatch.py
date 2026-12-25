# English for the script files (A/KA*.BIN ...): the Japanese strings' own bytes hold the English.
# The converter (0x80072e84 in MAIN.EXE) gets one new control code, GOTO = 0x15 + a signed 24-bit displacement from the
# code byte (handler in mainpatch.py). Each Japanese string [o, o+n) keeps its NUL at o+n and its place in the bytecode:
#   - English that fits with room for a goto is written in place, then a goto to the NUL; the rest of the string's
#     bytes become free space for longer lines.
#   - Longer English starts in place and continues through gotos in free space, ending with a goto back to its NUL.
# The file keeps its size and every bytecode offset, so relative jumps in the scripts stay valid.
import re
import struct
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font  # noqa: E402

GOTO = 0x15
DICT_END = 0x14  # ends a dictionary entry (mainpatch `dret`)
ONE_BYTE = 64  # codes 0xa0-0xdf
TWO_BYTE_LEADS = range(0xF0, 0xFC)  # then 256 codes per lead
UNIT = re.compile(r" ?[A-Za-z']+|.", re.S)
QUOTES = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", "「": '"', "」": '"', "«": '"', "»": '"',
          "☆": "", "×": "x", "～": "", "。": ".", "？": "?", "！": "!", "é": "e", "É": "E", "ō": "o",
          " ": " ", "　": " "}
AFTER_NAME = 112  # px left on the first line when the game prints a name before it
WIDTH = 160  # px a bubble line (Japanese bubbles hold 10 full-width characters)


def code(i):
    if i < ONE_BYTE:
        return bytes([0xA0 + i])
    i -= ONE_BYTE
    return bytes([TWO_BYTE_LEADS[0] + i // 256, i % 256])


def units(seg):
    return UNIT.findall(seg)


def make_dict(texts, budget):
    """Pick dictionary entries (words with their leading space, and word pairs) that save the most bytes over texts,
    the commonest first; their blob (entry + end code) and u16 offset table stay within budget bytes."""
    cnt = {}
    for t in texts:
        for part in re.split(r"\{[0-9a-fA-F ]+\}", t):
            us = [u for u in units("".join(QUOTES.get(c, c) for c in part))]
            for k, u in enumerate(us):
                if len(u) > 2:
                    cnt[u] = cnt.get(u, 0) + 1
                if k + 1 < len(us) and len(u) > 1 and len(us[k + 1]) > 1:
                    cnt[u + us[k + 1]] = cnt.get(u + us[k + 1], 0) + 1
    ranked = sorted(cnt, key=lambda w: -cnt[w] * (len(w) - 2))
    out, used = [], 0
    for w in ranked:
        if cnt[w] < 3 or not all(0x20 <= ord(c) < 0x7F for c in w):
            continue
        cost = len(w) + 1 + 4 + 2  # entry, end code, table word, alignment
        if used + cost > budget or len(out) >= ONE_BYTE + 256 * len(TWO_BYTE_LEADS):
            break
        out.append(w)
        used += cost
    # the 64 one-byte codes go to the entries that save most at one byte
    out.sort(key=lambda w: -cnt[w] * (len(w) - 1))
    return out


def add_line(dictionary, text):
    """A whole line (bytes, control codes included) as a dictionary entry; returns its code."""
    line = b"".join(tokens(text))
    assert DICT_END not in line and GOTO not in line, text
    if line not in dictionary:
        if len(dictionary) >= ONE_BYTE + 256 * len(TWO_BYTE_LEADS):
            raise ValueError("the dictionary is full")
        dictionary.append(line)
    return code(dictionary.index(line))


def prefix(raw):
    """How many leading bytes of a dumped string are parameters of the command before it, not text. The dump starts a
    string at the first 09 / 0a, which can be a parameter (`16 03 0c 02 | 0a text`: face 0a; `16 2d | 09 11 0b text`)."""
    n = 0
    while n < len(raw) and raw[n] < 0x20:
        n += 1
    if not n or raw[0] not in (9, 10):
        return 0
    return n if n >= 3 and (raw[n - 2] == 2 or raw[n - 2:n] == b"\x11\x0b") else 1  # else an inline code starts the text


def strip_prefix(text, keep):
    """The English without those bytes, which the dump shows as "\\t{02 01}...", "\\n{11}{0b}..."."""
    if keep == 1 or text[:1] not in ("\t", "\n"):
        return text[1:] if text[:1] in ("\t", "\n") else text
    return re.sub(r"^([\t\n]|\{[0-9a-f ]+\})+", "", text)


def strip_bytes(text, raw):
    """The English without the longest leading run of codes/characters that spells the start of `raw` (bytes the build
    keeps in place, which hand lines may or may not repeat: "{01 22}{07}...", "{01}\"...")."""
    done, cut = b"", 0
    for m in re.finditer(r"\{[0-9a-fA-F ]+\}|.", text, re.S):
        t = m.group()
        b = bytes.fromhex(t[1:-1].replace(" ", "")) if len(t) > 1 else (t.encode("latin-1") if ord(t) < 0x80 else b"\xff")
        if not raw.startswith(done + b):
            break
        done, cut = done + b, m.end()
        if done == raw:
            break
    return text[cut:]


def tokens(text, dictionary=None):
    """English text -> list of atomic byte groups (a control code with its parameters is never split)."""
    out = []
    look = {w: code(i) for i, w in enumerate(dictionary or ()) if isinstance(w, str)}
    for part in re.split(r"(\{[0-9a-fA-F ]+\})", text):
        if part.startswith("{") and part.endswith("}"):
            out.append(bytes.fromhex(part[1:-1].replace(" ", "")))
            continue
        part = "".join(QUOTES.get(c, c) for c in part)
        if look:
            us, k, rest = units(part), 0, []
            while k < len(us):
                if k + 1 < len(us) and us[k] + us[k + 1] in look:
                    out.append(look[us[k] + us[k + 1]])
                    k += 2
                elif us[k] in look:
                    out.append(look[us[k]])
                    k += 1
                else:
                    out += tokens(us[k])
                    k += 1
            continue
        for ch in part:
            if ch == "\n":
                out.append(b"\x0a")
            elif ch == "\t":
                out.append(b"\x09")
            elif 0x20 <= ord(ch) < 0x7F:
                out.append(ch.encode("ascii"))
            else:
                out.append(b"?")
    return out


CLINGS = {"a", "an", "the", "to", "of", "my", "your", "Miss", "Mr."}  # reads badly at the end of a row


def no_lone_word(rows, fits):
    """Rows of words, wrapped: a last row of one word takes the word before it down (and an article before that), as long
    as it fits and the row above keeps two words. The number of rows stays the same. fits(row number, row) -> bool."""
    if len(rows) < 2 or len(rows[-1]) != 1:
        return rows
    up, last = rows[-2][:], rows[-1][:]
    while len(up) > 2 and (len(last) == 1 or up[-1] in CLINGS) and fits(len(rows) - 1, up[-1:] + last):
        last.insert(0, up.pop())
    return rows[:-2] + [up, last]


def wrap(text, width=None, first=None, pixels=False):
    """Rewrap an English line, keeping its page breaks (tabs): to WIDTH pixels of the proportional font, or, with `width`,
    to that many characters of a fixed-pitch one (inline codes count as 4)."""
    if width is None or pixels:
        width, measure = width or WIDTH, font.width
    else:
        def measure(s):
            return len(re.sub(r"\{[^}]*\}", "____", s))
    pages = []
    lead = text[:len(text) - len(text.lstrip(" "))]
    for page in text.replace("\n", " ").split("\t"):
        lines, cur = [], ""
        for word in re.findall(r"(?:\{[^}]*\}|\S)+", page):  # a {05 09} code is never split
            limit = first if first is not None and not lines and not pages else width
            if not lines and not pages:  # the first row also holds the leading space put back below
                limit -= measure(lead)
            if cur and measure(f"{cur} {word}") > limit:
                lines.append(cur)
                cur = word
            else:
                cur = f"{cur} {word}" if cur else word
        if cur:
            lines.append(cur)
        rows = no_lone_word([re.findall(r"(?:\{[^}]*\}|\S)+", row) for row in lines], lambda _, row: measure(" ".join(row)) <= width)
        pages.append("\n".join(" ".join(row) for row in rows))
    trail = text[len(text.rstrip(" ")):]
    return lead + "\t".join(pages) + trail


def goto(at, to):
    d = to - at
    assert -(1 << 23) <= d < (1 << 23)
    return bytes([GOTO]) + struct.pack("<i", d)[:3]


def pack(data, regions):
    """data: file bytes; regions: [(offset, jp byte length without NUL, [tokens])]. Returns new bytes.
    Raises MemoryError if the English does not fit the file's free string space."""
    data = bytearray(data)
    for o, n, _ in regions:
        assert data[o + n] == 0, hex(o)
    free = []  # [start, end) spans
    pending = []  # (goto position, remaining tokens, NUL position)
    for o, n, toks in regions:
        size = sum(map(len, toks))
        nul = o + n
        if size == n:
            data[o:nul] = b"".join(toks)
        elif size <= n - 4:
            data[o:o + size] = b"".join(toks)
            data[o + size:o + size + 4] = goto(o + size, nul)
            if nul - (o + size + 4) >= 5:
                free.append([o + size + 4, nul])
        else:
            head, used = [], 0
            while toks and used + len(toks[0]) <= n - 4:
                used += len(toks[0])
                head.append(toks.pop(0))
            data[o:o + used] = b"".join(head)
            pending.append((o + used, toks, nul))
            if nul - (o + used + 4) >= 5:
                free.append([o + used + 4, nul])
    for at, toks, nul in pending:
        while True:
            free.sort(key=lambda s: s[1] - s[0])
            size = sum(map(len, toks))
            span = next((s for s in free if s[1] - s[0] >= size + 4), None)
            if span is None:  # split across the biggest span
                if not free or free[-1][1] - free[-1][0] < 5:
                    raise MemoryError("English does not fit")
                span = free[-1]
            data[at:at + 4] = goto(at, span[0])
            p, room = span[0], span[1] - span[0] - 4
            if len(toks[0]) > room:
                raise MemoryError("English does not fit")
            while toks and len(toks[0]) <= room:
                data[p:p + len(toks[0])] = toks[0]
                p += len(toks[0])
                room -= len(toks.pop(0))
            span[0] = p + 4
            if span[1] - span[0] < 5:
                free.remove(span)
            at = p
            if not toks:
                data[at:at + 4] = goto(at, nul)
                break
    return bytes(data)


def pack_list(data, start, end, english, dictionary):
    """[start, end) holds NUL-terminated strings the game finds by counting NULs, so they stay in order, one after the
    other, and no byte of them may be 0 (no GOTO). english: {string start: text}, the rest keep their bytes."""
    look = [w if isinstance(w, str) and (i < ONE_BYTE or code(i)[1]) else b"" for i, w in enumerate(dictionary)]
    out, o = [], start
    while o < end:
        e = data.index(0, o)
        en = english.get(o)
        out.append([bytes(data[o:e]) if en is None else b"".join(tokens(en, look)), en])
        o = e + 1
    assert o == end
    while sum(len(b) + 1 for b, _ in out) > end - start:
        worst = max((r for r in out if r[1]), key=lambda r: len(r[0]))
        if len(dictionary) >= ONE_BYTE and code(len(dictionary))[1] == 0:
            dictionary.append(b" ")
        worst[0] = add_line(dictionary, worst[1])
        worst[1] = None
        assert 0 not in worst[0]
    data[start:end] = b"".join(b + b"\0" for b, _ in out).ljust(end - start, b"\0")
