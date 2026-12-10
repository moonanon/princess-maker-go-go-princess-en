# The game's own pictures, read from the disc in roms/ for the redraw scripts: nothing drawn over game art is kept in
# the repo, every build makes it again from the disc.
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "rom"))
import tim  # noqa: E402
from disc import Disc  # noqa: E402

BASE = "roms/Princess Maker - Go! Go! Princess (Japan).bin"
OUT = "build/gfx"  # where the English pictures go


def image(path, offset):
    """The TIM at `offset` of the disc's file `path`, in its first palette, as RGBA."""
    disc = Disc(BASE)
    data = disc.read(*next((l, s) for p, l, s in disc.walk() if p.lstrip("/").split(";")[0] == path))
    rows = tim.to_rgba(data, tim.parse(data, offset))
    im = Image.new("RGBA", (len(rows[0]), len(rows)))
    im.putdata([px for row in rows for px in row])
    return im


def save(im, name):
    os.makedirs(OUT, exist_ok=True)
    im.save(os.path.join(OUT, name))
