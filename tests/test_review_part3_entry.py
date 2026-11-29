"""Review of 1.26.31, part 3: entry points (home routes, commands, copy), the version, config and form
checks, criteria-file refusals, and the scoring server's answer to a window of another project."""
import datetime as dt
import json
import re
import shutil
import socket
import stat
import sys
import time
import tomllib
from pathlib import Path

import pytest
import tifffile

import wormscore
from wormscore import cli, home
from wormscore import config as C
from wormscore import criteriafile as F
from wormscore import interim as I
from wormscore import scoreform as S
from wormscore import update as U
from wormscore.pipeline import read_csv

from test_criteriafile import other_project
from test_definitions import with_definitions
from test_home import call, desk, state, wait_for_job  # noqa: F401  (desk is a fixture)
from test_interim import save_scores
from test_practice import score_set
from test_results_options import edit_config, write_scores
from test_scorers import score_package
from test_update import desk_upd  # noqa: F401  (a fixture)

ROOT = Path(__file__).resolve().parents[1]
QUIET = {"log": lambda *a: None}


def pyproject_version():
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


# ------------------------------------------------------------------ the version

def test_the_version_is_the_same_in_the_package_pyproject_and_citation():
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    cited = re.search(r"^version:\s*['\"]?([^'\"\s]+)['\"]?\s*$", cff, re.M)
    released = re.search(r"^date-released:\s*['\"]?([^'\"\s]+)['\"]?\s*$", cff, re.M)
    assert cited and released
    assert wormscore.__version__ == pyproject_version() == cited.group(1)
    assert re.fullmatch(r"\d+\.\d+\.\d+", wormscore.__version__)
    # CITATION.cff dates are YYYY-MM-DD
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", released.group(1))
    dt.date.fromisoformat(released.group(1))


def test_the_command_prints_the_version(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out == f"wormscore {pyproject_version()}\n"


# ------------------------------------------------------------------ home routes

def select(port, project):
    assert call(port, "POST", "/api/select", {"path": str(project)})[0] == 200


def run_job(port, route, body):
    """POST a route that starts a step, wait for it, and return (status, response, the step's own lines)."""
    since = state(port)["job"]["next"]
    status, r = call(port, "POST", route, body)
    if status != 200 or r.get("ok") is False:
        return status, r, None
    wait_for_job(port)
    return status, r, call(port, "GET", f"/api/state?since={since}")[1]["job"]


def last_section(project, title):
    """The lines of the last log.md section with this title."""
    log = (project / "log.md").read_text(encoding="utf-8")
    body = log.rsplit(f" {title}\n", 1)[1].split("\n## ", 1)[0]
    return [line for line in body.splitlines() if line.startswith("- ")]


def score_one(project):
    key = read_csv(project / "key" / "key.csv")
    write_scores(project, [{"code": key[0]["code"], "usable": "yes", "count_this_image": "yes", "cells_seen": "2",
                            "n1_call": "normal", "n2_call": "normal", "confidence": "sure"}])


def test_unblind_from_the_home_screen_uses_the_override_only_when_asked(desk):
    port, project = desk["port"], desk["project"]
    select(port, project)
    score_one(project)              # 1 image scored; the demo's plan asks for at least 5
    for extra in ({}, {"anyway": "yes"}, {"anyway": 1}, {"anyway": False}):
        status, _, job = run_job(port, "/api/run", {"step": "unblind", "finished": True, **extra})
        assert status == 200 and job["outcome"] == "stopped", extra
        assert "Stopped: Only 1 images scored; the project plan says at least 5 before comparing calls to numbers. " \
               "Use --anyway to override (recorded in the log)." in job["lines"], extra
        assert not (project / "outputs" / "unblinded").exists()
    status, _, job = run_job(port, "/api/run", {"step": "unblind", "finished": True, "anyway": True})
    assert job["outcome"] == "done"
    assert (project / "outputs" / "unblinded" / "summary.txt").is_file()
    assert "- 1 images scored at unblinding (below the planned minimum; override used)" in last_section(project, "unblinded")


def test_the_interim_look_from_the_home_screen_is_recorded_and_counted(desk):
    port, project = desk["port"], desk["project"]
    select(port, project)
    status, r = call(port, "POST", "/api/interim", {})
    assert (status, r["error"]) == (400, "Nothing is scored yet.")
    assert I.looks(project) == 0
    save_scores(project, [("normal", "dim"), ("normal", "normal"), None])
    status, r = call(port, "POST", "/api/interim", {})
    assert status == 200 and r["ok"] is True
    rep = r["report"]
    # 3 saved, 1 not usable; the 2 usable give calls normal, dim, normal, normal -> normal 3, dim 1, missing 0;
    # animals with a defect call (dim or missing): 1 of the 2 judged = 50%
    assert (rep["scored"], rep["coded"], rep["left"], rep["usable"], rep["unusable"]) == (3, 6, 3, 2, 1)
    assert rep["calls"] == {"normal": 3, "dim": 1, "missing": 0}
    assert (rep["affected"], rep["judged"], rep["affected_pct"]) == (1, 2, 50)
    assert last_section(project, "interim look (no results by genotype)") == [
        "- Scored 3 of 6 images (2 usable, 1 not usable).",
        "- Calls: normal 3, dim 1, missing 0 (4 neurons).",
        "- Animals with a defect call: 1 of 2 (50%), all genotypes together.",
        "- No result by genotype and nothing about hidden repeats was shown."]
    assert I.looks(project) == 1
    assert call(port, "POST", "/api/interim", {})[0] == 200
    assert I.looks(project) == 2
    assert "looked 2 times at interim totals" in I.methods_sentence(project)
    # a settings error is shown, not a dropped connection, and nothing is recorded
    good = (project / "config.json").read_text(encoding="utf-8")
    edit_config(project, lambda c: c.update(marker={"preset": "Nope"}))
    status, r = call(port, "POST", "/api/interim", {})
    assert status == 400 and r["error"].startswith("marker.preset 'Nope' is not known.")
    (project / "config.json").write_text(good, encoding="utf-8")
    # after unblinding there is no interim look
    (project / "outputs" / "unblinded").mkdir(parents=True)
    (project / "outputs" / "unblinded" / "summary.txt").write_text("done\n", encoding="utf-8")
    status, r = call(port, "POST", "/api/interim", {})
    assert status == 400 and r["error"].startswith("The project is unblinded")
    assert I.looks(project) == 2


def unblind_all(project, unsure=0):
    """Score every image (mutants' neuron 1 missing), the first `unsure` of them not marked sure, and unblind."""
    from wormscore.unblind import unblind
    key = read_csv(project / "key" / "key.csv")
    write_scores(project, [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "cells_seen": "2",
                            "n1_call": "missing" if r["genotype"] == "mutant" else "normal", "n2_call": "normal",
                            "confidence": "unsure" if i < unsure else "sure"} for i, r in enumerate(key)])
    unblind(project, finished=True, **QUIET)
    return key


def test_practice_sets_are_made_and_recorded_from_the_home_screen(desk, demo_project, tmp_path):
    port, project = desk["port"], desk["project"]
    unblind_all(project, unsure=2)
    select(port, project)
    for n in (0, 501, True, "6"):
        status, r = call(port, "POST", "/api/practice", {"action": "make", "n": n})
        assert (status, r["error"]) == (400, "A practice set has 1 to 500 images."), n
    assert call(port, "POST", "/api/practice", {"action": "make", "n": 6})[1] == {"ok": False}   # no folder chosen
    sure, every = tmp_path / "sure", tmp_path / "every"
    desk["picks"].append(str(sure))
    status, _, job = run_job(port, "/api/practice", {"action": "make", "n": 6})
    assert job["outcome"] == "done"
    key = json.loads((sure / "practice_key.json").read_text(encoding="utf-8"))
    assert (key["n"], len(key["answers"]), key["sure_only"]) == (4, 4, True)       # 6 scored, 2 unsure: 4 sure
    desk["picks"].append(str(every))
    run_job(port, "/api/practice", {"action": "make", "n": 6, "sure_only": False})
    key = json.loads((every / "practice_key.json").read_text(encoding="utf-8"))
    assert (key["n"], key["sure_only"]) == (6, False)
    # the new scorer's own project records the scored set
    mine = tmp_path / "mine"
    shutil.copytree(demo_project, mine)
    score_set(every, change=1)
    select(port, mine)
    desk["picks"].append(str(every))
    status, r = call(port, "POST", "/api/practice", {"action": "add"})
    assert status == 200
    rec = r["result"]
    # every image scored, one neuron-1 call changed from the key (normal or missing, now dim)
    assert (rec["total"], rec["differences"], rec["before_scoring"], rec["same_criteria"]) == (6, 1, True, True)
    assert "scored" not in rec                  # only a partial result says how many were scored
    assert (mine / "practice" / f"{rec['id']}.json").is_file()
    assert "practice result added" in (mine / "log.md").read_text(encoding="utf-8")
    # the set itself can only be scored
    select(port, every)
    status, r = call(port, "POST", "/api/practice", {"action": "make", "n": 2})
    assert status == 400 and "it can only be scored" in r["error"]
    select(port, mine)
    assert call(port, "POST", "/api/practice", {"action": "teach"})[1]["error"] == "unknown practice action"


def test_bleed_through_check_runs_on_the_chosen_folder(desk, monkeypatch, tmp_path):
    from wormscore import bleed as BL
    calls = []
    monkeypatch.setattr(BL, "measure", lambda p, d, kind, log: calls.append((p, d, kind)) or log("measured here"))
    port, project = desk["port"], desk["project"]
    select(port, project)
    status, r = call(port, "POST", "/api/bleed", {"kind": "both"})
    assert (status, r["error"]) == (400, "unknown kind of control")
    assert call(port, "POST", "/api/bleed", {"kind": "identity-only"})[1] == {"ok": False}       # no folder chosen
    assert calls == []
    for kind in ("identity-only", "reporter-only"):
        desk["picks"].append(str(tmp_path / kind))
        status, _, job = run_job(port, "/api/bleed", {"kind": kind})
        assert job["outcome"] == "done" and job["title"] == "Bleed-through check" and "measured here" in job["lines"]
        assert calls[-1] == (project, str(tmp_path / kind), kind)


def test_flat_field_routes_measure_turn_off_or_add_and_rebuild_keeping_codes(desk, monkeypatch, tmp_path):
    from wormscore import flatfield as FF
    from wormscore import pipeline
    calls = []
    monkeypatch.setattr(FF, "measure", lambda p, d, dark, across, between, log: calls.append(("measure", p, d, dark, across, between)))
    monkeypatch.setattr(FF, "turn_off", lambda p, log: calls.append(("off", p)))
    monkeypatch.setattr(FF, "add_sessions", lambda p, d, log: calls.append(("add", p, d)))
    monkeypatch.setattr(pipeline, "prepare", lambda p, **kw: calls.append(("prepare", p, sorted(kw))))
    port, project = desk["port"], desk["project"]
    select(port, project)
    status, r = call(port, "POST", "/api/flat-field", {"action": "set"})
    assert (status, r["error"]) == (400, "Choose what to correct.")
    assert call(port, "POST", "/api/flat-field", {"action": "dim"})[1]["error"] == "unknown flat-field action"
    slides, darks = str(tmp_path / "slides"), str(tmp_path / "darks")
    desk["picks"].append(slides)          # the dark folder is cancelled: nothing runs
    assert call(port, "POST", "/api/flat-field", {"action": "set", "across_field": True, "dark": True})[1] == {"ok": False}
    assert calls == []
    desk["picks"].append(slides)
    status, _, job = run_job(port, "/api/flat-field", {"action": "set", "across_field": True})
    assert job["outcome"] == "done" and "Rebuilding the blind set, keeping its codes..." in job["lines"]
    # a built blind set is rebuilt with prepare(p, log=...): no reassign or add, so the codes are kept
    assert calls == [("measure", project, slides, None, True, False), ("prepare", project, ["log"])]
    calls.clear()
    desk["picks"] += [slides, darks]
    run_job(port, "/api/flat-field", {"action": "set", "between_sessions": True, "dark": True, "across_field": "yes"})
    assert calls == [("measure", project, slides, darks, False, True), ("prepare", project, ["log"])]
    calls.clear()
    status, r = call(port, "POST", "/api/score", {})          # an open scoring window is closed for the rebuild
    assert status == 200 and desk["app"].scoring is not None
    run_job(port, "/api/flat-field", {"action": "off"})
    assert calls == [("off", project), ("prepare", project, ["log"])] and desk["app"].scoring is None
    calls.clear()
    desk["picks"].append(slides)
    status, _, job = run_job(port, "/api/flat-field", {"action": "add"})
    assert job["title"] == "Add slide images" and calls == [("add", project, slides)]      # nothing rebuilt
    calls.clear()
    (project / "key" / "key.csv").unlink()           # no blind set yet: nothing to rebuild
    run_job(port, "/api/flat-field", {"action": "off"})
    assert calls == [("off", project)]


def test_autofluorescence_check_runs_as_a_step(desk, monkeypatch):
    from wormscore import autofluor as AF
    calls = []
    monkeypatch.setattr(AF, "check", lambda p, log: calls.append(p) or log("checked"))
    port, project = desk["port"], desk["project"]
    status, r = call(port, "POST", "/api/autofluor", {})
    assert status == 400 and "Choose a project folder" in r["error"] and calls == []
    select(port, project)
    status, r, job = run_job(port, "/api/autofluor", {})
    assert r == {"ok": True} and job["title"] == "Gut autofluorescence check" and "checked" in job["lines"]
    assert calls == [project]


def test_demo_route_makes_a_simulated_or_real_demo_in_the_chosen_folder(desk, monkeypatch, tmp_path):
    from wormscore import demo, realdemo
    real_make = demo.make_demo
    made, fetched = [], []
    monkeypatch.setattr(demo, "make_demo", lambda d, log: made.append(d) or real_make(d, n_per_group=1, log=log))
    monkeypatch.setattr(realdemo, "make_real_demo", lambda d, log: fetched.append(d))     # never the network
    port = desk["port"]
    assert call(port, "POST", "/api/demo", {})[1] == {"ok": False}
    sim = tmp_path / "sim"
    desk["picks"].append(str(sim))
    status, r, job = run_job(port, "/api/demo", {"real": "yes"})       # only true asks for the real images
    assert job["outcome"] == "done" and made == [str(sim)] and fetched == []
    assert sorted(p.name for p in (sim / "data").glob("*.ome.tif")) == ["demo_control_01.ome.tif", "demo_mutant_01.ome.tif"]
    assert json.loads((sim / "config.json").read_text(encoding="utf-8"))["unblinding"]["min_scored_worms"] == 5
    assert state(port)["project"]["path"] == str(sim)          # the new project is the current one
    real = tmp_path / "real"
    desk["picks"].append(str(real))
    run_job(port, "/api/demo", {"real": True})
    assert fetched == [str(real)] and made == [str(sim)]


def test_open_project_takes_only_a_folder_with_a_config(desk, tmp_path):
    port, project = desk["port"], desk["project"]
    assert call(port, "POST", "/api/open-project", {})[1] == {"ok": False}
    empty = tmp_path / "empty"
    empty.mkdir()
    desk["picks"].append(str(empty))
    status, r = call(port, "POST", "/api/open-project", {})
    assert (status, r["error"]) == (400, f"{empty} has no config.json. Use New project to make one.")
    assert state(port)["project"] is None
    desk["picks"].append(str(project))
    assert call(port, "POST", "/api/open-project", {}) == (200, {"ok": True})
    s = state(port)
    assert s["project"]["path"] == str(project) and s["recent"][0]["path"] == str(project)


def test_theme_is_saved_and_the_page_opens_in_it(desk):
    port = desk["port"]
    assert call(port, "POST", "/api/theme", {"theme": "light"}) == (200, {"ok": True})
    assert home.load_settings()["theme"] == "light"
    assert b'<html lang="en" data-theme="light">' in call(port, "GET", "/")[1]
    assert state(port)["theme"] == "light"
    call(port, "POST", "/api/theme", {"theme": "blue"})            # anything else is dark
    assert home.load_settings()["theme"] == "dark"
    assert b'<html lang="en" data-theme="dark">' in call(port, "GET", "/")[1]


def test_check_now_asks_github_again_and_shows_an_error(desk_upd, monkeypatch):
    port = desk_upd["port"]
    call(port, "POST", "/api/update", {"action": "later"})
    assert state(port)["update"]["show"] is False
    asked = []
    monkeypatch.setattr(U, "check", lambda timeout=5: asked.append(1) or
                        {"version": "9.1.0", "notes": "More", "page": "http://x/p", "asset": None})
    assert call(port, "POST", "/api/update", {"action": "check"}) == (200, {"ok": True})
    u = state(port)["update"]
    assert asked == [1] and u["latest"] == "9.1.0" and u["show"] is True and u["error"] is None
    assert u["can_install"] is False                  # no download for this system in that release

    def offline(timeout=5):
        raise U.UpdateError("Could not reach GitHub.")
    monkeypatch.setattr(U, "check", offline)
    call(port, "POST", "/api/update", {"action": "check"})
    u = state(port)["update"]
    assert u["error"] == "Could not reach GitHub." and u["checking"] is False and u["latest"] == "9.1.0"


def test_go_back_puts_the_previous_version_back_and_skips_this_one(desk_upd, monkeypatch):
    port, app = desk_upd["port"], desk_upd["app"]
    monkeypatch.setattr(U, "previous_version", lambda: None)
    status, r = call(port, "POST", "/api/update", {"action": "rollback"})
    assert (status, r["error"]) == (400, "There is no previous version to go back to.")
    went = []
    monkeypatch.setattr(U, "previous_version", lambda: "1.26.30")
    monkeypatch.setattr(U, "rollback", lambda: went.append(1) or "1.26.30")
    assert call(port, "POST", "/api/update", {"action": "rollback"}) == (200, {"ok": True})
    for _ in range(200):                 # the app waits 2 s so the page can say it is restarting
        if desk_upd["exits"]:
            break
        time.sleep(0.05)
    assert went == [1] and desk_upd["exits"] == [True]
    assert app.upd["message"] == "Going back to wormscore 1.26.30."
    # the older copy should not offer this version again
    assert home.load_settings()["skip_version"] == pyproject_version()


def test_a_second_scorer_package_is_made_and_imported_from_the_home_screen(desk, tmp_path):
    from wormscore import scorers
    port, project = desk["port"], desk["project"]
    select(port, project)
    pkg = tmp_path / "for_sam"
    for bad, msg in (({"scorer": "", "percent": 50}, "short name"), ({"scorer": "Sam", "percent": 0}, "from 1 to 100%"),
                     ({"scorer": "Sam", "percent": True}, "from 1 to 100%")):
        status, r = call(port, "POST", "/api/second-scorer", {"action": "export", **bad})
        assert status == 400 and msg in r["error"]
    desk["picks"].append(str(pkg))
    status, _, job = run_job(port, "/api/second-scorer", {"action": "export", "scorer": " Sam K ", "percent": 50})
    assert job["outcome"] == "done"
    order = json.loads((pkg / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"]
    assert len(order) == 4                      # 50% of 3 images in each of 2 genotypes: round(1.5) = 2 each
    (info,) = scorers.packages(project)
    assert (info["scorer"], info["images"], info["imported"]) == ("Sam K", 4, False)
    assert len(score_package(pkg)) == 4
    desk["picks"].append(str(pkg))
    status, _, job = run_job(port, "/api/second-scorer", {"action": "import"})
    assert job["outcome"] == "done" and job["title"] == "Import second scorer's scores"
    (info,) = scorers.packages(project)
    assert (info["imported"], info["scored"]) == (True, 4)
    own = project / "scorers" / info["id"] / "scoring" / "scores.csv"
    assert own.read_bytes() == (pkg / "scoring" / "scores.csv").read_bytes()
    assert not (project / "scoring" / "scores.csv").exists()      # the primary scores are untouched
    assert "second-scorer scores imported" in (project / "log.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ "Not now" is the default (page)

FAKE_UPDATE = {"kind": "windows", "enabled": True, "checking": False, "error": None, "latest": "9.9.9", "newer": True,
               "show": True, "notes": "- One change", "page": "", "can_install": True, "pip_command": "",
               "phase": None, "frac": None, "message": "", "result": None, "previous": None}


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_not_now_is_the_default_while_a_project_is_between_build_and_unblind(desk, monkeypatch, engine):
    sync_api = pytest.importorskip("playwright.sync_api")
    view = dict(FAKE_UPDATE, warning="Scoring is in progress in Demo.")
    app = desk["app"]
    monkeypatch.setattr(app, "update_view", lambda statuses: dict(view, show=not app.upd["dismissed"]))
    with sync_api.sync_playwright() as p:
        try:
            b = getattr(p, engine).launch()
        except Exception as exc:
            pytest.skip(f"{engine} is not installed for Playwright ({type(exc).__name__})")
        try:
            page = b.new_page(viewport={"width": 1200, "height": 800})
            page.goto(f"http://127.0.0.1:{desk['port']}/")
            page.wait_for_selector("#updModal:not([hidden]) .ud-foot")
            focused = page.evaluate("[document.activeElement.textContent, document.activeElement.className]")
            assert focused == ["Not now", "primary"]
            update = page.get_by_role("button", name="Update anyway")
            assert update.is_disabled() and "primary" not in update.get_attribute("class")
            page.keyboard.press("Enter")                   # the default answer
            page.wait_for_function("document.querySelector('#updModal').hidden")
            assert app.upd["dismissed"] is True
            # without a project in progress, updating is the default
            view["warning"] = ""
            app.upd["dismissed"] = False
            page.reload()
            page.wait_for_selector("#updModal:not([hidden]) .ud-foot")
            assert page.evaluate("document.activeElement.textContent") == "Update and restart"
        finally:
            b.close()


# ------------------------------------------------------------------ the command line

def test_init_writes_the_template_and_never_overwrites(tmp_path, capsys):
    proj = tmp_path / "new"
    cli.main(["init", str(proj), "--name", "Lab X"])
    raw = json.loads((proj / "config.json").read_text(encoding="utf-8"))
    assert raw["project_name"] == "Lab X"
    assert raw["sources"][0]["genotypes"] == [{"match": "*control*", "genotype": "control"},
                                              {"match": "*mutant*", "genotype": "mutant"}]
    assert (raw["scoring"]["calls"], raw["scoring"]["defect_calls"]) == (["on", "dim", "off"], ["dim", "off"])
    assert "Edit 'sources'" in capsys.readouterr().out
    before = (proj / "config.json").read_bytes()
    with pytest.raises(SystemExit, match="already exists; not overwriting"):
        cli.main(["init", str(proj), "--name", "Other"])
    assert (proj / "config.json").read_bytes() == before


def test_demo_inventory_prepare_and_add_new_images_by_command(tmp_path, capsys):
    proj = tmp_path / "p"
    cli.main(["demo", str(proj), "--n", "1"])
    assert sorted(p.name for p in (proj / "data").glob("*.tif")) == ["demo_control_01.ome.tif", "demo_mutant_01.ome.tif"]
    assert tifffile.imread(proj / "data" / "demo_mutant_01.ome.tif").shape[0] == 2       # GFP and brightfield
    assert "wormscore inventory" in capsys.readouterr().out
    cli.main(["inventory", str(proj)])
    assert sorted((r["file"], r["genotype"]) for r in read_csv(proj / "outputs" / "inventory.csv")) == \
        [("demo_control_01.ome.tif", "control"), ("demo_mutant_01.ome.tif", "mutant")]
    cli.main(["prepare", str(proj)])
    first = {r["code"]: r["file"] for r in read_csv(proj / "key" / "key.csv")}
    assert sorted(first.values()) == ["demo_control_01.ome.tif", "demo_mutant_01.ome.tif"]
    # a third image (the second mutant of a bigger demo, so not a copy of one already coded)
    more = tmp_path / "more"
    cli.main(["demo", str(more), "--n", "2"])
    shutil.copy2(more / "data" / "demo_mutant_02.ome.tif", proj / "data")
    cli.main(["inventory", str(proj)])
    cli.main(["prepare", str(proj), "--add-new-images"])
    now = {r["code"]: r["file"] for r in read_csv(proj / "key" / "key.csv")}
    assert len(now) == 3 and {c: now[c] for c in first} == first           # the old codes are kept
    (new_code,) = set(now) - set(first)
    assert now[new_code] == "demo_mutant_02.ome.tif"
    # once a score is saved, new codes are refused
    write_scores(proj, [{"code": new_code, "usable": "no"}])
    with pytest.raises(SystemExit, match="Refusing to reassign codes"):
        cli.main(["prepare", str(proj), "--reassign-codes"])
    assert {r["code"]: r["file"] for r in read_csv(proj / "key" / "key.csv")} == now


def test_reassign_codes_by_command_gives_new_codes_before_scoring(fresh_project):
    seed = fresh_project / "key" / "seed.txt"
    before, old_seed = {r["file"]: r["code"] for r in read_csv(fresh_project / "key" / "key.csv")}, seed.read_text()
    cli.main(["prepare", str(fresh_project)])
    assert {r["file"]: r["code"] for r in read_csv(fresh_project / "key" / "key.csv")} == before
    assert seed.read_text() == old_seed
    cli.main(["prepare", str(fresh_project), "--reassign-codes"])
    after = {r["file"]: r["code"] for r in read_csv(fresh_project / "key" / "key.csv")}
    # a new random seed (the same order again has a chance of 1 in 6! = 720, so the codes are not compared)
    assert set(after) == set(before) and sorted(after.values()) == sorted(before.values())
    assert seed.read_text() != old_seed


def test_demo_with_an_identity_channel_and_the_real_demo_by_command(tmp_path, monkeypatch):
    from wormscore import realdemo
    proj = tmp_path / "ident"
    cli.main(["demo", str(proj), "--n", "1", "--identity"])
    assert json.loads((proj / "config.json").read_text(encoding="utf-8"))["identity"] == {"preset": "mCherry"}
    assert tifffile.imread(proj / "data" / "demo_control_01.ome.tif").shape[0] == 3      # GFP, mCherry, brightfield
    got = []
    monkeypatch.setattr(realdemo, "make_real_demo", lambda project: got.append(project))      # never the network
    cli.main(["demo", str(tmp_path / "real"), "--real"])
    assert got == [str(tmp_path / "real")]


def test_app_and_browse_commands_pass_the_port_and_the_browser_choice(monkeypatch, tmp_path):
    from wormscore import browse, server
    got = []
    monkeypatch.setattr(server, "serve", lambda project, port, open_browser: got.append(("app", project, port, open_browser)))
    monkeypatch.setattr(browse, "serve", lambda project, port, open_browser: got.append(("browse", project, port, open_browser)))
    cli.main(["app", "P", "--port", "9001", "--no-browser"])
    cli.main(["app", "P"])
    cli.main(["browse", "Q", "--port", "9002"])
    assert got == [("app", "P", 9001, False), ("app", "P", 8765, True), ("browse", "Q", 9002, True)]


def test_a_missing_config_is_a_plain_message(tmp_path):
    with pytest.raises(SystemExit, match=r"No config.json in .*Run 'wormscore init"):
        cli.main(["inventory", str(tmp_path)])


def test_unblind_command_needs_the_finished_flag_and_the_override_below_the_minimum(fresh_project):
    score_one(fresh_project)
    with pytest.raises(SystemExit, match="Confirm you have finished scoring"):
        cli.main(["unblind", str(fresh_project)])
    with pytest.raises(SystemExit, match="Only 1 images scored; the project plan says at least 5"):
        cli.main(["unblind", str(fresh_project), "--i-have-finished-scoring"])
    assert not (fresh_project / "outputs" / "unblinded").exists()
    cli.main(["unblind", str(fresh_project), "--i-have-finished-scoring", "--anyway"])
    assert (fresh_project / "outputs" / "unblinded" / "summary.txt").is_file()
    assert "- 1 images scored at unblinding (below the planned minimum; override used)" in \
        last_section(fresh_project, "unblinded")


def test_export_and_import_scorer_commands(fresh_project, tmp_path, capsys):
    from wormscore import scorers
    pkg = tmp_path / "for_sam"
    with pytest.raises(SystemExit):
        cli.main(["export-scorer", str(fresh_project), str(pkg), "--scorer", "Sam", "--percent", "0"])
    cli.main(["export-scorer", str(fresh_project), str(pkg), "--scorer", "Sam", "--percent", "50"])
    assert f"Give {pkg} to Sam" in capsys.readouterr().out
    order = json.loads((pkg / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"]
    assert len(order) == 4                       # 50% of 3 images in each of 2 genotypes: 2 + 2
    pkg30 = tmp_path / "for_kim"
    cli.main(["export-scorer", str(fresh_project), str(pkg30), "--scorer", "Kim"])
    # the default 30%: round(0.3 * 3) = 1 image of each genotype
    assert len(json.loads((pkg30 / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"]) == 2
    score_package(pkg)
    cli.main(["import-scorer", str(fresh_project), str(pkg)])
    sam = next(p for p in scorers.packages(fresh_project) if p["scorer"] == "Sam")
    assert (sam["imported"], sam["scored"], sam["images"]) == (True, 4, 4)
    assert "second-scorer scores imported" in (fresh_project / "log.md").read_text(encoding="utf-8")


def test_make_and_add_practice_commands(fresh_project, demo_project, tmp_path, capsys):
    unblind_all(fresh_project, unsure=2)
    sure, every = tmp_path / "sure", tmp_path / "every"
    cli.main(["make-practice", str(fresh_project), str(sure), "--n", "6"])
    key = json.loads((sure / "practice_key.json").read_text(encoding="utf-8"))
    assert (key["n"], key["sure_only"]) == (4, True)              # 6 scored, 2 not marked sure
    assert f"wormscore add-practice <their project> {sure}" in capsys.readouterr().out
    cli.main(["make-practice", str(fresh_project), str(every), "--n", "5", "--any-confidence"])
    key = json.loads((every / "practice_key.json").read_text(encoding="utf-8"))
    assert (key["n"], key["sure_only"]) == (5, False)
    mine = tmp_path / "mine"
    shutil.copytree(demo_project, mine)
    score_set(every)
    cli.main(["add-practice", str(mine), str(every)])
    (rec,) = list((mine / "practice").glob("*.json"))
    assert json.loads(rec.read_text(encoding="utf-8"))["key_sha256"] == key["sha256"]
    assert "practice result added" in (mine / "log.md").read_text(encoding="utf-8")


@pytest.fixture
def no_net(monkeypatch, tmp_path):
    """The update command with GitHub, the install kind and the home settings replaced."""
    monkeypatch.setattr(home, "SETTINGS", tmp_path / "settings.json")
    got = {"install": [], "rollback": []}
    monkeypatch.setattr(U, "install", lambda info, say, relaunch: got["install"].append((info["version"], relaunch)))
    monkeypatch.setattr(U, "rollback", lambda relaunch: got["rollback"].append(relaunch) or "1.26.30")
    monkeypatch.setattr(U, "install_kind", lambda: "windows")
    return got


def test_update_command_reports_installs_and_goes_back(no_net, monkeypatch, fresh_project, capsys):
    newest = {"version": wormscore.__version__}
    monkeypatch.setattr(U, "check", lambda timeout: dict(newest))
    cli.main(["update"])
    assert capsys.readouterr().out == f"wormscore {pyproject_version()} is the latest version.\n"
    newest["version"] = "99.0.0"
    cli.main(["update"])
    assert capsys.readouterr().out.endswith("Install it with:  wormscore update --install\n")
    monkeypatch.setattr(U, "install_kind", lambda: "pip")
    cli.main(["update", "--install"])
    assert f"Update it with:  {U.PIP_COMMAND}" in capsys.readouterr().out and no_net["install"] == []
    monkeypatch.setattr(U, "install_kind", lambda: "windows")
    home.SETTINGS.write_text(json.dumps({"project": str(fresh_project), "recent": [str(fresh_project)]}), encoding="utf-8")
    with pytest.raises(SystemExit, match="two wormscore versions.* Add --anyway to update now."):
        cli.main(["update", "--install"])        # a blind set is built and not unblinded
    assert no_net["install"] == []
    cli.main(["update", "--install", "--anyway"])
    assert no_net["install"] == [("99.0.0", False)]
    cli.main(["update", "--rollback"])
    assert no_net["rollback"] == [False]
    assert capsys.readouterr().out.endswith("wormscore 1.26.30 is put back when this command ends.\n")

    def offline(timeout):
        raise U.UpdateError("Could not reach GitHub.")
    monkeypatch.setattr(U, "check", offline)
    with pytest.raises(SystemExit, match="^Could not reach GitHub.$"):
        cli.main(["update"])


# ------------------------------------------------------------------ copy with checksums

def tree(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_copy_verified_copies_every_file_read_only_with_its_time(tmp_path):
    from wormscore.copydata import copy_verified
    src = tmp_path / "src"
    (src / "a" / "b").mkdir(parents=True)
    files = {"x.tif": b"\x00\x01" * 100, ".hidden": b"h", "a/y.lif": b"lif", "a/b/z.czi": b""}
    for rel, data in files.items():
        (src / rel).write_bytes(data)
    old = 1_600_000_000                           # 2020-09-13
    import os
    os.utime(src / "a" / "y.lif", (old, old))
    said = []
    dst = tmp_path / "dst"
    assert copy_verified(src, dst, log=said.append) == 4
    assert tree(dst) == files
    assert said[-1] == f"All 4 files copied to {dst} and verified by SHA-256. Copies are read-only."
    assert said[0] == "copied and checked 4/4"
    assert int((dst / "a" / "y.lif").stat().st_mtime) == old
    assert all(not (p.stat().st_mode & stat.S_IWRITE) for p in dst.rglob("*") if p.is_file())
    assert all(p.stat().st_mode & stat.S_IWRITE for p in src.rglob("*") if p.is_file())   # the source is untouched
    # copying again over the read-only copies works and picks up a changed file
    (src / "x.tif").write_bytes(b"new")
    assert copy_verified(src, dst, log=said.append) == 4
    assert (dst / "x.tif").read_bytes() == b"new"
    for p in dst.rglob("*"):
        if p.is_file():
            p.chmod(stat.S_IWRITE | stat.S_IREAD)


def test_copy_verified_says_every_25_files_and_stops_on_a_mismatch(tmp_path, monkeypatch):
    from wormscore import copydata
    src = tmp_path / "src"
    src.mkdir()
    for i in range(30):
        (src / f"f{i:02d}.txt").write_text(str(i))
    said = []
    copydata.copy_verified(src, tmp_path / "ok", log=said.append)
    assert said[:2] == ["copied and checked 25/30", "copied and checked 30/30"]
    with pytest.raises(SystemExit, match="is not a folder"):
        copydata.copy_verified(src / "f00.txt", tmp_path / "x", log=said.append)
    # a copy whose checksum differs from its original is reported, never called verified
    real = copydata.sha256
    monkeypatch.setattr(copydata, "sha256", lambda p: "0" if "bad" in str(p) and "f03" in str(p) else real(p))
    said.clear()
    with pytest.raises(SystemExit, match=r"^1 files did not match after copying: \['.*f03.txt'\]$"):
        copydata.copy_verified(src, tmp_path / "bad", log=said.append)
    assert not any("verified" in s for s in said)
    for folder in (tmp_path / "ok", tmp_path / "bad"):
        for p in folder.rglob("*"):
            p.chmod(stat.S_IWRITE | stat.S_IREAD)


def test_copy_command(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    (src / "one.tif").write_bytes(b"1")
    cli.main(["copy", str(src), str(tmp_path / "dst")])
    assert (tmp_path / "dst" / "one.tif").read_bytes() == b"1"
    assert "All 1 files copied" in capsys.readouterr().out
    (tmp_path / "dst" / "one.tif").chmod(stat.S_IWRITE | stat.S_IREAD)


# ------------------------------------------------------------------ config.check

def good_raw():
    """Settings that use most optional rules and pass config.check."""
    return {
        "scoring": {
            "neuron_questions": [
                {"id": "axon", "label": "Axon short?", "options": ["yes", "no", "can't tell"], "required": True,
                 "skip_when_calls": ["missing"]},
                {"id": "branch", "label": "Extra branch?", "options": ["yes", "no"]},
                {"id": "dl", "label": "Dendrite length", "type": "scale", "options": ["full", "partial", "short", "can't tell"],
                 "cant_tell": "can't tell"}],
            "animal_questions": [{"id": "healthy", "label": "Healthy?", "options": ["yes", "no"], "required": False},
                                 {"id": "puncta", "label": "Puncta", "type": "count", "options": ["0", "1", "2", "3+"]}],
        },
        "unblinding": {
            "question_outcomes": [{"name": "axon defect", "questions": ["axon"], "defect_answers": ["yes"],
                                   "unclear_answers": ["can't tell"], "not_visible_calls": ["missing"],
                                   "unclear": "exclude_animal"}],
            "rank_outcomes": [{"name": "dendrite length", "question": "dl", "rollup": "worst", "unclear": "exclude_neuron"},
                              {"name": "puncta", "question": "puncta", "cutoff": 1}],
            "interaction": {"single_a": "a", "single_b": "b", "double": "ab", "outcome": "axon defect",
                            "expected_direction": "higher", "model": "additive", "test": "likelihood_ratio"},
            "primary_outcome": "axon defect",
            "comparisons": [["a", "b"], ("a", "ab")],
            "alternative": "greater",
            "secondary_defect_calls": ["missing"],
            "allow_cross_microscope": ["calls", "axon defect"],
        },
        "marker": {"emission_nm": [500, 550], "color": [0, 1, 0]},
        "identity": {"preset": "mCherry", "color": [1, 0, 1], "emission_nm": [595, 645]},
        "sources": [{"name": "ij", "path": ".", "imagej_tiff": {"channels": ["marker", "identity", "brightfield", "other"]}}],
        "reliability": {"repeat_fraction": 0.1, "extra_statistics": True, "call_weights": "quadratic"},
    }


def cfg_of(raw):
    return C.apply_identity(C.merge(C.DEFAULTS, raw), raw.get("identity"))


def un(r):
    return r["unblinding"]


def nq(r, qid):
    return next(q for q in r["scoring"]["neuron_questions"] if q["id"] == qid)


def aq(r, qid):
    return next(q for q in r["scoring"]["animal_questions"] if q["id"] == qid)


def ro(r, name):
    return next(x for x in un(r)["rank_outcomes"] if x["name"] == name)


def imagej(r, chans):
    r["sources"][0]["imagej_tiff"] = chans


CONFIG_REFUSALS = [
    # question_outcomes (config.check)
    ("outcome named calls", lambda r: un(r)["question_outcomes"][0].update(name="calls"),
     "question_outcomes: each entry needs a unique 'name' other than 'calls' (got 'calls')."),
    ("outcome without a name", lambda r: un(r)["question_outcomes"][0].pop("name"),
     "question_outcomes: each entry needs a unique 'name' other than 'calls' (got '')."),
    ("two outcomes with one name", lambda r: un(r)["question_outcomes"].append(
        {"name": "axon defect", "questions": ["branch"], "defect_answers": ["yes"]}),
     "question_outcomes: each entry needs a unique 'name' other than 'calls' (got 'axon defect')."),
    ("outcome without defect answers", lambda r: un(r)["question_outcomes"][0].update(defect_answers=[]),
     "question_outcomes 'axon defect': set 'questions' and 'defect_answers'."),
    ("outcome without questions", lambda r: un(r)["question_outcomes"][0].pop("questions"),
     "question_outcomes 'axon defect': set 'questions' and 'defect_answers'."),
    ("outcome unclear rule", lambda r: un(r)["question_outcomes"][0].update(unclear="drop"),
     "question_outcomes 'axon defect': 'unclear' must be exclude_neuron or exclude_animal."),
    # neuron questions
    ("neuron question required as text", lambda r: nq(r, "branch").update(required="yes"),
     "neuron question 'branch': required must be true or false."),
    ("skip call that is not a call", lambda r: nq(r, "branch").update(skip_when_calls=["faint"]),
     "neuron question 'branch': skip_when_calls must be a list of scoring.calls."),
    ("skip calls as text", lambda r: nq(r, "branch").update(skip_when_calls="missing"),
     "neuron question 'branch': skip_when_calls must be a list of scoring.calls."),
    # primary outcome
    ("unknown primary outcome", lambda r: un(r).update(primary_outcome="nothing"),
     "primary_outcome must be 'calls', a question_outcomes name or a rank_outcomes name."),
    # interaction
    ("interaction without single_b", lambda r: un(r)["interaction"].pop("single_b"),
     "interaction: set 'single_b' to a genotype name."),
    ("interaction with an empty double", lambda r: un(r)["interaction"].update(double=""),
     "interaction: set 'double' to a genotype name."),
    ("interaction on an unknown outcome", lambda r: un(r)["interaction"].update(outcome="brightness"),
     "interaction: outcome must be 'calls' or a question_outcomes name."),
    ("interaction direction", lambda r: un(r)["interaction"].update(expected_direction="up"),
     "interaction: expected_direction must be 'higher', 'lower' or left out."),
    # calls, alternative, comparisons
    ("defect call that is not a call", lambda r: r["scoring"].update(defect_calls=["dim", "faint"]),
     "scoring.defect_calls: ['faint'] are not in scoring.calls."),
    ("unknown alternative", lambda r: un(r).update(alternative="bigger"),
     "alternative must be one of two-sided, greater, less."),
    ("comparison of three", lambda r: un(r).update(comparisons=[["a", "b", "ab"]]),
     "comparisons: each entry must be a pair [genotype_a, genotype_b]."),
    ("comparison as text", lambda r: un(r).update(comparisons=["ab"]),
     "comparisons: each entry must be a pair [genotype_a, genotype_b]."),
    # ImageJ TIFF channels
    ("two brightfield channels", lambda r: imagej(r, {"channels": ["marker", "brightfield", "brightfield"]}),
     "source 'ij': imagej_tiff channels need exactly one \"marker\", and at most one \"identity\" and one \"brightfield\"."),
    ("two identity channels", lambda r: imagej(r, {"channels": ["marker", "identity", "identity"]}),
     "source 'ij': imagej_tiff channels need exactly one \"marker\""),
    ("no marker channel", lambda r: imagej(r, {"channels": ["other", "brightfield"]}),
     "source 'ij': imagej_tiff channels need exactly one \"marker\""),
    ("two marker channels", lambda r: imagej(r, {"channels": ["marker", "marker"]}),
     "source 'ij': imagej_tiff channels need exactly one \"marker\""),
    ("no channels", lambda r: imagej(r, {"channels": []}),
     "source 'ij': imagej_tiff needs \"channels\", a list of \"marker\", \"identity\", \"brightfield\" or \"other\""),
    ("unknown channel", lambda r: imagej(r, {"channels": ["marker", "red"]}), "source 'ij': imagej_tiff needs \"channels\""),
    ("channels not in an object", lambda r: imagej(r, ["marker"]), "source 'ij': imagej_tiff needs \"channels\""),
    # marker and identity
    ("marker emission high below low", lambda r: r["marker"].update(emission_nm=[550, 500]),
     "marker.emission_nm must be [low, high] in nm, for example [500, 550]."),
    ("marker emission one number", lambda r: r["marker"].update(emission_nm=[500]), "marker.emission_nm must be [low, high]"),
    ("marker color black", lambda r: r["marker"].update(color=[0, 0, 0]),
     "marker.color must be [red, green, blue] with values from 0 to 1, for example [1, 0, 1]."),
    ("marker color above 1", lambda r: r["marker"].update(color=[0, 2, 0]), "marker.color must be [red, green, blue]"),
    ("identity color above 1", lambda r: r["identity"].update(color=[1, 2, 0]), "identity.color must be [red, green, blue]"),
    ("identity emission as text", lambda r: r["identity"].update(emission_nm="590"), "identity.emission_nm must be [low, high]"),
    ("second identity channel setting", lambda r: r.update(identity=[r["identity"], {"preset": "BFP", "colour": [0, 0, 1]}]),
     "identity channel 2: unknown setting(s) ['colour']."),
    # animal, side and scale or count questions (ranks.check)
    ("animal questions not a list", lambda r: r["scoring"].update(animal_questions={"id": "x"}),
     "scoring.animal_questions must be a list."),
    ("side questions not a list", lambda r: r["scoring"].update(side_questions="left"),
     "scoring.side_questions must be a list."),
    ("animal question with one answer", lambda r: aq(r, "healthy").update(options=["yes"]),
     "Each animal question needs an 'id' and at least two 'options'."),
    ("side question without an id", lambda r: r["scoring"].update(side_questions=[{"label": "x", "options": ["yes", "no"]}]),
     "Each side question needs an 'id' and at least two 'options'."),
    ("unknown question type", lambda r: nq(r, "branch").update(type="ordinal"),
     "question 'branch': type must be \"scale\" or \"count\" (or left out)."),
    ("can't tell not an answer", lambda r: nq(r, "dl").update(cant_tell="unsure"),
     "question 'dl': cant_tell must be one of its options."),
    ("can't tell not an answer, no rank outcome", lambda r: nq(r, "branch").update(cant_tell="unsure"),
     "question 'branch': cant_tell must be one of its options."),
    ("animal question required as text", lambda r: aq(r, "healthy").update(required="no"),
     "animal question 'healthy': required must be true or false."),
    ("rank outcomes not a list", lambda r: un(r).update(rank_outcomes={"name": "x"}), "rank_outcomes must be a list."),
    ("rank outcome named calls", lambda r: ro(r, "puncta").update(name="calls"),
     "rank_outcomes: each entry needs a unique 'name' other than 'calls' and the question_outcomes names (got 'calls')."),
    ("two rank outcomes with one name", lambda r: ro(r, "puncta").update(name="dendrite length"),
     "rank_outcomes: each entry needs a unique 'name' other than 'calls' and the question_outcomes names "
     "(got 'dendrite length')."),
    ("rank outcome on an unknown question", lambda r: ro(r, "puncta").update(question="nope"),
     "rank_outcomes 'puncta': no question with id 'nope'."),
    ("rank outcome on a yes/no question", lambda r: ro(r, "puncta").update(question="healthy"),
     "rank_outcomes 'puncta': question 'healthy' must have type \"scale\" or \"count\"."),
    ("rank unclear answer not an answer", lambda r: ro(r, "dendrite length").update(unclear_answers=["unsure"]),
     "rank_outcomes 'dendrite length': unclear_answers ['unsure'] are not options of question 'dl'."),
    ("scale with one level", lambda r: nq(r, "dl").update(options=["full", "can't tell"]),
     "rank_outcomes 'dendrite length': question 'dl' needs at least two levels."),
    ("count levels with a gap after unclear answers", lambda r: ro(r, "puncta").update(unclear_answers=["1"]),
     "rank_outcomes 'puncta': count answers must be whole numbers going up by one"),
    ("rank unclear rule", lambda r: ro(r, "dendrite length").update(unclear="drop"),
     "rank_outcomes 'dendrite length': 'unclear' must be exclude_neuron or exclude_animal."),
    ("count cutoff 0", lambda r: ro(r, "puncta").update(cutoff=0),
     "rank_outcomes 'puncta': cutoff for a count must be a whole number of 1 or more."),
    ("count cutoff true", lambda r: ro(r, "puncta").update(cutoff=True),
     "rank_outcomes 'puncta': cutoff for a count must be a whole number of 1 or more."),
    ("count cutoff as text", lambda r: ro(r, "puncta").update(cutoff="2"),
     "rank_outcomes 'puncta': cutoff for a count must be a whole number of 1 or more."),
    ("unknown rank setting", lambda r: ro(r, "dendrite length").update(direction="lower"),
     "rank_outcomes 'dendrite length': unknown setting(s) ['direction']."),
]


def test_the_settings_used_by_the_refusal_cases_pass():
    C.check(cfg_of(good_raw()))
    for primary in ("calls", "dendrite length", "puncta", ""):       # every kind of outcome can be primary
        r = good_raw()
        un(r)["primary_outcome"] = primary
        C.check(cfg_of(r))
    r = good_raw()
    un(r)["alternative"], un(r)["interaction"]["expected_direction"] = "two-sided", ""
    un(r)["interaction"].pop("test")
    C.check(cfg_of(r))


@pytest.mark.parametrize("change, message", [c[1:] for c in CONFIG_REFUSALS], ids=[c[0] for c in CONFIG_REFUSALS])
def test_config_check_refuses(change, message):
    raw = good_raw()
    change(raw)
    with pytest.raises(SystemExit) as stop:
        C.check(cfg_of(raw))
    assert str(stop.value).startswith(message)


# ------------------------------------------------------------------ the score form builder

def builder_model():
    """A blank form with one yes/no question for each neuron, not analysed."""
    m = S.preset_model("blank")
    m["questions"] = [{"label": "Extra branch?", "type": "yesno", "ask": "neuron", "cant_tell": "", "defect": [],
                       "required": False, "skip_when": [], "outcome": "", "defs": {}}]
    return m


def q0(m):
    return m["questions"][0]


def count_q(m, **kw):
    m["questions"] = [{"label": "Cells", "type": "count", "ask": "neuron", "count": {"min": 0, "max": 3, "top": True},
                       "cant_tell": "", "defect": [], "required": False, "skip_when": [], "outcome": "cells",
                       "rollup": "sum", "cutoff": "1", "defs": {}} | kw]


def yes_no(i, ask="neuron"):
    return {"label": f"Question {i}?", "type": "yesno", "ask": ask, "cant_tell": "", "defect": [], "required": False,
            "skip_when": [], "outcome": ""}


def scale(n):
    return {"label": "Score", "type": "scale", "ask": "neuron", "options": [f"level {i}" for i in range(n)],
            "cant_tell": "", "required": False, "skip_when": [], "outcome": ""}


BUILDER_REFUSALS = [
    ("no form", lambda m: "x", "No scoring criteria were sent."),
    ("nine neurons", lambda m: m.update(neurons=[f"N{i}" for i in range(9)]), "At most 8 neurons per image."),
    ("no neuron", lambda m: m.update(neurons=[]), "Neuron: give at least 1."),
    ("calls not a list", lambda m: m.update(calls="seen"), "Calls: expected a list."),
    ("questions not a list", lambda m: m.update(questions={"a": 1}), "Questions: expected a list."),
    ("thirteen questions per neuron", lambda m: m.update(questions=[yes_no(i) for i in range(13)]),
     "At most 12 questions per neuron."),
    ("thirteen questions per animal", lambda m: m.update(questions=[yes_no(i, "animal") for i in range(13)]),
     "At most 12 questions per animal."),
    ("a question not filled in", lambda m: m["questions"].append("x"), "Question 2 is not filled in."),
    ("a question without words", lambda m: q0(m).update(label="  "), "Question 1: the question is empty."),
    ("a question that is not text", lambda m: q0(m).update(label=5), "Question 1: the question must be text."),
    ("unknown question type", lambda m: q0(m).update(type="free text"),
     "Question \"Extra branch?\": pick Yes / No, Choice, Scale or Count."),
    ("count bounds not numbers", lambda m: count_q(m, count={"min": "a", "max": 3}),
     "Question \"Cells\": give the lowest and highest count as whole numbers."),
    ("count below 0", lambda m: count_q(m, count={"min": -1, "max": 3}),
     "Question \"Cells\": the highest count must be above the lowest, and the lowest 0 or more."),
    ("scale of 22 levels", lambda m: m.update(questions=[scale(22)]), "Question \"Score\": at most 21 levels."),
    ("can't tell is an answer", lambda m: q0(m).update(cant_tell="Yes"),
     "Question \"Extra branch?\": the can't tell answer is also one of the answers."),
    ("defect not an answer", lambda m: q0(m).update(defect=["maybe"], outcome="branch"),
     "Question \"Extra branch?\": a defect answer is not one of its answers."),
    ("defects not a list", lambda m: q0(m).update(defect={"yes": True}, outcome="branch"),
     "Question \"Extra branch?\": a defect answer is not one of its answers."),
    ("skip call not a call", lambda m: q0(m).update(skip_when=["faint"]),
     "Question \"Extra branch?\": a skip call is not one of the calls."),
    ("required as text", lambda m: q0(m).update(required="yes"), "Question \"Extra branch?\": required must be true or false."),
    ("count cutoff 0", lambda m: count_q(m, cutoff="0"), "Question \"Cells\": the cutoff must be a whole number of 1 or more."),
    ("count cutoff not a number", lambda m: count_q(m, cutoff="two"),
     "Question \"Cells\": the cutoff must be a whole number of 1 or more."),
    ("no unusable reason", lambda m: m.update(unusable_reasons=[]), "Unusable reason: give at least 1."),
    ("count question without words", lambda m: m.update(count={"label": "", "options": ["0", "1"]}),
     "The count question is empty."),
    ("one count answer", lambda m: m.update(count={"label": "Cells", "options": ["0"]}), "Count answer: give at least 2."),
    ("rule too long", lambda m: m.update(rules=["x" * 501]), "Rule 1 is longer than 500 characters."),
    ("criteria name too long", lambda m: m.update(source={"name": "n" * 81}), "The criteria's name is longer than 80 characters."),
]


def test_the_forms_used_by_the_builder_refusal_cases_pass():
    S.clean(builder_model())
    for edge in (lambda m: m.update(neurons=[f"N{i}" for i in range(8)]),       # the limits themselves are allowed
                 lambda m: m.update(questions=[yes_no(i) for i in range(12)] + [yes_no(i, "animal") for i in range(12)]),
                 lambda m: m.update(questions=[scale(21)]),
                 lambda m: count_q(m),
                 lambda m: count_q(m, count={"min": 0, "max": 20, "top": False}),
                 lambda m: q0(m).update(defect=["yes"], outcome="branch", skip_when=["not seen"], required=True),
                 lambda m: m.update(count={"label": "Cells", "options": []}, rules=["x" * 500, "x" * 500]),
                 lambda m: m.update(source={"name": "n" * 80})):
        m = builder_model()
        edge(m)
        S.clean(m)


@pytest.mark.parametrize("change, message", [c[1:] for c in BUILDER_REFUSALS], ids=[c[0] for c in BUILDER_REFUSALS])
def test_builder_refuses(change, message):
    m = builder_model()
    m = change(m) or m
    with pytest.raises(ValueError) as stop:
        S.clean(m)
    assert str(stop.value).startswith(message)


# ------------------------------------------------------------------ criteria files

@pytest.fixture
def exported(fresh_project, tmp_path):
    m, path = with_definitions(fresh_project)
    return m, json.loads(F.export(fresh_project, m, "Lab A")[1]), other_project(tmp_path)


def test_criteria_files_that_cannot_be_read_are_refused_before_anything_is_written(exported):
    m, doc, other = exported
    (image,) = doc["images"]
    cases = [
        (None, "That file is too large to be a criteria file."),
        # 60 MB = 60 * 1024 * 1024 = 62,914,560 characters: one more is refused unread
        (" " * 62_914_561, "That file is too large to be a criteria file."),
        (json.dumps([doc]), "That file is not a wormscore criteria file. Criteria files end in .wormscore-criteria.json."),
        (json.dumps(dict(doc, format_version="1")), "That criteria file was made by a newer wormscore."),
        (json.dumps(dict(doc, images=[1])), "The criteria file's images could not be read."),
        (json.dumps(dict(doc, images={f"criteria/{i:016x}.png": "" for i in range(101)})),
         "The criteria file's images could not be read."),
        (json.dumps({k: v for k, v in doc.items() if k != "criteria"}), "The criteria file has no criteria in it."),
        (json.dumps(dict(doc, images={image: "bm90IGFuIGltYWdl"})), "criteria/"),     # "not an image" in base64
        (json.dumps(dict(doc, name="")), "The name is empty."),
        (json.dumps({k: v for k, v in doc.items() if k != "name"}), "The name is empty."),
        (json.dumps(dict(doc, version="v" * 21)), "The version is longer than 20 characters."),
        (json.dumps(dict(doc, citation="c" * 301)), "The citation is longer than 300 characters."),
    ]
    for text, message in cases:
        with pytest.raises(ValueError) as stop:
            F.load(other, text)
        assert str(stop.value).startswith(message), (message, str(stop.value))
        assert not (other / "criteria").exists(), message
    with pytest.raises(ValueError, match="is not a PNG or JPEG image"):
        F.load(other, json.dumps(dict(doc, images={image: "bm90IGFuIGltYWdl"})))
    # the limits themselves are allowed: 100 images, a 20-character version, a 300-character citation
    got = F.load(other, json.dumps(dict(doc, version="v" * 20, citation="c" * 300)))
    assert got["source"]["version"] == "v" * 20 and len(got["source"]["citation"]) == 300


def test_criteria_export_refuses_a_missing_image_and_long_names(exported, fresh_project):
    m, doc, other = exported
    for kw, message in (({"version": "v" * 21}, "The version is longer than 20 characters."),
                        ({"citation": "c" * 301}, "The citation is longer than 300 characters."),
                        ({"name": "n" * 81}, "The name is longer than 80 characters.")):
        with pytest.raises(ValueError) as stop:
            F.export(fresh_project, m, **({"name": "Lab A"} | kw))
        assert str(stop.value) == message
    (image,) = doc["images"]
    (fresh_project / image).unlink()
    with pytest.raises(ValueError) as stop:
        F.export(fresh_project, m, "Lab A")
    assert str(stop.value) == f"The reference image {image} is not in this project's criteria folder. Add it again first."


# ------------------------------------------------------------------ a window of another project

@pytest.mark.skipif(sys.platform != "win32", reason="the reset that loses the answer is how Windows handles it")
def test_a_save_from_another_projects_window_gets_its_answer_when_the_body_comes_late(fresh_project):
    """http.client (and a browser under load) send the headers and the body apart. The server answers 409 as soon as
    it has read the headers and closes with the body unread; Windows then resets the connection and the answer is
    lost (ConnectionAbortedError, WinError 10053). This is why test_app.py::test_window_from_another_project_cannot_save
    aborted when many test runs shared the computer."""
    import threading
    from wormscore.server import make_server
    srv = make_server(fresh_project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    body = json.dumps({"usable": "no"}).encode()
    head = (f"POST /api/worm/W0001/score HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\n"
            f"X-Wormscore-Project: {'0' * 16}\r\nContent-Length: {len(body)}\r\n\r\n").encode()
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
            s.sendall(head)
            time.sleep(0.1)            # the sender is slower than the server, as a busy computer makes it
            s.sendall(body)
            time.sleep(0.1)
            answer = b""
            while chunk := s.recv(65536):
                answer += chunk
        assert answer.split(b"\r\n", 1)[0].endswith(b" 409 Conflict")
        assert not (fresh_project / "scoring" / "scores.json").exists()
    finally:
        srv.shutdown()
        srv.server_close()


def test_a_body_larger_than_any_page_sends_is_refused_unread(fresh_project):
    """Review of 1.26.31: the body is read before the answer, up to 16 MiB; a larger one is refused (413) at once,
    not held in memory or waited for."""
    import threading
    from wormscore.server import make_server
    srv = make_server(fresh_project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    head = (f"POST /api/worm/W0001/score HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\n"
            f"X-Wormscore-Project: {'0' * 16}\r\nContent-Length: {16 * 1024 * 1024 + 1}\r\n\r\n").encode()
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
            s.sendall(head)                      # no body follows: the answer must not wait for one
            answer = s.recv(65536)
        assert answer.split(b"\r\n", 1)[0].split(b" ")[1] == b"413"     # its wording differs between Pythons
    finally:
        srv.shutdown()
        srv.server_close()
