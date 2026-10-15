#!/usr/bin/env python3
"""Draw assets/wordmark.svg: the handle set in JetBrains Mono Bold, then
rebuilt out of the portrait's own characters.

One-off, not part of the daily workflow:

    pip install pillow
    python3 scripts/wordmark.py path/to/JetBrainsMono-Bold.ttf

The full TTF is only needed here, to rasterise the big letters; the SVG
itself embeds the small subset in scripts/fonts like every other graphic.

It types itself in left to right once the portrait has developed, then
leaves a blinking caret behind, the way a prompt waits for input.
"""
import sys
import pathlib

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import svgkit  # noqa: E402
from portrait import RAMP, FONT, CW, LH, PAD  # same grid as the portrait

TEXT = "dhimxn"
COLS_PER_LETTER = 15
DELAY = 3.2          # start once the portrait's last tone has landed
TYPE = 1.1           # seconds for the full word


def raster(ttf):
    px = 400
    font = ImageFont.truetype(ttf, px)
    l, t, r, b = font.getbbox(TEXT)
    im = Image.new("L", (r - l + 20, b - t + 20), 0)
    ImageDraw.Draw(im).text((10 - l, 10 - t), TEXT, font=font, fill=255)
    cols = COLS_PER_LETTER * len(TEXT)
    rows = round(cols * im.height / im.width * (CW / LH))
    return im.resize((cols, rows), Image.BOX), cols, rows


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__.split("\n\n")[1])
    small, cols, rows = raster(sys.argv[1])
    n = len(RAMP)
    lines = []
    for y in range(rows):
        s = "".join(
            RAMP[min(n - 1, round(small.getpixel((x, y)) / 255 * (n - 1)))]
            for x in range(cols))
        lines.append(s.rstrip())
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    print("\n".join(lines))

    rows = len(lines)
    tw = max(len(s) for s in lines) * CW
    caret_x = PAD + tw + CW
    width = round(caret_x + CW * 2 + PAD)
    height = round(rows * LH + PAD * 2)

    text = "".join(
        f'<text x="{PAD}" y="{PAD + i * LH + FONT * 0.9:.1f}" '
        f'xml:space="preserve">{svgkit.esc(s)}</text>'
        for i, s in enumerate(lines))
    body = (
        f'<clipPath id="wipe"><rect x="0" y="0" height="{height}" '
        f'width="{width}">'
        f'<animate attributeName="width" values="0;0;{width}" '
        f'keyTimes="0;{DELAY / (DELAY + TYPE):.3f};1" '
        f'dur="{DELAY + TYPE}s" fill="freeze" calcMode="spline" '
        f'keySplines="0 0 1 1;.4 0 .2 1"/>'
        f'</rect></clipPath>'
        f'<g class="fg" clip-path="url(#wipe)">{text}</g>'
        # the caret: a block one cell wide, full cap height, blinking
        f'<rect class="accent" x="{caret_x:.1f}" y="{PAD + LH:.1f}" '
        f'width="{CW * 1.6:.1f}" height="{(rows - 2) * LH:.1f}" opacity="0">'
        f'<animate attributeName="opacity" values="1;1;0;0" '
        f'keyTimes="0;.5;.5;1" dur="1.1s" begin="{DELAY + TYPE}s" '
        f'repeatCount="indefinite"/></rect>'
    )
    css = f"text{{font-size:{FONT}px}}"
    svgkit.write("wordmark.svg", svgkit.svg(width, height, body,
                                            extra_css=css))
    print(f"assets/wordmark.svg  {rows} rows x {cols} cols")


if __name__ == "__main__":
    main()
