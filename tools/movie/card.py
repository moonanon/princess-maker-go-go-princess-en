"""The title logo in the opening: "Go!Go!" stays the movie's own, the Japanese beside and above it becomes English.

The logo shrinks into place while it fades in, over a waving flag. The picture behind the letters comes from the last frame
before the logo, moved to where the flag is now and lit like what can be seen round the letters.
"""

import cv2
import numpy as np
from title import princess

FIRST, LAST = 282, 332  # frames with the logo; LAST is the logo at rest
NEEDS = range(FIRST - 1, LAST + 1)
SHOW = [284, 288, 292, 300, 310, 322, 332]
CENTRE = 160.0, 119.0  # what the logo shrinks towards
LETTERS = (18, 84, 304, 134)  # the big line
JAPANESE = (152, 82, 306, 136), (96, 57, 232, 87)  # left, top, right, bottom at rest
LINES = (
    ("Princess", (155, 88.5, 297, 127), 1000, 0.35, 3.2, "gold"),
    ("Princess Maker", (105, 62.5, 224, 80), 900, 0.6, 3, "white"),
)
FLAG = (18, 68), (320, 58), (320, 76), (72, 174), (58, 172)  # roughly, in the last frame before the logo
H, W = 240, 320


def inside(boxes) -> np.ndarray:
    m = np.zeros((H, W), np.uint8)
    for x0, y0, x1, y1 in boxes:
        m[y0:y1, x0:x1] = 1
    return m


def zoomed(picture: np.ndarray, s: float) -> np.ndarray:
    m = np.float32([[s, 0, CENTRE[0] * (1 - s)], [0, s, CENTRE[1] * (1 - s)]])
    return cv2.warpAffine(picture, m, (W, H), flags=cv2.INTER_CUBIC)


def red(a: np.ndarray) -> np.ndarray:
    """How red each pixel is: the flag and nothing else, whatever the light does."""
    return cv2.GaussianBlur((a[..., 0] - a[..., 1]).astype(np.float32).clip(-20, 160), (0, 0), 1)


def cloth(a: np.ndarray) -> np.ndarray:
    """The flag in a frame without the logo."""
    near = np.zeros((H, W), np.uint8)
    cv2.fillPoly(near, [np.int32(FLAG)], 1)
    m = ((red(a) > 4) & (near > 0)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


def lit(now: np.ndarray, moved: np.ndarray, seen: np.ndarray) -> np.ndarray:
    """`moved` in the light of `now`, going by the pixels that can be seen."""
    more, weight = 0, 0
    for sigma, trust in ((6, 1), (16, 0.1), (45, 0.01)):  # from close by, or further off where nothing is close
        soft = lambda a, s=sigma: cv2.GaussianBlur(a.astype(np.float32), (0, 0), s).reshape(H, W, -1)  # noqa: E731
        more, weight = more + trust * soft((now - moved) * seen[..., None]), weight + trust * soft(seen)
    return moved + more / np.maximum(weight, 1e-5)


def behind(frames: dict, n: int, hidden: np.ndarray, way: np.ndarray) -> tuple:
    """(what frame n shows behind the logo, how the flag moved)."""
    source, now = (frames[k].astype(np.float32) for k in (FIRST - 1, n))
    wide = cv2.dilate(hidden, np.ones((5, 5), np.uint8))
    stop = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5)
    try:
        _, found = cv2.findTransformECC(red(now), red(source), way.copy(), cv2.MOTION_AFFINE, stop, 1 - wide, 1)
        corners = np.float32([[28, 78, 1], [73, 166, 1], [312, 69, 1]])
        if abs(corners @ (found - np.eye(2, 3)).T).max() < 8:
            way = found
    except cv2.error:  # too little to go by: as in the frame before
        pass
    how = dict(flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    flag = cv2.warpAffine(cloth(source).astype(np.float32), way, (W, H), **how).clip(0, 1)
    seen = 1 - cv2.dilate(hidden, np.ones((3, 3), np.uint8))
    sky = cv2.inpaint(
        source.clip(0, 255).astype(np.uint8), cv2.dilate(cloth(source), np.ones((5, 5), np.uint8)), 5, cv2.INPAINT_TELEA
    )
    sky = lit(now, sky.astype(np.float32), seen * (flag < 0.02))
    moved = lit(now, cv2.warpAffine(source, way, (W, H), **how), seen * (flag > 0.98))
    return sky * (1 - flag[..., None]) + moved * flag[..., None], way


def make(frames: dict) -> dict:
    """For each frame with the logo: (where it changes, the picture there)."""
    rest = frames[LAST].astype(np.float32)
    still = np.eye(2, 3, dtype=np.float32)
    r, g, b = (rest[..., c] for c in range(3))
    dark, light = (r < 95) & (g < 60) & (b < 80), (abs(r - b) < 45) & (g > 150)  # outlines; the small line's white
    gold = (r - b > 35) & (g - b > -15) & (r > 120)
    ink = ((dark | gold) & (inside([LETTERS]) > 0)) | (
        (dark | light)
        & (inside([JAPANESE[1]]) > 0)
        & (cv2.dilate(dark.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0)
    )
    ink = cv2.morphologyEx(ink.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    ink = cv2.morphologyEx(ink & inside([LETTERS, JAPANESE[1]]), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    old = cv2.dilate(ink & inside(JAPANESE), np.ones((7, 7), np.uint8)) & inside(JAPANESE)
    new = princess(np.zeros((H, W, 4), np.uint8), LINES, shadow=False).astype(np.float32)
    cover, colour = new[..., 3] / 255, new[..., :3]
    kept = (ink > 0) & (inside(JAPANESE) == 0)
    parts, s, way = {}, 1.0, still
    for n in range(LAST, FIRST - 1, -1):
        now = frames[n].astype(np.float32)
        best = None
        for step in np.linspace(-0.004, 0.05, 28):  # going back in time the logo only grows
            size = s + step
            hidden = (zoomed(cv2.dilate(ink, np.ones((3, 3), np.uint8)).astype(np.float32), size) > 0.3).astype(
                np.uint8
            )
            if best is None:
                back, way = behind(frames, n, hidden, way)
            letters = zoomed(kept.astype(np.float32), size) > 0.6
            a, b = (now - back)[letters].ravel(), (zoomed(rest, size) - back)[letters].ravel()
            alike = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))
            if best is None or alike > best[0]:
                best = alike, size, float(np.clip(a @ b / (b @ b), 0, 1)), hidden
        _, s, shown, hidden = best
        back, way = behind(frames, n, hidden, way)
        k = zoomed(cover, s).clip(0, 1)[..., None] * shown
        picture = (
            back * (1 - k) + zoomed(colour * cover[..., None], s) / np.maximum(zoomed(cover, s), 0.05)[..., None] * k
        )
        place = np.maximum(zoomed(old.astype(np.float32), s), (zoomed(cover, s) > 0.02).astype(np.float32)).clip(0, 1)
        parts[n] = place[..., None], picture.clip(0, 255), (best[0], s, shown)
    return parts


def english(frame: np.ndarray, n: int, parts: tuple) -> np.ndarray:
    place, picture, _ = parts
    return frame * (1 - place) + picture * place
