# Merge a private machine-draft run into src/text/draft-en.json, the English the build reads.
#   python3 -I tools/text/export_drafts.py DRAFTS.json
# DRAFTS.json is {"lines": {"FILE@offset": {"text": English, "source": Japanese}}}, one entry for each text's first
# occurrence. Every other copy of the same text gets the same draft, and only English is written out: the Japanese stays
# private. Lines already in draft-en.json are kept unless the run has a new one for them.
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "rom"))
import dump_script  # noqa: E402
from disc import Disc  # noqa: E402

BASE = "roms/Princess Maker - Go! Go! Princess (Japan).bin"
OUT = "src/text/draft-en.json"


def norm(t):  # as the drafting run saw it: breaks and full-width spaces collapsed
    return re.sub(r"\s+", " ", t).strip()


# the house spelling (glossary.tsv: 妖精 = faery), whatever the drafting model wrote
SPELLING = [(r"\b([Ff])air(y|ies)\b", r"\1aer\2"), (r"\b([Ff])aerie\b", r"\1aery")]


def spell(t):
    for a, b in SPELLING:
        t = re.sub(a, b, t)
    return t


def main(source):
    disc = Disc(BASE)
    jp = dump_script.dump_files((p.lstrip("/").split(";")[0], lambda l=l, s=s: disc.read(l, s)) for p, l, s in disc.walk())
    with open(source) as f:
        drafts = json.load(f)["lines"]
    by_source = {norm(v["source"]): v["text"] for v in drafts.values()}
    out = {}
    if os.path.exists(OUT):
        with open(OUT) as f:
            out = json.load(f)
    # MAIN.EXE takes only drafts made for the offset itself
    out.update({k: v["text"] for k, v in drafts.items() if k.startswith("MAIN.EXE@")})
    for path, rows in jp.items():
        if path == "END.EXE" or path.endswith(".BIN"):
            for off, _, text in rows:
                d = drafts.get(f"{path}@{off}")
                en = d["text"] if d else by_source.get(norm(text))
                if en:
                    # the page wait that ends a line is not in the draft's source
                    out[f"{path}@{off}"] = en + "\t" if text.endswith("\t") and not en.endswith("\t") else en
    out = {k: spell(v) for k, v in out.items()}
    with open(OUT, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
        f.write("\n")
    print(f"{OUT}: {len(out)} lines")


if __name__ == "__main__":
    main(sys.argv[1])
