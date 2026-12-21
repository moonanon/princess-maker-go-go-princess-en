# Count Shift-JIS runs (>= MIN full-width chars, with some kana) in each extracted disc file.
#   python3 -I tools/text/sjis_scan.py build/disc [MIN]
import os, re, sys
root = sys.argv[1]; MIN = int(sys.argv[2]) if len(sys.argv) > 2 else 6
# lead 81-9F/E0-EF, trail 40-7E/80-FC; kana = 82 9F-F1 (hiragana), 83 40-96 (katakana)
pair = rb'(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc])'
rx = re.compile(rb'(?:' + pair + rb'){%d,}' % MIN)
for dp, _, fs in sorted(os.walk(root)):
    for f in sorted(fs):
        p = os.path.join(dp, f)
        if f.endswith(('.STR', '.NLF')): continue
        d = open(p, 'rb').read(); n = 0; kana = 0; first = None
        for m in rx.finditer(d):
            try: t = m.group().decode('cp932')
            except UnicodeDecodeError: continue
            if re.search('[ぁ-ヿ]', t):
                n += 1; kana += len(t); first = first if first is not None else (m.start(), t[:20])
        if n: print(f'{n:6} runs {kana:8} chars  {p}  first {first}')
