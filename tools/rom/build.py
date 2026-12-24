# Build the English disc: the Japanese disc in roms/ + src/ -> build/ bin/cue (and dist/ xdelta if xdelta3 is there).
#   python3 tools/rom/build.py
# Files are rewritten over their own sectors (same size), each touched sector gets new EDC/ECC, so the image keeps
# the original's size and layout. Needs Pillow and numpy (requirements.txt).
import hashlib
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gfx"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "text"))

from disc import DATA, DATA_OFF, RAW, Disc  # noqa: E402
from sector import fix_sector  # noqa: E402
import tim  # noqa: E402
import discwrite  # noqa: E402
import mainpatch  # noqa: E402
import padpatch  # noqa: E402
import scriptpatch  # noqa: E402
import psxpatch  # noqa: E402
import endpatch  # noqa: E402
import savepatch  # noqa: E402
import credits  # noqa: E402
import boardgfx  # noqa: E402
import dump_script  # noqa: E402
import checks  # noqa: E402

BASE = "roms/Princess Maker - Go! Go! Princess (Japan).bin"
BASE_MD5 = "50a09058a3e4c455b360621a24e41e7d"
OUT = "build/go-go-princess-en"
DIST = "dist/go-go-princess-en.xdelta"
GFX = "src/gfx"
GFX_OUT = "build/gfx"  # the English pictures, drawn from the disc on every build
DRAW = ("buttons.py", "title.py", "labels.py")
SCRIPT_EN = "src/text/script-en.json"
PSX_EN = "src/text/psx-en.json"  # {file offset: text}, hand-written, wrapped here
PSX_OVERRIDES = "src/text/psx-overrides.json"  # {file offset: text}, hand-written, written as is
PSX_WIDTH = 192  # px a line in PSX.EXE's bubbles (Japanese: 12 full-width characters)
PSX_FREE = "src/psx-free-ram.json"  # RAM PSX.EXE leaves zero, see tools/rom/freeram.py
DICT_BUDGET = 42000  # bytes of MAIN.EXE's old kanji font for the script dictionary
# script files whose bytecode runs from header word 0 to the end of the file and is read through MAIN.EXE's converter
# (every dumped .BIN with a valid word 0; SAVE.BIN has no such header). Battle files (CB*.BIN) keep their script in
# [word 1, word 0] plus the enemy's name just after word 0; what the dump found beyond is picture data.
CB_TAIL = 0x400
# (start, end) of string lists read by index: the item screen's prompts and the item descriptions (windows 18 cells wide)
LISTS = {"A/ITEM.BIN": [(416474, 416920), (416920, 425429)]}
LIST_WIDTH = 288
SCRIPT_FILES = None  # filled in main() from the dump
NOT_MAIN_SCRIPTS = {"SAVE.BIN"}  # no script header


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_file(f, lba, data):
    for k in range((len(data) + DATA - 1) // DATA):
        f.seek((lba + k) * RAW)
        sector = bytearray(f.read(RAW))
        chunk = data[k * DATA:(k + 1) * DATA]
        sector[DATA_OFF:DATA_OFF + len(chunk)] = chunk
        fix_sector(sector)
        f.seek((lba + k) * RAW)
        f.write(sector)


def movie(f):
    """The opening in English, if tools/movie/make.py has made it: its changed sectors, at their own places."""
    made = "build/movie/PG_MOVIE.sectors"
    if not os.path.exists(made):
        print("the opening movie stays Japanese (tools/movie/make.py makes the English one)")
        return
    data = open(made, "rb").read()
    for at in range(0, len(data), 4 + RAW):
        lba = int.from_bytes(data[at : at + 4], "little")
        f.seek(lba * RAW)
        old = f.read(24)
        assert old == data[at + 4 : at + 28], f"sector {lba} of the movie is not where it was"
        f.seek(lba * RAW)
        f.write(data[at + 4 : at + 4 + RAW])
    print(f"the opening movie in English: {len(data) // (4 + RAW)} sectors")


def main():
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if not os.path.exists(BASE):
        sys.exit(f"put your copy of the Japanese disc image at {BASE}")
    if md5(BASE) != BASE_MD5:
        sys.exit(f"{BASE}: md5 is not the Japanese disc ({BASE_MD5})")
    disc = Disc(BASE)
    files = {p.lstrip("/").split(";")[0]: (l, s) for p, l, s in disc.walk()}
    changed = {}  # path -> bytearray
    gates = checks.Report()
    ledgers = {}  # path -> checks.Ledger: which step changed which bytes

    def get(path):
        if path not in changed:
            changed[path] = bytearray(disc.read(*files[path]))
            ledgers[path] = checks.Ledger(path, changed[path])
        return changed[path]

    def done(step):
        for path, ledger in ledgers.items():
            ledger.step(step, changed[path], gates)

    def rows_fit(key, en, width, first=None):
        for k, page in enumerate(en.split("\t")):
            for i, row in enumerate(page.split("\n")):
                limit = first if first is not None and k == 0 and i == 0 else width
                if scriptpatch.font.width(row) > limit:
                    gates.fail("wrap", key, f"row {row!r} is {scriptpatch.font.width(row)} px, the window has {limit}")

    for script in DRAW:
        subprocess.run([sys.executable, os.path.join("tools", "gfx", script)], check=True)  # no -I: numpy may be a user package
    images, errors = 0, []
    manifest = os.path.join(GFX, "images.json")
    for img in json.load(open(manifest))["images"] if os.path.exists(manifest) else []:
        for path in img["files"]:
            try:
                tim.import_png(get(path), img["offset"], os.path.join(GFX_OUT, img["png"]))
                images += 1
            except ValueError as err:
                errors.append(f"{path}: {err}")
    done("pictures")

    grown = {}
    # the Japanese strings, read from the disc on every build
    jp = dump_script.dump_files((p, lambda l=l, s=s: disc.read(l, s)) for p, (l, s) in files.items())
    jp_text = {f"{p}@{o}": s for p, rows in jp.items() for o, _, s in rows}
    english = {int(k): v for k, v in json.load(open("src/text/main-overrides.json")).items()}  # MAIN.EXE strings
    script_en = json.load(open(SCRIPT_EN))  # {"FILE@offset": text}
    global SCRIPT_FILES
    SCRIPT_FILES = sorted(p for p in jp if p.endswith(".BIN") and p not in NOT_MAIN_SCRIPTS
                          and int.from_bytes(get(p)[0:4], "little") < len(get(p)))
    script = {}  # path -> [(offset, jp length, wrapped English, hand-written)]
    no_english = 0
    for path in SCRIPT_FILES:
        data = get(path)
        start, end = int.from_bytes(data[0:4], "little"), len(data)
        if "/CB" in path:
            start, end = int.from_bytes(data[4:8], "little"), start + CB_TAIL
        script[path] = []
        for off, n, _ in jp[path]:
            key = f"{path}@{off}"
            hand = en = script_en.get(key)
            if not start <= off < end or any(a <= off < b for a, b in LISTS.get(path, ())):
                continue
            if en is None:
                if checks.words(jp_text.get(key)):
                    no_english += 1
                else:
                    gates.note(key, f"no English, nothing to translate: {jp_text.get(key)!r}")
                continue
            checks.line(gates, key, jp_text.get(key), en)
            # the dump read a string's first characters as the parameters of a preceding 1D xx code (J/Q000C.BIN):
            # the text really starts right after `1d xx`, normally `00 1d xx`
            # (a file's opening narration has no 00 there, only the 88/89 parameter)
            real = data.rfind(b"\x1d", off - 7, off)
            if real >= 0 and real + 2 < off and (data[real - 1] == 0 or data[real + 1] in (0x88, 0x89)):
                pre = data[real + 2:off]
                if max(pre) < 0x80:  # speaker, portrait and name codes (`1d 02 01 22 07`): they stay as they are
                    en = scriptpatch.strip_bytes(en, pre)
                else:
                    n += off - (real + 2)
                    off = real + 2
            # control bytes before the first letter that belong to the bytecode (a bubble position or face that happens
            # to be 09 / 0a ...) stay as they are
            keep = scriptpatch.prefix(data[off:off + n])
            if keep:
                off, n, en = off + keep, n - keep, scriptpatch.strip_prefix(en, keep)
            # hand lines with their own line breaks (narration boxes wider than a bubble) are kept as written
            if not (hand and "\n" in en):
                after = hand and en[0] in " ,!?':"  # follows a name the game prints
                en = scriptpatch.wrap(en, scriptpatch.WIDTH, scriptpatch.AFTER_NAME if after else None, pixels=True)
                rows_fit(key, en, scriptpatch.WIDTH, scriptpatch.AFTER_NAME if after else None)
            script[path].append((off, n, en, bool(hand)))
    gates.count("script lines left in Japanese", no_english)
    dictionary = scriptpatch.make_dict([r[2] for rs in script.values() for r in rs], DICT_BUDGET)
    for path, spans in LISTS.items():
        texts = {int(k.split("@")[1]): v for k, v in script_en.items() if k.startswith(path + "@")}
        for off, en in texts.items():
            checks.line(gates, f"{path}@{off}", jp_text.get(f"{path}@{off}"), en)
        for a, b in spans:
            scriptpatch.pack_list(get(path), a, b, texts, dictionary)
    done("lists")
    # a file whose English outgrows its string space: its longest overflows move into the dictionary whole (2 bytes left)
    nlines, whole = 0, 0
    for path in SCRIPT_FILES:
        regions = [[o, n, scriptpatch.tokens(en, dictionary), en] for o, n, en, _ in script[path]]
        while True:
            try:
                changed[path] = bytearray(scriptpatch.pack(get(path), [(o, n, list(t)) for o, n, t, _ in regions]))
                break
            except MemoryError:
                worst = max(regions, key=lambda r: sum(map(len, r[2])) - r[1])
                if len(worst[2]) == 1:
                    errors.append(f"{path}: the English does not fit")
                    break
                worst[2] = [scriptpatch.add_line(dictionary, worst[3])]
                whole += 1
        nlines += len(regions)
    done("script")
    print(f"script: {nlines} English lines in {len(SCRIPT_FILES)} files, {whole} kept whole in the dictionary")
    main = get("MAIN.EXE")
    for off, text in json.load(open("src/text/main-inplace.json")).items():
        # strings code reads directly (format strings): English over the Japanese bytes
        off, data = int(off), text.encode("latin-1") if isinstance(text, str) else mainpatch.pad(*text[:2]) + text[2].encode("ascii")
        cap = main.index(0, off) - off
        if data.endswith(b"\x04\x08"):
            cap = len(data)  # the code's parameters run into the terminator
        if len(data) > cap:
            errors.append(f"MAIN.EXE@{off}: {len(data)} bytes, the record holds {cap}")
            continue
        main[off:off + cap] = data + bytes(cap - len(data))
    done("in-place strings")
    for off, en in english.items():
        checks.line(gates, f"MAIN.EXE@{off}", jp_text.get(f"MAIN.EXE@{off}"), en)
    new_main, used, free = mainpatch.build(get("MAIN.EXE"), jp["MAIN.EXE"], english, dictionary,
                                           json.load(open("src/text/main-labels.json")))
    assert len(new_main) == files["MAIN.EXE"][1]
    changed["MAIN.EXE"] = bytearray(new_main)
    done("MAIN.EXE strings")
    print(f"MAIN.EXE: {used} English strings, {free.left()} bytes of the kanji font's space left")

    print(f"dictionary: {len(dictionary)} entries")

    # SAVE.BIN: its line renderer goes into MAIN.EXE's free space
    save_en = {int(k): v for k, v in json.load(open("src/text/save-en.json")).items() if not k.startswith("_")}
    new_main, new_save, save_errors = savepatch.build(changed["MAIN.EXE"], get("SAVE.BIN"), save_en, free)
    changed["MAIN.EXE"], changed["SAVE.BIN"] = bytearray(new_main), bytearray(new_save)
    done("save screen")
    for off, en in save_en.items():
        checks.line(gates, f"SAVE.BIN@{off}", jp_text.get(f"SAVE.BIN@{off}"), en)
    errors += save_errors
    print(f"SAVE.BIN: {len(save_en) - len(save_errors)} English strings")

    # END.EXE: the endings (src/text/end-en.json, the pieces between name codes)
    end_exe = bytes(get("END.EXE"))
    end_en = {int(k): v for k, v in json.load(open("src/text/end-en.json")).items()}
    new_end, n_end, end_free, end_errors = endpatch.build(end_exe, end_en)
    assert len(new_end) == len(end_exe)
    changed["END.EXE"] = bytearray(new_end)
    done("endings")
    for off, en in end_en.items():
        checks.line(gates, f"END.EXE@{off}", jp_text.get(f"END.EXE@{off}"), en)
    errors += end_errors
    print(f"END.EXE: {n_end} English strings, {end_free} bytes free, {len(end_errors)} problems")

    # the staff credits: after END.EXE's strings, which are built from the original bytes
    print(f"credits: {credits.apply(get('MM/STFR2.DAT'), changed['END.EXE'])} rows in English")
    done("credits")

    print(f"board pictures: {boardgfx.apply(get)} TIMs in English")
    done("board pictures")

    # PSX.EXE: its English, wrapped here
    psx_tr = {int(k): v for k, v in json.load(open(PSX_EN)).items() if not k.startswith("_")}
    psx_hand = {int(k): v for k, v in json.load(open(PSX_OVERRIDES)).items() if not k.startswith("_")}
    for off, _, _ in jp["PSX.EXE"]:
        en = psx_tr.get(off)
        # a hand line keyed at a record's true start (before leading 02/03 indent codes) covers this offset
        inside = any(k < off <= k + 3 and all(c in (2, 3) for c in get("PSX.EXE")[k:off]) for k in psx_hand)
        if en is not None and off not in psx_hand and not inside:
            # a tail after a printed name or label ("'s Master, ...") leaves room on its first line for that name
            first = PSX_WIDTH - 64 if en[:1] in "',.?!: " else None
            psx_hand[off] = scriptpatch.wrap(en, PSX_WIDTH, first, pixels=True).replace("\n", "{01}")
    new_psx, n_psx, too_long = psxpatch.build(get("PSX.EXE"), jp["PSX.EXE"], {},
                                              json.load(open(PSX_FREE))["free"], psx_hand)
    for off, n, cap in too_long:
        errors.append(f"PSX.EXE@{off}: {n} bytes, the record holds {cap}: left Japanese")
    changed["PSX.EXE"] = bytearray(new_psx)
    done("PSX.EXE strings")
    padpatch.apply(changed["MAIN.EXE"], free, changed["PSX.EXE"], changed["END.EXE"])
    done("pad buttons")
    print(f"button icons: {padpatch.icons(get)} pictures with Circle and Cross swapped")
    done("button icons")
    for off, en in psx_tr.items():
        checks.line(gates, f"PSX.EXE@{off}", jp_text.get(f"PSX.EXE@{off}"), en)
    gates.count("PSX.EXE strings left in Japanese", sum(1 for o, _, s in jp["PSX.EXE"] if o not in psx_hand and checks.words(s)
                                                    and not any(k < o <= k + 3 for k in psx_hand)))
    lists = mainpatch.list_extents(bytes(disc.read(*files["MAIN.EXE"])), json.load(open("src/text/main-labels.json")))
    in_place = {int(k) for k in json.load(open("src/text/main-inplace.json"))}
    gates.count("MAIN.EXE strings left in Japanese", sum(1 for o, _, s in jp["MAIN.EXE"] if checks.words(s)
                                                         and o not in english and o not in in_place
                                                         and not any(a <= o < e for a, e in lists.values())))
    for e in errors:
        gates.fail("fit", e.split(":")[0], e)
    os.makedirs("build", exist_ok=True)
    with open("build/bytes.txt", "w") as f:  # which step changed which bytes of each file
        for path, ledger in sorted(ledgers.items()):
            f.writelines(f"{path} {a:#08x}-{b:#08x} {b - a + 1:7d} {step}\n" for step, a, b in ledger.runs)
    if "--accept" in sys.argv:
        gates.accept(sys.argv[sys.argv.index("--accept") + 1])
    if not gates.finish():
        sys.exit("build stopped: fix the new problems, or list them with a reason in src/text/known-problems.json")
    print(f"PSX.EXE: {n_psx} English strings, {len(too_long)} too long for their record (left Japanese)")
    os.makedirs("build", exist_ok=True)
    out_bin = OUT + ".bin"
    shutil.copyfile(BASE, out_bin)
    with open(out_bin, "r+b") as f:
        for path, data in changed.items():
            write_file(f, files[path][0], data)
        recs = discwrite.records(disc)
        for path, data in grown.items():
            discwrite.grow(f, recs["/" + path], data)
        movie(f)
    with open(OUT + ".cue", "w") as f:
        f.write(f'FILE "{os.path.basename(out_bin)}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n')

    for e in errors:
        print("BAD:", e)
    print(f"{out_bin}\n{OUT}.cue\n{images} images in {len(changed)} files, {len(errors)} errors")
    print(f"md5 {md5(out_bin)}")
    if shutil.which("xdelta3"):  # a local patch for testing; this is not the released patch
        os.makedirs("dist", exist_ok=True)
        subprocess.run(["xdelta3", "-f", "-e", "-9", "-s", BASE, out_bin, DIST], check=True)

if __name__ == "__main__":
    main()
