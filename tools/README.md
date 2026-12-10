# tools/

Scripts run by hand with `python3 -I` from the repository root. They read the base disc image from `roms/` (not
included). Each file's first comment says what it does and how to run it.

## rom/

- `disc.py`: the ISO 9660 filesystem of a raw PlayStation track (`list`, `extract OUTDIR`).
- `sector.py`: EDC/ECC for rewritten Mode 2 sectors.

## exe/

- `disasm.py`: a MIPS disassembler for the executables, by RAM address.

(`emu/` is private and gitignored; see its README.)

## Building

    python3 tools/rom/build.py        # -> build/go-go-princess-en.bin/.cue

It needs only the disc in `roms/` and what is in the repository (setup in the top README). The Japanese strings are
read from the disc on every build and the English pictures are drawn over the disc's own into `build/gfx/`. With
`xdelta3` installed it also writes `dist/go-go-princess-en.xdelta` for local testing; patches are not released.

## What the build reads

- `src/text/draft-en.json`: machine drafts, `{"FILE@offset": English}`. Any hand-written file below wins over it.
- `src/text/script-en.json`, `main-*.json`, `psx-en.json`, `psx-overrides.json`, `end-en.json`, `save-en.json`: hand
  English, keyed by offset.
- `src/gfx/*.json`: where the pictures are and what to write on them.
- `src/psx-free-ram.json`: RAM that PSX.EXE leaves unused (`rom/freeram.py`).
- `src/font/`: the fonts and their licences.

## text/

- `dump_script.py`: the disc's Japanese strings (`build.py` calls it).
- `export_drafts.py`: merge a drafting run into `src/text/draft-en.json`, English only.

## gfx/

- `tim.py`: read TIMs, put an edited PNG back onto a TIM's own palette.
- `tim_scan.py`, `tim_match.py`, `tim_png.py`: find which TIMs a screen is drawn from (compare with a VRAM dump) and view them.
- `buttons.py`: the English menu buttons.
