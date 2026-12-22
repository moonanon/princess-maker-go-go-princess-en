#!/usr/bin/env python3
"""The build's gates. Every step reports what is wrong to one Report; tools/rom/build.py stops at the end with the whole list.

  fail(gate, key, why)   stops the build unless src/text/known-problems.json allows it ("allowed": {"gate key": reason})
  count(what, n)         something not checked yet: stops the build only when n is above the recorded number ("counts")
  note(key, why)         worth a look, never stops: build/line-notes.txt

An allowed problem that no longer happens is reported, so the list shrinks. `build.py --accept REASON` writes the current
failures and counts into the file: for a baseline, never to get past a new fault.

Gates on the English (line): empty, source (kana or kanji left in), glyph (a letter the font cannot draw: the encoder
would print "?"), markers (inline codes {xx} must match the Japanese), style (house rules). build.py adds fit (English
that does not reach the game), wrap (a row wider than its window) and bytes (Ledger: two steps changing one byte)."""
import collections
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KNOWN = REPO / 'src' / 'text' / 'known-problems.json'
JP = re.compile(r'[ぁ-ゖァ-ヺ一-鿿々ｦ-ﾟ]')
TAG = re.compile(r'\{[0-9a-fA-F ]+\}')
sys.path.insert(0, str(REPO / 'tools' / 'rom'))
from scriptpatch import QUOTES  # noqa: E402


def words(jp: str | None) -> bool:
    """True if a Japanese line has something to translate (kana or kanji), not only dots, marks or codes ("……")."""
    return bool(jp and JP.search(TAG.sub('', jp)))


def drawn() -> set[str]:
    """Letters the English font draws, the space, line and page breaks, and what QUOTES turns into one of those."""
    font = json.loads((REPO / 'src' / 'font' / 'abaddon.json').read_text())
    out = {c for c in font if len(c) == 1} | {' ', '\n', '\t'}
    return out | {k for k, v in QUOTES.items() if all(c in out for c in v)}


class Report:
    def __init__(self):
        self.found, self.counts, self.notes = {}, {}, []
        self.known = json.loads(KNOWN.read_text()) if KNOWN.exists() else {'allowed': {}, 'counts': {}}
        self.letters = drawn()

    def fail(self, gate, key, why):
        self.found.setdefault(f'{gate} {key}', why)

    def count(self, what, n):
        self.counts[what] = n

    def note(self, key, why):
        self.notes.append(f'{key}\t{why}')

    def accept(self, reason):
        old = self.known['allowed']
        self.known = {**self.known, 'allowed': {k: old[k] if old.get(k, '').endswith(f': {why}') else f'{reason}: {why}' for k, why in sorted(self.found.items())},
                      'counts': self.counts}  # other keys ("reasons" for the counts) are kept
        KNOWN.write_text(json.dumps(self.known, ensure_ascii=False, indent=1) + '\n')

    def finish(self) -> bool:
        """Print the result; True if the build may go on."""
        allowed, was = self.known['allowed'], self.known['counts']
        new = {k: why for k, why in self.found.items() if not allowed.get(k, '').endswith(f': {why}')}
        build = REPO / 'build'
        build.mkdir(exist_ok=True)
        (build / 'line-notes.txt').write_text('\n'.join(self.notes) + '\n')
        (build / 'problems.txt').write_text(''.join(f'{k}: {why}\n' for k, why in self.found.items()))
        per = collections.Counter(k.split()[0] for k in self.found)
        print(f'checks: {len(self.found)} problems ({", ".join(f"{g} {n}" for g, n in per.most_common()) or "none"}), '
              f'{len(self.found) - len(new)} of them listed; {len(self.notes)} notes in build/line-notes.txt')
        for what, n in self.counts.items():
            print(f'  {what}: {n}' + (f' (was {was[what]}: lower it with --accept)' if n < was.get(what, n) else ''))
        gone = [k for k in allowed if k not in self.found]
        if gone:
            print(f'  {len(gone)} listed problems are fixed, take them out of {KNOWN.name}: '
                  + ', '.join(gone[:8]) + (' ...' if len(gone) > 8 else ''))
        over = [f'{what}: {n}, was {was.get(what, 0)}' for what, n in self.counts.items() if n > was.get(what, 0)]
        if not new and not over:
            return True
        print(f'{len(new) + len(over)} NEW PROBLEMS (full list: build/problems.txt)')
        for line in over + [f'{k}: {why}' for k, why in list(new.items())[:40]]:
            print('  ' + line)
        return False


class Ledger:
    """Which step of the build changed which bytes of one file. Two steps changing the same byte is a failure."""

    def __init__(self, name, data):
        self.name, self.last, self.owner, self.runs = name, bytes(data), {}, []

    def step(self, step, data, report):
        now, old = bytes(data), self.last.ljust(len(data), b'\0')
        at, size = 0, 4096
        while at < len(now):
            if now[at:at + size] != old[at:at + size]:
                for i in range(at, min(at + size, len(now))):
                    if now[i] == old[i]:
                        continue
                    if now[i] == 0:  # cleared: free space a later step may take (MAIN.EXE's kanji font)
                        self.owner.pop(i, None)
                        continue
                    if i in self.owner and self.owner[i] != step:
                        report.fail('bytes', f'{self.name}:{i:#x}', f'{step} changes a byte {self.owner[i]} already changed')
                    self.owner[i] = step
                    if self.runs and self.runs[-1][0] == step and i - self.runs[-1][2] <= 8:
                        self.runs[-1][2] = i
                    else:
                        self.runs.append([step, i, i])
            at += size
        self.last = now


def style(jp: str, en: str) -> list[str]:
    """House rules a program can judge."""
    text, bad = TAG.sub('', en).replace('…', '...'), []
    silence = not text.strip('.?! \n\t')
    if re.search(r'\.{4,}', text) and not (silence and len(text.strip('?! \n\t')) <= 6):
        bad.append('more than three dots')
    if '...!' in text:
        bad.append('"...!"')
    if re.search(r'(^|[.!?]\s)\.\.\.[^.?]*!', text):
        bad.append('"..." opening a sentence that ends in "!"')
    if re.search(r'[~*]', text) and not re.search(r'[~*〜～＊※]', jp):
        bad.append('tilde or asterisk')
    return bad


PARAM = {0x02, 0x03, 0x05, 0x18, 0x19}  # codes that take one parameter byte (tools/text/dump_script.py)
PRINTS = {0x03, 0x04, 0x05, 0x18, 0x19}  # codes that print a value: a name, a stat, a number


def printing(text: str) -> collections.Counter:
    """The value-printing codes of a line, after its leading codes (bubble, face, speaker: the build keeps those).
    Parsed from the bytes, since the dump and the English group a code's bytes differently ({04}{08} = {04 08})."""
    out, lead = collections.Counter(), True
    for part in re.split(r'(\{[0-9a-fA-F ]+\})', text):
        if not TAG.fullmatch(part):
            lead = lead and not part.strip()
            continue
        raw, i = bytes.fromhex(part[1:-1].replace(' ', '')), 0
        while i < len(raw):
            c = raw[i]
            k = 2 if c in PARAM else 1
            if c in PRINTS and not lead:
                out[raw[i:i + k].hex(' ')] += 1
            i += k
    return out


def line(report: Report, key: str, jp: str | None, en: str | None) -> None:
    """Gates on one line of English against its Japanese (dump notation, {xx} codes)."""
    if en is None:
        return
    text = TAG.sub('', en)
    if not text.strip() and not TAG.search(en):
        if jp and JP.search(jp):
            report.fail('empty', key, 'no English')
        return
    if JP.search(text):
        report.fail('source', key, 'Japanese in the English')
    if odd := sorted({c for c in text if c not in report.letters and not JP.search(c)}):
        report.fail('glyph', key, f'the font has no {" ".join(map(repr, odd))}: printed as "?"')
    if jp is not None:
        a, b = printing(jp), printing(en)
        if a != b:
            report.fail('markers', key, f'codes {dict(a - b)} missing, {dict(b - a)} added')
    if faults := style(jp or '', en):
        report.fail('style', key, '; '.join(faults))
