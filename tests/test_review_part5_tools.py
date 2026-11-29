"""Review of 1.26.31, part 5 (tools): rescan, Check the reading, criteria files, practice sets and markers.
Each test here shows a bug found by the review of 1.26.31 (Part 5), fixed in the same commit."""
import base64
import csv
import json
import shutil

import numpy as np
import pytest
import tifffile

from wormscore import checkreading as K
from wormscore import config as C
from wormscore import criteriafile as F
from wormscore import editconfig as E
from wormscore import readers as R
from wormscore import rescan
from wormscore import scoreform as S
from wormscore.demo import make_demo
from wormscore.files import read_csv
from wormscore.inclusion import include_reason
from wormscore.pipeline import inventory, prepare

QUIET = {"log": lambda *a: None}


# ------------------------------------------------------------------ rescan

@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """A scanned and built demo project: one microscope, one settings group (A)."""
    project = tmp_path_factory.mktemp("rescan")
    make_demo(project, n_per_group=2, **QUIET)
    inventory(project, **QUIET)
    prepare(project, **QUIET)
    return project


@pytest.fixture
def project(built, tmp_path):
    dst = tmp_path / "p"
    shutil.copytree(built, dst)
    rescan._scan_changes.clear()
    return dst


def rewrite(path, change):
    rows = read_csv(path)
    for r in rows:
        change(r)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    rescan._scan_changes.clear()


def new_scan(project, change):
    """What a newer Scan data could read for every coded image."""
    rewrite(project / "outputs" / "inventory.csv", change)


def test_the_pixel_size_line_is_the_reference(project):
    """Not a bug: a new pixel size is said on the Build card. The tests below expect the same for the other
    values the key records and the Methods draft reports."""
    new_scan(project, lambda r: r.update(pixel_um="0.5"))
    assert any("pixel size" in line for line in rescan.scan_changes(project)["lines"])


def test_new_settings_for_a_whole_group_are_said(project):
    # a newer reading finds the reporter's gain (as 1.26.20 did for FluoView); every coded image is in group A
    new_scan(project, lambda r: r.update(settings=(r["settings"] + "; " if r["settings"] else "") + "gain 700"))
    ch = rescan.scan_changes(project)
    assert ch["changed"]                       # scan_changes knows the settings changed (reworded is None) ...
    assert ch["lines"], "... but the Build card and the Build log say nothing, and the Methods table changes"


def test_a_new_z_step_is_said(project):
    key = read_csv(project / "key" / "key.csv")
    assert {r["z_step_um"] for r in key} == {"1.0"}
    new_scan(project, lambda r: r.update(z_step_um="0.5"))
    assert any("z-step" in line.lower() for line in rescan.scan_changes(project)["lines"])


def test_an_objective_read_differently_is_said(project):
    rewrite(project / "key" / "key.csv", lambda r: r.update(objective="40x/1.2 W"))
    new_scan(project, lambda r: r.update(objective="63x/1.4 Oil"))
    assert any("objective" in line for line in rescan.scan_changes(project)["lines"])


def test_a_microscope_read_under_another_name_is_said(project):
    new_scan(project, lambda r: r.update(system=r["system"] + " 2"))
    ch = rescan.scan_changes(project)
    assert ch["changed"] and ch["lines"]


# ------------------------------------------------------------------ Check the reading

def time_series(path, n_t=3):
    data = np.random.default_rng(0).integers(90, 3000, (n_t, 2, 12, 32, 32), dtype=np.uint16)
    tifffile.imwrite(path, data, ome=True, photometric="minisblack",
                     metadata={"axes": "TCZYX", "PhysicalSizeX": 0.2, "PhysicalSizeY": 0.2, "PhysicalSizeZ": 1.0,
                               "Channel": {"Name": ["GFP", "Brightfield"]}})
    return path


def test_a_time_series_is_said_to_be_left_out_as_build_does(tmp_path):
    path = time_series(tmp_path / "t.ome.tif")
    cfg = K.default_settings()
    img = R.images_in(path, cfg, None)[0]
    img.update(source="s", relative_path=path.name, marker_channel=R.pick(img["channel_roles"], "MARKER"),
               identity_channel=None)
    assert include_reason(img, cfg) == "time series (3 time points)"       # what Build does with it
    text = K.check_reading(path)
    assert "only the first is used" not in text


# ------------------------------------------------------------------ criteria files

def test_an_exported_criteria_file_can_be_imported(fresh_project, tmp_path, monkeypatch):
    """The real case: reference images may be 5 MB each, so 10 of them make a file of about 67 MB, over the
    60 MiB import limit. The limit is made small here to keep the test fast; export never looks at it."""
    monkeypatch.setattr(F, "MAX_FILE_BYTES", 1024 * 1024)
    m = E.current(fresh_project)["form"]["model"]
    rng = np.random.default_rng(0)
    for c in m["calls"][:2]:
        png = b"\x89PNG\r\n\x1a\n" + rng.integers(0, 256, 600_000, dtype=np.uint8).tobytes()
        c["image"] = S.save_image(fresh_project, base64.b64encode(png).decode(), "ref.png")
    try:
        text = F.export(fresh_project, m, "Big")[1]
    except ValueError:
        return                                  # refused at export: fine
    other = tmp_path / "other"
    other.mkdir()
    (other / "config.json").write_text(json.dumps(C.template("Other")), encoding="utf-8")
    F.load(other, text)                          # the file wormscore wrote must read back


def test_a_form_saved_without_the_page_still_never_reuses_a_removed_questions_id(fresh_project):
    """Review of 1.26.31: the ids saved answers use were reserved only through the model the page sends back, so a
    form saved another way (an imported criteria file, a request) could give a new question the id of a question
    removed after scoring began, and its old answers would be read as the new question's."""
    import json as _json
    from wormscore import editconfig as E
    from wormscore import scoreform as S
    from wormscore.server import Project
    p = fresh_project
    raw = _json.loads((p / "config.json").read_text(encoding="utf-8"))
    raw["scoring"]["neuron_questions"] = [{"id": "dendrite_reaches_the_nos", "label": "Dendrite reaches the nose tip?",
                                           "options": ["yes", "no"]}]
    (p / "config.json").write_text(_json.dumps(raw), encoding="utf-8")
    Project(p).save_score("W0001", {"usable": "yes", "cells_seen": "1", "n1_call": "normal", "n2_call": "normal",
                                    "confidence": "sure", "n1_dendrite_reaches_the_nos": "yes",
                                    "n2_dendrite_reaches_the_nos": "no"})
    # the question removed and another added, the form posted without "reserved_ids"
    model = S.to_model_cfg(S._cfg_from_raw(raw))
    model["questions"] = [{**model["questions"][0], "id": "", "label": "Dendrite reaches the nose, then branches?"}]
    model.pop("reserved_ids", None)
    removed = {**raw, "scoring": {**raw["scoring"], "neuron_questions": []}}
    out, changed = E.form_change(p, raw, removed, model, reason="the question was replaced")
    assert changed
    (q,) = out["scoring"]["neuron_questions"]
    assert q["label"] == "Dendrite reaches the nose, then branches?" and q["id"] != "dendrite_reaches_the_nos"
