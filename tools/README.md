# tools/

Scripts run by hand with `python3 -I` from the repository root. They read the base disc image from `roms/` (not
included). Each file's first comment says what it does and how to run it.

## movie/

The opening in English: subtitles for the song, and the title logo drawn again.

    .venv/bin/python tools/movie/make.py   # -> build/movie/PG_MOVIE.sectors, which rom/build.py puts on the disc

- `captions.py`: the lines and their times.
- `card.py`: the logo: how it fades and moves, and the picture behind it.
- `make.py`: draws them and encodes the changed frames, each into the sectors it had. `--preview OUT.png` shows them.
- `mdec.py`, `pixels.py`: the PlayStation's movie format, read and written.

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
`xdelta3` installed it also writes `dist/go-go-princess-en.xdelta` for local testing; this is not the released patch.

## What the build reads

- `src/text/script-en.json`, `main-*.json`, `psx-en.json`, `psx-overrides.json`, `end-en.json`, `save-en.json`: the
  English, keyed by offset.
- `src/text/known-problems.json`: faults the build's checks allow for now, each with a reason (`text/checks.py`).
- `src/gfx/*.json`: where the pictures are and what to write on them.
- `src/psx-free-ram.json`: RAM that PSX.EXE leaves unused (`rom/freeram.py`).
- `src/font/`: the fonts and their licences.

## text/

- `dump_script.py`: the disc's Japanese strings (`build.py` calls it).
- `checks.py`: the build's checks; `build.py` stops on any problem not listed in `src/text/known-problems.json`
  (`build.py --accept REASON` writes the current list).

## gfx/

- `tim.py`: read TIMs, put an edited PNG back onto a TIM's own palette.
- `tim_scan.py`, `tim_match.py`, `tim_png.py`: find which TIMs a screen is drawn from (compare with a VRAM dump) and view them.
- `buttons.py`: the English menu buttons.
