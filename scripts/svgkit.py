"""Shared bits for every SVG on the profile page.

GitHub strips <script> and external CSS from READMEs, but an <img>-loaded SVG
keeps its own <style>, @font-face and SMIL animation. So each graphic carries
its palette (light + dark via prefers-color-scheme) and an inlined subset of
JetBrains Mono, and nothing is fetched from a third party at view time.

Standard library only, so the scheduled workflow needs no pip install.
"""
import base64
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONTS = ROOT / "scripts" / "fonts"
ASSETS = ROOT / "assets"

FAMILY = "JBM,ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

# One palette for the whole page. The accent is the slate blue of the
# mountain banner on dhimxn.in.
LIGHT = {"fg": "#1f2328", "muted": "#59636e", "faint": "#d1d9e0",
         "ghost": "#eef1f4", "accent": "#3d6a99"}
DARK = {"fg": "#e6edf3", "muted": "#8b949e", "faint": "#30363d",
        "ghost": "#161b22", "accent": "#7fa7cf"}


def font_face(*weights):
    out = []
    for w in weights:
        name = {400: "regular", 600: "semibold"}[w]
        data = base64.b64encode((FONTS / f"jbmono-{name}.woff2").read_bytes())
        out.append("@font-face{font-family:JBM;font-weight:%d;"
                   "font-display:block;src:url(data:font/woff2;base64,%s)"
                   " format('woff2')}" % (w, data.decode()))
    return "".join(out)


def palette_css():
    """Classes .fg .muted .faint .accent for fill, plus s- variants for stroke."""
    def rules(p):
        return "".join(f".{k}{{fill:{v}}}.s-{k}{{stroke:{v}}}"
                       for k, v in p.items())
    return (rules(LIGHT) +
            "@media (prefers-color-scheme:dark){%s}" % rules(DARK))


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg(width, height, body, weights=(400,), extra_css=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}" '
        f'font-family="{FAMILY}">'
        f"<style>{font_face(*weights)}{palette_css()}{extra_css}</style>"
        f"{body}</svg>"
    )


def write(name, content):
    """Write only when the bytes changed, so the workflow commits nothing
    on a quiet day."""
    path = ASSETS / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.write_text(content, encoding="utf-8")
    return True
