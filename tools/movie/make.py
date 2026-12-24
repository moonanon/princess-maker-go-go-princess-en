#!/usr/bin/env python3
"""The opening movie in English: subtitles for the song, and the title logo.

    python3 tools/movie/make.py                    # build/movie/PG_MOVIE.sectors, which tools/rom/build.py puts on the disc
    python3 tools/movie/make.py --preview OUT.png  # the middle of every line and the logo, at the shape of a television

Only frames with English change; each keeps its sectors, its place and the sound between them.
"""

import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
os.chdir(REPO)
sys.path[:0] = [str(HERE), str(REPO / "tools" / "rom"), str(REPO / "tools" / "gfx")]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import captions  # noqa: E402
import card  # noqa: E402
import mdec  # noqa: E402
import pixels  # noqa: E402
from disc import RAW, Disc, default_image  # noqa: E402
from sector import fix_sector  # noqa: E402

NAME, OUT, FPS = "PG_MOVIE.STR", REPO / "build" / "movie" / "PG_MOVIE.sectors", 15
W, H = 640, 480  # subtitles are drawn at twice the movie's size
SIZE, ROW, LAST, WIDTH, FADE = 27, 33, 436, 580, 0.15


def subtitle(text: str) -> tuple[np.ndarray, np.ndarray]:
    """(colour, cover) of a subtitle."""
    font, lines = ImageFont.truetype("src/font/nunito.ttf", SIZE), text.split("\n")
    font.set_variation_by_axes([700])
    if (wide := max(map(font.getlength, lines))) > WIDTH:
        raise SystemExit(f"{text!r} is {wide:.0f} pixels wide, a row holds {WIDTH}")
    fill, edge = Image.new("L", (W, H)), Image.new("L", (W, H))
    for n, line in enumerate(lines):
        at = W // 2, LAST - ROW * (len(lines) - 1 - n)
        ImageDraw.Draw(fill).text(at, line, font=font, anchor="mm", fill=255)
        ImageDraw.Draw(edge).text(at, line, font=font, anchor="mm", fill=255, stroke_width=3)
    half = lambda i: np.asarray(i, float).reshape(H // 2, 2, W // 2, 2).mean((1, 3))[..., None] / 255  # noqa: E731
    fill, edge = half(fill), half(edge)
    return 255 * fill / np.maximum(edge, 1e-6), edge


def draw(picture: np.ndarray, number: int, parts) -> np.ndarray | None:
    """Frame `number` in English, None where there is none. Frame 1 is shown at 0 s."""
    t, new = (number - 1) / FPS, None
    if parts is not None:
        new = picture = card.english(picture, number, parts)
    for start, end, text in captions.SUNG:
        if start <= t < end:
            colour, cover = subtitle(text)
            cover = cover * min(1, (t - start) / FADE + 0.3, (end - t) / FADE + 0.3)
            new = picture * (1 - cover) + colour * cover
    return new


def fit(quant: int, blocks: list, old: np.ndarray, new: np.ndarray, room: int) -> bytes:
    """The new frame in its room: only the changed blocks anew, or where that is too much all of it, in the smallest step."""
    try:
        return pixels.encode(quant, blocks, old, new, room)
    except ValueError:
        pass
    for step in range(quant + 1, 64):
        try:
            return pixels.encode(step, blocks, new + 99, new, room)
        except ValueError:
            continue
    raise ValueError(f"does not fit in {room} bytes")


def look(data: bytes, w: int, h: int) -> np.ndarray:
    return pixels.decode(*mdec.parse(data, w * h // 256 * 6), w, h)


def english(number: int, data: bytes, room: int, w: int, h: int, parts=None, looks: bool = False):
    """The frame's new bit stream (or what it looks like), None if it stays."""
    t = (number - 1) / FPS
    if parts is None and not any(a <= t < b for a, b, _ in captions.SUNG):
        return None
    quant, blocks = mdec.parse(data, w * h // 256 * 6)
    old = pixels.decode(quant, blocks, w, h)
    if (new := draw(old, number, parts)) is None:
        return None
    made = fit(quant, blocks, old, new.clip(0, 255), room)
    made = made[:2] + data[2:4] + made[4:]
    return look(made, w, h) if looks else made


def movie() -> tuple[int, mdec.Movie]:
    disc = Disc(default_image())
    lba, size = next((lba, size) for path, lba, size in disc.walk() if path.split(";")[0].endswith("/" + NAME))
    disc.f.seek(lba * RAW)
    return lba, mdec.Movie(disc.f.read((size + 2047) // 2048 * RAW))


def main() -> None:
    os.nice(10)
    lba, film = movie()
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        seen = sorted(set(card.NEEDS))
        parts = card.make(dict(zip(seen, pool.map(look, *zip(*((film.data(n), *film.head(n)[1:]) for n in seen))))))
        given = lambda n: (n, film.data(n), film.room(n), *film.head(n)[1:], parts.get(n))  # noqa: E731
        if "--preview" in sys.argv:
            wanted = [round((a + b) / 2 * FPS) + 1 for a, b, _ in captions.SUNG] + card.SHOW
            shots = [f.result() for f in [pool.submit(english, *given(n), True) for n in wanted]]
            sheet = Image.new("RGB", (4 * W, -(-len(shots) // 4) * H))
            for i, s in enumerate(shots):
                picture = Image.fromarray(s.clip(0, 255).round().astype(np.uint8)).resize((W, H))
                sheet.paste(picture, (i % 4 * W, i // 4 * H))
            sheet.save(sys.argv[sys.argv.index("--preview") + 1])
            return
        out, changed = [], 0
        for number, job in [(n, pool.submit(english, *given(n))) for n in sorted(film.frames)]:
            if (data := job.result()) is None:
                continue
            changed += 1
            for at in film.put(number, data):
                sector = bytearray(film.raw[at : at + RAW])
                sector = fix_sector(sector) or sector
                out.append(struct.pack("<I", lba + at // RAW) + sector)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    part = OUT.with_suffix(".part")
    part.write_bytes(b"".join(out))
    part.replace(OUT)
    print(f"{changed} of {len(film.frames)} frames, {len(out)} sectors -> {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
