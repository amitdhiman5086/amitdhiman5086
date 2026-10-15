#!/usr/bin/env python3
"""Draw assets/portrait.svg from the dhimxn.in avatar.

One-off, not part of the daily workflow:

    pip install pillow numpy opencv-python-headless
    python3 scripts/portrait.py portfolio-avatar.webp --preview

The avatar is an illustration on a flat peach background, so the background
is keyed out by colour with a flood fill from the border; no ML matting
model is needed. The dark outline of the illustration stops the fill.

The animation "develops" the portrait like a print: the densest characters
(outline, hair, shadow) ink in first, then each lighter tone follows, so the
face resolves from its line work outward. SMIL, because GitHub strips scripts.
"""
import argparse
import sys

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import svgkit  # noqa: E402

RAMP = " .:-=+*#%@"      # light -> dense; index 0 is blank paper
COLS = 96
FONT = 12
CW = FONT * 0.6          # JetBrains Mono advance is exactly 0.600 em
LH = 13.6
PAD = 8
CROP = (0.20, 0.04, 0.80, 0.60)
BG_TOL = 34                       # colour distance still counted as backdrop
CURVE = 1.1
SHARP = 1.2                       # unsharp-mask strength
STEP = 0.32                       # seconds between tone layers


def load(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    l, t, r, b = CROP
    return np.array(im.crop((int(l * w), int(t * h), int(r * w), int(b * h))))


def backdrop_mask(rgb):
    """True where the pixel is backdrop connected to the image border."""
    h, w, _ = rgb.shape
    corners = np.concatenate([rgb[:12, :12], rgb[:12, -12:]]).reshape(-1, 3)
    bg = np.median(corners, axis=0)
    near = (np.linalg.norm(rgb.astype(float) - bg, axis=2) < BG_TOL)
    n, labels = cv2.connectedComponents(near.astype(np.uint8), connectivity=4)
    border = set(np.unique(np.concatenate(
        [labels[0], labels[-1], labels[:, 0], labels[:, -1]])))
    border.discard(0)
    return np.isin(labels, list(border))


def to_rows(rgb, cols):
    mask = backdrop_mask(rgb)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(6, 6)).apply(gray)
    # Unsharp mask: the illustration's thin features (eyes, brows, beard
    # edge) are a few pixels wide and vanish on downscale without it.
    blur = cv2.GaussianBlur(gray, (0, 0), 6)
    gray = cv2.addWeighted(gray, 1 + SHARP, blur, -SHARP, 0)
    gray = 255.0 * (gray / 255.0) ** CURVE
    gray[mask] = 255

    h, w = gray.shape
    rows = int(cols * (h / w) * (CW / LH))
    small = cv2.resize(gray, (cols, rows), interpolation=cv2.INTER_AREA)
    msmall = cv2.resize(mask.astype(np.float32), (cols, rows),
                        interpolation=cv2.INTER_AREA)

    n = len(RAMP)
    grid = []
    for y in range(rows):
        row = []
        for x in range(cols):
            if msmall[y, x] > 0.6:
                row.append(0)
                continue
            dark = 1 - small[y, x] / 255.0
            row.append(max(1, min(n - 1, int(round(dark * (n - 1))))))
        grid.append(row)
    while grid and not any(grid[0]):
        grid.pop(0)
    while grid and not any(grid[-1]):
        grid.pop()
    return grid


def build(grid, cols):
    rows = len(grid)
    width = round(cols * CW + PAD * 2)
    height = round(rows * LH + PAD * 2)
    levels = sorted({v for r in grid for v in r if v}, reverse=True)

    body = []
    for order, lv in enumerate(levels):
        lines = []
        for y, r in enumerate(grid):
            s = "".join(RAMP[lv] if v == lv else " " for v in r).rstrip()
            if s.strip():
                lines.append(
                    f'<text x="{PAD}" y="{PAD + y * LH + FONT * 0.9:.1f}" '
                    f'xml:space="preserve">{svgkit.esc(s)}</text>')
        # The base state is fully drawn and the fade runs from t=0, so if a
        # viewer's browser never starts the animation the portrait still shows.
        total = len(levels) * STEP + 0.5
        a, b = order * STEP / total, (order * STEP + 0.5) / total
        body.append(
            f'<g class="t{lv}">'
            f'<animate attributeName="opacity" values="0;0;1" '
            f'keyTimes="0;{a:.3f};{b:.3f}" dur="{total:.2f}s" fill="freeze"/>'
            + "".join(lines) + "</g>")

    # Denser characters read darker on their own; tint the light end a
    # touch fainter so the portrait has depth rather than a flat grey.
    css = (f"text{{font-size:{FONT}px}}"
           ".t1,.t2,.t3{fill:#8c959f}"
           "@media (prefers-color-scheme:dark){.t1,.t2,.t3{fill:#6e7681}}")
    fg = "".join(f".t{lv}{{fill:{svgkit.LIGHT['fg']}}}" for lv in levels
                 if lv > 3)
    fgd = "".join(f".t{lv}{{fill:{svgkit.DARK['fg']}}}" for lv in levels
                  if lv > 3)
    css += fg + "@media (prefers-color-scheme:dark){%s}" % fgd
    return svgkit.svg(width, height, "".join(body), extra_css=css)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photo")
    ap.add_argument("--cols", type=int, default=COLS)
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()

    grid = to_rows(load(a.photo), a.cols)
    if a.preview:
        print("\n".join("".join(RAMP[v] for v in r).rstrip() for r in grid))
    svgkit.write("portrait.svg", build(grid, a.cols))
    print(f"assets/portrait.svg  {len(grid)} rows x {a.cols} cols")


if __name__ == "__main__":
    main()
