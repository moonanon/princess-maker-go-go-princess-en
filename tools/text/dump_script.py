# Dump every NUL-terminated Shift-JIS string of the disc's files. build.py calls dump_files(); by hand:
#   python3 -I tools/rom/disc.py extract build/disc   (first)
#   python3 -I tools/text/dump_script.py [build/disc] > reference/text/script-jp.json
# Output: {"file": [[offset, byte_length, "text"], ...]}; "\n" = 0x0A line break, "\t" = 0x09 page wait.
# A string is: bytes from the set {SJIS pair, 0A, 09, inline code}, ended by 00, mostly kana / common kanji (JIS level 1, lead
# 0x88-0x98) so that graphics data does not pass. Containers whose strings are not NUL-terminated are not covered.
import json, os, re, sys

SKIP = ('.STR', '.NLF', '.NLL', 'SYSTEM.CNF', 'EVENT.DAT', 'SEASON.DAT', 'ENDING.DAT')  # the .DAT files hold no plain text
# Files whose kanji-only strings are tables or fonts, not text (the kana-less rule in dump() does not apply).
KANA_ONLY = ('PSX.EXE', 'SAVE.BIN', 'C/B0003.BIN')
# Inline codes (a name, a number, a stat name, a button icon) sit inside the text: 02/03/05/18/19 take one parameter
# byte, the others (01, 04, 06-08, 0B-1F; 1A = a heart) none. They are kept in the dump as {05 08}.
PARAM = b'\x02\x03\x05\x18\x19'
code = rb'(?:[\x02\x03\x05\x18\x19][\x01-\x7f]|[\x01\x04\x06-\x08\x0b-\x17\x1a-\x1f])'
sj = rb'[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]'
head = rb'(?:' + sj + rb'|[\x0a\x09])'
# A menu list opens with 1D plus a parameter byte (0x81-0x9F, e.g. 86) that looks like a lead byte; the text starts after it.
rx = re.compile(rb'(?:(?<![\x81-\x9f\xe0-\xef])|(?<=\x1d[\x81-\x9f\xe0-\xef]))(' + head + rb'(?:' + head + rb'|' + code + rb')+)\x00')
kana = re.compile('[ぁ-ヿ]')

# Strings the pattern misses: a stray ASCII or half-width character, or a speaker code, in the middle of the text; and
# monster names without kana (the name plate in battle).
EXTRA = {'C/CB56.BIN': [157350], 'H/E0050.BIN': [81592], 'J/E0107.BIN': [152089], 'J/Q0013.BIN': [426646],
         'K/Q0028.BIN': [652512], 'K/Q0030.BIN': [512724], 'K/Q0038.BIN': [469767],
         'E/CB25.BIN': [157238], 'E/CB33.BIN': [157592], 'E/CB43.BIN': [157526], 'E/CB45.BIN': [157515], 'E/CB47.BIN': [157154]}


def decode(b):
    """Bytes -> (text with {xx} tags for the codes, the text alone, share of common chars). None if not text."""
    out, plain, i, n, ok = [], [], 0, 0, 0
    while i < len(b):
        c = b[i]
        if c in (0x0a, 0x09):
            out.append(chr(c)); i += 1
        elif c < 0x20:
            k = 2 if c in PARAM else 1
            out.append('{' + b[i:i + k].hex(' ') + '}'); i += k
        else:
            try:
                ch = b[i:i + 2].decode('cp932')
            except UnicodeDecodeError:
                return None
            out.append(ch); plain.append(ch); n += 1
            ok += c <= 0x87 or 0x88 <= c <= 0x98
            i += 2
    return ''.join(out), ''.join(plain), (ok / n if n else 0)


def dump(d):
    out = []
    for m in rx.finditer(d):
        b = m.group(1)
        r = decode(b)
        if not r:
            continue
        t, txt, share = r
        rare = len(txt) >= 10 and share >= 0.8 and len(kana.findall(txt)) >= len(txt) * 0.4  # a level 2 kanji in real text
        if not kana.search(txt) and share == 1 and '{' not in t and len(set(txt)) >= 3 and re.search('[…。、？！（]', txt):
            pass  # kanji-only text with punctuation (a lesson menu, 魔界…。) has no kana but is not graphics junk
        elif len(txt) < 2 or not kana.search(txt) or share < 0.97 and not rare or len(txt) <= t.count('{'):
            continue  # junk from graphics has about as many codes as characters
        out.append([m.start(1), len(b), t])
    return out


def dump_files(files):
    """files: (path, read) pairs, read() -> bytes. {path: [[offset, byte_length, text], ...]} for those with text."""
    res = {}
    for path, read in files:
        if path.endswith(SKIP):
            continue
        data = read()
        r = dump(data)
        if path in KANA_ONLY:
            r = [x for x in r if kana.search(x[2])]
        for off in EXTRA.get(path, ()):
            b = data[off:data.index(0, off)]
            r = [x for x in r if not off <= x[0] < off + len(b)] + [[off, len(b), b.decode('cp932', 'replace')]]
        r.sort()
        if r and max(len(re.sub(r'\{[0-9a-f ]+\}', '', x[2])) for x in r) >= 6:  # only short runs: graphics, not text
            res[path] = r
    return res


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else 'build/disc'
    paths = [os.path.join(dp, f) for dp, _, fs in sorted(os.walk(root)) for f in sorted(fs)]
    res = dump_files((os.path.relpath(p, root), lambda p=p: open(p, 'rb').read()) for p in paths)
    json.dump(res, sys.stdout, ensure_ascii=False, indent=0)
    print(f'{len(res)} files, {sum(len(v) for v in res.values())} strings', file=sys.stderr)


if __name__ == '__main__':
    main()
