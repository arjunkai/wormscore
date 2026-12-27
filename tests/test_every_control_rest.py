"""What the first three walks left, found with tools/page_coverage.py: every "?", every Cancel, lost connections,
NeuroPAL's extra channels, answers changed while a score is saved, the small pages, and the rarer messages."""
import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import Pretend, dialog, looks_right, press, toast, walk_desk  # noqa: E402, F401
from test_every_control_home import JOB, RESULTS, opened  # noqa: E402, F401
from test_every_control_scoring import DARK, browsing, fill, message  # noqa: E402
from test_every_control_settings import cfg, save, settings  # noqa: E402, F401
from test_neuropal import project as neuropal  # noqa: E402, F401
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium, make_project, serving  # noqa: E402, F401
from test_review_part3_page import opened as scoring  # noqa: E402
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore.files import patiently  # noqa: E402
from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None


# ---------------------------------------------------------------- the home page

def test_every_question_mark_says_something(opened):  # noqa: F811
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    fake.show(bleed={}, identity_label="mCherry", autofluor={"channel": "DAPI", "result": None})
    marks = page.locator("#main .tip-btn")
    said = []
    for i in range(marks.count()):
        marks.nth(i).scroll_into_view_if_needed()
        page.wait_for_timeout(80)
        marks.nth(i).click()
        page.wait_for_selector(".tip-bubble.on")
        said.append(page.locator(".tip-bubble.on").inner_text())
        looks_right(page, f"? {marks.nth(i).get_attribute('aria-label')}")
        page.keyboard.press("Escape")
        page.wait_for_timeout(60)
        assert not page.locator(".tip-bubble.on").count(), marks.nth(i).get_attribute("aria-label")
    assert len(said) == len(set(said)) >= 9 and min(map(len, said)) > 40
    # closed before its text had come: it stayed on the page, and neither Escape nor a click closed it
    page.evaluate("() => { document.querySelector('#main .tip-btn').click(); wsHelp.closeAll(); }")
    page.wait_for_timeout(120)
    assert not page.locator(".tip-bubble.on").count()
    page.unroute("**/api/**")
    page.evaluate("void openProjectSettings('form')")
    page.wait_for_selector(".sf")
    page.locator(".sf .tip-btn").first.scroll_into_view_if_needed()
    page.wait_for_timeout(100)
    page.locator(".sf .tip-btn").first.click()
    page.wait_for_selector(".tip-bubble.on")
    # the button of the top row, and a dead end of the help itself
    page.locator(".ps-foot .btn").first.click()
    page.locator("[data-k=settings]").click()
    page.wait_for_selector("#psName")
    assert page.evaluate("wsHelp(h, 'no such word')") is None


def test_every_cancel_of_the_steps(opened):  # noqa: F811
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    p = fake.state["project"]
    page.locator("[data-k=step2]").click()                            # a blind set exists already
    press(page, "Cancel")
    fake.show(scoring_started=True, scored=2)
    page.locator("[data-k=step2]").click()
    press(page, "Cancel")
    page.locator("[data-k=step2]").click()
    press(page, "Rebuild, keeping the current codes")
    page.wait_for_timeout(150)
    assert fake.last("run") == {"step": "build", "mode": "keep"}
    # Build with criteria nobody saved and rules that match nothing
    fake.show(scoring_started=False, scored=0, coded=None, scanned=6, groups={}, form={**p["form"], "recorded": False, "locked": ""},
              rule_warnings=["The genotype rule *x* for y matches no image."])
    page.locator("[data-k=step2]").click()
    assert "You have not saved the scoring criteria yet" in dialog(page).inner_text() and "*x* for y" in dialog(page).inner_text()
    looks_right(page, "build with warnings")
    press(page, "Build with these criteria")
    page.wait_for_timeout(150)
    assert fake.last("run") == {"step": "build", "mode": "new"}
    # Unblind below the plan's own minimum, and with one image left
    fake.show(coded=6, scored=2, min_scored=30, min_set=True, rule_warnings=[], scoring_started=True)
    page.locator("[data-k=finished]").check()
    page.locator("[data-k=step4]").click()
    assert "Your plan set a minimum of 30, so here all 6." in dialog(page).inner_text()
    press(page, "Unblind anyway")
    page.wait_for_timeout(150)
    assert fake.last("run") == {"step": "unblind", "finished": True, "anyway": True}
    for scored, text, button in ((5, "The 1 unscored image is left out", "Unblind with 5 scored images"), (4, "The 2 unscored images are left out", "Unblind with 4 scored images")):
        fake.show(scored=scored, min_scored=3)
        page.locator("[data-k=step4]").click()
        assert text in dialog(page).inner_text()
        press(page, button)
        page.wait_for_function("document.querySelector('#modal').hidden")
    fake.show(unblinded=True, results=None, scored=6)
    page.locator(".step [data-k=results]").click()                    # results without a summary the page can show
    fake.show(top={"job": {**JOB, "project": p["path"], "running": False, "outcome": "done", "lines": ["x"], "elapsed_s": 4000, "next": 1}},
              rule_warnings=["W"])
    assert "Done in 1 h" in page.locator("#main").inner_text()


def test_a_log_that_grows_while_it_is_read(opened):  # noqa: F811
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    path = fake.state["project"]["path"]
    job = lambda n, **k: {"job": {**JOB, "project": path, "lines": [f"line {i}" for i in range(n)], "next": n, **k}}
    fake.show(top=job(200))
    page.locator("[data-k=log]").click()
    page.evaluate("document.querySelector('#log').scrollTop = 40")
    fake.show(top=job(3, first=0, next=203, frac=0.6))
    page.wait_for_timeout(100)
    assert page.evaluate("document.querySelector('#log').scrollTop") == 40
    fake.show(top=job(2, first=0, next=205, title="Another step"), name="Renamed")
    assert page.evaluate("document.querySelector('#log').scrollTop") == 40
    fake.show(top=job(1, first=0, next=1))                             # the program began a new log
    assert page.evaluate("st.log.length") <= 206


def test_small_things_of_the_home_page(opened):  # noqa: F811
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    fake.show(scan_changes=[], results=RESULTS, unblinded=True, scored=6,
              flat_field={"on": {"across_field": True, "between_sessions": True}, "summary": None, "locked": "", "build": None})
    assert "On" in page.locator("#main").inner_text()
    fake.show(package={"scorer": "Sam"}, name="", scored=2, unblinded=False)
    assert "Package" in page.locator("#main").inner_text() and "Continue scoring" in page.locator("#main").inner_text()
    fake.show(package={"practice": True}, practice_set=None, name="", scored=0)
    assert "Practice set" in page.locator("#main").inner_text()
    fake.show(package={"practice": True}, practice_set={"scored": 1, "total": 1, "done": True, "measures": [
        {"measure": "a new one", "same_answer": 1, "pairs": 1, "percent_agreement": 100, "kappa": None}], "differences": []})
    assert "a new one" in page.locator("#main").inner_text()
    # Tab in an open window with nothing to press; leaving the window; a window hidden and shown again
    page.evaluate("dispatchEvent(new Event('blur')); document.dispatchEvent(new Event('visibilitychange'))")
    page.locator("#settingsBtn").click()
    page.locator("#cite-tab-BibTeX").click()
    page.locator("#cite-tab-APA").click()
    page.locator(".cite-text").click()
    fake.answers["update"] = {"error": "GitHub did not answer."}
    press(page, "Check now")
    toast(page, "GitHub did not answer.")
    page.locator("#mCancel").click()
    fake.answers.pop("update")
    base = fake.state["update"]
    fake.show(top={"update": {**base, "checking": True}})
    page.locator("#settingsBtn").click()
    assert "Checking..." in dialog(page).inner_text()
    page.locator("#mCancel").click()
    fake.show(top={"update": {**base, "previous": "1.28.0"}})
    page.locator("#settingsBtn").click()
    press(page, "Go back to 1.28.0")
    page.wait_for_function("document.querySelector('#mTitle').textContent.startsWith('Go back')")
    press(page, "Cancel")
    fake.show(top={"update": {**base, "phase": "restarting", "latest": "9.9.9", "newer": True}})
    fake.show(top={"update": {**base, "phase": "restarting", "latest": "9.9.9", "newer": True, "message": "x"}})
    assert "wormscore is restarting. This window reconnects by itself" in page.locator("#updBox").inner_text()
    page.route("**/api/state*", lambda r: r.abort())
    page.evaluate("refresh()")                                          # while it restarts, nothing is said about a lost program
    page.wait_for_timeout(200)
    assert not page.locator("#reconn").is_visible()


def test_answers_the_program_gives_badly(opened):  # noqa: F811
    desk, page = opened
    page.route("**/api/open", lambda r: r.fulfill(status=502, body="<html>"))
    page.locator("[data-k=folder]").click()
    toast(page, "Request failed (502)")
    page.route("**/api/state*", lambda r: r.fulfill(status=500, json={}))
    page.evaluate("refresh()")
    toast(page, "Request failed (500)")
    page.unroute("**/api/state*")
    assert page.evaluate("[duration(null), duration(30), duration(300), shortPath('/a/b'), listed(['x'])]")
    # one channel chosen, and leaving the question about an unsaved page: the list is not touched
    page.evaluate("void openProjectSettings()")
    page.wait_for_selector("#psName")
    page.locator("#psName").fill("changed")
    page.locator(".recent .x").first.click()
    press(page, "Keep editing")
    page.locator("[data-act=open-project]").click()
    press(page, "Keep editing")
    assert page.locator("#psName").input_value() == "changed"
    # closing the window asks too
    page.evaluate("() => { const e = new Event('beforeunload', { cancelable: true }); window.__stopped = !dispatchEvent(e); }")
    assert page.evaluate("window.__stopped") is True
    page.route("**/api/dirty", lambda r: r.abort())
    page.locator("#psName").fill(cfg(desk.project)["project_name"])
    page.wait_for_timeout(100)


# ---------------------------------------------------------------- the settings and the criteria

def test_the_rest_of_the_settings(settings):  # noqa: F811
    desk, go = settings
    p = desk.project
    f = p / "config.json"
    # a second scorer's package locks both cards; one comparison cannot be taken away
    page = go()
    now = page.evaluate("async () => await api('/api/project-settings', { action: 'load' })")
    page.locator(".ps-foot .btn").first.click()

    def answer(route):
        b = route.request.post_data_json or {}
        if b.get("action") != "load":
            return route.continue_()
        route.fulfill(json={**now, "analysis": {**now["analysis"], "locked": "x", "packages": True, "comparisons": [["control", "mutant"]]},
                            "markers": {**now["markers"], "locked": True, "packages": True}})
    page.route("**/api/project-settings", answer)
    page = go()
    assert page.locator(".ps").inner_text().count("Locked: a second-scorer package exists") == 2
    looks_right(page, "locked by a package")
    page.locator(".ps-foot .btn").first.click()
    page.unroute("**/api/project-settings")
    # no source at all, then one without a folder; the folder window fails
    raw = cfg(p)
    kept = json.loads(json.dumps(raw))
    raw["sources"] = []
    f.write_text(json.dumps(raw), encoding="utf-8")
    page = go()
    assert page.locator("#srcPath0").input_value() == ""
    page.locator("#srcName0").fill("x")
    page.wait_for_timeout(400)
    assert "appears here once you choose the folder" in page.locator(".ps .pv").first.inner_text()
    page.get_by_role("button", name="Add image folder").click()
    page.locator("#srcPath1").fill("C:\\somewhere")
    page.wait_for_function("document.querySelectorAll('.ps .pv')[1].textContent.includes('Fill in every name')")
    assert "appears here once" in page.locator(".ps .pv").first.inner_text()
    page.route("**/api/project-settings", lambda r: r.fulfill(status=400, json={"ok": False, "error": "No window could be opened."})
               if (r.request.post_data_json or {}).get("action") == "browse" else r.continue_())
    page.get_by_role("button", name="Browse...").first.click()
    toast(page, "No window could be opened.")
    page.unroute("**/api/project-settings")
    page.locator(".ps-foot .btn").first.click()
    press(page, "Discard changes")
    f.write_text(json.dumps(kept), encoding="utf-8")
    # saved before the first scan, and with nothing but markers changed after it
    for d in ("blind", "key"):
        patiently(lambda: shutil.rmtree(p / d))          # the app reads in it now and then, and Windows lets nobody delete what is read
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.coded === null")
    page = go()
    page.locator("#psReporter").select_option("YFP")
    save(page, "Saved. Next: Scan data again, so the new markers are used.")
    page = go()
    page.locator("#psReporter").select_option("GFP")
    page.locator(".an-more summary").click()
    page.locator(".an-more").get_by_label("Any defect call").check()
    save(page)
    patiently(lambda: shutil.rmtree(p / "outputs"))
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.scanned === null")
    page = go()
    page.wait_for_function("document.querySelector('.ps .pv').textContent.includes('Not scanned with these settings yet')")
    save(page, "Saved.")
    page = go()
    page.locator("#srcName0").fill("other name")
    save(page, "Saved. Next: Scan data.")


def test_the_rest_of_the_criteria(settings, tmp_path):  # noqa: F811
    desk, go = settings
    page = go("form")
    assert "None. The call is the only answer" in page.locator(".sf").inner_text() or page.locator(".sf-q").count()
    page.get_by_role("button", name="Export criteria...").click()
    press(page, "Cancel")
    page.locator(".sf-more summary").click()
    page.locator("#sfCount").fill("")
    page.locator("#sfCountAnswers").fill("")
    page.locator("#sfCountAnswers").fill("0, 1")
    page.get_by_label("Neuron 1 name").fill("")
    page.get_by_label("Neuron 1 name").fill("Neuron 1")
    # move calls and neurons, and a question whose words come after its outcome
    page.get_by_label("Move call 1 down").click()
    page.get_by_label("Move call 2 up").click()
    page.get_by_role("button", name="Add question").click()
    n = page.locator(".sf-q").count()
    q = page.locator(".sf-q").last
    q.get_by_label("Test this question at unblinding").check()
    assert q.get_by_label(f"Question {n}: outcome name").input_value() == f"question {n}"
    page.locator("#sfPrimary").select_option(f"question {n}")
    q.get_by_label("Test this question at unblinding").uncheck()          # its outcome goes, and with it the primary one
    assert page.locator("#sfPrimary").input_value() == ""
    q.locator("input[type=text]").first.fill("Count")
    q.get_by_label("Count", exact=True).check()
    q.get_by_label("Test this question at unblinding").check()
    q.get_by_label(f"Question {n}: cutoff").select_option("5")
    q.get_by_label(f"Question {n}: highest count").fill("2")
    q.get_by_label(f"Question {n}: highest count").press("Tab")
    page.wait_for_timeout(60)
    assert q.get_by_label(f"Question {n}: cutoff").input_value() == ""     # a cutoff that is no longer an answer
    # a text box left by dragging away, and by a click that opens a window
    page.get_by_label("Call 1", exact=True).fill("fine")
    box = page.locator(".sf-prev-head").bounding_box()
    page.mouse.move(box["x"] + 4, box["y"] + 4)
    page.mouse.down()
    page.wait_for_timeout(1700)
    page.mouse.up()
    page.wait_for_timeout(100)
    page.get_by_label("Call 1", exact=True).fill("normal")
    page.get_by_role("button", name="Start from a template...").click()
    page.wait_for_timeout(300)
    page.route("**/api/project-settings", lambda r: r.fulfill(status=400, json={"ok": False, "error": "It could not be read."})
               if (r.request.post_data_json or {}).get("action") in ("preset", "export-criteria") else r.continue_())
    dialog(page).locator(".choice").first.click()
    toast(page, "It could not be read.")
    page.locator(".t-x").click()
    page.get_by_role("button", name="Export criteria...").click()
    press(page, "Choose a folder...")
    toast(page, "It could not be read.")
    page.unroute("**/api/project-settings")
    # the number of questions asked for each neuron is full: the next is asked for each side
    for _ in range(12 - n):
        page.get_by_role("button", name="Add question").click()
    page.get_by_role("button", name="Add question").click()
    assert page.locator(".sf-q").last.get_by_label("For each side").is_checked()
    # keyboard: a row that goes takes the keyboard to its Add button, also when that is out of sight
    page.get_by_label(f"Remove question {page.locator('.sf-q').count()}").focus()
    page.keyboard.press("Enter")
    page.wait_for_timeout(80)
    assert page.evaluate("document.activeElement.textContent") == "Add question"
    # a preview answered with a call that skips its question; Enter in it sends nothing
    prev = page.locator(".sf-form")
    prev.locator("[name=n1_call]").last.check()
    prev.locator("[name=n1_call]").last.press("Enter")
    page.route("**/api/project-settings", lambda r: r.fulfill(status=400, json={"ok": False, "error": 'Question "Nobody": x'})
               if (r.request.post_data_json or {}).get("action") == "save" else r.continue_())
    page.locator(".ps-foot .primary").click()
    page.wait_for_function("!document.querySelector('.ps-foot .m-err').hidden")
    page.unroute("**/api/project-settings")
    # the criteria saved in another window meanwhile
    raw = cfg(desk.project)
    raw["scoring"]["rules"] = ["Theirs"]
    (desk.project / "config.json").write_text(json.dumps(raw), encoding="utf-8")
    page.locator(".ps-foot .primary").click()
    page.wait_for_function("!document.querySelector('#modal').hidden || !document.querySelector('.ps-foot .m-err').hidden")
    if page.locator("#modal").is_visible():
        assert "saved the scoring criteria after you opened this page" in dialog(page).inner_text()
        press(page, "Keep editing")


def test_the_last_error_of_a_file_that_cannot_be_read(settings, monkeypatch):  # noqa: F811
    desk, go = settings
    page = go("form")
    page.evaluate("() => { FileReader.prototype.readAsText = FileReader.prototype.readAsDataURL = function () { setTimeout(() => this.onerror()); }; }")
    with page.expect_file_chooser() as fc:
        page.get_by_role("button", name="Import criteria...").click()
    fc.value.set_files({"name": "x.json", "mimeType": "application/json", "buffer": b"{}"})
    toast(page, "That file could not be read.")
    page.locator(".t-x").click()
    page.get_by_label("Add a definition for Call 1").click()
    with page.expect_file_chooser() as fc:
        page.get_by_label("Add a reference image for Call 1").click()
    fc.value.set_files({"name": "x.png", "mimeType": "image/png", "buffer": b"x"})
    toast(page, "That file could not be read.")


# ---------------------------------------------------------------- the scoring page

def test_neuropals_four_channels_are_drawn_and_turned(chromium, neuropal, tmp_path):  # noqa: F811
    p = shutil.copytree(neuropal, tmp_path / "np")
    with serving(p) as (_, url):
        page = scoring(chromium, url)
        assert page.evaluate("st.meta.identity_extra") == [True, True, True]
        page.locator("[data-chan=both]").click()
        page.wait_for_function("st.xMip.every(Boolean)")
        looks_right(page, "four identity channels", DARK)
        page.locator("[data-view=plane]").click()
        page.locator("#zSlider").fill("1")
        page.locator("#zSlider").fill("2")
        page.wait_for_function("st.xPlanes.every(x => !x || x[2])")
        page.locator("[data-view='3d']").click()
        page.locator("#aSlider").fill("30")
        page.wait_for_function("st.rot.size && !st.rendering", timeout=40_000)
        page.locator("#tSlider").fill("20")
        page.wait_for_function("st.rot.has(viewKey(30, 20)) && !st.rendering", timeout=40_000)
        assert page.evaluate("st.rot.get(viewKey(30, 20)).x.length") == 3
        page.locator("[data-chan=identity]").click()
        page.locator("[data-view=mip]").click()
        page.close()


def test_the_connection_while_scoring(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = scoring(chromium, url)
        page.evaluate("st.cfg.can_start = true")
        page.route("**/api/**", lambda r: r.abort())
        page.evaluate("void checkIn()")
        page.wait_for_function("!document.querySelector('#conn').classList.contains('hidden')")
        assert "Reconnecting to wormscore..." in page.locator("#connText").inner_text()
        page.locator("[name=usable][value=yes]").check()
        message(page, "#saveMsg", "Unsaved changes")
        page.evaluate("st.downSince = Date.now() - 9000; void checkIn()")
        page.wait_for_function("document.querySelector('#connText').textContent.includes('Click Start wormscore')")
        looks_right(page, "the program is not running", DARK)
        page.locator("#connStart").click()
        page.evaluate("st.connected = false")
        page.locator("[name=notes]").fill("typed meanwhile")
        message(page, "#saveMsg", "they stay in this window")
        page.unroute("**/api/**")
        page.evaluate("st.connected = true; document.dispatchEvent(new Event('visibilitychange'))")
        message(page, "#saveMsg", "Connected again. Click Save")
        # a server without a word for its error
        page.route("**/api/worm/W0001/score", lambda r: r.fulfill(status=502, body="<html>"))
        fill(page)
        page.locator("#scoreForm button[type=submit]").click()
        message(page, "#saveMsg", "Not saved: 502")
        page.unroute("**/api/worm/W0001/score")
        page.close()
        # the window opened before the program answered starts by itself once it does
        page = chromium.new_page(viewport={"width": 1500, "height": 800})
        page.route("**/api/**", lambda r: r.abort())
        page.goto(url)
        page.wait_for_timeout(300)
        page.unroute("**/api/**")
        page.evaluate("void checkIn()")
        page.wait_for_function("st.code && !st.loading && st.drawn", timeout=20_000)
        page.close()


def test_saving_while_something_else_happens(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = scoring(chromium, url)
        held = []
        page.evaluate("st.loading = true")
        page.locator("#scoreForm button[type=submit]").click()
        message(page, "#saveMsg", "Wait for the image to load, then save.")
        page.evaluate("st.loading = false")
        fill(page)
        page.route("**/api/worm/W0001/score", lambda r: held.append(r))
        page.locator("#scoreForm button[type=submit]").click()
        page.wait_for_timeout(150)
        page.locator("[name=confidence][value=unsure]").check()
        held.pop().continue_()
        message(page, "#saveMsg", "but you changed an answer while it saved. Click Save again.")
        # a save that fails after another image was opened names its image
        page.locator("#scoreForm button[type=submit]").click()
        page.wait_for_timeout(150)
        page.evaluate("void openWorm('W0002')")
        page.wait_for_function("st.code === 'W0002'")
        held.pop().fulfill(status=500, json={"ok": False, "error": "The disk is full."})
        message(page, "#saveMsg", "W0001 not saved: The disk is full.")
        page.unroute("**/api/worm/W0001/score")
        # a draft that cannot be kept while typing, then leaving without it
        page.wait_for_function("!st.loading")
        page.route("**/draft", lambda r: r.fulfill(status=500, json={"ok": False, "error": "drafts.json is in use."}))
        page.locator("[name=usable][value=yes]").check()
        message(page, "#saveMsg", "could not keep a copy of them: drafts.json is in use. Trying again...")
        page.locator("#nextBtn").click()
        page.wait_for_selector("#leaveDlg:not(.hidden)")
        looks_right(page, "leave without the answers", DARK)
        page.locator("#leaveStay").click()
        page.locator("#nextBtn").click()
        page.locator("#leaveGo").click()
        page.wait_for_function("st.code === 'W0003' && !st.loading && st.drawn")
        page.unroute("**/draft")
        # the last image that was left, saved with the keys
        score(fresh_project, leave=("W0003",))
        page.evaluate("loadList()")
        fill(page)
        page.keyboard.press("Control+Enter")
        message(page, "#saveMsg", "Every image is scored.")
        page.locator("#list button").first.click()
        page.wait_for_function("st.code === 'W0001' && !st.loading")
        # closing the window with outlines that are not saved
        page.locator("#markTab").click()
        page.locator("#sugList button").first.click()
        page.locator(".defs summary, header summary").first.click()
        page.keyboard.press("Escape")
        page.locator("#sugHelp .tip-btn").click()
        page.wait_for_selector(".tip-bubble.on")
        page.locator("#markIntro .tip-btn").click()
        page.keyboard.press("Escape")
        page.locator("[data-label=background]").click()
        page.locator("[data-tool=ellipse]").click()
        b = page.locator("#cv").bounding_box()
        page.mouse.move(b["x"] + 300, b["y"] + 300)
        page.mouse.down()
        page.mouse.move(b["x"] + 330, b["y"] + 300)
        page.mouse.up()
        page.get_by_label("Remove the background outline").click()
        page.locator("[data-tool=polygon]").click()
        page.mouse.click(b["x"] + 300, b["y"] + 300)
        page.mouse.dblclick(b["x"] + 330, b["y"] + 300)                 # two corners are no outline
        assert page.evaluate("st.rois.length === 1 && !st.drawing")
        page.route("**/rois", lambda r: held.append(r))
        page.locator("#saveRois").click()
        page.wait_for_timeout(100)
        page.locator("#sugList button").nth(1).click()
        page.evaluate("document.querySelector('#saveRois').onclick()")   # a second press while it saves
        held.pop().continue_()
        message(page, "#roiMsg", "Unsaved changes")
        page.evaluate("() => { window.__stopped = !dispatchEvent(new Event('beforeunload', { cancelable: true })); }")
        assert page.evaluate("window.__stopped") is True
        page.close()


def test_images_built_long_ago_and_quick_changes(chromium, fresh_project):  # noqa: F811
    p = make_project(fresh_project, identity=True)
    f = p / "blind" / "W0001" / "meta.json"
    m = json.loads(f.read_text(encoding="utf-8"))
    f.write_text(json.dumps({**m, "z_step_um": 0, "flags": [{"id": "new", "text": "A flag of a later version."}]}), encoding="utf-8")
    with serving(p) as (_, url):
        page = scoring(chromium, url)
        assert "built with wormscore 0.14.0 or later" in page.evaluate("why3dOff()")
        assert "Before saving:" in page.locator("#flags").inner_text() and page.locator("#flags input").count() == 1
        page.evaluate("st.range = 'faint'; syncButtons()")               # an image that has no Faint
        assert page.evaluate("st.range") == "enhanced"
        page.locator("body").press("p")
        page.locator("body").press("p")
        page.locator("body").press("3")
        page.locator("body").press("1")
        page.evaluate("void openWorm('W0002'); void openWorm('W0003'); void openWorm('W0002')")
        page.wait_for_function("st.code === 'W0002' && !st.loading && st.drawn")
        page.locator("body").press("d")
        for k in ("ArrowLeft", "ArrowLeft", "ArrowUp"):
            page.locator("body").press(k)
        page.locator("body").press("d")
        page.evaluate("dispatchEvent(new Event('resize'))")
        # 3D while a plane cannot be read, and while the planes are still coming
        page.route("**/planes/z02.png*", lambda r: r.abort())
        page.evaluate("void openWorm('W0004')")
        page.wait_for_function("st.code === 'W0004' && !st.loading && st.planeFailed.size")
        page.route("**/api/**", lambda r: r.continue_())
        page.evaluate("st.view = '3d'; draw()")
        assert page.evaluate("st.planeFailed.size") > 0
        looks_right(page, "3D without a plane", DARK)
        page.unroute("**/planes/z02.png*")
        page.close()


# ---------------------------------------------------------------- Browse images, and the pages it opens

def test_every_control_of_browse(chromium, fresh_project):  # noqa: F811
    score(fresh_project, leave=("W0002",))
    c = cfg(fresh_project)
    c["scoring"].update(side_questions=[{"id": "ok", "label": "Cord fine", "options": ["yes", "no"]}],
                        animal_questions=[{"id": "moves", "label": "Moves", "options": ["yes", "no"]}])
    f = fresh_project / "scoring" / "scores.json"
    s = json.loads(f.read_text(encoding="utf-8"))
    s["W0001"].update(left_ok="yes", a_moves="no", old_field="x", n1_dendrite="yes", n1_gone="1")
    f.write_text(json.dumps(s), encoding="utf-8")
    unblind(fresh_project, finished=True, anyway=True, log=quiet)
    (fresh_project / "config.json").write_text(json.dumps(c), encoding="utf-8")
    c["sources"][0]["exclude"] = [{"match": "*_03*", "reason": "left out late"}]
    (fresh_project / "config.json").write_text(json.dumps(c), encoding="utf-8")
    (fresh_project / "outputs" / "unblinded" / "autofluorescence.csv").write_text(
        "code,genotype,region,source,channel,signal_to_noise,flag\nW0001,control,Neuron 1,drawn,DAPI,5,possibly gut autofluorescence\n", encoding="utf-8")
    srv, url = browsing(fresh_project)
    try:
        page = chromium.new_page(viewport={"width": 1440, "height": 860})
        page.goto(url)
        page.wait_for_function("st.code && !st.loading && st.drawn")
        said = page.locator("#browseInfo").inner_text()
        assert "Left side: Cord fine" in said and "Moves" in said
        looks_right(page, "browse with every answer")
        for sel in ("[data-view=plane]", "[data-view='3d']", "[data-view=mip]", "[data-range=full]", "[data-range=enhanced]", "[data-range=faint]",
                    "[data-zoom='2']", "[data-zoom='1']", "#rangeHelp .tip-btn", "[data-label='Neuron 2']", "[data-label=background]",
                    "[data-tool=polygon]", "[data-tool=ellipse]", "#sugHelp .tip-btn", "#markIntro .tip-btn"):
            loc = page.locator(sel).first
            loc.click() if loc.is_visible() else None
        page.locator("[data-view='3d']").click()
        page.locator("#aSlider").fill("15")
        page.locator("#tSlider").fill("15")
        page.locator("[data-view=plane]").click()
        page.locator("#zSlider").fill("1")
        page.locator("[data-view=mip]").click()
        page.locator("#bfToggle").check()
        page.locator("#sugToggle").uncheck()
        page.locator("#sugToggle").check()
        page.locator("#saveRois").click()
        message(page, "#measureOut", "Draw a cell region to measure it.")
        page.locator("#sugList button").first.click()
        page.locator("#roiList button").first.click()
        page.locator("#list button").nth(2).click()
        page.locator("#nextBtn").click()
        page.wait_for_function("!st.loading")
        page.evaluate("void openWorm('W0002')")
        page.wait_for_function("st.code === 'W0002' && !st.loading")
        assert "No score was saved for this code." in page.locator("#browseInfo").inner_text()
        page.locator("#listFind").fill("autofluorescence")
        page.locator("#listFind").fill("")
        page.route("**/api/ping", lambda r: r.fulfill(status=409, json={"ok": False, "error": "other project"}))
        page.evaluate("void checkIn()")
        page.wait_for_function("document.querySelector('#connText').textContent.includes('This window belongs to another project')")
        # All fields in the file
        with page.expect_popup() as pop:
            page.locator(".b-link").first.click()
        m = pop.value
        m.context.grant_permissions(["clipboard-read", "clipboard-write"])
        m.wait_for_url("**/metadata/*")                                  # a new window starts on an empty page
        m.wait_for_load_state()
        assert m.locator("#copyFields").count() == 1, (m.url, m.locator("body").inner_text()[:400])
        m.evaluate("() => { window.print = () => { window.__printed = 1; }; }")
        for b in ("copyFields", "copySummary", "print"):
            m.locator(f"#{b}").click()
        assert m.evaluate("window.__printed") == 1 and len(m.evaluate("navigator.clipboard.readText()")) > 20
        with m.expect_download() as d:
            m.get_by_role("link", name="Download .txt").click()
        assert d.value.suggested_filename.endswith(".txt")
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_open_image_in_a_project_says_where_it_is_recorded(chromium, fresh_project, tmp_path):  # noqa: F811
    import threading

    from wormscore import single
    score(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    f = sorted(Path(cfg(fresh_project)["sources"][0]["path"]).glob("*.ome.tif"))[0]
    srv = single.make_server(str(f), 0, [str(fresh_project)], port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        page = chromium.new_page(viewport={"width": 1440, "height": 860})
        page.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
        page.wait_for_function("st.code && !st.loading && st.drawn")
        rec = page.evaluate("st.cfg.recorded_in")
        said = page.locator("#browseInfo").inner_text()
        assert ("each image you view is recorded there" in said) == bool(rec)
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------- the last of the list

def test_answers_in_the_preview_of_the_criteria(settings):  # noqa: F811
    """The preview has the scoring page's own questions; each kind can be tried there, and nothing is saved."""
    desk, go = settings
    f = desk.project / "config.json"
    c = cfg(desk.project)
    many = [str(i) for i in range(12)]
    c["scoring"].update({"call_definitions": {"dim": {"text": "Weaker"}},
                         "neuron_questions": [{"id": "n", "label": "Branches", "type": "count", "options": many, "skip_when_calls": ["missing"]},
                                              {"id": "y", "label": "Axon", "options": ["yes", "no"]}],
                         "side_questions": [{"id": "s", "label": "Cells", "type": "count", "options": many}, {"id": "t", "label": "Cord", "options": ["yes", "no"]}],
                         "animal_questions": [{"id": "a", "label": "Eggs", "type": "count", "options": many}, {"id": "b", "label": "Moves", "options": ["yes", "no"]}]})
    f.write_text(json.dumps(c), encoding="utf-8")
    page = go("form")
    looks_right(page, "preview with every kind")
    prev = page.locator(".sf-form")
    for s in prev.locator("select").all():
        s.select_option(index=2)
    for name in page.evaluate("[...new Set([...document.querySelectorAll('.sf-form input[type=radio]')].map(e => e.name))]"):
        prev.locator(f"[name='{name}']").first.check()
    prev.locator("[name=n1_call][value=missing]").check()               # its question is skipped, and its answer cleared
    assert not prev.locator("[name=n1_p0]").is_visible() and prev.locator("[name=n1_p0]").input_value() == ""
    prev.locator(".meanings summary").click()
    page.evaluate("() => { document.querySelector('.sf-form').requestSubmit(); }")
    assert cfg(desk.project) == c
    # a scale's question with an empty answer, a count without numbers, no neuron at all, and a full form
    page.get_by_role("button", name="Add question").click()
    q = page.locator(".sf-q").last
    q.get_by_label("Scale").check()
    q.get_by_role("button", name="Add level").click()
    q.get_by_label("Test this question at unblinding").check()
    page.evaluate("() => { for (const b of document.querySelectorAll('.sf-def-add')) if (/answer$/.test(b.getAttribute('aria-label').trim())) { b.click(); break; } }")
    q.get_by_label("Count", exact=True).check()
    q.get_by_label("highest count").fill("")
    q.get_by_label("The last answer means").uncheck()
    q.get_by_label("Test this question at unblinding").check() if not q.get_by_label("Test this question at unblinding").is_checked() else None
    for typed, choices in (("2.5", 3), ("99999999", 1000), ("3", 4)):    # 2.5 stopped the form from drawing; the large one hung the window
        q.get_by_label("highest count").fill(typed)
        q.get_by_label("highest count").press("Tab")
        page.wait_for_timeout(120)
        assert q.locator("[aria-label$=': cutoff'] option").count() == choices, typed
    q.get_by_label("The last answer means").check()
    page.evaluate("formForPreview({ neurons: [], calls: [], sides: false, count: { label: '', options: [] }, questions: [], rules: [] })")
    n = page.locator(".sf-q").count()
    for _ in range(40):
        add = page.get_by_role("button", name="Add question")
        if not add.count():
            break
        add.click()
    assert page.locator(".sf-q").count() == 36 > n and page.locator(".sf-q").last.get_by_label("Once per animal").is_checked()


def test_the_last_of_the_home_page(opened):  # noqa: F811
    desk, page = opened
    page.locator("[data-k=settings]").click()
    page.wait_for_selector("#psName")
    more = page.locator(".ps details").first
    more.locator("summary").click()
    more.get_by_role("button", name="Add a rule").click()
    page.keyboard.type("x")
    more.get_by_label("Remove rule 1").focus()
    page.keyboard.press("Enter")                                        # the section closes with its last rule: its heading keeps the keyboard
    assert page.evaluate("document.activeElement.tagName") == "SUMMARY"
    more.locator("summary").click()
    page.locator(".ps-foot .btn").first.click()
    fake = Pretend(page, page.evaluate("st.data"))
    fake.show(flat_field={"on": {"across_field": True, "between_sessions": False}, "summary": None, "locked": "Scoring has started.", "build": None})
    page.locator("[data-k=ff-sessions]").click()
    press(page, "Add slide images")
    page.wait_for_timeout(100)
    assert fake.last("flat-field") == {"action": "add"}
    page.route("**/api/project-settings", lambda r: r.fulfill(status=400, json={"ok": False, "error": "line 3"}))
    page.evaluate("void openProjectSettings()")
    press(page, "Cancel")
    assert page.evaluate("wsGeno.parts('flp-17. C. elegans a b').map(x => [x.text, x.italic])") == [
        ["flp-17", True], [". ", False], ["C. elegans", True], [" a b", False]]
    page.evaluate("() => { previewText({ folder_found: true, images: 0, genotypes: {}, warnings: [] }, true, null); }")
    # another project is chosen while the settings are open: they close
    other = {**fake.state["project"], "path": "C:/other", "name": "Other"}
    page.evaluate("st.settingsOpen = st.data.project.path")
    fake.show(top={"project": other})
    page.wait_for_function("st.settingsOpen === null")
    # the program began a new log while this one was read
    fake.show(top={"job": {**JOB, "project": "C:/other"}})
    page.locator("[data-k=log]").click()
    page.evaluate("() => { document.querySelector('#log').dataset.n = 99; st.log.push('one more'); updateActivity(st.data.job); }")
    assert "one more" in page.locator("#log").inner_text()
    # an update window with nothing to press holds Tab
    fake.show(top={"update": {**fake.state["update"], "phase": "downloading", "newer": True, "latest": "9.9.9", "frac": None, "message": ""}})
    page.keyboard.press("Tab")
    assert "Starting the download..." in page.locator("#updBox").inner_text()


def test_the_last_of_the_scoring_page(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = scoring(chromium, url)
        assert page.evaluate("[sameList([1, 2], [1, 2]), sameList([1], [1, 2]), sameList([1], null), sameList(null, undefined)]") == [True, False, False, True]
        assert page.evaluate("[answerLabel('cells_seen'), answerLabel('n9_call')]")[1] == "Neuron 9: call"
        page.route("**/rois-version", lambda r: r.abort())
        page.route("**/score-version", lambda r: r.abort())
        page.evaluate("Promise.all([checkOutlines(), checkScore()])")
        # a plane that cannot be read, and 3D turned: said on the image
        page.route("**/planes/z02.png*", lambda r: r.abort())
        page.evaluate("void openWorm('W0004')")
        page.wait_for_function("st.code === 'W0004' && !st.loading && st.planesDone && st.planeFailed.size")
        page.evaluate("st.view = '3d'; st.angle = 20; draw()")
        looks_right(page, "3D is not available", DARK)
        # an image so large that it is turned at half size, with an identity channel and an extra one
        got = page.evaluate("""async () => {
          const W = 1600, H = 1000, stack = () => [0, 1].map(z => { const p = new Uint16Array(W * H).fill(10); p[500 * W + 800] = 900 + z; return p; });
          Object.assign(st, { meta: { ...st.meta, width: W, height: H, n_z: 2, has_identity: true, identity_extra: [true, false] },
            planes: stack(), idPlanes: stack(), xPlanes: [stack(), null], vol: null, rot: new Map() });
          const r = await render3d(st.openSeq, 20, 10);
          const max = a => a.reduce((m, v) => Math.max(m, v), 0);
          return [st.vol.r, r.img.length, max(r.img), max(r.id), max(r.x[0]), r.x[1]];
        }""")
        assert got[0] == 2 and got[1] == 1600 * 1000 and min(got[2:5]) > 500 and got[5] is None
        page.close()
        # a "?" with the keyboard on it when the next image opens; a picture closed with nothing behind it
        page = scoring(chromium, url)
        page.locator("#usableHelp .tip-btn").focus()
        page.keyboard.press("n")
        page.wait_for_function("st.code === 'W0002' && !st.loading && st.drawn")
        page.evaluate("wsForm.zoom(h, 'x.png', 'Title', '')")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.m-zoom')")
        page.keyboard.press("n")
        page.evaluate("document.querySelector('#scoreForm').classList.add('hidden'); focusFirstQuestion()")
        page.close()


def test_the_rest_of_browse_and_the_fields_page(chromium, fresh_project):  # noqa: F811
    from test_production_pass_3 import made_before
    from wormscore import autofluor
    score(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    made_before(fresh_project)
    key = fresh_project / "outputs" / "unblinded"
    from wormscore.files import write_csv
    write_csv(key / autofluor.RESULTS if isinstance(autofluor.RESULTS, str) else key / "autofluorescence.csv",
              [{"code": "W0001", "region": "Neuron 1", "possibly_gut_autofluorescence": "True", "channel": "DAPI", "signal_to_noise": "5"}])
    srv, url = browsing(fresh_project)
    try:
        page = chromium.new_page(viewport={"width": 1440, "height": 860}, accept_downloads=True)
        page.route("**/api/worms*", lambda r: r.fulfill(json={"worms": [{**w, "genotype": "" if w["code"] == "W0002" else w["genotype"],
                                                                         "autofluor": 1 if w["code"] == "W0001" else None} for w in r.fetch().json()["worms"]]}))
        page.goto(url)
        page.wait_for_function("st.code && !st.loading && st.drawn")
        assert "Gut autofluorescence?" in page.locator("#list").inner_text() and "no genotype" in page.locator("#list").inner_text()
        looks_right(page, "browse, what the gut check found")
        page.locator("#listFind").fill("gut auto")
        assert page.locator("#list button").count() == 1
        page.locator("#listFind").fill("")
        page.locator("#rangeHelp .tip-btn").click()
        page.wait_for_selector(".tip-bubble.on")
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
        page.goto(url.rstrip("/") + page.locator(".b-link").first.get_attribute("href"))
        page.evaluate("() => { window.print = () => { window.__printed = 1; }; }")
        for b in ("copyFields", "copySummary", "print"):
            page.locator(f"#{b}").click()
        with page.expect_download():
            page.get_by_role("link", name="Download .txt").click()
        looks_right(page, "all fields", widths=(1280, 900))
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_names_with_a_full_stop_and_plain_words():
    from wormscore.nomenclature import as_markdown
    assert as_markdown("flp-17. and unc-86 C. elegans") == "_flp-17_. and _unc-86_ _C. elegans_"


def test_the_last_corners(settings, chromium):  # noqa: F811
    desk, go = settings
    p = desk.project
    page = go()
    # the section's heading with a rule in it; a tick for a second outcome keeps the first
    page.locator(".ps details button", has_text="Add a rule").evaluate("b => b.click()")
    page.locator(".ps details").first.locator("summary").click()
    now = page.evaluate("async () => await api('/api/project-settings', { action: 'load' })")
    page.locator(".ps-foot .btn").first.click()
    press(page, "Discard changes")
    page.route("**/api/project-settings", lambda r: r.fulfill(json={**now, "analysis": {**now["analysis"], "outcomes": ["calls", "axon"]}})
               if (r.request.post_data_json or {}).get("action") == "load" else r.continue_())
    page = go()
    page.locator(".an-more summary").click()
    page.locator(".an-more").get_by_label("Any defect call").check()
    page.locator(".an-more").get_by_label("axon").check()
    assert page.locator(".an-more").get_by_label("Any defect call").is_checked()
    page.locator(".ps-foot .btn").first.click()
    press(page, "Discard changes")
    page.unroute("**/api/project-settings")
    raw = cfg(p)                                    # a scale tested without saying how the neurons make one value: the first way
    raw["scoring"]["neuron_questions"].append({"id": "bend", "label": "Bends", "type": "scale", "options": ["none", "some"]})
    raw["unblinding"]["rank_outcomes"] = [{"name": "bends", "question": "bend"}]
    (p / "config.json").write_text(json.dumps(raw), encoding="utf-8")
    page = go("form")
    assert page.locator("[aria-label$=': value per animal']").input_value() == "worst"
    page.get_by_role("button", name="Add question").click()
    q = page.locator(".sf-q").last
    q.get_by_label("Count", exact=True).check()
    for typed in ("2.5", ""):
        q.get_by_label("highest count").fill(typed)
        q.get_by_label("The last answer means").uncheck()
        q.get_by_label("The last answer means").check()
    page.locator(".ps-foot .btn").first.click()
    press(page, "Discard changes")
    fake = Pretend(page, page.evaluate("st.data"))
    fake.answers["open-image"] = lambda b: {"ok": True, "url": "x"} if "channel" in b else {
        "ok": True, "path": "a.lif", "name": "a.lif", "choose": [{"index": 0, "name": "GFP", "found": "The reporter"}]}
    page.locator("[data-act=open-image]").click()
    press(page, "GFP")
    page.wait_for_timeout(100)
    assert fake.last("open-image")["channel"] == 0
    fake.show(unblinded=True, scored=6, results=RESULTS)
    page.locator("[data-k=step4]").click()
    press(page, "Cancel")
    page.evaluate("wsHelp(h, 'roi')")

    # the scoring page: an image that is not there yet, no storage, a press while the image loads
    with serving(p) as (_, url):
        s = chromium.new_page(viewport={"width": 1400, "height": 800})
        s.add_init_script("Object.defineProperty(window, 'localStorage', { get() { throw new Error('blocked'); } });")
        c = cfg(p)
        c["scoring"]["call_definitions"] = {"dim": {"text": "Weaker"}}
        c["scoring"]["count_question"] = {"label": "", "options": ["0", "1"]}
        c["scoring"]["side_questions"] = [{"id": "ok", "label": "Cord", "options": ["yes", "no"]}]
        (p / "config.json").write_text(json.dumps(c), encoding="utf-8")
    with serving(p) as (_, url):
        s.goto(url)
        s.wait_for_function("st.code && !st.loading && st.drawn")
        s.locator(".meanings summary").click()
        s.locator(".meanings summary").click()
        assert s.evaluate("[answerLabel('cells_seen'), answerLabel('right_ok')]") == ["Cells seen", "Right side: Cord"]
        s.evaluate("() => { const m = st.meta; st.meta = null; window.__got = [why3dOff(), depthAt(1, 1)]; syncButtons(); st.meta = m; syncButtons(); }")
        assert s.evaluate("window.__got") == ["No image", 0] and s.evaluate("[depthAt(-1, 1), depthAt(1, 99999)]") == [0, 0]
        s.evaluate("wsForm.zoom(h, 'x.png', 'T', 'text')")
        s.evaluate("() => { document.activeElement.blur(); document.querySelector('dialog.m-zoom').close(); }")
        # 3D: more turns than are kept, and one that fails
        s.locator("[data-view='3d']").click()
        for a in ("10", "30", "50", "-40", "-20", "5"):
            s.locator("#aSlider").fill(a)
            s.wait_for_function("a => st.rot.has(viewKey(a, 0))", arg=int(a), timeout=20_000)
        b = s.locator("#cv").bounding_box()
        s.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
        s.wait_for_function("!st.rendering")
        s.evaluate("() => { window.__r = render3d; render3d = () => Promise.reject(new Error('no memory')); st.vol = null; }")
        with s.expect_console_message(lambda m: "no memory" in m.text):
            s.locator("#aSlider").fill("60")
        assert s.evaluate("st.view") == "3d"
        s.evaluate("() => { st.angle = 0; st.tilt = 0; depthAt(5, 5); st.tilt = 10; depthAt(5, 5); }")
        s.evaluate("() => { render3d = window.__r; }")
        # outlines: one more drawn while the first are saved; a circle let go of at once
        s.locator("[data-view=mip]").click()
        s.evaluate("markAvailable(true); setTab('mark')")
        s.locator("#sugList button").first.click()
        held = []
        s.route("**/rois", lambda r: held.append(r))
        s.locator("#saveRois").click()
        s.wait_for_timeout(120)
        s.evaluate("""() => { const b = cv.getBoundingClientRect(), at = (t, x, y) => cv.dispatchEvent(new MouseEvent(t, { clientX: b.left + x, clientY: b.top + y, bubbles: true }));
          st.label = 'background'; at('mousedown', b.width / 2, b.height / 2); at('mousemove', b.width / 2 + 40, b.height / 2);
          at('mouseup', b.width / 2 + 40, b.height / 2); }""")
        held.pop().continue_()
        s.wait_for_function("!st.roisSaving")
        message(s, "#roiMsg", "Unsaved changes")
        s.close()


def test_open_image_of_a_project_not_built_yet(chromium, fresh_project):  # noqa: F811
    import threading

    from wormscore import single
    for d in ("blind", "key"):
        shutil.rmtree(fresh_project / d)
    f = sorted(Path(cfg(fresh_project)["sources"][0]["path"]).glob("*.ome.tif"))[0]
    srv = single.make_server(str(f), 0, [str(fresh_project)], port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        page = chromium.new_page(viewport={"width": 1440, "height": 860})
        page.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
        page.wait_for_function("st.code && !st.loading && st.drawn")
        assert "so each image you view is recorded there." in page.locator("#browseInfo").inner_text()
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()
