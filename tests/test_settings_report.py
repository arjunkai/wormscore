"""1.27.0: the imaging settings report (report.py) and an image's full metadata (metadata.py), both opened from
Browse images. They name files and genotypes, so they work only when Browse does: before the blind set is built and
after Unblind; never while the project is scored blind, never in a second scorer's package, and never from the
scoring server."""
import csv
import http.client
import io
import json
import re
import shutil
import threading
from pathlib import Path

import pytest

from wormscore import browse as B
from wormscore import cli
from wormscore import metadata as M
from wormscore import report as RP
from wormscore.pipeline import prepare, read_csv
from wormscore.scorers import export_package
from wormscore.server import STATIC_FILES, Project
from wormscore.server import make_server as scoring_server
from wormscore.unblind import unblind

QUIET = lambda *a: None
SRC = Path(__file__).resolve().parents[1] / "src" / "wormscore"


def get(port, path):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
    conn.request("GET", path)
    res = conn.getresponse()
    data = res.read()
    conn.close()
    return res.status, res.getheader("Content-Type") or "", data


def unbuilt(project):
    shutil.rmtree(project / "key")
    shutil.rmtree(project / "blind")
    shutil.rmtree(project / "scoring", ignore_errors=True)
    return project


def score_all(project):
    p = Project(project)
    for d in sorted(project.joinpath("blind").iterdir()):
        p.save_score(d.name, {"usable": "yes", "cells_seen": "2", "n1_call": "normal", "n2_call": "dim",
                              "confidence": "sure", "flag_answers": {}, "count_this_image": "yes"})


def unblinded(project):
    score_all(project)
    unblind(project, finished=True, anyway=True, log=QUIET)
    return project


@pytest.fixture
def served():
    started = []

    def start(project, make=B.make_server):
        srv = make(project, port=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        started.append(srv)
        return srv.server_address[1]
    yield start
    for srv in started:
        srv.shutdown()
        srv.server_close()


# ------------------------------------------------------------------ blinding

def test_no_report_while_the_project_is_scored_blind_or_in_a_package(fresh_project, tmp_path):
    p = fresh_project                       # built, not unblinded
    with pytest.raises(RP.Locked):
        RP.build(p)
    with pytest.raises(SystemExit) as said:
        cli.main(["report", str(p)])
    assert "Unblind" in str(said.value)
    assert not (p / "outputs" / "imaging_settings.html").exists()
    export_package(p, "Second", tmp_path / "pkg", fraction=0.5, log=QUIET)
    with pytest.raises(RP.Locked):
        RP.build(tmp_path / "pkg")
    with pytest.raises(SystemExit):
        cli.main(["report", str(tmp_path / "pkg"), "--out", str(tmp_path / "r.html")])
    assert not (tmp_path / "r.html").exists()
    # a blind set with its key moved away is scored blind too
    shutil.move(str(p / "key"), str(tmp_path / "key_away"))
    with pytest.raises(RP.Locked):
        RP.build(p)


def test_browse_stops_serving_both_pages_when_the_blind_set_is_built(fresh_project, served):
    p = unbuilt(fresh_project)
    port = served(p)
    status, ctype, page = get(port, "/report")
    assert status == 200 and ctype.startswith("text/html") and b"Imaging settings" in page
    status, ctype, page = get(port, "/metadata/F0001")
    assert status == 200 and b"Every field in the file" in page
    prepare(p, log=QUIET)                   # the blind set is built while the window is open
    for path in ("/report", "/report?format=csv", "/metadata/F0001"):
        status, _, body = get(port, path)
        assert status == 423, path
        assert b"genotype" not in body.lower() or b"browsing is off" in body.lower()


def test_the_scoring_server_has_neither_page(fresh_project, served):
    port = served(fresh_project, scoring_server)
    for path in ("/report", "/report?format=csv", "/metadata/W0001", "/metadata/F0001"):
        assert get(port, path)[0] == 404, path
    server_py = (SRC / "server.py").read_text(encoding="utf-8")
    assert not re.search(r"\b(report|metadata|pages)\b", "\n".join(
        line for line in server_py.splitlines() if line.lstrip().startswith(("from", "import")))), \
        "server.py must not import the report or metadata pages"
    # nothing new among the files the scoring server hands out: the pages carry their own styles and script
    assert set(STATIC_FILES) == {"app.js", "form.js", "terms.js", "style.css", "form.css", "geist.woff2", "icon.svg",
                                 "icon-192.png", "icon-512.png", "manifest.webmanifest"}


def test_a_second_scorers_package_never_opens_browse_or_the_report(fresh_project, tmp_path):
    export_package(fresh_project, "Second", tmp_path / "pkg", fraction=0.5, log=QUIET)
    with pytest.raises(SystemExit):
        B.make_server(tmp_path / "pkg", port=0)


# ------------------------------------------------------------------ the report

def test_before_the_build_groups_are_numbered_and_nothing_is_counted_yet(fresh_project, served):
    p = unbuilt(fresh_project)
    rep = RP.build(p)
    assert rep["state"] == "before" and [g["label"] for g in rep["groups"]] == ["S1"]
    g = rep["groups"][0]
    assert len(g["images"]) == 6 and all(i["code"] == "" for i in g["images"])
    assert {geno for geno, _ in g["genotypes"]} == {"N2", "mutant-x"} or len(g["genotypes"]) == 2
    page = RP.html(rep)
    assert "Settings S1" in page and "Counted</th>" not in page and "Build gives each a letter" in page
    rows = list(csv.DictReader(io.StringIO(RP.csv_text(rep))))
    assert len(rows) == 6 and {r["settings_group"] for r in rows} == {"S1"} and all(not r["code"] for r in rows)
    # viewing the report writes nothing: it shows no image
    port = served(p)
    assert get(port, "/report")[0] == 200
    assert not (p / "outputs" / B.BROWSED).exists()


def test_after_unblinding_each_image_has_its_code_group_and_whether_it_is_counted(fresh_project, tmp_path):
    p = unblinded(fresh_project)
    rep = RP.build(p)
    key = [r for r in read_csv(p / "key" / "key.csv") if not r.get("repeat_of")]
    images = [i for g in rep["groups"] for i in g["images"]]
    assert sorted(i["code"] for i in images) == sorted(r["code"] for r in key)
    assert {g["label"] for g in rep["groups"]} == {r["settings_group"] for r in key}
    assert {i["counted"] for i in images} <= {"Yes", "No: not counted for this animal"}
    assert rep["repeats"] == sum(1 for r in read_csv(p / "key" / "key.csv") if r.get("repeat_of"))
    page = RP.html(rep)
    assert "Counted</th>" in page and "Codes are the blind codes" in page
    out = tmp_path / "rep" / "settings.html"
    cli.main(["report", str(p), "--out", str(out)])
    assert out.is_file() and out.with_suffix(".csv").is_file()
    assert 'href="settings.csv"' in out.read_text(encoding="utf-8")
    assert out.with_suffix(".csv").read_bytes().startswith(b"\xef\xbb\xbf")     # a BOM, so Excel reads UTF-8
    rows = list(csv.DictReader(out.with_suffix(".csv").open(encoding="utf-8-sig")))
    assert list(rows[0].keys()) == RP.CSV_FIELDS
    assert len(rows) == len(key) + len(rep["left"])
    # one group only
    letter = key[0]["settings_group"]
    assert [g["label"] for g in RP.build(p, [letter])["groups"]] == [letter]
    with pytest.raises(ValueError, match="No settings group"):
        RP.build(p, ["ZZ"])


def test_an_older_scan_says_what_it_did_not_record_and_with_which_version(fresh_project):
    p = unblinded(fresh_project)
    inv = p / "outputs" / "inventory.csv"
    rows = read_csv(inv)
    fields = [f for f in rows[0] if f not in ("scan_settings", "scanned_with", "camera_fields")]
    with open(inv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows({**r, "acquired": ""} for r in rows)
    with open(p / "log.md", "a", encoding="utf-8") as fh:
        fh.write('\n## 2026-10-31 12:39 inventory\n- Software: {"wormscore": "0.14.0", "python": "3.14.3"}\n')
    rep = RP.build(p)
    assert rep["scanned_with"] == "0.14.0" and not rep["has_scan_column"]
    g = rep["groups"][0]
    assert ("Scan", "not recorded at Scan data (scanned with wormscore 0.14.0)") in g["shared"]
    page = RP.html(rep)
    assert "not recorded at Scan data (scanned with wormscore 0.14.0)" in page
    assert "it was scanned with wormscore 0.14.0" in page
    assert all(r["scan_settings"] == "not recorded at Scan data (scanned with wormscore 0.14.0)"
               for r in csv.DictReader(io.StringIO(RP.csv_text(rep))) if r["settings_group"])


def test_a_value_the_files_lack_is_not_blamed_on_the_scan(fresh_project):
    """The demo's OME-TIFFs record no date or objective. Scanned by this version, the report says the files lack them,
    and does not tell the user to scan again."""
    rep = RP.build(unbuilt(fresh_project))
    shared = dict(rep["groups"][0]["shared"])
    assert shared["Acquired"] == "not recorded in the files" and shared["Objective"] == "not recorded in the files"
    page = RP.html(rep)
    assert "Scan data with this version records them" not in page and "Objective</th>" not in page
    assert RP.older_scan("1.26.17", RP.ACQUIRED_SINCE) and not RP.older_scan("1.26.18", RP.ACQUIRED_SINCE)
    assert RP.older_scan("", RP.ACQUIRED_SINCE)              # a scan that did not say which version made it


def _img(code, genotype, zoom, pixel, planes="30", settings="HyD gain 458.3; 488nm@35.0%; line avg 3",
         scan="400 Hz; pinhole 1 AU", microscope="Leica TCS SP8"):
    from wormscore import checkreading as CR
    parts = CR.reporter_parts(settings, "Leica LIF", microscope)
    return {"code": code, "genotype": genotype, "file": "a.lif", "location": f"series {code}", "relative_path": "a.lif",
            "format": "Leica LIF", "acquired": "2026-10-30 10:00:00", "system": microscope, "microscope": microscope,
            "settings": settings, "parts": {w: v for w, v, _ in parts}, "part_keys": {w: k for w, _, k in parts},
            "scan": scan, "objective": "HC PL APO CS2 63x/1.40 OIL", "zoom": zoom, "pixel_um": pixel,
            "z_step_um": "1.0", "planes": planes, "width": "512", "height": "512", "bits": "8", "counted": "Yes", "note": ""}


def test_a_group_shows_what_all_images_share_and_the_range_of_what_differs():
    """The BAG check: group J's 48 images share gain, laser and averaging; zoom runs 1.09 to 1.44 (by genotype too)."""
    imgs = [_img("W0001", "hlh-16", "1.2", "0.3001"), _img("W0163", "hlh-16", "1.09", "0.3308"),
            _img("W0142", "hlh-16", "1.44", "0.2514"), _img("W0008", "double", "1.11", "0.3249", scan="600 Hz; pinhole 1 AU"),
            _img("W0056", "double", "1.4", "0.2571")]
    g = RP._group("J", imgs, "1.27.0", True)
    shared = dict(g["shared"])
    assert shared["Detector gain"] == "458.3 % (HyD)" and shared["Laser 488 nm"] == "35.0%"
    assert shared["Averaging"] == "line avg 3" and shared["Pinhole"] == "pinhole 1 AU" and shared["Z-step"] == "1.0 µm"
    differs = {k: (v, by) for k, v, by in g["differs"]}
    assert differs["Zoom"][0] == "1.09 to 1.44"
    assert differs["Zoom"][1] == [("double", "1.11 to 1.4"), ("hlh-16", "1.09 to 1.44")]
    assert differs["Pixel size"][0] == "0.2514 to 0.3308 µm"
    assert differs["Scan speed"][0] == "400 Hz to 600 Hz"
    assert "Scan speed" in g["columns"] and "Pinhole" not in g["columns"]     # a scan value that differs gets a column
    assert g["acquired"] == "2026-10-30"
    assert "Laser Lines, Intensity" in g["check"]


def test_several_microscopes_each_get_their_own_group_and_vendor_line(fresh_project):
    p = unblinded(fresh_project)
    rep = RP.build(p)
    page = RP.html(rep)
    # the demo's OME-TIFFs name no vendor software, so no "To check a row" line; each group says its microscope
    assert all(g["check"] == "" for g in rep["groups"])
    assert all(f"Group {g['label']}" in page for g in rep["groups"])
    a = _img("W1", "x", "1", "0.2")
    z = dict(_img("W2", "x", "1", "0.2", settings="PMT 650 V; 488nm@0.20%; avg 2", microscope="Zeiss LSM 800"),
             format="Zeiss CZI")
    from wormscore import checkreading as CR
    z["parts"] = {w: v for w, v, _ in CR.reporter_parts(z["settings"], "Zeiss CZI", z["system"])}
    z["part_keys"] = {w: k for w, _, k in CR.reporter_parts(z["settings"], "Zeiss CZI", z["system"])}
    ga, gz = RP._group("A", [a], "1.27.0", True), RP._group("B", [z], "1.27.0", True)
    assert ga["check"].startswith("To check a row in Leica LAS X") and gz["check"].startswith("To check a row in Zeiss ZEN")
    assert dict(gz["shared"])["Detector voltage"] == "650 V"


def test_the_printed_page_numbers_its_pages_and_repeats_table_headers(fresh_project):
    page = RP.html(RP.build(unblinded(fresh_project)))
    assert 'counter(page) " of " counter(pages)' in page
    assert "thead { display: table-header-group; }" in page and "break-inside: avoid" in page
    assert "@media print" in page and "Save as PDF" in page and "Download CSV" in page
    assert "<svg" in page and "wormscore" in page              # the logo, inline
    assert re.search(r"Made by wormscore \S+ on \d+ \w+ \d{4} at \d\d:\d\d", page)
    # printed light: the print rules set white paper and dark text whatever the screen theme
    print_rules = page[page.index("@media print"):]
    assert "--bg: #fff" in print_rules and "--text: #111" in print_rules


def test_text_from_files_cannot_run_as_a_formula_in_the_csv(fresh_project):
    p = unblinded(fresh_project)
    key = p / "key" / "key.csv"
    rows = read_csv(key)
    rows[0]["genotype"] = "=HYPERLINK(1)"
    with open(key, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (p / "outputs" / "unblinded" / B.KEY_STAMP).write_text(B.key_checksum(key), encoding="utf-8")
    text = RP.csv_text(RP.build(p))
    assert "'=HYPERLINK(1)" in text and ",=HYPERLINK" not in text


# ------------------------------------------------------------------ all metadata

def test_all_metadata_lists_every_field_with_the_reading_on_top(fresh_project, served):
    p = unbuilt(fresh_project)
    port = served(p)
    status, ctype, page = get(port, "/metadata/F0001")
    text = page.decode("utf-8")
    assert status == 200 and ctype.startswith("text/html")
    assert "wormscore's reading" in text and "Every field in the file" in text
    assert "Pixel size" in text and "DimensionOrder" in text              # the summary, then the OME-XML's fields
    assert 'id="q"' in text and "copyFields" in text and "copySummary" in text   # search and Copy
    assert "Nothing was written" in text
    assert not (p / "outputs" / B.BROWSED).exists()                     # no image was shown, so nothing is recorded
    assert get(port, "/metadata/F9999")[0] == 404


def test_all_metadata_after_unblinding_names_the_code(fresh_project, served):
    p = unblinded(fresh_project)
    port = served(p)
    status, _, page = get(port, "/metadata/W0001")
    assert status == 200 and b"<dt>Code</dt><dd>W0001</dd>" in page


def test_a_missing_file_still_shows_what_scan_data_recorded(fresh_project, served):
    p = unbuilt(fresh_project)
    b = B.Browse(p)
    img = b.items["F0001"]["img"]
    # the file is gone (moved or on a drive not plugged in); the demo's files are shared by every test, so the record
    # points elsewhere instead of deleting one
    img["local_path"] = str(p / "moved_away" / Path(img["local_path"]).name)
    page = M.page_for(b, "F0001", "dark")
    assert "The original file is not at" in page and "what Scan data recorded" in page and "Pixel size" in page


def test_imagej_fields_are_listed(tmp_path):
    from test_formats import imagej_project
    from wormscore.pipeline import inventory, load_images
    p, _ = imagej_project(tmp_path, {"channels": ["marker", "brightfield"]})
    inventory(p, log=QUIET)
    img = load_images(p)[0]
    rows = M.raw_fields(img).rows
    assert any(s == "ImageJ" for s, _, _ in rows) and any(s.startswith("TIFF tags") for s, _, _ in rows)


@pytest.mark.parametrize("name, section", [("zenodo17186598.nd2", "Text info"), ("sequence.oir", "Image"),
                                           ("cord.oib", "Acquisition Parameters Common"), ("PR2729.lif", "Element"),
                                           ("idr0011.czi", "Information")])
def test_every_reader_lists_the_files_own_fields(name, section):
    from test_formats import cfg_with, sample
    from wormscore import checkreading as CR
    from wormscore import readers as R
    img = R.images_in(sample(name), cfg_with())[0]
    f = M.raw_fields(img)
    assert len(f.rows) > 50 and not f.cut
    assert any(s == section or s.startswith(section + " ") or s.startswith(section + " /") for s, _, _ in f.rows), \
        sorted({s for s, _, _ in f.rows})[:10]
    rows, vendor = CR.reading_rows(img, cfg_with())
    assert vendor is not None and rows[0][0] == "Microscope"
    assert any(where for _, _, where in rows)                          # each vendor's place for a value


def test_xml_records_are_named_by_their_own_name():
    import xml.etree.ElementTree as ET
    out = M.Fields()
    M._xml(out, ET.fromstring('<A><ScannerSettingRecord Identifier="dblZoom" Description="Zoom" Variant="1.2" Unit=""/>'
                              '<ChannelProperty><Key>DetectorName</Key><Value>HyD 2</Value></ChannelProperty>'
                              '<Objective ID="Objective:0" LensNA="1.4"/></A>'), "")
    assert ("ScannerSettingRecord", "Zoom", "1.2") in out.rows
    assert ("ChannelProperty", "DetectorName", "HyD 2") in out.rows
    assert ("Objective 0", "LensNA", "1.4") in out.rows


# ------------------------------------------------------------------ Browse

def test_browse_shows_a_coded_image_from_its_file_when_its_blind_folder_is_gone(fresh_project, served):
    """Labs delete blind/ after unblinding to save space; Browse opened none of the coded images then."""
    p = unblinded(fresh_project)
    shutil.rmtree(p / "blind" / "W0001")
    port = served(p)
    status, _, data = get(port, "/api/worm/W0001")
    assert status == 200, data[:300]
    assert json.loads(data)["meta"]["n_z"] > 0


def test_the_browse_page_opens_both_pages_in_their_own_tab():
    js = (SRC / "static" / "app.js").read_text(encoding="utf-8")
    assert re.search(r'href: `/metadata/\$\{encodeURIComponent\(st\.code\)\}`,\s+target: "_blank"', js)
    assert 'href: "/report", target: "_blank"' in js
    # the last row of the image's details, as OMERO.web keeps Original Metadata at the end of the image's panel
    info = js[js.index("function renderInfo"):js.index("const MEASURE_COLS")]
    assert 'h("dt", {}, "Metadata")' in info and "All fields in the file" in info
    # only in Browse: the links are added by setupBrowse and renderInfo, which the scoring page never runs
    setup = js[js.index("function setupBrowse"):js.index("function browseRow")]
    assert '"/report"' in setup


def test_all_metadata_marks_search_matches_and_mutes_what_is_not_recorded(fresh_project, served):
    """1.28.0: search matches are marked (also in section titles), section titles keep the shared path quiet and stay
    in view, and a value the file does not hold is muted."""
    sync_api = pytest.importorskip("playwright.sync_api")
    p = unbuilt(fresh_project)
    port = served(p)
    text = get(port, "/metadata/F0001")[2].decode("utf-8")
    assert re.search(r'<td class="none">not recorded', text)              # the simulated files hold no acquisition date
    assert re.search(r'<dd class="none">not recorded', get(port, "/report")[2].decode("utf-8"))   # and in the report
    with sync_api.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception as exc:
            pytest.skip(f"chromium is not installed for Playwright ({type(exc).__name__})")
        try:
            page = b.new_page()
            page.goto(f"http://127.0.0.1:{port}/metadata/F0001")
            page.fill("#q", "physicalsize")
            page.wait_for_function("document.querySelectorAll('#fields mark').length > 0")
            marks = page.evaluate("[...document.querySelectorAll('#fields mark')].map(m => m.textContent.toLowerCase())")
            assert marks and set(marks) == {"physicalsize"}
            # marking leaves the copied text as it was
            assert page.evaluate("[...document.querySelectorAll('#fields tbody tr[data-t]:not([hidden]) td')]"
                                 ".every(td => !td.textContent.includes('<'))")
            page.fill("#q", "")
            page.wait_for_function("document.querySelectorAll('#fields mark').length === 0")
            sticky = page.evaluate("getComputedStyle(document.querySelector('#fields th.sec')).position")
            assert sticky == "sticky"
            assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--find-h')").strip().endswith("px")
        finally:
            b.close()
