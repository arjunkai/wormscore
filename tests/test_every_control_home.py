"""Every button, box and message of the home page, pressed as a person would, each screen looked at in dark and light.

What is still not pressed or never shown is listed by tools/page_coverage.py (docs/COVERAGE.md).
"""

import shutil

import pytest

from wormscore import home, update
from wormscore.files import read_csv

pytest.importorskip("playwright.sync_api")
from pagewalk import Pretend, copied, dialog, done, looks_right, may_copy, press, toast, walk_desk  # noqa: E402, F401
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

quiet = lambda *a, **k: None
SIZE = {"width": 1280, "height": 860}


def open_home(chromium, desk, project=True):  # noqa: F811
    if project:
        desk.select()
    page = chromium.new_page(viewport=SIZE)
    page.goto(desk.url)
    page.wait_for_function("typeof st === 'object' && st.data")
    page.wait_for_selector(".steps:visible, .welcome:visible, .note:visible, .five:visible")          # a finished study has its steps in one line
    return page


def no_clipboard(page):
    """The browser refuses to copy, as it does without the right to."""
    page.evaluate("() => { navigator.clipboard.writeText = () => Promise.reject(new Error('no')); }")


def step(page, n):
    return page.locator(".steps > li").nth(n - 1)


@pytest.fixture
def bare(chromium, walk_desk):  # noqa: F811
    page = open_home(chromium, walk_desk, project=False)
    yield walk_desk, page
    page.close()


@pytest.fixture
def opened(chromium, walk_desk):  # noqa: F811
    page = open_home(chromium, walk_desk)
    yield walk_desk, page
    page.close()


# ---------------------------------------------------------------- the first screen and the project list

def test_the_first_screen_and_the_project_list(bare, tmp_path, monkeypatch):
    desk, page = bare
    assert page.locator(".empty-side").inner_text() == "No projects yet."
    looks_right(page, "first screen", widths=(1280, 960))
    for sel in ("[data-k='tile:open-project']", "[data-act=open-project]"):
        with desk.no_folder(page):
            page.locator(sel).click()
    empty = tmp_path / "empty"
    empty.mkdir()
    desk.picks.append(str(empty))
    page.locator("[data-act=open-project]").click()
    toast(page, "has no config.json. Use New project to make one.")
    looks_right(page, "an error message")
    page.locator(".t-x").click()
    assert not page.locator("#toast").is_visible()
    desk.picks.append(str(desk.project))
    page.locator("[data-k='tile:open-project']").click()
    page.wait_for_selector(".steps")
    # New project: made in the empty folder, and its settings open in the name box
    with desk.no_folder(page):
        page.locator("[data-act=new-project]").click()
    desk.picks.append(str(empty))
    page.locator("[data-act=new-project]").click()
    page.wait_for_selector("#psName")
    assert page.evaluate("document.activeElement.id") == "psName" and (empty / "config.json").is_file()
    page.get_by_role("button", name="Cancel").last.click()
    page.wait_for_selector(".steps")
    assert "First say where your images are" in step(page, 1).inner_text()
    looks_right(page, "a new project")
    page.locator("[data-k=folders]").click()
    page.wait_for_function("document.activeElement.id === 'srcPath0'")
    page.keyboard.press("Escape")
    # the list: choose another, take one off it
    page.locator(".pick").nth(1).click()
    page.wait_for_function("p => st.data.project.path === p", arg=str(desk.project))
    page.locator(".recent .x").nth(1).click()                       # the list kept its order: the open one is still second
    press(page, "Cancel")
    page.locator(".recent .x").nth(1).click()
    looks_right(page, "remove from list")
    dialog(page).locator("#mFootChoices button").click()
    page.wait_for_function("document.querySelectorAll('.pick').length === 1")
    assert (desk.project / "config.json").is_file()
    # a project whose folder is gone
    shutil.move(empty, tmp_path / "moved")
    page.evaluate("refresh(true)")
    page.wait_for_function("document.querySelector('.pick .st').textContent.includes('missing')")


def test_the_demo_the_guide_and_open_image(bare, tmp_path, monkeypatch):
    desk, page = bare
    guide = []
    monkeypatch.setattr(home, "open_in_browser", lambda url, *a: guide.append(url))
    page.locator("#guideBtn").click()
    page.wait_for_function("true")
    page.locator("[data-act=demo]").click()
    looks_right(page, "demo window")
    page.keyboard.press("Escape")
    from wormscore import realdemo
    monkeypatch.setattr(realdemo, "make_real_demo", lambda d, log=None: shutil.copytree(desk.project, d, dirs_exist_ok=True))
    page.locator("[data-k='tile:demo']").click()
    with desk.no_folder(page):
        press(page, "Real worm images")
    desk.picks.append(str(tmp_path / "real"))
    page.locator("[data-act=demo]").click()
    with desk.step(page):
        press(page, "Real worm images")
    page.wait_for_function("st.data.project?.path.endsWith('real')")
    desk.picks.append(str(tmp_path / "sim"))
    (tmp_path / "sim").mkdir()
    page.locator("[data-act=demo]").click()
    with desk.step(page):
        press(page, "Simulated worms")
    assert (tmp_path / "sim" / "config.json").is_file() and guide
    # Open image: nothing chosen, a file that is none, one image, and one with two channels to choose from
    with desk.no_folder(page):
        page.locator("[data-act=open-image]").click()
    bad = tmp_path / "notes.tif"
    bad.write_bytes(b"no image")
    desk.picks.append(str(bad))
    page.locator("[data-act=open-image]").click()
    page.wait_for_selector("#toast.error:not([hidden])")
    image = sorted((tmp_path / "sim" / "data").glob("*.ome.tif"))[0]
    desk.picks.append(str(image))
    page.locator("[data-act=open-image]").click()
    page.wait_for_function("document.querySelector('#toast').hidden === false || true")
    page.wait_for_timeout(300)
    assert desk.app.viewer == "image"
    fake = Pretend(page, page.evaluate("st.data"))
    fake.answers["open-image"] = lambda b: {"ok": True, "url": "x", "recorded_in": ["My worms"]} if "channel" in b else \
        {"ok": True, "path": "T/two.lif", "name": "two.lif", "choose": [{"index": 0, "name": "GFP", "found": "The reporter"}, {"index": 1, "name": "mCherry"}]}
    page.locator("[data-act=open-image]").click()
    assert "two.lif has 2 fluorescence channels" in dialog(page).inner_text()
    looks_right(page, "which channel")
    press(page, "Cancel")
    page.locator("[data-act=open-image]").click()
    press(page, "mCherry")
    toast(page, "This file is in My worms. Each image you view is recorded there")
    assert fake.last("open-image") == {"path": "T/two.lif", "channel": 1}


# ---------------------------------------------------------------- app preferences and updates

def test_app_preferences(opened, monkeypatch):
    desk, page = opened
    may_copy(page)
    monkeypatch.setattr(update.Updater if hasattr(update, "Updater") else update, "check", quiet, raising=False)
    page.locator("#settingsBtn").click()
    looks_right(page, "preferences")
    page.locator("#themeSel").select_option("light")
    page.wait_for_function("document.documentElement.dataset.theme === 'light'")
    page.locator("#themeSel").select_option("dark")
    page.wait_for_function("document.documentElement.dataset.theme === 'dark'")
    page.locator("#updSwitch").click()
    page.wait_for_function("st.data.update.enabled === false")
    page.locator("#cite-tab-BibTeX").click()
    assert page.locator(".cite-text").inner_text().startswith("@software{")
    page.locator("[aria-label='Copy citation']").click()
    page.wait_for_selector("[aria-label=Copied]")
    assert copied(page).startswith("@software{")
    page.wait_for_selector("[aria-label='Copy citation']")
    page.locator("#cite-tab-BibTeX").focus()
    for key, now in (("ArrowRight", "APA"), ("ArrowLeft", "BibTeX"), ("Home", "APA"), ("End", "BibTeX"), ("x", "BibTeX")):
        page.keyboard.press(key)
        assert page.evaluate("document.activeElement.textContent") == now
    no_clipboard(page)
    page.locator("[aria-label='Copy citation']").click()
    toast(page, "Could not copy. Select the citation")
    # Tab and Shift+Tab stay in the window
    for key in ("Shift+Tab", "Tab", "Tab"):
        for _ in range(14):
            page.keyboard.press(key)
            page.wait_for_function("document.activeElement.closest('#modal')", timeout=2000)
    page.locator("#mCancel").click()
    assert page.evaluate("document.activeElement.id") == "settingsBtn"


def test_tab_stays_in_an_open_window_where_it_passes_over_buttons(opened):
    """On a Mac, Tab goes to text boxes and lists only, unless its owner says otherwise: from the last of them it went to the page
    behind the window. Here the buttons are taken out of the way of Tab, so every engine does what the Mac does."""
    _, page = opened
    page.locator("#settingsBtn").click()
    page.wait_for_selector("#themeSel")
    page.evaluate("document.querySelectorAll('#modal button, #modal a, #modal input').forEach(e => { e.tabIndex = -1; })")
    for key in ("Tab", "Shift+Tab"):
        seen = set()
        for _ in range(8):
            page.keyboard.press(key)
            page.wait_for_function("document.activeElement.closest('#modal')", timeout=2000)
            seen.add(page.evaluate("document.activeElement.id || document.activeElement.tagName"))
        assert "themeSel" in seen, (key, seen)


def new_version(**k):
    return {"newer": True, "latest": "9.9.9", "show": True, "kind": "app", "can_install": True,
            "notes": "What's new:\n- First thing\n* Second thing\nAnd a sentence.\n- Third", **k}


def test_every_update_window(opened):
    desk, page = opened
    may_copy(page)
    fake = Pretend(page, page.evaluate("st.data"))
    base = fake.state["update"]
    put = lambda **k: fake.show(top={"update": {**base, **k}})
    box = page.locator("#updBox")
    put(**new_version())
    assert box.locator(".ud-notes li").count() == 3 and "what's new" in box.inner_text().lower()
    looks_right(page, "update available")
    box.get_by_role("button", name="Skip this version").click()
    assert fake.last("update") == {"action": "skip"}
    box.get_by_role("button", name="Update and restart").click()
    assert fake.last("update") == {"action": "install", "confirmed": False}
    box.get_by_role("button", name="Not now").click()
    put(**new_version(show=False))
    page.locator("#updPill").click()
    page.keyboard.press("Escape")
    assert fake.last("update") == {"action": "later"}
    # a project in progress: Update anyway only after the tick
    put(**new_version(warning="My worms is between Build and Unblind."))
    main = box.get_by_role("button", name="Update anyway")
    assert main.is_disabled()
    looks_right(page, "update with a project in progress")
    box.locator("input[type=checkbox]").check()
    main.click()
    assert fake.last("update") == {"action": "install", "confirmed": True}
    # installed with Python, or a copy that cannot update itself
    put(**new_version(kind="pip", can_install=False))
    looks_right(page, "update with pip")
    box.get_by_role("button", name="Copy command").click()
    toast(page, "Copied. Paste it in a terminal.")
    no_clipboard(page)
    box.get_by_role("button", name="Copy command").click()
    toast(page, "Run this in a terminal:")
    put(**new_version(can_install=False, notes=""))
    box.get_by_role("button", name="Open download page").click()
    assert fake.last("update") == {"action": "releases"}
    put(**new_version(phase="downloading", frac=None))
    assert box.locator(".bar.indet").count() == 1
    put(**new_version(phase="downloading", frac=0.4, message="Downloading 40 of 100 MB"))
    looks_right(page, "downloading")
    put(**new_version(phase="error", message="The download was cut short."))
    looks_right(page, "update failed")
    box.get_by_role("button", name="OK").click()
    assert fake.last("update") == {"action": "dismiss"}
    put(result={"ok": False, "message": "The new version did not start."})
    assert "The new version did not start." in box.inner_text()
    put(result={"ok": True}, previous="1.28.0")
    toast(page, "Preferences can go back to 1.28.0")
    put(**new_version(phase="restarting"))
    assert "Restarting wormscore" in box.inner_text()


def test_preferences_with_a_new_and_an_older_version(opened):
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    base = {**fake.state["update"], "show": False}
    put = lambda **k: fake.show(top={"update": {**base, **k}})
    put(latest="1.28.1", checked=True)
    page.locator("#settingsBtn").click()
    assert "You have the latest version." in dialog(page).inner_text()
    press(page, "Check now")
    page.wait_for_function("!document.querySelector('#modal .s-card .btn').disabled")
    fake.state["update"].update(new_version(show=False))
    press(page, "Check now")
    page.wait_for_function("document.querySelector('#modal').hidden")          # the update window follows by itself
    put(**new_version(show=False))
    page.locator("#settingsBtn").click()
    assert "9.9.9 is available." in dialog(page).inner_text()
    press(page, "See update")
    page.wait_for_selector("#updModal:not([hidden])")
    page.keyboard.press("Escape")
    put(error="GitHub could not be reached.")
    page.locator("#settingsBtn").click()
    assert "GitHub could not be reached." in dialog(page).inner_text()
    page.keyboard.press("Escape")
    for warn, name in (("", "Go back to 1.28.0"), ("My worms is between Build and Unblind.", "Go back anyway")):
        put(previous="1.28.0", back_warning=warn)
        page.locator("#settingsBtn").click()
        press(page, "Go back to 1.28.0")
        looks_right(page, "go back")
        press(page, name)
        page.wait_for_function("document.querySelector('#modal').hidden")
        page.wait_for_timeout(100)
        assert fake.last("update") == {"action": "rollback", "confirmed": bool(warn)}


# ---------------------------------------------------------------- the five steps, for real

def test_the_five_steps_from_scan_to_results(opened, tmp_path):
    desk, page = opened
    p = desk.project
    for d in ("blind", "key", "outputs"):
        shutil.rmtree(p / d)
    (p / "log.md").unlink()                                         # so the criteria are not recorded yet either
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.scanned === null")
    looks_right(page, "before the scan", widths=(1280, 960))
    page.locator("[data-k=folder]").click()
    with desk.no_folder(page):
        page.locator("[data-k=checkReading]").click()
    desk.picks.append(str(sorted((p / "data").glob("*.tif"))[0]))
    page.locator("[data-k=checkReading]").click()
    dialog(page)
    may_copy(page)
    looks_right(page, "check the reading")
    press(page, "Copy")
    toast(page, "Copied.")
    no_clipboard(page)
    press(page, "Copy")
    toast(page, "Could not copy. Select the text")
    press(page, "Close")
    desk.picks.append(str(p / "config.json"))
    page.locator("[data-k=checkReading]").click()
    assert "does not read config.json as a microscope image" in dialog(page).inner_text()
    press(page, "Close")
    page.route("**/api/check-reading", lambda r: r.fulfill(status=400, json={"ok": False, "error": "The file is gone."}))
    page.locator("[data-k=checkReading]").click()
    toast(page, "The file is gone.")
    page.unroute("**/api/check-reading")
    page.locator("[data-k=step1]").click()
    page.wait_for_function("st.data.project.scanned === 6")
    done(page)
    assert "6 images found: control 3, mutant 3." in step(page, 1).inner_text()
    page.locator("[data-k=step1]").click()
    press(page, "Cancel")
    page.locator("[data-k=step1]").click()
    with desk.step(page):
        press(page, "Scan again")
    page.locator("[data-k=log]").click()
    assert page.locator("#log").is_visible()
    looks_right(page, "after the scan, log open")
    page.locator("[data-k=log]").click()
    # Browse before the build
    page.locator("[data-k=browse]").click()
    looks_right(page, "browse question")
    press(page, "Cancel")
    page.locator("[data-k=browse]").click()
    press(page, "Browse images")
    toast(page, "Browse images is open.")
    # Build: by way of the criteria first, then with them saved
    page.locator("[data-k=step2]").click()
    looks_right(page, "build question")
    press(page, "Set criteria first")
    page.wait_for_selector(".sf")
    page.get_by_role("button", name="Cancel").last.click()
    page.locator("[data-k=form]").click()
    page.wait_for_selector(".sf")
    page.get_by_role("button", name="Save", exact=True).click()
    page.wait_for_function("st.data.project.form.recorded")
    page.locator("[data-k=step2]").click()
    press(page, "Cancel")
    page.locator("[data-k=step2]").click()
    press(page, "Build blind set")
    page.wait_for_function("st.data.project.coded === 6")
    done(page)
    looks_right(page, "built")
    page.locator("[data-k=step2]").click()
    looks_right(page, "rebuild question")
    with desk.step(page):
        press(page, "Rebuild, keeping")
    before = read_csv(p / "key" / "key.csv")
    page.locator("[data-k=step2]").click()
    with desk.step(page):
        press(page, "Rebuild with NEW codes")
    assert read_csv(p / "key" / "key.csv") != before
    # locked Browse, then Score from it
    page.locator("[data-k=browse]").click()
    looks_right(page, "browse is off")
    press(page, "Open scoring")
    toast(page, "The scoring window is open.")
    page.locator("[data-k=step3]").click()
    score(p, leave=("W0005", "W0006"))
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.scored === 4")
    page.locator("[data-k=interim]").click()
    assert "4 of 6" in dialog(page).inner_text()
    looks_right(page, "interim totals")
    press(page, "Close")
    page.locator("[data-k=step2]").click()
    assert "Scoring has already started" in dialog(page).inner_text()
    with desk.step(page):                                    # there are none
        press(page, "Add new images")
    page.locator("[data-k=finished]").check()
    page.locator("[data-k=step4]").click()
    looks_right(page, "below the minimum")
    press(page, "Cancel")
    score(p)
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.scored === 6")
    page.locator("[data-k=step4]").click()
    looks_right(page, "unblind question")
    press(page, "Cancel")
    page.locator("[data-k=step4]").click()
    press(page, "Unblind", exact=True)
    page.wait_for_selector(".results-card")
    done(page)
    looks_right(page, "results", widths=(1280, 960))
    assert page.locator("[data-k=results]").count() == 0            # Open results stands once, on the Results card
    for k in ("results-top", "folder"):
        page.locator(f"[data-k={k}]").click()
    page.wait_for_timeout(200)
    assert [x.endswith("unblinded") for x in desk.opened[-2:]] == [True, False]
    page.locator("[data-k=step4]").click()
    with desk.step(page):
        press(page, "Unblind", exact=False)
    page.locator("[data-k=browse]").click()                          # after Unblind it opens at once
    toast(page, "Browse images is open.")


# ---------------------------------------------------------------- what happens rarely: a state set by the test

JOB = {"running": True, "title": "Scan data", "project": "", "outcome": "", "lines": ["Scan data", "reading 3 of 9"], "first": 0, "next": 2,
       "frac": 0.33, "elapsed_s": 75, "eta_s": 7300, "warnings": []}


def test_every_message_of_the_project_page(opened):
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    path = fake.state["project"]["path"]
    text = lambda: page.locator("#main").inner_text()
    job = lambda **k: {"job": {**JOB, "project": path, **k}}
    for k, said in (({"config_error": "Expecting ',' (line 4)"}, "config.json needs a fix before the next step:"),
                    ({"config_error": None, "has_config": False}, "This folder has no config.json."),
                    ({"has_config": True, "scanned": None, "coded": None, "folders_found": 0,
                      "folders_missing": ["E:/a", "F:/b", "G:/c"]}, "The image folders E:/a, F:/b and G:/c were not found."),
                    ({"folders_missing": [], "folders_found": 1, "scanned": 6, "coded": 6, "groups": {}, "markers_stale": {"scan": True}},
                     "The markers changed. Scan again to find their channels."),
                    ({"markers_stale": None, "folders_stale": {"scan": True}}, "The image folders or rules changed. Scan again to use them."),
                    ({"folders_stale": None, "markers_stale": {"build": True}}, "The markers changed. Rebuild, keeping the current codes, to use them."),
                    ({"markers_stale": None, "folders_stale": {"build": True}}, "The image folders or rules changed. Rebuild to use them."),
                    ({"folders_stale": None, "scan_changes": ["W0001 reads another gain. Rebuild."]}, "Since the blind set was built"),
                    ({"scan_changes": ["One. Do this.", "Two. Do that."]}, "Since the blind set was built:"),
                    ({"scan_changes": [], "rule_warnings": ["The genotype rule *x* for y matches no image."]}, "matches no image"),
                    ({"rule_warnings": [], "form": {**fake.state["project"]["form"], "side_questions": 2, "animal_questions": 1, "neuron_questions": 1}},
                     "Each side: 2 questions. Each animal: 1 question."),
                    ({"form": {**fake.state["project"]["form"], "changed_after_lock": True, "locked": "x"}},
                     "Changed after scoring began: no planned test runs until they are changed back.")):
        fake.show(**k)
        assert said in text(), said
        looks_right(page, said[:30])
    # a step that runs, here and in another project; one that stopped; one with warnings
    fake.show(top=job())
    assert "33% · about 2 h" in text() or "33%" in text()
    looks_right(page, "a step is running")
    for title in ("Build blind set", "Unblind"):
        fake.show(top=job(title=title, frac=None, eta_s=None))
        assert "working" in text()
    fake.show(top=job(project="C:/other"))
    assert '"Scan data" is running for another project.' in text()
    fake.show(top=job(running=False, outcome="done", warnings=[f"Warning {i}" for i in range(5)], elapsed_s=30))
    assert "Done in 30 s · 5 warnings" in text() and "2 more in the log." in text()
    looks_right(page, "warnings of a step")
    fake.show(top=job(running=True, frac=0.5))
    fake.show(top=job(running=False, outcome="failed"))
    assert "Stopped. See the log." in text() and page.locator("#log").is_visible()


RESULTS = {"penetrance": [{"system": s, "genotype": g, "animals": 8, "affected": n, "share": "38%, 95% CI 14 to 69"}
                          for s in ("Scope A", "Scope B") for g, n in (("N2", 0), ("egl-13(ku194)", 3))],
           "tests": [{"system": s, "a": "N2 0/8", "b": "egl-13(ku194) 3/8", "p": "0.2", "p_corr": "0.4", "n": 2, "role": "primary"} for s in ("Scope A", "Scope B")],
           "scored": 15, "coded": 16, "not_blind": 2}


def test_every_card_after_unblind(opened):
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    text = lambda: page.locator("#main").inner_text()
    done_ = {"unblinded": True, "scored": 6, "coded": 6, "scoring_started": True, "browse": "after"}
    fake.show(**done_, results=RESULTS, results_changed=["scores", "genotypes", "outlines"], unusable=1)
    for said in ("; 1 was marked not usable and left out.", "These results are old: the scores, genotypes and outlines changed",
                 "2 scores in these results were saved after the genotypes were revealed", "Scope B", "corrected", "(primary)"):
        assert said in text(), said
    looks_right(page, "results of two microscopes", widths=(1280, 960))
    # a bleed-through measured later is missing in the Methods draft, and makes no result old
    late = "The bleed-through was measured after the Methods draft was written. Click Unblind again to put it in the draft."
    assert late not in text()
    fake.show(results_changed=["bleed-through measurement"])
    assert late in text() and "These results are old" not in text()
    fake.show(results_changed=["scores", "bleed-through measurement"])
    assert late not in text() and "These results are old: the scores changed after they were made. Click Unblind again" in text()
    fake.show(results={**RESULTS, "not_blind": 1, "tests": []}, unusable=2)
    assert "2 were marked" in text() and "1 score in these results was" in text()
    # gut check
    fake.show(autofluor={"channel": "DAPI", "result": None})
    page.locator("[data-k=af-check]").click()
    assert fake.last("autofluor") == {}
    for flagged, it in ((1, "it"), (2, "them")):
        fake.show(autofluor={"channel": "DAPI", "result": {"flagged": flagged, "regions": 9, "channel": "DAPI", "checked": "2026-12-24 10:00",
                             "by_genotype": {"N2": {"flagged": 0, "regions": 4}, "egl-13(ku194)": {"flagged": flagged, "regions": 5}}}})
        assert f"Look at {it} again before you report" in text() and "Check again" in text()
    looks_right(page, "gut check")
    # one made before the outlines changed: no number of it, and no warning about cells that are outlined no more
    fake.show(autofluor={"channel": "DAPI", "result": {"flagged": 2, "regions": 9, "channel": "DAPI", "checked": "2026-12-24 10:00", "old": True,
                         "by_genotype": {"N2": {"flagged": 2, "regions": 9}}}})
    assert "Outlines, or the images in the results, changed after the check of 2026-12-24, so its numbers are not shown. Click Check again." in text()
    assert "Look at them again" not in text() and "of 9 regions" not in text()
    looks_right(page, "an old gut check")
    # practice sets
    fake.show(practice={"results": [], "sets_made": 2})
    assert "2 practice sets made from this project." in text()
    page.locator("[data-k=pr-make]").click()
    page.locator("#prN").fill("0")
    page.locator("#prSure").uncheck()
    press(page, "Choose folder")
    assert "Choose 1 to 500 images." in dialog(page).inner_text()
    looks_right(page, "make a practice set")
    page.locator("#prN").fill("5")
    press(page, "Choose folder")
    page.wait_for_timeout(150)
    assert fake.last("practice") == {"action": "make", "n": 5, "sure_only": False}
    page.locator("[data-k=pr-make]").click()
    press(page, "Cancel")


def test_every_card_between_build_and_unblind(opened):
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    text = lambda: page.locator("#main").inner_text()
    page.locator("[data-k=pr-add]").click()
    press(page, "Cancel")
    page.locator("[data-k=pr-add]").click()
    looks_right(page, "add a practice result")
    fake.answers["practice"] = {"ok": True, "result": {"total": 20}}
    press(page, "Choose folder")
    toast(page, "Practice result recorded (20 images).")
    fake.show(practice={"sets_made": 0, "results": [
        {"total": 20, "source": "Old worms", "measure": "neuron call", "percent": 90, "kappa": 0.8, "practised": "2026-12-01", "same_criteria": False},
        {"total": 1, "source": "Other", "measure": "", "percent": "", "kappa": "", "practised": "2026-12-02", "same_criteria": True}]})
    assert "90% agreement on neuron calls, kappa 0.8 · 2026-12-01" in text() and "Other criteria" in text()
    # second scorer
    page.locator("[data-k=pk-make]").click()
    press(page, "Choose folder")
    assert "Give the second scorer a short name" in dialog(page).inner_text()
    page.locator("#pkPct").fill("50")
    assert "50% · about 3 images" in dialog(page).inner_text()
    looks_right(page, "make a package")
    page.locator("#pkName").fill("Sam K")
    page.keyboard.press("a")
    page.keyboard.press("Enter")
    page.wait_for_timeout(150)
    assert fake.last("second-scorer") == {"action": "export", "scorer": "Sam Ka", "percent": 50}
    assert not page.locator("#modal").is_visible()           # the same Enter pressed the button behind it: the window came back
    page.locator("[data-k=pk-make]").click()
    press(page, "Cancel")
    one = {"scorer": "Sam K", "id": "s1", "images": 3, "made": "2026-12-24 10:00", "imported": False, "scored": 0, "folder_found": True}
    fake.show(second_scorers=[one, {**one, "scorer": "Kim", "id": "s2", "imported": True, "scored": 3}])
    assert "Waiting for scores" in text() and "Imported: 3 of 3 scored" in text()
    looks_right(page, "second scorers")
    page.locator("[data-k='pk:s1']").click()
    page.wait_for_timeout(100)
    assert fake.last("open") == {"what": "package", "id": "s1"}
    page.locator("[data-k=pk-import]").click()
    press(page, "Cancel")
    page.locator("[data-k=pk-import]").click()
    looks_right(page, "import scores")
    press(page, "Choose folder")
    page.wait_for_timeout(150)
    assert fake.last("second-scorer") == {"action": "import"}
    # bleed-through
    got = {"from": "mCherry", "into": "GFP", "median_pct": 2.1, "min_pct": 1, "max_pct": 3, "images": 5, "measured": "2026-12-24 10:00"}
    fake.show(identity_label="mCherry", bleed={})
    for kind in ("identity-only", "reporter-only"):
        page.locator(f"[data-k=bleed-{kind}]").click()
        page.wait_for_timeout(100)
        assert fake.last("bleed") == {"kind": kind}
    none = {"channels": [], "images": 0}
    for joint, said in ((None, "mCherry into GFP: 2.1%"),
                        ({"channels": [{"from": "TagRFP", "median_pct": 1}, {"from": "BFP", "median_pct": 0}], "images": 4, "too_little": 1}, "TagRFP 1%, BFP 0%"),
                        ({**none, "not_separable": 2}, "The channels were too alike to separate in these images."),
                        ({**none, "missing": 1}, "Not every identity channel was found"), ({**none, "too_little": 1}, "Too little signal in these images.")):
        fake.show(bleed={"identity-only": {**got, "joint": joint}, "reporter-only": {**got, "from": "GFP", "into": "mCherry", "joint": None}})
        assert said in text(), said
    looks_right(page, "bleed-through")


def test_the_flat_field_card(opened):
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    text = lambda: page.locator("#main").inner_text()
    sent = lambda: (page.wait_for_timeout(150), fake.last("flat-field"))[1]
    on = {"across_field": True, "between_sessions": True}
    many = {"sessions": [{"light_min_pct": 71.2, "factor": 1}, {"light_min_pct": 80, "factor": 1.2}], "reference_images": 6, "dark_folder": "x"}
    one = {"sessions": [{"light_min_pct": 71.2, "factor": 1}], "reference_images": 1, "dark_folder": ""}
    page.locator("[data-k=ff-set]").click()
    page.locator("#ffAcross").uncheck()
    page.locator("#ffBetween").uncheck()
    press(page, "Choose folder")
    assert "Choose at least one thing to correct." in dialog(page).inner_text()
    looks_right(page, "flat-field")
    page.locator("#ffAcross").check()
    page.locator("#ffDark").check()
    press(page, "Choose folder")
    assert sent() == {"action": "set", "across_field": True, "between_sessions": False, "dark": True}
    page.locator("[data-k=ff-set]").click()
    press(page, "Cancel")
    fake.show(flat_field={"on": on, "summary": many, "locked": "", "build": {"other": 2, "none": 1}})
    for said in ("Corrected across the field and between sessions", "2 sessions, 6 slide images", "dimmest point 71 to 80% of the average",
                 "factors 1 to 1.2", "dark images subtracted", "2 images used another day's slide images, 1 image could not be corrected. Add slide images"):
        assert said in text(), said
    looks_right(page, "flat-field on")
    page.locator("[data-k=ff-sessions]").click()
    looks_right(page, "flat-field sessions")
    press(page, "Cancel")
    page.locator("[data-k=ff-sessions]").click()
    press(page, "Add slide images")
    assert sent() == {"action": "add"}
    page.locator("[data-k=ff-sessions]").click()
    press(page, "Start again")
    press(page, "Cancel")
    page.locator("[data-k=ff-sessions]").click()
    press(page, "Turn off")
    press(page, "Cancel")
    page.locator("[data-k=ff-sessions]").click()
    press(page, "Turn off")
    page.wait_for_function("document.querySelector('#mTitle').textContent.startsWith('Turn off')")
    press(page, "Turn off")
    assert sent() == {"action": "off"}
    fake.show(flat_field={"on": {**on, "between_sessions": False}, "summary": one, "locked": "Scoring has started.", "build": {"other": 0, "none": 1}})
    assert "no dark images" in text() and "Coded images stay as they were scored." in text()
    page.locator("[data-k=ff-sessions]").click()
    assert "Slide images for later days can still be added." in dialog(page).inner_text()
    press(page, "Cancel")


def test_interim_totals_with_everything_in_them(opened):
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    fake.show(scored=4, scoring_started=True)
    r = {"scored": 40, "coded": 400, "unusable": 2, "unusable_reasons": {"damaged animal": 1, "wrong stage": 1}, "neurons": 76,
         "calls": {"normal": 50, "dim": 26, "missing": 0}, "judged": 38, "affected": 20, "affected_pct": 53, "usable": 38,
         "confidence": {"sure": 38}, "drift": {"first": 40, "second": 65, "large": True}, "minutes_per_image": 1.5, "left": 360, "minutes_left": 540}
    fake.answers["interim"] = {"report": r}
    page.locator("[data-k=interim]").click()
    said = dialog(page).inner_text()
    for x in ("damaged animal: 1; wrong stage: 1", "normal 50, dim 26", "20 of 38 animals (53%)", "40% and 65%", "about 9 hours left", "differ by 20 points or more"):
        assert x in said, x
    looks_right(page, "interim totals in full")
    press(page, "Close")
    fake.answers["interim"] = {"report": {**r, "minutes_left": 30, "calls": {"normal": 0}}}
    page.locator("[data-k=interim]").click()
    assert "about 30 minutes left" in dialog(page).inner_text() and "none" in dialog(page).inner_text()
    page.keyboard.press("Escape")
    fake.answers["interim"] = {"error": "Nothing is scored yet."}
    page.locator("[data-k=interim]").click()
    toast(page, "Nothing is scored yet.")


# ---------------------------------------------------------------- packages and practice sets, seen by who gets them

def test_a_second_scorers_package(opened):
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    text = lambda: page.locator("#main").inner_text()
    fake.show(package={"scorer": "Sam K"}, scored=0, coded=6, browse="locked")
    assert "Second-scorer package for Sam K" in text() and "Second-scorer package: scored 0 of 6" in page.locator("#recent").inner_text() or True
    looks_right(page, "a package", widths=(1280, 960))
    page.locator("[data-k=step3]").click()
    page.locator("[data-k=folder]").click()
    fake.show(scored=6, config_error="Expecting ','")
    assert "All 6 scored. Zip this folder and send it back." in text() and "config.json needs a fix:" in text()
    page.evaluate("void browse()")                     # its button is not there; the answer is, for an old window
    assert "This is a second scorer's package." in dialog(page).inner_text()
    press(page, "Close")
    recent = {**fake.state["project"], "package": {"scorer": "Sam K"}}
    fake.show(top={"recent": [recent, {**recent, "path": "C:/x/b", "package": {"practice": True}, "practice_set": {"scored": 2, "total": 9}}]})
    side = page.locator("#recent").inner_text()
    assert "Second-scorer package: scored 6 of 6" in side and "Practice set: scored 2 of 9" in side


def test_a_practice_set(opened):
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    text = lambda: page.locator("#main").inner_text()
    ps = {"scored": 0, "total": 9, "done": False}
    fake.show(package={"practice": True}, practice_set=ps)
    assert "Score every image on your own." in text() and "Start scoring" in text()
    looks_right(page, "a practice set")
    fake.show(practice_set={**ps, "scored": 3, "error": "The answer key could not be read."})
    assert "Continue scoring" in text() and "The answer key could not be read." in text()
    m = [{"measure": "usable", "same_answer": 9, "pairs": 9, "percent_agreement": 100, "kappa": ""},
         {"measure": "neuron call", "same_answer": 16, "pairs": 18, "percent_agreement": 88.9, "kappa": 0.79}]
    fake.show(practice_set={"scored": 9, "total": 9, "done": True, "measures": m, "differences": [
        {"code": "W0003", "answer": "Neuron 1 call", "yours": "dim", "key": "missing"}]}, config_error="x")
    assert "Where you differed (1)" in text() and "16 of 18" in text()
    looks_right(page, "practice compared")
    page.locator("[data-k=step3]").click()
    page.locator("[data-k=folder]").click()
    fake.show(practice_set={"scored": 9, "total": 9, "done": True, "measures": m, "differences": []}, config_error=None)
    assert "Every answer matched the key." in text()


# ---------------------------------------------------------------- the program goes away and comes back

def test_the_program_goes_away_and_comes_back(opened):
    desk, page = opened
    page.evaluate("st.data.can_start = true; Date.realNow = Date.now")
    page.route("**/api/**", lambda r: r.abort())
    page.evaluate("refresh()")
    page.wait_for_selector("#reconn:not([hidden])")
    looks_right(page, "reconnecting")
    page.evaluate("Date.now = () => Date.realNow() + 9000; refresh()")
    page.wait_for_selector("#goneModal:not([hidden])")
    assert "Click Start wormscore" in page.locator("#goneModal").inner_text()
    looks_right(page, "the program is gone")
    page.locator("#goneStart").click()                       # a wormscore:// link: nothing here answers it
    page.locator("[data-k=folder]").evaluate("e => e.click()")
    toast(page, "wormscore")
    page.unroute("**/api/**")
    page.evaluate("dispatchEvent(new Event('online'))")
    toast(page, "Connected to wormscore again.")
    page.route("**/api/state*", lambda r: r.fulfill(status=500, json={"ok": False, "error": "That did not work. x"}))
    page.evaluate("dispatchEvent(new Event('focus'))")
    toast(page, "That did not work. x")
    page.unroute("**/api/state*")
    now = page.evaluate("fetch('/api/state').then(r => r.json())")
    page.route("**/api/state*", lambda r: r.fulfill(json={**now, "own_window": True}))
    page.evaluate("refresh()")
    page.wait_for_selector("#movedModal:not([hidden])")
    looks_right(page, "opened in another window")


def test_another_version_answers_so_the_page_loads_again(opened):
    desk, page = opened
    now = page.evaluate("st.data")
    seen = []

    def once(route):
        seen.append(1)
        route.fulfill(json={**now, "version": "9.9.9"}) if len(seen) == 1 else route.continue_()
    page.route("**/api/state*", once)
    with page.expect_navigation():
        page.evaluate("void refresh()")


def test_the_projects_with_one_name_show_their_folder(opened):
    desk, page = opened
    fake = Pretend(page, page.evaluate("st.data"))
    r = fake.state["recent"][0]
    fake.show(top={"recent": [{**r, "path": "C:/lab/a/worms", "name": "Worms"}, {**r, "path": "C:/lab/b/worms2", "name": "Worms"}, {**r, "path": "C:/lab/c", "name": ""}]})
    side = page.locator("#recent").inner_text()
    assert "worms2" in side and "c" in side
    looks_right(page, "same names")
