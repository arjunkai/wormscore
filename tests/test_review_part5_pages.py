"""The pages save what the user chose (review of 1.26.31, part 5: app.js, home.js, form.js).

Each test drives the real page in Chromium. The scoring page tests reuse the made-up images of
test_review_part3_page.py; the home screen tests reuse the home server fixture of test_home.py.
Needs Playwright with Chromium (skipped without it).
"""
import json

import pytest

from test_home import call, desk  # noqa: F401  (the home server fixture, reused)
from test_review_part3_page import (chromium, edit_scoring, make_project, opened, pick, posts, save,  # noqa: F401
                                    score_posts, serving)
from test_scoring_page import playwright  # noqa: F401

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def webkit(playwright):  # noqa: F811
    try:
        b = playwright.webkit.launch()
    except Exception as exc:          # the engine is not installed on this computer
        pytest.skip(f"webkit is not installed for Playwright ({type(exc).__name__})")
    yield b
    b.close()


@pytest.fixture
def blocks(fresh_project):
    return make_project(fresh_project)


def answer_all(page):
    for name, value in (("usable", "yes"), ("cells_seen", "1"), ("n1_call", "normal"), ("n2_call", "normal"),
                        ("confidence", "sure")):
        pick(page, name, value)


# ------------------------------------------------------------------ the scoring page


def save_then_next_while_it_saves(srv, page):
    """Save W0001, and open the next image (N) while the save waits for the disk."""
    answer_all(page)
    srv.project.lock.acquire()            # the save waits, as on a slow or busy disk
    try:
        save(page)
        page.wait_for_function("st.saving")
        page.keyboard.press("n")          # the next image, while W0001 saves
        page.wait_for_function("st.code === 'W0002' && !st.loading && st.drawn")
    finally:
        srv.project.lock.release()
    page.wait_for_function("!st.saving")
    page.wait_for_timeout(300)


# review of 1.26.31: a save that answered after the next image opened marked that image saved and switched it to Outline cells
def test_a_save_that_answers_after_the_next_image_opened_leaves_that_image_unsaved(chromium, blocks):
    with serving(blocks) as (srv, url):
        page = opened(chromium, url)
        save_then_next_while_it_saves(srv, page)
        assert "W0001" in srv.project.load("scores.json", {})          # the save itself went to the right code
        assert "W0002" not in srv.project.load("scores.json", {})
        # W0002 has no score: it should still say nothing is saved and stay on the Score step
        state = page.evaluate("""() => ({code: st.code, score: st.score, tab: st.tab,
            markOff: document.querySelector('#markTab').getAttribute('aria-disabled'),
            msg: document.querySelector('#saveMsg').textContent})""")
        assert state == {"code": "W0002", "score": None, "tab": "score", "markOff": "true", "msg": ""}


# review of 1.26.31: after that race the next image kept the saved image's score version, so its first save warned of another window
def test_saving_the_next_image_after_that_race_gives_no_other_window_warning(chromium, blocks):
    with serving(blocks) as (srv, url):
        page = opened(chromium, url)
        save_then_next_while_it_saves(srv, page)
        page.locator(".tabs button[data-tab=score]").click()
        answer_all(page)                       # one window only: W0002 is scored here and nowhere else
        save(page)
        page.wait_for_function("st.worms.find(w => w.code === 'W0002').scored")
        page.wait_for_timeout(200)
        assert page.locator("#saveMsg").inner_text().startswith("Saved ")


# review of 1.26.31: list options had no value, so an answer with two spaces was sent collapsed and refused
def test_an_answer_from_a_long_list_is_saved_as_the_criteria_spell_it(chromium, blocks):
    # more than 7 answers: asked as a list (a <select>). One answer, as typed in config.json, has two spaces.
    stage = {"id": "stage", "label": "Stage",
             "options": ["L1", "L2", "L3", "L4", "young adult", "day  1", "day 2", "older"]}
    edit_scoring(blocks, animal_questions=[stage])
    with serving(blocks) as (srv, url):
        page = opened(chromium, url)
        sent = posts(page)
        answer_all(page)
        page.locator('#scoreForm select[name="a_stage"]').select_option(index=6)     # "day  1" ("choose" is 0)
        save(page)
        page.wait_for_function("!st.saving && document.querySelector('#saveMsg').textContent !== ''")
        page.wait_for_timeout(200)
        assert score_posts(sent)[0]["a_stage"] == "day  1", page.locator("#saveMsg").inner_text()
        assert srv.project.load("scores.json", {})["W0001"]["a_stage"] == "day  1"


# ------------------------------------------------------------------ the home screen: criteria builder


def home_page(chromium, desk, section):  # noqa: F811
    call(desk["port"], "POST", "/api/select", {"path": str(desk["project"])})
    page = chromium.new_page(viewport={"width": 1400, "height": 900})
    page.goto(f"http://127.0.0.1:{desk['port']}/")
    page.wait_for_function("st.data && st.data.project")
    page.evaluate(f"openProjectSettings('{section}')")
    page.wait_for_selector(".ps-foot")
    return page


def press_save(page, project):
    before = (project / "config.json").read_text(encoding="utf-8")
    page.locator(".ps-foot button", has_text="Save").click()
    for _ in range(100):
        if not page.locator(".ps-foot").count() or not page.locator(".ps-foot .m-err").is_hidden():
            break
        page.wait_for_timeout(50)
    err = page.locator(".ps-foot .m-err").inner_text() if page.locator(".ps-foot").count() else ""
    after = json.loads((project / "config.json").read_text(encoding="utf-8"))
    return after, err, before != (project / "config.json").read_text(encoding="utf-8")


def question(cfg, label):
    return next(q for q in cfg["scoring"]["neuron_questions"] if q["label"] == label)


def add_question(page, label):
    page.locator("button", has_text="Add question").click()
    n = page.locator(".sf-q").count()
    page.locator(f"[aria-label='Question {n}']").fill(label)
    return n


# review of 1.26.31: renaming a call moved every skip rule naming its old text, so typing a new call through "missing" took its rule
def test_typing_a_new_call_does_not_move_another_calls_skip_rule(chromium, desk):  # noqa: F811
    page = home_page(chromium, desk, "form")
    add_question(page, "Axon reaches the ring?")          # a new question is skipped when the call is missing
    page.locator("button", has_text="Add call").click()   # a new call, at the end
    page.locator("[aria-label='Call 4']").click()
    page.keyboard.type("missing (unsure)")                # passes through "missing" while it is typed
    after, err, _ = press_save(page, desk["project"])
    assert err == ""
    sc = after["scoring"]
    assert sc["calls"] == ["normal", "dim", "missing", "missing (unsure)"]
    assert question(after, "Axon reaches the ring?")["skip_when_calls"] == ["missing"]


# review of 1.26.31: the server trimmed calls but not skip rules, so a call typed with a space at the end had its skip rule refused
def test_a_call_typed_with_a_space_at_the_end_is_saved(chromium, desk):  # noqa: F811
    page = home_page(chromium, desk, "form")
    add_question(page, "Axon reaches the ring?")          # skipped when the call is missing
    page.locator("[aria-label='Call 3']").click()
    page.keyboard.press("End")
    page.keyboard.type(" ")                               # "missing " (a space typed at the end)
    after, err, _ = press_save(page, desk["project"])
    assert err == ""
    assert question(after, "Axon reaches the ring?")["skip_when_calls"] == ["missing"]


# review of 1.26.31: definitions were keyed by the answer as typed; the server collapsed the answer's spaces and dropped its definition
def test_a_definition_of_an_answer_typed_with_two_spaces_is_kept(chromium, desk):  # noqa: F811
    page = home_page(chromium, desk, "form")
    n = add_question(page, "Dendrite shape")
    page.locator(f"[aria-label='Question {n}: answer type'] label", has_text="Choice").click()
    answers = page.locator(f"[aria-label='Question {n}: answers']")
    answers.fill("straight, very  wavy")
    answers.press("Tab")
    page.wait_for_timeout(300)
    page.locator(f"[aria-label='Question {n}, answer 2: definition']").fill("bends more than twice")
    after, err, _ = press_save(page, desk["project"])
    assert err == ""
    q = question(after, "Dendrite shape")
    assert q["options"][:2] == ["straight", "very wavy"]
    assert q.get("definitions", {}).get("very wavy", {}).get("text") == "bends more than twice"


# review of 1.26.31: a count limit of 5.5 was saved as 5 (int() truncated)
def test_a_count_up_to_5_5_is_refused_not_saved_as_5(chromium, desk):  # noqa: F811
    page = home_page(chromium, desk, "form")
    n = add_question(page, "Branches")
    page.locator(f"[aria-label='Question {n}: answer type'] label", has_text="Count").click()
    hi = page.locator(f"[aria-label='Question {n}: highest count']")
    hi.fill("5.5")
    hi.press("Tab")
    after, err, changed = press_save(page, desk["project"])
    q = next((q for q in after["scoring"]["neuron_questions"] if q["label"] == "Branches"), {})
    assert err and not changed, (err, q.get("options"))


# review of 1.26.31: Save in Project settings had no guard, so a double click saved and logged the criteria twice
def test_a_double_click_on_save_saves_the_criteria_once(chromium, desk):  # noqa: F811
    page = home_page(chromium, desk, "form")
    add_question(page, "Axon reaches the ring?")
    sent = []
    page.on("request", lambda r: sent.append(json.loads(r.post_data).get("action"))
            if r.method == "POST" and r.url.endswith("/api/project-settings") else None)
    log = desk["project"] / "log.md"
    before = log.read_text(encoding="utf-8") if log.exists() else ""
    page.locator(".ps-foot button", has_text="Save").dblclick()
    page.wait_for_function("!document.querySelector('.ps-foot')")
    page.wait_for_timeout(500)
    added = log.read_text(encoding="utf-8")[len(before):]
    assert sent.count("save") == 1
    assert added.count("score form saved in Project settings") == 1


# review of 1.26.31: a new question could take the id of one removed after scoring began, so its old answers were read as the new one's
def test_a_new_question_does_not_take_the_id_of_one_removed_after_scoring_began(chromium, desk):  # noqa: F811
    from wormscore.server import Project
    project = desk["project"]
    cfg = json.loads((project / "config.json").read_text(encoding="utf-8"))
    # ids are the label cut to 24 characters, so two different questions can share one
    old = {"id": "dendrite_reaches_the_nos", "label": "Dendrite reaches the nose tip?", "options": ["yes", "no"]}
    cfg["scoring"]["neuron_questions"] = [old]
    (project / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    Project(project).save_score("W0001", {"usable": "yes", "cells_seen": "1", "n1_call": "normal", "n2_call": "normal",
                                          "confidence": "sure", "n1_dendrite_reaches_the_nos": "yes",
                                          "n2_dendrite_reaches_the_nos": "no"})
    page = home_page(chromium, desk, "form")
    page.locator("[data-k=sfUnlock]").click()             # criteria are locked: change them anyway, with a reason
    page.locator("#sfReason").fill("the question was replaced")
    page.locator("#modal button", has_text="Unlock the criteria").click()
    page.locator("[aria-label='Remove question 1']").click()
    page.locator("#modal button", has_text="Remove").click()
    page.wait_for_timeout(300)
    add_question(page, "Dendrite reaches the nose, then branches?")
    after, err, _ = press_save(page, project)
    assert err == ""
    new = question(after, "Dendrite reaches the nose, then branches?")
    # W0001's "yes" and "no" were answers to the removed question, not to this one
    assert new["id"] != old["id"]


def test_the_new_rule_has_the_cursor_on_a_mac(webkit, desk):  # noqa: F811
    """Safari's engine gives a pressed button no keyboard: after "Add genotype rule" nobody could type at once."""
    call(desk["port"], "POST", "/api/select", {"path": str(desk["project"])})
    page = webkit.new_page(viewport={"width": 1400, "height": 700})
    page.goto(f"http://127.0.0.1:{desk['port']}/")
    page.wait_for_function("st.data && st.data.project")
    page.evaluate("openProjectSettings('folders')")
    boxes = page.locator(".ps .rules").first.locator(".rule:not(.dflt)")
    n = boxes.count()
    page.get_by_role("button", name="Add genotype rule").first.click()
    page.keyboard.type("*day2*")
    assert boxes.count() == n + 1 and boxes.last.locator("input").first.input_value() == "*day2*"
    page.close()
