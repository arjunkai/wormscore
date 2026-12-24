"""Production pass of 2026-12-24, second part: small faults that lose work or mislead. Each test fails without its fix."""
import json
import shutil
import sys
import threading
import time
from pathlib import Path

import pytest

from wormscore import config as C
from wormscore import editconfig, rulecheck
from wormscore.demo import make_demo
from wormscore.files import DAMAGED, read_csv, write_csv
from wormscore.home import Job, project_status
from wormscore.pipeline import inventory, prepare
from wormscore.server import Project
from wormscore.unblind import unblind

from test_home import call, desk, state, wait_for_job  # noqa: F401
from test_production_pass import score

quiet = lambda *a, **k: None


def raw(project):
    return json.loads((project / "config.json").read_text(encoding="utf-8"))


def put(project, cfg):
    (project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")


def unbuilt(project):
    for d in ("blind", "key"):
        shutil.rmtree(project / d)
    return project


# ---------------------------------------------------------------- unsaved answers

def test_a_draft_is_kept_while_the_file_is_in_use_for_a_moment(fresh_project, monkeypatch):
    p = Project(fresh_project)
    p.set_draft("W0001", {"notes": "first"})
    real, busy = Path.replace, []

    def replace(self, target):
        if len(busy) < 3:
            busy.append(1)
            raise PermissionError(13, "Access is denied")
        return real(self, target)
    monkeypatch.setattr(Path, "replace", replace)
    p.set_draft("W0002", {"notes": "second"})
    assert {c: d["values"]["notes"] for c, d in p.drafts().items()} == {"W0001": "first", "W0002": "second"}


def test_a_drafts_file_that_cannot_be_opened_is_not_taken_for_an_empty_one(fresh_project, monkeypatch):
    p = Project(fresh_project)
    p.set_draft("W0001", {"notes": "first"})
    real = Path.read_text

    def held(self, *a, **k):
        if self.name == "drafts.json":
            raise PermissionError(13, "Access is denied")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", held)
    monkeypatch.setattr(time, "sleep", quiet)
    with pytest.raises(PermissionError):
        p.set_draft("W0002", {"notes": "second"})           # the page is told, and nothing is overwritten
    monkeypatch.undo()
    assert list(p.drafts()) == ["W0001"]


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows refuses to replace a file that is being read")
def test_drafts_and_scores_are_kept_while_the_page_reads_them(fresh_project):
    p, stop, failed = Project(fresh_project), threading.Event(), []

    def reading():
        while not stop.is_set():
            p.drafts()
            p.load("scores.json", {})
    readers = [threading.Thread(target=reading) for _ in range(4)]
    for t in readers:
        t.start()
    for i in range(150):
        try:
            p.set_draft("W0001", {"notes": str(i)})
            p.save("scores.json", {"W0001": {"notes": str(i)}})
        except OSError as exc:
            failed.append(exc)
    stop.set()
    for t in readers:
        t.join()
    assert failed == [] and p.drafts()["W0001"]["values"]["notes"] == "149"


# ---------------------------------------------------------------- image files that cannot be read

def damage(data, folder="egl-13(ku194)"):
    """A cut-off .tif and an empty .lif in a strain's folder, and a picture that is whole."""
    import numpy as np
    import tifffile
    (data / folder).mkdir()
    whole = data / folder / "whole.tif"
    tifffile.imwrite(whole, np.zeros((6, 64, 64), np.uint16))
    (data / folder / "cut.tif").write_bytes(whole.read_bytes()[:20000])
    (data / folder / "empty.lif").write_bytes(b"")


def data_folder(project):
    return Path(raw(project)["sources"][0]["path"])


@pytest.fixture
def own_images(fresh_project):
    """fresh_project with a copy of the images, which a test may add to."""
    cfg = raw(fresh_project)
    shutil.copytree(cfg["sources"][0]["path"], fresh_project / "own", dirs_exist_ok=True)
    cfg["sources"][0]["path"] = str(fresh_project / "own")
    put(fresh_project, cfg)
    return fresh_project


def test_an_image_file_that_cannot_be_read_is_named_after_the_scan(own_images):
    project = unbuilt(own_images)
    damage(data_folder(project))
    said = []
    inventory(project, log=said.append)
    roles = {Path(r["relative_path"]).name: r["role"] for r in read_csv(project / "outputs" / "manifest.csv")}
    assert roles["cut.tif"] == DAMAGED and roles["whole.tif"].startswith("other image")
    (line,) = [x for x in said if x.startswith("Warning: 2 image files could not be read")]
    assert "cut.tif" in line and "empty.lif" in line and "whole.tif" not in line
    assert project_status(project)["rule_warnings"][0] == line[len("Warning: "):]


def test_a_scan_while_scored_blind_names_no_strain(own_images):
    damage(data_folder(own_images))
    said = []
    inventory(own_images, log=said.append)
    shown = "\n".join(said + project_status(own_images)["rule_warnings"])
    assert "2 image files could not be read" in shown
    assert "egl-13" not in shown and str(own_images) not in shown and "mutant" not in shown


@pytest.mark.parametrize("big", [False, True])
def test_only_a_tiff_that_ends_too_early_counts_as_cut_off(tmp_path, big):
    import numpy as np
    import tifffile
    from wormscore.readers import tiff_cut_short
    f, a = tmp_path / "a.tif", np.random.default_rng(1).integers(0, 4000, (5, 64, 64)).astype(np.uint16)
    for kind in ({"imagej": not big}, {"compression": "zlib"}, {"byteorder": ">"}, {"tile": (32, 32)}):
        tifffile.imwrite(f, a, bigtiff=big, **kind)
        data = f.read_bytes()
        assert not tiff_cut_short(f)
        for share in (0, 0.0001, 0.01, 0.4, 0.95):
            f.write_bytes(data[:int(len(data) * share)])
            assert tiff_cut_short(f), (kind, share)
    for other in (b"a text file with the wrong ending", b"t"):
        f.write_bytes(other)
        assert not tiff_cut_short(f)


# ---------------------------------------------------------------- the template's hint

def test_the_templates_hint_never_stands_as_a_folder(fresh_project):
    assert "first came from" not in json.dumps(C.template())
    cfg = raw(fresh_project)
    cfg["sources"][0]["original_path"] = C.ORIGINAL_HINT             # a project made before
    put(fresh_project, cfg)
    score(fresh_project)
    key = read_csv(fresh_project / "key" / "key.csv")
    for r in key:
        r["original_path"] = f"{C.ORIGINAL_HINT}\\{r['file']}"
    write_csv(fresh_project / "key" / "key.csv", key)
    out = unblind(fresh_project, finished=True, log=quiet)
    assert all(r["original_path"] == r["local_path"] for r in read_csv(out / "merged.csv"))
    # Project settings saves it away, also after scoring began, without calling that a changed folder
    cur = editconfig.current(fresh_project)
    assert cur["sources"][0]["original_path"] == ""
    editconfig.save(fresh_project, {"project_name": cur["project_name"], "sources": cur["sources"]})
    assert "original_path" not in raw(fresh_project)["sources"][0]
    unbuilt(fresh_project)
    shutil.rmtree(fresh_project / "scoring")
    inventory(fresh_project, log=quiet)
    prepare(fresh_project, log=quiet)
    assert not any("first came from" in r["original_path"] for r in read_csv(fresh_project / "key" / "key.csv"))


# ---------------------------------------------------------------- the minimum number of scores

def test_the_minimum_is_called_the_plans_only_when_the_plan_sets_it(fresh_project):
    codes = [r["code"] for r in read_csv(fresh_project / "key" / "key.csv")]
    score(fresh_project, leave=codes[1:])
    assert project_status(fresh_project)["min_set"] is True          # the demo sets 5
    with pytest.raises(SystemExit, match="the project plan says at least 5"):
        unblind(fresh_project, finished=True, log=quiet)
    cfg = raw(fresh_project)
    del cfg["unblinding"]["min_scored_worms"]
    put(fresh_project, cfg)
    assert project_status(fresh_project)["min_set"] is False
    with pytest.raises(SystemExit, match="wormscore asks for at least 6 before"):      # not 30: there are 6 images
        unblind(fresh_project, finished=True, log=quiet)
    unblind(fresh_project, finished=True, anyway=True, log=quiet)
    last = (fresh_project / "log.md").read_text(encoding="utf-8").split("\n## ")[-1]
    assert "below wormscore's minimum of 6; override used" in last and "planned minimum" not in last


# ---------------------------------------------------------------- folders

def test_a_demo_made_with_a_relative_name_works_from_any_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    make_demo("my_demo", n_per_group=1, log=quiet)
    from wormscore.realdemo import make_real_demo

    def fetch(name, md5, size, cache, log):
        (tmp_path / "f").write_bytes(b"x")
        return tmp_path / "f"
    make_real_demo("real_demo", log=quiet, fetch=fetch, cache=tmp_path / "cache")
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")
    for name in ("my_demo", "real_demo"):
        assert Path(raw(tmp_path / name)["sources"][0]["path"]).is_dir(), name
    assert len(inventory(tmp_path / "my_demo", log=quiet)) == 2


def test_a_chosen_folder_that_is_not_there_is_named(fresh_project):
    project = unbuilt(fresh_project)
    (project / "outputs" / "inventory.csv").unlink()
    cfg = raw(project)
    cfg["sources"][0]["path"] = "Q:\\worms 2026"
    put(project, cfg)
    st = project_status(project)
    assert st["folders_found"] == 0 and st["folders_missing"] == ["Q:\\worms 2026"]
    cur = editconfig.current(project)
    saved = editconfig.save(project, {"project_name": "new name", "sources": cur["sources"]})
    assert saved["folders_missing"] == ["Q:\\worms 2026"]
    put(project, C.template())                                       # the template's example is not a chosen folder
    assert project_status(project)["folders_missing"] == []


# ---------------------------------------------------------------- Project settings in two windows

def test_the_second_window_to_save_settings_is_asked(fresh_project):
    first, second = editconfig.current(fresh_project), editconfig.current(fresh_project)
    body = lambda cur, name: {"project_name": name, "sources": cur["sources"], "version": cur["versions"]["settings"]}
    assert editconfig.save(fresh_project, body(first, "first"))["ok"]
    before = (fresh_project / "config.json").read_bytes()
    assert editconfig.save(fresh_project, body(second, "second")) == {"ok": False, "conflict": True}
    assert (fresh_project / "config.json").read_bytes() == before
    # the scoring criteria are another page: a change of name is no conflict there
    form = {"form": second["form"]["model"], "version": second["versions"]["form"]}
    assert editconfig.save(fresh_project, form)["ok"]
    assert editconfig.save(fresh_project, {**body(second, "second"), "replace": True})["ok"]
    assert raw(fresh_project)["project_name"] == "second"


# ---------------------------------------------------------------- Show log

def run(job, title, project, fn):
    assert job.start(title, project, fn)
    while job.running:
        time.sleep(0.01)


def test_the_log_shown_is_the_projects_own_and_starts_again_at_the_blind_set():
    job = Job()
    run(job, "Scan data", "A", lambda: job.say("Images per genotype: N2 8, egl-13 16."))
    run(job, "Scan data", "A", lambda: job.say("again"))
    assert len(job.snapshot(0)["lines"]) == 6                        # one project's steps stay together
    run(job, "Build blind set", "A", lambda: job.say("coded"))
    assert job.snapshot(0)["lines"] == ["--- Build blind set ---", "coded", "--- Build blind set: done ---"]
    run(job, "Scan data", "B", lambda: job.say("B"))
    snap = job.snapshot(0)
    assert "coded" not in snap["lines"] and "B" in snap["lines"]
    assert snap["next"] == snap["first"] + 3 and job.snapshot(snap["next"])["lines"] == []


# ---------------------------------------------------------------- the pages, in a browser

try:
    from test_review_part3_page import chromium, make_project, opened, pick, serving  # noqa: E402, F401
    from test_scoring_page import playwright  # noqa: E402, F401
except pytest.skip.Exception:          # no Playwright on this computer: only the tests in a browser are skipped
    @pytest.fixture
    def chromium():
        pytest.skip("Playwright is not installed")


@pytest.fixture
def blocks(fresh_project):
    return make_project(fresh_project)


def test_the_next_image_waits_until_the_answers_are_kept(chromium, blocks):  # noqa: F811
    with serving(blocks) as (srv, url):
        page = opened(chromium, url)
        page.route("**/draft", lambda r: r.fulfill(status=500, content_type="application/json",
                                                   body='{"ok": false, "error": "The disk is full."}'))
        pick(page, "usable", "yes")
        page.keyboard.press("n")
        page.wait_for_selector("#leaveDlg:not(.hidden)")
        assert "The disk is full." in page.locator("#leaveText").inner_text()
        page.locator("#leaveStay").click()
        assert page.evaluate("[st.code, st.formDirty]") == ["W0001", True]
        assert page.locator('#scoreForm input[name="usable"][value="yes"]').is_checked()
        page.unroute("**/draft")
        page.evaluate("nextImage()")
        page.wait_for_function("st.code === 'W0002' && !st.loading")
        assert srv.project.drafts()["W0001"]["values"]["usable"] == "yes"


def test_number_keys_go_on_after_a_help_button(chromium, blocks):  # noqa: F811
    with serving(blocks) as (_, url):
        page = opened(chromium, url)
        pick(page, "n1_call", "normal")
        page.locator("#rangeHelp .tip-btn").click()
        page.wait_for_selector("#rangeHelp .tip-bubble.on")
        page.keyboard.press("2")
        assert page.evaluate("formValues().n1_call") == "dim"
        # opened with the keyboard: the "?" has the focus, and the next image still starts at its first question
        page.locator("#rangeHelp .tip-btn").focus()
        page.keyboard.press("Enter")
        page.keyboard.press("n")
        page.wait_for_function("st.code === 'W0002' && !st.loading && st.drawn")
        page.keyboard.press("1")
        assert page.evaluate("formValues().usable") == "yes"


def test_browse_says_what_it_records_and_how_enhanced_is_set(chromium, fresh_project):  # noqa: F811
    from wormscore.browse import make_server
    unbuilt(fresh_project)
    srv = make_server(fresh_project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        page = chromium.new_page(viewport={"width": 1400, "height": 800})
        page.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
        page.wait_for_function("st.code && !st.loading && document.querySelector('.browse-note')")
        note = page.locator(".browse-note").inner_text()
        assert "log.md records" in note and "Nothing is saved" not in note
        page.locator("#rangeHelp .tip-btn").click()
        page.wait_for_selector("#rangeHelp .tip-bubble.on")
        said = page.locator("#rangeHelp .tip-bubble").inner_text()
        assert "from each image alone" in said and "same for every image from one microscope, so" not in said
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()


def home(chromium, desk):  # noqa: F811
    call(desk["port"], "POST", "/api/select", {"path": str(desk["project"])})
    page = chromium.new_page(viewport={"width": 1300, "height": 900})
    page.goto(f"http://127.0.0.1:{desk['port']}/")
    page.wait_for_selector(".steps")
    return page


def test_the_home_page_names_a_missing_folder_and_a_second_save_asks(chromium, desk):  # noqa: F811
    project = unbuilt(desk["project"])
    (project / "outputs" / "inventory.csv").unlink()
    cfg = raw(project)
    cfg["sources"][0]["path"] = "Q:\\worms 2026"
    put(project, cfg)
    page = home(chromium, desk)
    card = page.locator(".steps > li").first.inner_text()
    assert "Q:\\worms 2026 was not found" in card and "First tell wormscore" not in card
    page.evaluate("openProjectSettings('folders')")
    page.wait_for_selector("#psName")
    other = editconfig.current(project)
    editconfig.save(project, {"project_name": "the other window", "sources": other["sources"]})
    page.fill("#psName", "this window")
    page.get_by_role("button", name="Save", exact=True).click()
    page.get_by_text("Replace the other window's settings?").wait_for()
    assert raw(project)["project_name"] == "the other window"
    page.get_by_role("button", name="Replace them").click()
    page.wait_for_function("!document.querySelector('#psName')")
    assert raw(project)["project_name"] == "this window"
    assert "Q:\\worms 2026 was not found" in page.locator("#toast").inner_text()
    page.close()


def test_the_unblind_question_gives_the_number_the_scoring_page_gives(chromium, desk):  # noqa: F811
    cfg = raw(desk["project"])
    del cfg["unblinding"]["min_scored_worms"]
    put(desk["project"], cfg)
    codes = [r["code"] for r in read_csv(desk["project"] / "key" / "key.csv")]
    score(desk["project"], leave=codes[2:])
    page = home(chromium, desk)
    page.evaluate("void unblind()")
    page.get_by_text("Fewer images scored than the minimum").wait_for()
    text = page.locator("body").inner_text()
    assert "wormscore asks for at least 6 scored images" in text and "Your plan set" not in text
    page.close()
