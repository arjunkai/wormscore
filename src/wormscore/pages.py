"""The page frame of wormscore's document pages: All metadata (metadata.py) and the imaging settings report
(report.py). Browse images serves them (browse.py); the report can also be saved as a file from the command
line. Each page is one self-contained HTML file: its styles, script and logo are written into it, so the
scoring server's static files are not touched and a saved report opens anywhere.

The colours are the home screen's tokens (home.css, read here so the two never drift apart). On screen the
page follows the app's theme; printed, it is always light, with the accent on the logo and one rule only."""
import base64
import html
import re
from pathlib import Path

from . import __version__

STATIC = Path(__file__).resolve().parent / "static"
esc = html.escape


def tokens_css():
    """The token blocks of home.css: the dark theme (also the default), the shared scales and the light theme."""
    css = re.sub(r"/\*.*?\*/", "", (STATIC / "home.css").read_text(encoding="utf-8"), flags=re.S)
    keep = (':root, [data-theme="dark"]', ":root", '[data-theme="light"]')
    blocks = [f"{sel.strip()} {{{body}}}" for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
              if sel.strip() in keep]
    return "\n".join(blocks)


def font_css():
    """The app's font, written into the page like the rest, so that a saved report looks the same where wormscore is not installed."""
    data = base64.b64encode((STATIC / "geist.woff2").read_bytes()).decode("ascii")
    return ('@font-face { font-family: "Geist"; font-weight: 200 800; '
            f'src: url("data:font/woff2;base64,{data}") format("woff2"); }}')


def logo_svg(size=24):
    """The app icon, inline, with a size and no title (the name is written next to it)."""
    svg = (STATIC / "icon.svg").read_text(encoding="utf-8").strip()
    return svg.replace("<svg ", f'<svg width="{size}" height="{size}" aria-hidden="true" focusable="false" ', 1)


def app_theme():
    """The theme chosen in the app's settings: "dark" or "light"."""
    try:
        from .home import load_settings
        return load_settings()["theme"]
    except Exception:
        return "dark"


BASE_CSS = """
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font: var(--text-md)/1.5 var(--font);
}
.doc { max-width: 1180px; margin: 0 auto; padding: var(--space-xl) var(--space-xl) var(--space-2xl); }
.masthead { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--space-lg);
  padding-bottom: var(--space-lg); border-bottom: 2px solid var(--accent); }
.brand { display: flex; align-items: center; gap: var(--space-sm); font-weight: 600; font-size: var(--text-md);
  color: var(--muted); }
.brand svg { flex: none; border-radius: 6px; }
h1 { font-size: var(--text-2xl); line-height: 1.25; margin: var(--space-md) 0 var(--space-xs); font-weight: 600;
  overflow-wrap: anywhere; }
.byline { color: var(--muted); font-size: var(--text-sm); margin: 0; max-width: none; }
.tools { display: flex; flex-wrap: wrap; gap: var(--space-sm); justify-content: flex-end; flex: none; }
.btn {
  display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: var(--radius-sm);
  border: 1px solid var(--line-strong); background: var(--raised); color: var(--text); font: inherit;
  font-size: var(--text-sm); text-decoration: none; cursor: pointer; white-space: nowrap;
}
.btn:hover { background: var(--hover); }
.btn.primary { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); font-weight: 600; }
.btn.primary:hover { filter: brightness(1.08); }
:focus-visible { outline: 2px solid var(--run); outline-offset: 2px; }
h2 { font-size: var(--text-lg); margin: var(--space-2xl) 0 var(--space-sm); font-weight: 600; }
h3 { font-size: var(--text-md); margin: var(--space-lg) 0 var(--space-xs); font-weight: 600; }
p { margin: 0 0 var(--space-sm); max-width: 80ch; }
.muted { color: var(--muted); }
.small { font-size: var(--text-sm); }
.num { font-variant-numeric: tabular-nums; }
table { border-collapse: collapse; width: 100%; font-size: var(--text-sm); }
th, td { text-align: left; vertical-align: top; padding: 6px 10px 6px 0; border-bottom: 1px solid var(--line); }
thead th { font-weight: 600; color: var(--muted); font-size: var(--text-xs); border-bottom: 1px solid var(--line-strong);
  vertical-align: bottom; }
td.sub, .sub { color: var(--muted); }
.copied { color: var(--accent); font-size: var(--text-sm); }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 720px) {
  .doc { padding: var(--space-lg) var(--space-lg) var(--space-xl); }
  .masthead { flex-direction: column; }
  .tools { justify-content: flex-start; }
}
/* printed: always light, black text, no fills; the accent stays on the logo and the rule under the title */
@media print {
  :root, [data-theme] {
    --bg: #fff; --panel: #fff; --raised: #fff; --text: #111; --muted: #4a4f55; --faint: #4a4f55;
    --line: #c9cdd2; --line-strong: #8a9097; --accent: #1a7646;
  }
  body { font-size: 9pt; line-height: 1.4; }
  .doc { max-width: none; padding: 0; }
  .no-print { display: none !important; }
  h1 { font-size: 15pt; margin-top: 6pt; }
  h2 { font-size: 11.5pt; margin-top: 16pt; break-after: avoid; }
  h3 { break-after: avoid; }
  table { font-size: 8pt; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; }
  th, td { padding: 3pt 6pt 3pt 0; }
  a { color: inherit; text-decoration: none; }
}
"""


def page(title, body, theme="dark", css="", script="", footer_left=""):
    """A whole HTML page. footer_left is the text printed at the bottom left of every page (the page number
    is at the bottom right)."""
    foot = esc(footer_left).replace('"', "'")
    print_css = f"""
@page {{ margin: 14mm 12mm 16mm;
  @bottom-left {{ content: "{foot}"; font: 7.5pt "Segoe UI", system-ui, sans-serif; color: #4a4f55; }}
  @bottom-right {{ content: "Page " counter(page) " of " counter(pages); font: 7.5pt "Segoe UI", system-ui, sans-serif; color: #4a4f55; }} }}
"""
    return (f'<!doctype html>\n<html lang="en" data-theme="{"light" if theme == "light" else "dark"}">\n<head>\n'
            f'<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<meta name="generator" content="wormscore {esc(__version__)}">\n'
            f"<title>{esc(title)}</title>\n<style>\n{font_css()}\n{tokens_css()}\n{BASE_CSS}\n{print_css}\n{css}\n</style>\n</head>\n"
            f"<body>\n{body}\n" + (f"<script>\n{script}\n</script>\n" if script else "") + "</body>\n</html>\n")
