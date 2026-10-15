#!/usr/bin/env python3
"""Draw the section headings, assets/hd-*.svg.

GitHub strips CSS from READMEs, so a heading in the page's own typeface has
to be an image. Each one is numbered like a chapter and names, on the right,
the matching page on dhimxn.in; the README links the image there.

    python3 scripts/headings.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import svgkit  # noqa: E402

W, H = 720, 30
SECTIONS = [
    ("about", "dhimxn.in"),
    ("experience", "/work-experience"),
    ("projects", "/projects"),
    ("stack", "/resume"),
    ("activity", "github.com/amitdhiman5086"),
    ("say hi", "work.amit.dhiman@gmail.com"),
]


def heading(i, label, path):
    num = f"{i:02d}"
    lx = 30                      # after the number and a gap
    rule_x1 = lx + len(label) * 8.4 + 14
    rule_x2 = W - len(path) * 6.6 - 14
    body = (
        f'<text class="accent" x="0" y="20" font-size="14">{num}</text>'
        f'<text class="fg" x="{lx:.1f}" y="20" font-size="14" '
        f'font-weight="600">{svgkit.esc(label)}</text>'
        f'<line class="s-faint" x1="{rule_x1:.1f}" x2="{rule_x2:.1f}" '
        f'y1="15.5" y2="15.5" stroke-width="1"/>'
        f'<text class="muted" x="{W}" y="20" font-size="11" '
        f'text-anchor="end">{svgkit.esc(path)}</text>'
    )
    return svgkit.svg(W, H, body, weights=(400, 600))


def main():
    for i, (label, path) in enumerate(SECTIONS, 1):
        slug = label.replace(" ", "-")
        svgkit.write(f"hd-{slug}.svg", heading(i, label, path))
    print("wrote", len(SECTIONS), "headings")


if __name__ == "__main__":
    main()
