"""What somebody's first day with the app showed (27 December 2026): answers that were lost or given without anyone noticing, and pages that said
two different things about the same step. The person made a study of ten images, scored it, unblinded it and moved an image to the other group."""
import json
import time

import pytest

pytest.importorskip("playwright.sync_api")
from test_editconfig import body_of  # noqa: E402
from test_every_control_scoring import fill  # noqa: E402
from pagewalk import Pretend, press, walk_desk  # noqa: E402, F401
from test_answers_left_behind import score_as_seen  # noqa: E402
from test_every_control_home import JOB, open_home  # noqa: E402
from test_review_part3_page import chromium, opened, serving  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore import editconfig as E  # noqa: E402
from wormscore.browse import browse_state  # noqa: E402
from wormscore.files import never_saved  # noqa: E402
from wormscore.home import project_status  # noqa: E402
from wormscore.pipeline import read_csv  # noqa: E402
from wormscore.server import Project  # noqa: E402
from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None


def at(page, code):
    page.wait_for_function("c => st.code === c && !st.loading", arg=code)


def test_an_answered_image_is_not_left_unsaved_without_a_word(chromium, fresh_project):  # noqa: F811
    """Everything was answered, and Next image stands beside Save score: the next image opened, the count stayed, and in the results
    the animal was missing."""
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        ask, saved = page.locator("#leaveDlg"), lambda: sorted(srv.project.load("scores.json", {}))
        page.locator("[name=usable][value=yes]").check()
        page.locator("#nextBtn").click()                      # begun only: nothing is asked, the answers wait
        at(page, "W0002")
        fill(page)
        page.locator("#nextBtn").click()
        ask.wait_for()
        assert "Save this score first?" in ask.inner_text() and page.evaluate("document.activeElement.id") == "leaveStay"
        page.keyboard.press("Escape")                         # stays, with the answers
        assert ask.is_hidden() and page.evaluate("st.code") == "W0002" and saved() == []
        page.locator("#nextBtn").click()
        page.get_by_role("button", name="Continue without saving").click()
        at(page, "W0003")
        assert saved() == [] and never_saved(fresh_project) == ["W0001", "W0002"]
        page.evaluate("void openWorm('W0002')")                    # they came back
        at(page, "W0002")
        page.evaluate("void openWorm('W0005')")                    # the same from the list of images
        page.get_by_role("button", name="Save and continue").click()
        at(page, "W0005")
        assert saved() == ["W0002"] and never_saved(fresh_project) == ["W0001"]
        # an image that is not usable is answered with its reason
        page.locator("[name=usable][value=no]").check()
        page.locator("#nextBtn").click()
        at(page, "W0006")
        assert ask.is_hidden()
        # and the question about outlines is still the one it was
        page.evaluate("void confirmLeave()")          # not waited for: it answers when the dialog closes
        assert "Leave without saving the outlines?" in ask.inner_text() and "danger" in page.locator("#leaveGo").get_attribute("class")
        page.keyboard.press("Escape")
        page.close()


def test_a_note_to_confirm_counts_among_the_answers(chromium, fresh_project):  # noqa: F811
    """An image with a note is answered once the note is confirmed too: before that Save would refuse it, so nothing is asked."""
    f = fresh_project / "blind" / "W0001" / "meta.json"
    meta = json.loads(f.read_text(encoding="utf-8"))
    meta["flags"] = [{"id": "saturation", "text": "A suggested cell has pixels at the detector's maximum."}]
    f.write_text(json.dumps(meta), encoding="utf-8")
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        fill(page)
        page.locator("#nextBtn").click()
        at(page, "W0002")
        page.evaluate("void openWorm('W0001')")
        at(page, "W0001")
        page.locator("[name=flag_saturation]").check()
        page.locator("#nextBtn").click()
        page.locator("#leaveDlg").wait_for()
        assert "Save this score first?" in page.locator("#leaveDlg").inner_text() and page.evaluate("st.code") == "W0001"
        page.close()


def test_answers_that_were_never_saved_are_said_before_and_after_unblind(fresh_project):
    score_as_seen(fresh_project)
    p = Project(fresh_project)
    scores = p.load("scores.json", {})
    kept = scores.pop("W0004")
    p.dump("scores.json", scores) if hasattr(p, "dump") else (fresh_project / "scoring" / "scores.json").write_text(json.dumps(scores), encoding="utf-8")
    assert project_status(fresh_project)["begun"] == []
    p.set_draft("W0004", {k: v for k, v in kept.items() if isinstance(v, str)})
    p.set_draft("W0002", {**{k: v for k, v in scores["W0002"].items() if isinstance(v, str)}, "notes": "changed"})
    status = project_status(fresh_project)
    assert (status["begun"], status["unsaved"]) == (["W0004"], ["W0002"])
    out = unblind(fresh_project, finished=True, log=quiet)
    said = (out / "summary.txt").read_text(encoding="utf-8")
    assert "WARNING: 1 image was answered and never saved: W0004. It is not in these results." in said
    assert "1 image answered and never saved: not in the results." in (fresh_project / "log.md").read_text(encoding="utf-8")


def test_a_number_key_gives_the_number_that_was_counted(chromium, fresh_project):  # noqa: F811
    """2 gave the second answer, which is "1", and the keyboard was in the next question already."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        value = lambda name: page.evaluate("n => document.querySelector(`#scoreForm [name=${n}]:checked`)?.value", name)
        page.locator("[name=usable][value=yes]").focus()
        page.keyboard.press("1")                              # "Yes": a place, as with words
        for key, count in (("2", "2"), ("0", "0"), ("1", "1"), ("3", "3+"), ("7", "3+")):
            page.locator("[name=cells_seen]").first.focus()
            page.keyboard.press(key)
            assert value("cells_seen") == count, key
        page.keyboard.press("2")                              # and the call after it: its second answer
        assert (value("usable"), value("n1_call")) == ("yes", "dim")
        # an answer that is a number is its own key; the others show theirs
        shown = "n => [...document.querySelectorAll(`#scoreForm [name=${n}]`)].map(i => i.closest('label')?.querySelector('.opt-k')?.textContent ?? '')"
        assert page.evaluate(shown, "cells_seen") == [""] * 4 and page.evaluate(shown, "n1_call") == ["1", "2", "3"]
        assert page.evaluate("""[["0", "1", "2", "can't tell"], ["yes", "no"], ["0 (normal)", "1", "6 (lost)"], ["2 cells"]].map(o => [1, 2, 6].map(k => wsForm.byKey(o, k)))""") == \
            [[1, 2, -1], [0, 1, 5], [1, -1, 2], [0, 1, 5]]
        page.close()


def test_number_keys_go_on_after_a_press_beside_the_form(chromium, fresh_project):  # noqa: F811
    """After the list of keys was opened and closed, or Extra bright pressed, the numbers did nothing until an answer was clicked."""
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        value = lambda name: page.evaluate("n => document.querySelector(`#scoreForm [name=${n}]:checked`)?.value ?? null", name)
        page.locator("[data-range=full]").click()
        page.keyboard.press("1")                              # nothing had the keyboard yet: the first question
        assert value("usable") == "yes"
        page.keyboard.press("2")
        page.locator("[data-range=enhanced]").click()
        page.keyboard.press("1")                              # goes on where it was
        assert (value("cells_seen"), value("n1_call")) == ("2", "normal")
        page.evaluate("void openWorm('W0002')")
        at(page, "W0002")
        page.locator("[data-range=full]").click()
        page.keyboard.press("1")                              # a new image: its first question, not the one that was next on the image before
        assert (value("usable"), value("n1_call"), value("n2_call")) == ("yes", None, None)
        page.locator("[data-range=enhanced]").click()         # the button keeps the keyboard while the next image opens
        page.keyboard.press("n")
        at(page, "W0003")
        page.keyboard.press("1")
        assert (value("usable"), value("n1_call"), value("n2_call")) == ("yes", None, None)
        page.close()


def test_a_score_after_unblind_says_that_it_is_not_blind(chromium, fresh_project):  # noqa: F811
    score_as_seen(fresh_project)
    scores = fresh_project / "scoring" / "scores.json"
    all_scores = json.loads(scores.read_text(encoding="utf-8"))
    scores.write_text(json.dumps({c: s for c, s in all_scores.items() if c != "W0001"}), encoding="utf-8")
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        assert page.locator("#saveMsg").inner_text() == ""
        page.close()
    unblind(fresh_project, finished=True, log=quiet)
    time.sleep(1.1)              # log.md has the reveal to the second: a score of the same second counts as given before it
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        assert page.locator("#saveMsg").inner_text() == "The genotypes have been revealed: a score you save now is marked as not blind."
        fill(page)
        page.locator("#scoreForm button[type=submit]").click()
        page.wait_for_function("document.querySelector('#saveMsg').textContent.endsWith('marked as not blind')")
        page.close()
    unblind(fresh_project, finished=True, log=quiet)
    results = project_status(fresh_project)["results"]
    assert (results["not_blind"], results["not_blind_codes"]) == (1, ["W0001"])


def test_a_genotype_rule_changed_after_unblind_is_no_new_blind_set(fresh_project):
    """One image was in the wrong group. Browse images said "off while this project is scored blind", with the results on the page, and
    the message after Save asked for a scan, which nothing needed."""
    def one_moved(b):
        b["folders_reason"] = "it was in the wrong tube"
        b["sources"][0]["genotypes"].insert(0, {"match": "*mutant_01*", "genotype": "control"})

    score_as_seen(fresh_project)
    assert browse_state(fresh_project)[0] == "locked"
    first = E.save(fresh_project, body_of(fresh_project, lambda b: (one_moved(b), b["sources"][0]["genotypes"][0].update(match="*mutant_02*"))))
    assert first["folders_followed"] and browse_state(fresh_project)[0] == "locked"          # scored blind: it stays off
    unblind(fresh_project, finished=True, log=quiet)
    assert browse_state(fresh_project)[0] == "after"
    r = E.save(fresh_project, body_of(fresh_project, one_moved))
    assert r["folders_followed"] and browse_state(fresh_project)[0] == "after"
    status = project_status(fresh_project)
    assert status["folders_stale"] is None and "genotypes" in status["results_changed"]          # still said: the results are old
    unblind(fresh_project, finished=True, log=quiet)
    assert {r["genotype"]: r["animals"] for r in read_csv(fresh_project / "outputs" / "unblinded" / "penetrance.csv")} == {"control": "5", "mutant": "1"}
    assert not E.save(fresh_project, body_of(fresh_project, lambda b: b.update(project_name="Another name")))["folders_followed"]


def test_the_summary_gives_the_brightness_of_every_neuron_under_its_name(fresh_project):
    """Four cells were outlined and two stood there, as "Neuron 1", which the criteria called AWA."""
    f = fresh_project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"].update(neurons=["AWA", "AWB"], neuron_order="AWA is the one nearer the nose")
    f.write_text(json.dumps(c), encoding="utf-8")
    score_as_seen(fresh_project)
    p = Project(fresh_project)
    square = lambda x, y: [[x, y], [x + 12, y], [x + 12, y + 12], [x, y + 12]]
    for code in ("W0001", "W0002"):
        p.save_rois(code, [{"type": "polygon", "label": "AWA", "points": square(180, 180)}, {"type": "polygon", "label": "AWB", "points": square(210, 180)}])
    out = unblind(fresh_project, finished=True, log=quiet)
    said = (out / "summary.txt").read_text(encoding="utf-8")
    parts = {n: said.split(f"{n} drawn-region mean above background (sharpest plane), by settings group and call;")[1] for n in ("AWA", "AWB")}
    assert "Neuron 1 drawn-region" not in said and all("(n=" in part.split("drawn-region mean")[0] for part in parts.values())
    assert 'by this written rule: "AWA is the one nearer the nose". ' in (out / "methods_text.md").read_text(encoding="utf-8")


def test_an_answer_that_is_put_back_is_no_change(chromium, fresh_project):  # noqa: F811
    """A tester changed an answer of a finished study and set it back: "Unsaved changes" stayed, with Save beside it, and that save would have marked a
    score given blind as not blind."""
    f = fresh_project / "config.json"
    c = json.loads(f.read_text(encoding="utf-8"))
    c["scoring"]["neuron_questions"][0]["skip_when_calls"] = ["missing"]
    f.write_text(json.dumps(c), encoding="utf-8")
    score_as_seen(fresh_project, n1_dendrite=("yes", ""), n2_dendrite=("yes", "yes"))
    control = next(r["code"] for r in read_csv(fresh_project / "key" / "key.csv") if r["genotype"] == "control")
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url, control)
        said, dirty = lambda: page.locator("#saveMsg").inner_text(), lambda: page.evaluate("!!st.formDirty")
        call = lambda v: page.locator(f"[name=n1_call][value={v}]").check()
        saved = said()
        assert saved.startswith("Saved 20") and not dirty()
        call("dim")
        assert (said(), dirty()) == ("Unsaved changes", True)
        page.wait_for_timeout(900)                             # long enough for a copy of the changed answers to be kept
        assert control in srv.project.read_drafts()
        call("normal")
        assert (said(), dirty()) == (saved, False)
        page.wait_for_timeout(300)
        assert srv.project.read_drafts() == {} and project_status(fresh_project)["unsaved"] == []
        page.locator("[name=notes]").fill("x")
        assert dirty()
        page.locator("[name=notes]").fill("")
        assert (said(), dirty()) == (saved, False)
        # "missing" skips a question and clears its answer: back at "normal" that answer is still gone, so something is not as saved
        call("missing")
        call("normal")
        assert (said(), dirty()) == ("Unsaved changes", True)
        page.locator("[name=n1_dendrite][value=yes]").check()
        assert (said(), dirty()) == (saved, False)
        # while a save runs, what is saved is about to change: an answer put back then is a change
        held = []
        page.route("**/score", lambda r: held.append(r))
        call("dim")
        page.locator("#scoreForm button[type=submit]").click()
        call("normal")
        assert dirty()
        held[0].continue_()
        page.wait_for_function("document.querySelector('#saveMsg').textContent.includes('you changed an answer while it saved')")
        assert dirty()
        page.close(run_before_unload=False)


def test_an_unusable_image_and_a_note_are_put_back_too(chromium, fresh_project):  # noqa: F811
    f = fresh_project / "blind" / "W0001" / "meta.json"
    meta = json.loads(f.read_text(encoding="utf-8"))
    meta["flags"] = [{"id": "saturation", "text": "A suggested cell has pixels at the detector's maximum."}]
    f.write_text(json.dumps(meta), encoding="utf-8")
    p = Project(fresh_project)
    p.save_score("W0001", {"usable": "no", "unusable_reason": p.cfg["scoring"]["unusable_reasons"][0], "count_this_image": "yes",
                           "flag_answers": {"saturation": "noted"}, "notes": ""})
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        dirty, note = lambda: page.evaluate("!!st.formDirty"), page.locator("[name=flag_saturation]")
        page.route("**/draft", lambda r: r.abort())                        # the app does not answer: the page still knows what was saved
        if not note.is_checked():                                          # a note is confirmed anew each time an image opens
            note.check()
        page.locator("[name=notes]").fill("x")
        assert dirty()
        page.locator("[name=notes]").fill("")
        assert not dirty()
        note.uncheck()
        assert dirty()
        note.check()
        assert not dirty()
        page.close(run_before_unload=False)


def test_an_open_page_says_that_the_genotypes_were_revealed(chromium, fresh_project):  # noqa: F811
    """After Unblind the scoring page looked as before: only an image without a score said it, and its first answer took the words away."""
    score_as_seen(fresh_project)
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        said = lambda: page.locator("#saveMsg").inner_text()
        saved = said()
        page.evaluate("void checkIn()")
        page.wait_for_timeout(300)
        assert said() == saved                                 # nothing was revealed yet
        unblind(fresh_project, finished=True, log=quiet)
        page.evaluate("void checkIn()")
        page.wait_for_function("document.querySelector('#saveMsg').textContent.includes('The genotypes have been revealed: a score you save now is marked as not blind.')")
        page.locator("[name=n1_call][value=dim]").check()
        assert said() == "Unsaved changes. A score you save now is marked as not blind."
        page.evaluate("void checkIn()")                        # said once: it does not take the place of what the page says now
        page.wait_for_timeout(300)
        assert said() == "Unsaved changes. A score you save now is marked as not blind."
        page.close(run_before_unload=False)


def test_the_settings_are_left_and_kept_without_a_jump(chromium, walk_desk):  # noqa: F811
    page = open_home(chromium, walk_desk)
    page.set_viewport_size({"width": 1280, "height": 520})
    top = lambda: page.evaluate("document.querySelector('.main').scrollTop")
    foot = page.locator(".ps-foot")
    page.evaluate("void openProjectSettings()")
    page.locator("#psName").fill("Another name")
    page.locator(".main").evaluate("e => e.scrollTo(0, 260)")
    page.wait_for_timeout(100)
    foot.get_by_role("button", name="Cancel").click()
    was = top()
    assert was > 200
    press(page, "Keep editing")
    page.wait_for_timeout(150)
    assert top() == was and page.locator("#psName").input_value() == "Another name"
    foot.get_by_role("button", name="Cancel").click()
    press(page, "Discard changes")
    page.wait_for_selector(".steps")
    assert top() == 0
    page.close()


def test_a_project_that_is_being_made_is_not_called_broken(chromium, walk_desk):  # noqa: F811
    page = open_home(chromium, walk_desk)
    fake = Pretend(page, page.evaluate("st.data"))
    text = lambda: page.locator("#main").inner_text()
    here = page.evaluate("st.data.project.path")
    fake.show(has_config=False, top={"job": {**JOB, "title": "Create demo", "project": here}})
    assert "This folder has no config.json" not in text() and "Create demo" in text()
    fake.show(has_config=False, top={"job": {**JOB, "running": False}})
    assert "This folder has no config.json. Open another project or make a new one." in text()
    # nothing is scored: there is nothing to have finished
    fake.show(has_config=True, scored=0, unblinded=False)
    done = page.locator("[data-k=finished]")
    assert done.is_disabled() and done.get_attribute("title") == "Score at least one image first."
    fake.show(scored=1)
    done.check()
    assert page.locator("[data-k=step4]").is_enabled()
    page.close()


def test_the_preview_skips_what_a_template_skips(chromium, walk_desk):  # noqa: F811
    page = open_home(chromium, walk_desk)
    page.evaluate("void openProjectSettings('form')")
    page.wait_for_selector(".sf")
    page.get_by_role("button", name="Start from a template").click()
    page.locator("#modal .choice", has_text="Axon guidance").click()
    page.wait_for_function("document.querySelector(\"[aria-label='Call 2']\").value === 'not seen'")
    shown = lambda: page.locator(".sf-prev .nq").evaluate_all(r"xs => xs.filter(x => /^n\d_p\d+$/.test(x.querySelector('input').name)).map(x => !x.hidden)")
    before = shown()
    assert all(before) and len(before) >= 4
    page.locator(".sf-prev [name=n1_call][value='not seen']").check()
    half = len(before) // 2
    assert shown() == [False] * half + [True] * half                       # the first neuron's questions go, the second one's stay
    page.locator(".sf-prev [name=n1_call][value=seen]").check()
    assert all(shown())
    page.close()
