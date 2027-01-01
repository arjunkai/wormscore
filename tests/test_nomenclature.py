"""Genotype names show the C. elegans genetic parts in italics (WormBase / CGC nomenclature): in the app
(wsGeno in static/terms.js), on the metadata page and in the Methods draft (nomenclature.py). The p of a
test is italic too."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from wormscore import metadata, methods, nomenclature as N

STATIC = Path(__file__).resolve().parents[1] / "src" / "wormscore" / "static"

CASES = {
    "L1 larvae (flp-17::GFP)": "L1 larvae (<flp-17::GFP>)",
    "unc-86(e1416)": "<unc-86(e1416)>",
    "unc-86(e1416); otIs123[flp-17p::gfp]": "<unc-86(e1416)>; <otIs123[flp-17p::gfp]>",
    "mec-4(d) adults": "<mec-4(d)> adults",
    "lin-15B": "<lin-15B>",
    "F25B3.3(ok123)": "<F25B3.3(ok123)>",
    "kyEx45": "<kyEx45>",
    "myo-2p::mCherry::unc-54 UTR": "<myo-2p::mCherry::unc-54> UTR",
    "vs flp-17.": "vs <flp-17>.",
    "ttx-3(ks5) L4": "<ttx-3(ks5)> L4",
    "egl-1(n1084)/+": "<egl-1(n1084)/+>",
    "unc-86(e1416)/nT1": "<unc-86(e1416)/nT1>",
    "Pflp-17::gfp": "<Pflp-17::gfp>",
    "Cbr-unc-119(nm67)": "<Cbr-unc-119(nm67)>",
    "dpy-10(e128)/mIn1[mIs14 dpy-10(e128)] II": "<dpy-10(e128)/mIn1[mIs14 dpy-10(e128)]> II",
    "otIs123[flp-17p::gfp + unc-122p::rfp]": "<otIs123[flp-17p::gfp + unc-122p::rfp]>",
    "sDf1": "<sDf1>",
    "C. elegans N2": "<C. elegans> N2",
    "Caenorhabditis briggsae AF16": "<Caenorhabditis briggsae> AF16",
    "fed E. coli OP50": "fed <E. coli> OP50",
    "unc-86 X; him-5(e1490) V": "<unc-86> X; <him-5(e1490)> V",
    # roman: stages, proteins, strains, words
    "FLP-17::GFP": "FLP-17::GFP",
    "wild type": "wild type",
    "N2": "N2",
    "control (N2)": "control (N2)",
    "wt": "wt",
    "GFP": "GFP",
    "day-1 adults": "day-1 adults",
    "rep-2, line-3": "rep-2, line-3",
    "L1/L2 larvae": "L1/L2 larvae",
    "mutant A + B": "mutant A + B",
    "GFP::FLP-17": "GFP::FLP-17",
    "Pan-neuronal": "Pan-neuronal",
    "50% (2/4)": "50% (2/4)",
    "UNKNOWN": "UNKNOWN",
    "": "",
}


def marked(parts):
    return "".join(f"<{t}>" if i else t for t, i in parts)


@pytest.mark.parametrize("name", CASES)
def test_the_genetic_parts_are_italic_and_the_rest_roman(name):
    parts = N.parts(name)
    assert marked(parts) == CASES[name]
    assert "".join(t for t, _ in parts) == name


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_app_italicizes_the_same_parts():
    js = (STATIC / "terms.js").read_text(encoding="utf-8")
    js = "const document = { addEventListener() {} }, window = { addEventListener() {} };\n" + js + f"""
const names = {json.dumps(list(CASES))};
console.log(JSON.stringify(names.map(n => wsGeno.parts(n).map(p => p.italic ? "<" + p.text + ">" : p.text).join(""))));
const h = (tag, attrs, ...kids) => ({{ tag, kids }});
console.log(JSON.stringify(wsGeno.nodes(h, "L1 (flp-17::GFP)")));"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout.splitlines()
    assert json.loads(out[0]) == list(CASES.values())
    assert json.loads(out[1]) == ["L1 ", {"tag": "span", "kids": ["(", {"tag": "i", "kids": ["flp-17::GFP"]}, ")"]}]        # the brackets stay with the name


def test_html_and_markdown_forms():
    assert N.as_html("unc-86(e1416) <x>") == "<i>unc-86(e1416)</i> &lt;x&gt;"
    assert N.as_markdown("L1 larvae (flp-17::GFP)") == "L1 larvae (_flp-17::GFP_)"


def test_the_methods_table_and_comparisons_italicize_genotypes():
    key = [{"genotype": "unc-86(e1416)", "system": "Zeiss", "objective": "63x", "source": "s",
            "local_path": "a", "location_in_file": "1"}]
    assert "| _unc-86(e1416)_ | Zeiss | 63x | s | 1 | 0 |" in methods.images_table(key, [], {})
    cfg = {"unblinding": {"comparisons": [["flp-17::GFP", "unc-86(e1416); flp-17::GFP"]], "reference_genotype": "",
                          "alternative": "two-sided", "allow_cross_microscope": []}}
    text = methods.fisher_sentence(cfg, [{"definition": "primary"}])
    assert "two-sided Fisher's exact test (_flp-17::GFP_ vs _unc-86(e1416)_; _flp-17::GFP_)" in text


def test_the_metadata_page_italicizes_the_genotype(monkeypatch):
    d = {"name": "x.czi", "where": "1", "facts": [("Genotype", "L1 larvae (flp-17::GFP)"), ("File", "x.czi")],
         "rows": [], "vendor": None, "fields": metadata.Fields(), "why": "", "field_error": "", "made": "",
         "file_name": "x.txt"}
    page = metadata.page_html("P", {}, {}, {}, d=d)
    assert "<dd>L1 larvae (<i>flp-17::GFP</i>)</dd>" in page


def test_the_results_card_writes_p_in_italics():
    js = (STATIC / "home.js").read_text(encoding="utf-8")
    assert '''h("span", { class: "r-p" }, h("i", {}, "p"), " = "''' in js and '''"corrected ", h("i", {}, "p"), " = "''' in js


def test_the_home_screen_lists_genotypes_with_italics(tmp_path, monkeypatch):
    # the folder preview in Project settings and the gut autofluorescence line join several genotypes:
    # each must come out as text and <i>, never as "[object HTMLElement]"
    sync_api = pytest.importorskip("playwright.sync_api")
    import threading
    from wormscore import home
    monkeypatch.setattr(home, "SETTINGS", tmp_path / "settings.json")
    app = home.HomeApp(open_windows=False, pick=lambda title: None, opener=lambda *a: None)
    srv = home.make_home_server(app)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_api.sync_playwright() as p:
            try:
                b = p.chromium.launch()
            except Exception as exc:
                pytest.skip(f"chromium is not installed for Playwright ({type(exc).__name__})")
            try:
                page = b.new_page()
                page.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
                page.wait_for_function("typeof previewText === 'function'")
                preview, gut, said, last = page.evaluate("""() => {
                  const [, t] = previewText({ folder_found: true, images: 5, left_out: 0,
                    genotypes: { "L1 larvae (flp-17::GFP)": 2, "unc-86(e1416)": 3 } }, true);
                  const d = document.createElement("div"); d.replaceChildren(...[t].flat());
                  const card = autofluorCard({ autofluor: { result: { flagged: 1, regions: 4, channel: "DAPI",
                    checked: "2026-12-02 10:00", by_genotype: { "unc-86(e1416)": { flagged: 1, regions: 4 } } } } }, false);
                  const sc = { rules: [], neurons: ["AVA"], calls: ["on", "off"], call_definitions: { on: { text: "flp-18 is there" } }, neuron_order: "" };
                  const said = wsForm.meanings(h, sc, { open: true })[0].querySelector(".m-text").innerHTML;
                  st.log = ["Unblinded unc-86(e1416) against control."]; st.data = null;
                  const last = activity({ running: false, outcome: "done", title: "Scan data", warnings: [] }).querySelector(".a-last");
                  return [d.innerHTML, card.querySelector(".pk-meta").innerHTML, said, last.innerHTML]; }""")
            finally:
                b.close()
    finally:
        srv.shutdown()
        srv.server_close()
    assert "5 scanned images" in preview and "[object" not in preview
    assert '<dt>L1 larvae <span class="g">(<i>flp-17::GFP</i>)</span></dt> <dd>2</dd>' in preview and "<dt><i>unc-86(e1416)</i></dt> <dd>3</dd>" in preview
    assert gut == "<i>unc-86(e1416)</i> 1 of 4 · 2026-12-02"
    assert said == "<i>flp-18</i> is there" and "<i>unc-86(e1416)</i>" in last          # the criteria's own words, and the line of the last step
