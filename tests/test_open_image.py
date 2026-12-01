"""Open image (single.py, 1.28.0): one microscope file in the Browse viewer, without a project. Nothing is saved;
a file in a project on the app's list does not open while that project is scored blind, and is recorded there
otherwise, as Browse images records it."""
import http.client
import json
import shutil
import threading
from pathlib import Path

import numpy as np
import pytest
import tifffile

from wormscore import browse as B
from wormscore import home
from wormscore import single
from wormscore.methods import browsed_sentence
from wormscore.pipeline import prepare, read_csv
from wormscore.server import Project
from wormscore.unblind import unblind

QUIET = lambda *a: None


def get(port, path):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
    conn.request("GET", path)
    res = conn.getresponse()
    data = res.read()
    conn.close()
    return res.status, data


@pytest.fixture
def served():
    started = []

    def start(path, channel=None, projects=()):
        srv = single.make_server(path, channel, list(projects), port=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        started.append(srv)
        return srv.server_address[1], srv.project
    yield start
    for srv in started:
        srv.shutdown()
        srv.server_close()


def unbuilt(project):
    shutil.rmtree(project / "key")
    shutil.rmtree(project / "blind")
    shutil.rmtree(project / "scoring", ignore_errors=True)
    return project


def first_file(project):
    """The first image in the project's image folder (a copied project's settings still name the original's)."""
    src = json.loads((project / "config.json").read_text(encoding="utf-8"))["sources"][0]["path"]
    return sorted(Path(src).glob("*.ome.tif"))[0]


def two_channels(path, names=("GFP", "mCherry")):
    """An OME-TIFF with two fluorescence channels and brightfield, 6 planes."""
    rng = np.random.default_rng(0)
    stack = rng.integers(100, 140, size=(3, 8, 96, 96)).astype(np.uint16)
    yy, xx = np.mgrid[:96, :96]
    for ch, (y, x) in ((0, (64, 64)), (1, (24, 24))):          # a cell body about 3 um across in each channel
        for z, w in ((2, .4), (3, 1.0), (4, .4)):
            stack[ch, z] += (3000 * w * np.exp(-((yy - y) ** 2 + (xx - x) ** 2) / (2 * 4.0 ** 2))).astype(np.uint16)
    tifffile.imwrite(path, stack, photometric="minisblack", ome=True,
                     metadata={"axes": "CZYX", "PhysicalSizeX": 0.25, "PhysicalSizeY": 0.25, "PhysicalSizeZ": 1.0,
                               "SignificantBits": 16, "Channel": {"Name": [*names, "Brightfield"]}})
    return path


def test_a_file_outside_any_project_opens_and_nothing_is_written(fresh_project, tmp_path, served):
    f = tmp_path / "alone.ome.tif"
    shutil.copy(first_file(fresh_project), f)
    before = sorted(p.name for p in tmp_path.iterdir())
    assert single.choices(f)["channels"] == []           # one fluorescence channel: nothing to ask
    port, b = served(f, projects=[fresh_project])
    cfg = json.loads(get(port, "/api/config")[1])
    assert cfg["mode"] == "browse" and cfg["single"] is True and cfg["recorded_in"] == []
    assert cfg["project_name"] == "alone.ome.tif" and cfg["marker"] == "GFP"
    worms = json.loads(get(port, "/api/worms")[1])["worms"]
    assert [w["code"] for w in worms] == ["F1"] and worms[0]["genotype"] == ""
    status, data = get(port, "/api/worm/F1")
    assert status == 200
    w = json.loads(data)
    info = {x["k"]: x["v"] for x in w["info"]}
    assert info["File"] == "alone.ome.tif" and info["Channel shown"] == "GFP (channel 1)"
    assert "Genotype" not in info and "Included" not in info
    assert w["meta"]["enhanced_this_image"] is True and w["meta"]["candidates"]
    assert get(port, "/img/F1/mip.png")[0] == 200
    assert get(port, "/metadata/F1")[0] == 200            # All fields in the file
    assert get(port, "/report")[0] == 404                 # no settings groups to report
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    assert not (fresh_project / "outputs" / B.BROWSED).exists()


def test_a_file_of_a_project_scored_blind_does_not_open(fresh_project):
    f = first_file(fresh_project)
    assert B.browse_state(fresh_project)[0] == "locked"
    with pytest.raises(SystemExit, match="scored blind"):
        single.make_server(f, None, [fresh_project], port=0)
    # the copy wormscore reads and the original folder both count
    cfg = json.loads((fresh_project / "config.json").read_text())
    assert cfg["sources"][0]["original_path"]
    # a project not on the list is not known, so its file opens (as in Fiji)
    srv = single.make_server(f, None, [], port=0)
    srv.server_close()


def test_views_before_the_build_are_recorded_in_the_project(fresh_project, served):
    p = unbuilt(fresh_project)
    f = first_file(p)
    port, b = served(f, projects=[p])
    assert b.recorded_in == [json.loads((p / "config.json").read_text())["project_name"]]
    assert not (p / "outputs" / B.BROWSED).exists()      # nothing until an image is viewed
    assert get(port, "/api/worm/F1")[0] == 200
    get(port, "/api/worm/F1")                             # once per session
    rows = read_csv(p / "outputs" / B.BROWSED)
    assert len(rows) == 1 and rows[0]["session"].endswith(single.SESSION_TAG)
    inv = next(r for r in read_csv(p / "outputs" / "inventory.csv") if r["file"] == f.name)
    assert rows[0]["genotype"] == inv["genotype"] and rows[0]["relative_path"] == inv["relative_path"]
    log = (p / "log.md").read_text(encoding="utf-8")
    assert "open image" in log and "Images opened on their own with Open image" in log
    assert B.browse_log_line(p) and "(Open image, " in B.browse_log_line(p)[0] and "file names visible" in B.browse_log_line(p)[0]
    sentence = browsed_sentence(p)[0]
    assert "wormscore Open image" in sentence and "file names visible" in sentence and "genotypes" not in sentence
    # Browse images in the same project: both tools named, genotypes shown
    bsrv = B.make_server(p, port=0)
    threading.Thread(target=bsrv.serve_forever, daemon=True).start()
    try:
        item = next(k for k, it in bsrv.project.items.items() if it["img"]["file"] != f.name)
        assert get(bsrv.server_address[1], f"/api/worm/{item}")[0] == 200
    finally:
        bsrv.shutdown()
        bsrv.server_close()
    assert "(Browse images and Open image, " in B.browse_log_line(p)[0]
    assert "file names and genotypes visible" in browsed_sentence(p)[0]


def test_the_lock_is_checked_on_every_request(fresh_project, served):
    p = unbuilt(fresh_project)
    f = first_file(p)
    port, b = served(f, projects=[p])
    assert get(port, "/api/worms")[0] == 200
    prepare(p, log=QUIET)                                 # the blind set is built while the window is open
    status, data = get(port, "/api/worm/F1")
    assert status == 423 and b"scored blind" in data
    assert get(port, "/img/F1/mip.png")[0] == 423
    assert not (p / "outputs" / B.BROWSED).exists()


def test_after_unblinding_only_images_not_coded_are_recorded(fresh_project, served):
    p = fresh_project
    proj = Project(p)
    for d in sorted(p.joinpath("blind").iterdir()):
        proj.save_score(d.name, {"usable": "yes", "cells_seen": "2", "n1_call": "normal", "n2_call": "normal",
                                 "confidence": "sure", "flag_answers": {}, "count_this_image": "yes"})
    unblind(p, finished=True, anyway=True, log=QUIET)
    assert B.browse_state(p)[0] == "after"
    port, b = served(first_file(p), projects=[p])
    assert b.recorded_in == []                            # so the page does not say views are recorded
    assert get(port, "/api/worm/F1")[0] == 200
    assert not (p / "outputs" / B.BROWSED).exists()      # the file is coded: already unblinded


def test_several_fluorescence_channels_ask_which_to_show(tmp_path, served):
    f = two_channels(tmp_path / "two.ome.tif")
    ask = single.choices(f)
    assert [c["name"] for c in ask["channels"]] == ["GFP", "mCherry"]
    assert ask["channels"][0]["found"] and ask["suggested"] == 0
    port, b = served(f, channel=1)
    cfg = json.loads(get(port, "/api/config")[1])
    assert cfg["marker"] == "mCherry" and cfg["marker_color"] != [0, 1, 0]
    w = json.loads(get(port, "/api/worm/F1")[1])
    assert {x["k"]: x["v"] for x in w["info"]}["Channel shown"] == "mCherry (channel 2)"
    # the suggested cell is the mCherry spot, not the GFP one
    c = w["meta"]["candidates"][0]
    assert abs(c["y"] - 24) <= 3 and abs(c["x"] - 24) <= 3
    with pytest.raises(SystemExit, match="no fluorescence channel 3"):
        single.make_server(f, 2, [], port=0)              # brightfield is not offered


def test_an_unnamed_channel_is_drawn_white_under_its_own_name(tmp_path):
    f = two_channels(tmp_path / "plain.ome.tif", names=("Ch1", "Ch2"))
    b = single.SingleImage(f, 1)
    assert b.cfg["marker"]["label"] == "Ch2" and b.cfg["marker"]["color"] == [1, 1, 1]


def test_a_file_that_is_not_an_image_says_so(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_text("not an image")
    with pytest.raises(ValueError, match="could not read notes.txt"):
        single.choices(f)
    with pytest.raises(ValueError, match="is not a file"):
        single.choices(tmp_path / "gone.czi")


def test_home_opens_an_image_and_asks_for_the_channel(tmp_path, fresh_project, monkeypatch):
    monkeypatch.setattr(home, "load_settings", lambda: {"recent": [str(fresh_project)], "project": ""})
    f = two_channels(tmp_path / "two.ome.tif")
    asked = []
    app = home.HomeApp(open_windows=False, pick=lambda *a, **k: asked.append((a, k)) or str(f), opener=lambda p: None)
    try:
        r = app.post("open-image", {})
        assert r["choose"] and r["path"] == str(f)
        assert asked[0][1]["file"] is True and "*.czi" in asked[0][1]["types"][0][1]
        r = app.post("open-image", {"path": str(f), "channel": 1})
        assert r["url"].startswith("http://127.0.0.1:") and r["recorded_in"] == []
        assert app.viewer == "image" and app.scoring[1].project.channel == 1
        with pytest.raises(ValueError, match="unknown channel"):
            app.post("open-image", {"path": str(f), "channel": "1"})
        # a file of the project being scored blind is refused, with the reason
        with pytest.raises(ValueError, match="scored blind"):
            app.post("open-image", {"path": str(first_file(fresh_project))})
        assert app.post("open-image", {}) is not None
        app.pick = lambda *a, **k: None                   # cancelled
        assert app.post("open-image", {}) == {"ok": False}
    finally:
        app.stop_scoring()


def test_home_page_has_the_button_and_the_tile():
    from wormscore.server import STATIC
    html = (STATIC / "home.html").read_text(encoding="utf-8")
    js = (STATIC / "home.js").read_text(encoding="utf-8")
    order = [html.index(f'data-act="{a}"') for a in ("new-project", "open-project", "open-image", "demo")]
    assert order == sorted(order)
    assert 'tile("open-image", "Open image"' in js and 'api("/api/open-image"' in js
