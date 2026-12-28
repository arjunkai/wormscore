"""A browser tab with the scoring page, left open while the project changes on the home page (test_tab_left_open.py: what the server takes)."""
import json

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right  # noqa: E402
from test_every_control_scoring import fill  # noqa: E402
from test_neurons_renamed import three  # noqa: E402
from test_not_blind_after_unblind import text  # noqa: E402
from test_review_part3_page import chromium, opened, show  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401
from test_tab_left_open import app, criteria  # noqa: E402, F401
from wormscore import editconfig as E  # noqa: E402
from wormscore.files import read_csv  # noqa: E402

NEURONS = ("Neuron 1", "Neuron 2", "Neuron 3")
ON_SCREEN = "typeof st !== 'undefined' && st.code && st.drawn && !st.loading && st.connected !== false"


def back(page, app, loads=True):  # noqa: F811
    """Score is opened again on the home page, and the tab is looked at. loads: it has nothing to ask, and loads the new page."""
    page.evaluate("window.old = true")
    app.start_scoring()
    page.evaluate("() => { dispatchEvent(new Event('focus')); }")
    if loads:
        page.wait_for_function(f"!window.old && {ON_SCREEN}")


def answer(page, button, loads=True):
    page.wait_for_selector("#leaveDlg:not(.hidden)")
    said = page.locator("#leaveDlg").inner_text()
    looks_right(page, "the project changed")
    page.locator("#leaveDlg button", has_text=button).click()
    if loads:
        page.wait_for_function(f"!window.old && {ON_SCREEN}")
    return said


def kept(page):
    """Waits until the app has its copy of the answers that are not saved."""
    while not page.evaluate("fetch('/api/worms').then(r => r.json()).then(d => d.worms.find(w => w.code === st.code).draft)"):
        page.wait_for_timeout(50)


def draw(page, neuron, x):
    page.locator("#markTab").click()
    page.evaluate("([n, x]) => commitRoi({ type: 'ellipse', label: st.cfg.scoring.neurons[n - 1], cx: x, cy: 60, rx: 7, ry: 7, source: 'drawn' })", [neuron, x])


def outlines(project, code):
    f = project / "scoring" / "rois.json"
    return [(r["label"], r["cx"]) for r in (json.loads(text(project, "scoring/rois.json")).get(code) or [] if f.exists() else [])]


def test_a_new_question_is_asked_and_the_image_stays(chromium, app, fresh_project):  # noqa: F811
    page = opened(chromium, app.start_scoring()["url"], "W0003")
    criteria(app, lambda m: m["questions"].append({"label": "axon reaches the cord?", "type": "yesno", "ask": "neuron", "options": ["yes", "no"],
                                                  "cant_tell": "", "defect": ["no"], "required": True, "skip_when": ["missing"],
                                                  "outcome": "axon defect", "defs": {}}))
    back(page, app)
    assert page.evaluate("st.code") == "W0003" and "axon reaches the cord?" in page.locator("#scoreForm").inner_text()
    assert "#" not in page.url                                      # the next reload opens the first image that is not scored, as ever
    assert not page.locator("#leaveDlg").is_visible() and not page.locator("#conn").is_visible()
    page.close()


def test_what_was_not_saved_is_kept_with_its_neuron(chromium, app, fresh_project):  # noqa: F811
    three(fresh_project, NEURONS)
    page = opened(chromium, app.start_scoring()["url"], "W0002")
    had = outlines(fresh_project, "W0002")
    page.locator("[name=n1_call][value=missing]").check()           # it was "dim"
    draw(page, 2, 90)                                               # in place of its outline
    criteria(app, lambda m: m.update(neurons=["Neuron 3", "Neuron 4", "Neuron 2"]), [2, 0, 1])          # the first is called Neuron 4 now
    back(page, app, loads=False)
    said = answer(page, "Keep them")
    assert "The project changed" in said and "Your answers and the outlines you drew on W0002 are not saved yet." in said
    assert outlines(fresh_project, "W0002") == [("Neuron 4", had[0][1]), ("Neuron 3", had[2][1]), ("Neuron 2", 90)]
    form = page.evaluate("Object.fromEntries(new FormData(document.querySelector('#scoreForm')))")
    was = {r["code"]: r for r in read_csv(fresh_project / "scoring" / "scores.csv")}["W0002"]
    assert page.evaluate("st.code") == "W0002" and page.locator("#saveMsg").inner_text().startswith("Restored answers you had not saved (")
    assert (form["n2_call"], form["n3_call"], form["n1_call"]) == ("missing", was["n3_call"], was["n1_call"])
    page.close(run_before_unload=False)


def test_answers_whose_save_was_on_its_way_are_kept(chromium, app, fresh_project):  # noqa: F811
    """Saved on a slow disk, the next image opened, and then the criteria changed: the save is refused, and its image was no longer on screen."""
    page = opened(chromium, app.start_scoring()["url"], "W0001")
    held = []
    page.route("**/score", lambda r: held.append(r))
    fill(page)
    page.locator("#scoreForm button[type=submit]").click()
    page.wait_for_function("st.saving")
    show(page, "W0002")
    criteria(app, lambda m: m.update(neurons=["Neuron 2", "Neuron 1"]), [1, 0])
    held.pop().continue_()
    page.wait_for_function("st.late.size === 1")
    back(page, app)
    assert page.evaluate("st.code") == "W0002"
    page.unroute("**/score")
    page.evaluate("void openWorm('W0001')")
    page.wait_for_function("document.querySelector('#saveMsg').textContent.includes('Restored answers you had not saved')")
    assert page.locator("[name=n1_call][value=dim]").is_checked() and page.locator("[name=n2_call][value=normal]").is_checked()      # each with its neuron
    page.close(run_before_unload=False)


def test_what_was_not_saved_is_left_behind_when_the_scorer_says_so(chromium, app, fresh_project):  # noqa: F811
    three(fresh_project, NEURONS)
    page = opened(chromium, app.start_scoring()["url"], "W0002")
    had = outlines(fresh_project, "W0002")
    page.locator("[name=n1_call][value=missing]").check()
    draw(page, 2, 90)
    kept(page)
    criteria(app, lambda m: m.update(neurons=["Neuron 4", "Neuron 2", "Neuron 3"]))
    back(page, app, loads=False)
    answer(page, "Load without them")
    assert outlines(fresh_project, "W0002") == [("Neuron 4", had[0][1]), *had[1:]]
    assert page.evaluate("[st.code, st.formDirty, document.querySelector('#scoreForm').elements.n1_call.value]") == ["W0002", False, "dim"]
    assert "W0002" not in json.loads(text(fresh_project, "scoring_drafts/drafts.json"))
    page.close()


@pytest.mark.parametrize("mode", ["reassign", "keep"])
def test_answers_never_go_to_another_picture(chromium, app, fresh_project, mode):  # noqa: F811
    """Built again with new codes, the code on screen is another animal's. What is said is the same with the same codes, and whether or not
    this image's picture is another one: that would tell which code a replaced file has. Its answers open again as after a restart."""
    page = opened(chromium, app.start_scoring()["url"])
    page.locator("[name=usable][value=no]").check()
    kept(page)
    old = {r["code"]: r["file"] for r in read_csv(fresh_project / "key" / "key.csv")}
    for _ in range(20):                                             # until W0001 is another image's code
        assert app.post("run", {"step": "build", "mode": mode})["ok"]
        while app.job.running:
            page.wait_for_timeout(50)
        new = {r["code"]: r["file"] for r in read_csv(fresh_project / "key" / "key.csv")}
        if mode == "keep" or new["W0001"] != old["W0001"]:
            break
    back(page, app, loads=False)
    answer(page, "Not yet", loads=False)                            # to read what was typed; the window asks again when it is looked at
    assert page.evaluate("window.old && st.formDirty")
    page.evaluate("() => { dispatchEvent(new Event('focus')); }")
    said = answer(page, "Load the new images")
    assert "The images were built again" in said
    assert "This window has the old ones, so nothing can be saved from it any more. Your answers on W0001 are not saved." in said
    assert page.evaluate("[st.code, st.formDirty, document.querySelector('#scoreForm').elements.usable.value]") == \
        ["W0001", *((True, "no") if mode == "keep" else (False, ""))]
    assert (new == old) == (mode == "keep") and not (fresh_project / "scoring" / "scores.json").exists()
    page.close(run_before_unload=False)


def test_a_save_from_the_old_page_is_refused_and_the_page_asks(chromium, app, fresh_project):  # noqa: F811
    """Save is pressed before the page has looked: nothing is stored under the old criteria."""
    three(fresh_project, NEURONS)
    page = opened(chromium, app.start_scoring()["url"], "W0001")
    was = text(fresh_project, "scoring/scores.json")
    criteria(app, lambda m: m.update(neurons=["Neuron 2", "Neuron 1", "Neuron 3"]), [1, 0, 2])
    moved = text(fresh_project, "scoring/scores.json")
    app.start_scoring()
    page.evaluate("window.old = true")
    page.locator("[name=confidence][value=unsure]").check()
    page.locator("#scoreForm button[type=submit]").click()
    answer(page, "Keep them")
    assert was != moved == text(fresh_project, "scoring/scores.json")
    assert page.evaluate("document.querySelector('#scoreForm').elements.confidence.value") == "unsure"
    page.locator("#scoreForm button[type=submit]").click()
    page.wait_for_function("document.querySelector('#saveMsg').textContent.startsWith('Saved ')")
    now, before = (json.loads(x)["W0001"] for x in (text(fresh_project, "scoring/scores.json"), was))
    assert (now["n1_call"], now["n2_call"], now["n3_call"], now["confidence"]) == (before["n2_call"], before["n1_call"], before["n3_call"], "unsure")
    page.close()


def test_nothing_is_lost_while_the_new_page_cannot_be_loaded_or_the_work_not_kept(chromium, app, fresh_project):  # noqa: F811
    three(fresh_project, NEURONS)
    page = opened(chromium, app.start_scoring()["url"], "W0002")
    draw(page, 2, 90)
    criteria(app, lambda m: m.update(neurons=["Neuron 1", "Neuron 4", "Neuron 3"]))
    look = "() => { dispatchEvent(new Event('focus')); }"
    refuse = lambda route: route.fulfill(status=500, content_type="application/json", body='{"ok": false, "error": "the disk is full."}')
    # wormscore is there and goes away again: the window waits, and asks when it is back
    page.route("**/api/config", lambda route: route.abort())
    back(page, app, loads=False)
    page.wait_for_function("st.renewing === false")
    assert not page.locator("#leaveDlg").is_visible()
    page.unroute("**/api/config")
    page.route("**/rois", refuse)
    said = answer(page, "Keep them", loads=False)
    assert "The outlines you drew on W0002 are not saved yet." in said and "Your answers" not in said and "Kept answers" not in said
    page.wait_for_function("document.querySelector('#roiMsg').textContent === 'Not saved: the disk is full.'")
    page.wait_for_function("st.renewing === false")
    page.unroute("**/rois")
    # an open question of another kind is answered first
    page.evaluate("() => { confirmLeave(); }")
    page.evaluate(look)
    page.wait_for_function("st.renewing === false")
    assert "Leave without saving the outlines?" in page.locator("#leaveDlg").inner_text()
    page.locator("#leaveStay").click()
    page.locator(".tabs button[data-tab=score]").click()
    page.locator("[name=confidence][value=unsure]").check()
    page.route("**/draft", refuse)
    page.evaluate(look)
    answer(page, "Keep them", loads=False)
    page.wait_for_function("document.querySelector('#saveMsg').textContent === 'Not kept: the disk is full.'")
    assert page.evaluate("window.old && st.formDirty")
    page.unroute("**/draft")
    answer(page, "Keep them")                                       # asked again by itself, two seconds later
    assert outlines(fresh_project, "W0002")[-1] == ("Neuron 4", 90)
    assert page.evaluate("[st.code, document.querySelector('#scoreForm').elements.confidence.value]") == ["W0002", "unsure"]
    page.close(run_before_unload=False)


def test_a_page_whose_neurons_are_not_known_says_so_and_keeps_nothing(chromium, app, fresh_project):  # noqa: F811
    """The list was changed by hand while the tab was open: a call could go to another neuron. The app's own copy of the answers goes with them."""
    three(fresh_project, NEURONS)
    page = opened(chromium, app.start_scoring()["url"], "W0002")
    was = outlines(fresh_project, "W0002"), text(fresh_project, "scoring/scores.json")
    page.locator("[name=n1_call][value=missing]").check()
    kept(page)
    draw(page, 2, 90)
    app.stop_scoring()
    f = fresh_project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"]["neurons"] = ["Neuron 2", "Neuron 1", "Neuron 3"]
    f.write_text(json.dumps(c), encoding="utf-8")
    back(page, app, loads=False)
    answer(page, "Not yet", loads=False)
    assert page.evaluate("window.old && st.formDirty && st.roisDirty")
    page.evaluate("() => { dispatchEvent(new Event('focus')); }")
    said = answer(page, "Load the new list")
    assert "The neurons changed" in said and "This window has an old list of neurons, so nothing can be saved from it any more. Your answers and the outlines " \
        "you drew on W0002 are not saved. Note them down, then load the new list." in said
    form = page.evaluate("Object.fromEntries(new FormData(document.querySelector('#scoreForm')))")
    assert page.evaluate("st.code") == "W0002" and form["n2_call"] == "missing"
    assert (outlines(fresh_project, "W0002"), text(fresh_project, "scoring/scores.json")) == was
    page.close(run_before_unload=False)


def test_a_code_that_is_gone_after_a_new_build(chromium, app, fresh_project):  # noqa: F811
    page = opened(chromium, app.start_scoring()["url"], "W0006")
    cur = E.current(fresh_project)
    sources = [dict(s, **{"from": i}) for i, s in enumerate(cur["sources"])]
    sources[0]["exclude"] = [{"match": "*control_01*", "reason": "a male"}]
    assert E.save(fresh_project, {"project_name": cur["project_name"], "sources": sources})["ok"]
    assert app.post("run", {"step": "build", "mode": "reassign"})["ok"]
    while app.job.running:
        page.wait_for_timeout(50)
    back(page, app)                                                 # nothing is unsaved: it loads the images there are
    assert page.evaluate("[st.code, st.worms.length]") == ["W0001", 5]
    page.close()


def test_the_apps_own_window_keeps_what_was_not_saved_while_another_project_is_open(chromium, app, fresh_project):  # noqa: F811
    """It has one address for every project, and is told to load again when another one is opened (desktop.py). Work that is not saved
    stays on screen; it can be saved once its own project is opened again."""
    three(fresh_project, NEURONS)
    page = opened(chromium, app.start_scoring()["url"])
    draw(page, 1, 70)
    page.evaluate("st.projectId = 'another'")
    page.evaluate("() => { window.old = true; loadAgain(); }")
    page.wait_for_selector("#leaveDlg:not(.hidden)")
    assert "Leave without saving the outlines?" in page.locator("#leaveDlg").inner_text()
    page.locator("#leaveStay").click()
    assert "This scoring window belongs to another project." in page.locator("#conn").inner_text() and page.evaluate("window.old && st.roisDirty")
    page.evaluate("st.projectId = st.cfg.project_id")
    page.evaluate("loadAgain()")
    assert not page.locator("#conn").is_visible() and page.evaluate("window.old")
    page.locator("#saveRois").click()
    page.wait_for_function("!st.roisDirty")
    assert ("Neuron 1", 70) in outlines(fresh_project, "W0001")
    # nothing unsaved: it loads at once; and so it does with an outline the scorer leaves behind
    page.evaluate("() => { loadAgain(); }")
    page.wait_for_function(f"!window.old && {ON_SCREEN}")
    draw(page, 1, 80)
    page.evaluate("() => { window.old = true; st.projectId = 'another'; loadAgain(); }")
    answer(page, "Leave without saving")
    assert ("Neuron 1", 80) not in outlines(fresh_project, "W0001")
    page.close()
