"""The home screen and the scoring page share one set of design tokens. A token used on one page
but missing on the other makes the browser drop the whole rule silently, so the sets must match."""
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "src" / "wormscore" / "static"
PAGE_SPECIFIC = set()          # what may differ on purpose


def dark_tokens(name):
    """Custom properties set for the dark theme (the :root blocks) of one stylesheet."""
    css = re.sub(r"/\*.*?\*/", "", (STATIC / name).read_text(encoding="utf-8"), flags=re.S)
    out = {}
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if selector.strip() in (":root", ':root, [data-theme="dark"]'):
            out.update(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", body))
    return {k: v.strip() for k, v in out.items()}


def test_both_pages_have_the_same_tokens():
    home, scoring = dark_tokens("home.css"), dark_tokens("style.css")
    assert home and scoring
    assert set(home) - set(scoring) == set(), "tokens missing on the scoring page"
    differ = {k for k in set(home) & set(scoring) - PAGE_SPECIFIC if home[k] != scoring[k]}
    assert differ == set(), f"tokens with different values: {sorted(differ)}"


def test_every_token_used_is_defined():
    # the score form's styles (form.css) stand on both pages, with that page's own values
    shared = (STATIC / "form.css").read_text(encoding="utf-8")
    for name in ("home.css", "style.css"):
        css = (STATIC / name).read_text(encoding="utf-8") + shared
        defined = set(re.findall(r"(--[\w-]+)\s*:", css))
        used = set(re.findall(r"var\((--[\w-]+)", css))
        assert used - defined == set(), f"{name} uses undefined tokens"


def test_screens_use_one_word_for_each_thing():
    """The wording pass (1.12.0): what you draw around a cell is an outline everywhere (ROI only in
    the "?" help that defines it), and the criteria are no longer called a form on screen."""
    text = "\n".join((STATIC / n).read_text(encoding="utf-8") for n in ("index.html", "app.js", "home.js", "terms.js"))
    for old in ("Save ROIs", "Mark cells", "mark cells", "Saved ${st.rois.length} region", "Unknown starting form",
                "shown in Project settings will be used"):
        assert old not in text, old


def test_the_score_form_has_one_look_on_both_pages():
    """The scoring page and the preview in the scoring criteria show the same form: both load form.css, and neither has
    rules of its own for the answers, so what is set up is what the scorer sees."""
    for page in ("index.html", "home.html"):
        assert '<link rel="stylesheet" href="/static/form.css">' in (STATIC / page).read_text(encoding="utf-8"), page
    for name in ("style.css", "home.css"):
        css = re.sub(r"/\*.*?\*/", "", (STATIC / name).read_text(encoding="utf-8"), flags=re.S)
        own = [s.strip() for s in re.findall(r"([^{}]+)\{", css) if re.search(r"\.(calls|nq|nq-opts|opt-k)\b", s)]
        assert all(".qs" in s or ".missing" in s for s in own), (name, own)      # .missing: what Save still asks for, scoring only


def test_projects_on_the_home_screen_are_rows_with_how_far_along_they_are():
    """The project list reads like other apps' recent-projects lists (a small sign, the name and the status, a fill for
    hover and for the open project), not a stack of boxes; it scrolls on its own, so what stands under it stays in reach."""
    css = (STATIC / "home.css").read_text(encoding="utf-8")
    js = (STATIC / "home.js").read_text(encoding="utf-8")
    assert "border: 0" in re.search(r"(?m)^\.pick \{([^}]*)\}", css).group(1)
    assert "ring(p)," in js and "function ring(p)" in js
    assert re.search(r"\.card-p\.cur \.pick \{[^}]*background: ", css)
    assert re.search(r"\.recent \{[^}]*overflow-y: auto", css)


def _tokens(css, selector):
    block = re.search(re.escape(selector) + r" \{([^}]*)\}", css).group(1)
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})", block))


def _contrast(a, b):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_words_and_boxes_stand_out_in_both_themes():
    """The owner found the light home page faded (1.26.18). Every grey that words are written in passes on every surface it
    stands on (4.5:1), in both themes; in light the edge of a box to type in meets 3:1 (WCAG 1.4.11) against the page. In dark
    the box has a fill of its own and the edge the owner picked (27 December 2026)."""
    css = (STATIC / "home.css").read_text(encoding="utf-8")
    dark, light = _tokens(css, ':root, [data-theme="dark"]'), _tokens(css, '[data-theme="light"]')
    for name, t in (("dark", dark), ("light", light)):
        for words in ("--text", "--muted", "--faint"):
            for on in ("--bg", "--panel", "--chrome", "--raised"):
                assert _contrast(t[words], t[on]) >= 4.5, (name, words, on, round(_contrast(t[words], t[on]), 2))
        assert _contrast(t["--accent-ink"], t["--accent"]) >= 4.5, name
    assert _contrast(light["--line-input"], light["--bg"]) >= 3
    assert _contrast(dark["--line-input"], dark["--bg"]) >= 1.9


def test_red_words_on_a_red_tint_pass_at_rest_and_pointed_at():
    """A tinted button deepens under the pointer and sits on several surfaces: each is worked out."""
    mix = lambda a, b, share: "#" + "".join(f"{round(int(a[i:i + 2], 16) * share + int(b[i:i + 2], 16) * (1 - share)):02x}"
                                            for i in (1, 3, 5))
    css = (STATIC / "home.css").read_text(encoding="utf-8")
    for theme in (_tokens(css, ':root, [data-theme="dark"]'), _tokens(css, '[data-theme="light"]')):
        for surface in ("--panel", "--raised", "--bg"):
            for tint in (0.14, 0.22):
                assert _contrast(theme["--danger-text"], mix(theme["--danger"], theme[surface], tint)) >= 4.5
