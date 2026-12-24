"""Frames of a movie as pictures and back (numpy). Only blocks whose picture changed get new coefficients."""

import numpy as np

import mdec

_k = np.arange(8)
C = np.where(_k == 0, 8**-0.5, 0.5)[:, None] * np.cos((2 * _k + 1)[None] * _k[:, None] * np.pi / 16)  # DCT rows
QUANT = np.array(mdec.QUANT, float)
ZIGZAG = np.array(mdec.ZIGZAG)
SCAN_QUANT = QUANT[ZIGZAG]  # the table is in raster order, the codes in zigzag order


def scales(quant: int) -> np.ndarray:
    """Size of one step of each coefficient, in zigzag order."""
    s = SCAN_QUANT * quant / 8
    s[0] = QUANT[0]
    return s


def decode(quant: int, blocks: list, w: int, h: int) -> np.ndarray:
    """RGB, float, h x w x 3."""
    level = np.zeros((len(blocks), 64))
    for i, b in enumerate(blocks):
        at = 0
        level[i, 0] = b[0][1]
        for run, value in b[1:]:
            at += run + 1
            level[i, at] = value
    raster = np.zeros_like(level)
    raster[:, ZIGZAG] = level * scales(quant)
    px = C.T @ raster.reshape(-1, 8, 8) @ C
    mw, mh = w // 16, h // 16
    px = px.reshape(mw, mh, 6, 8, 8)
    y = np.block([[px[:, :, 2], px[:, :, 3]], [px[:, :, 4], px[:, :, 5]]]).transpose(1, 2, 0, 3).reshape(h, w) + 128
    cr, cb = (px[:, :, k].transpose(1, 2, 0, 3).reshape(h // 2, w // 2).repeat(2, 0).repeat(2, 1) for k in (0, 1))
    return np.stack([y + 1.402 * cr, y - 0.344136 * cb - 0.714136 * cr, y + 1.772 * cb], -1).clip(0, 255)


def encode(quant: int, blocks: list, old: np.ndarray, new: np.ndarray, room: int) -> bytes:
    """The frame with the picture changed from `old` to `new`, in at most `room` bytes: small coefficients of the new
    blocks are dropped until it fits."""
    h, w, _ = old.shape
    mw, mh = w // 16, h // 16
    r, g, b = np.moveaxis(new.clip(0, 255), -1, 0)
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb, cr = (b - y) / 1.772, (r - y) / 1.402
    half = lambda p: p.reshape(h // 2, 2, w // 2, 2).mean((1, 3))
    grid = lambda p, n: p.reshape(mh, n, mw, n).transpose(2, 0, 1, 3)
    luma = grid(y - 128, 16)
    px = np.stack(
        [
            grid(half(cr), 8),
            grid(half(cb), 8),
            luma[:, :, :8, :8],
            luma[:, :, :8, 8:],
            luma[:, :, 8:, :8],
            luma[:, :, 8:, 8:],
        ],
        2,
    )
    changed = np.abs(new - old).max(-1).reshape(mh, 16, mw, 16).max((1, 3)).T > 2
    step = scales(quant)
    exact = (C @ px @ C.T).reshape(mw, mh, 6, 64)[..., ZIGZAG] / step
    for dead in np.linspace(0.5, 3, 26):
        level = np.where(np.abs(exact) < dead, 0, np.round(exact)).astype(int).clip(-511, 511)
        level[..., 0] = np.round(exact[..., 0]).clip(-512, 511)
        out = list(blocks)
        for x, row in zip(*np.nonzero(changed)):
            for k in range(6):
                values = level[x, row, k]
                block, last = [(0, int(values[0]))], 0
                for at in np.nonzero(values[1:])[0] + 1:
                    block.append((int(at) - last - 1, int(values[at])))
                    last = int(at)
                out[(x * mh + row) * 6 + k] = block
        data = mdec.emit(quant, out)
        if len(data) <= room:
            return data
    raise ValueError(f"does not fit in {room} bytes")
