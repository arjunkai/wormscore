"""What a person who had not built 1.30.2 noticed on the way through it (27 December 2026). No number was wrong: these are the places where a
page or the Methods draft said something that was not so, or left out what somebody needs to know."""
import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import walk_desk  # noqa: E402, F401
from test_add_images import add_new_worms  # noqa: E402
from test_answers_left_behind import rename, score_as_seen  # noqa: E402
from test_brightness_on_the_page import outlined  # noqa: E402
from test_every_control_home import open_home  # noqa: E402
from test_every_control_scoring import fill  # noqa: E402
from test_first_day import at  # noqa: E402
from test_genotype_renamed import results, rules  # noqa: E402
from test_replaced_files import data, own_files  # noqa: E402, F401
from test_review_part3_page import chromium, opened, serving  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore import interim, methods  # noqa: E402
from wormscore.files import read_csv  # noqa: E402
from wormscore.home import project_status  # noqa: E402
from wormscore.pipeline import inventory, prepare  # noqa: E402
from wormscore.server import Project  # noqa: E402
from wormscore.unblind import counts_said, names_only  # noqa: E402

quiet = lambda *a, **k: None
log = lambda p: (p / "log.md").read_text(encoding="utf-8")


def test_a_genotype_that_got_another_name_is_said_with_both_names(fresh_project):
    score_as_seen(fresh_project)
    results(fresh_project)
    rules(fresh_project, ("*control*", "wild type"), ("*mutant*", "mutant"))
    assert "- Only the name changed: control is now called wild type." in log(fresh_project)          # the genotypes were revealed already
    _, summary, draft = results(fresh_project)
    assert "the genotype control was renamed wild type" in summary and "control is now called wild type" in draft
    # images moved to a genotype that others have, or given one for the first time, are no renaming
    row = lambda code, now, was=None: {"code": code, "genotype": now, "genotype_changed_after_scoring": f"{was} -> {now} (2026-12-28)" if was else ""}
    assert names_only([row("W1", "b", "a"), row("W2", "b")]) == {}
    assert names_only([row("W1", "b", "UNKNOWN"), row("W2", "c")]) == {}
    assert names_only([row("W1", "b", "a"), row("W2", "a")]) == {}
    assert names_only([row("W1", "b", "a"), row("W2", "c")]) == {"a": "b"}


def test_nothing_about_names_is_in_the_log_while_the_project_is_scored_blind(fresh_project):
    score_as_seen(fresh_project)
    rules(fresh_project, ("*control*", "wild type"), ("*mutant*", "mutant"))
    assert "is now called" not in log(fresh_project)


def test_a_change_that_was_taken_back_is_said(fresh_project):
    score_as_seen(fresh_project)
    rename(fresh_project, "missing", "absent")
    _, summary, draft = results(fresh_project)
    assert methods.AS_BEFORE not in summary + draft
    rename(fresh_project, "absent", "missing", reason="put back")
    _, summary, draft = results(fresh_project)
    assert methods.AS_BEFORE in summary and methods.AS_BEFORE in draft
    assert draft.count("the scoring criteria were changed after scoring began") == 2          # both changes stay on record


def test_images_found_later_are_said_without_a_number(chromium, walk_desk, tmp_path):  # noqa: F811
    p = walk_desk.project
    assert project_status(p)["uncoded"] is False
    add_new_worms(p, tmp_path)
    assert project_status(p)["uncoded"] is True
    page = open_home(chromium, walk_desk)
    step = page.locator(".step", has_text="Build blind set")
    step.get_by_text("New images were found: Rebuild gives them a code.").wait_for()
    page.close()
    prepare(p, add=True, log=quiet)
    assert project_status(p)["uncoded"] is False


def test_a_copy_of_a_coded_image_is_no_new_image_once_the_build_left_it_out(own_files):  # noqa: F811
    f = data(own_files) / "demo_mutant_01.ome.tif"
    f.with_name("demo_mutant_01 again.ome.tif").write_bytes(f.read_bytes() + b"\0")          # the same picture in a file that is not quite the same
    inventory(own_files, log=quiet)
    assert project_status(own_files)["uncoded"] is True          # nobody has compared its pixels yet
    with pytest.raises(SystemExit, match="every included image already has a code"):
        prepare(own_files, add=True, log=quiet)
    assert project_status(own_files)["uncoded"] is False


def test_answers_the_criteria_no_longer_have_are_said_before_unblind(chromium, walk_desk):  # noqa: F811
    p = walk_desk.project
    score_as_seen(p)
    assert project_status(p)["answers_left"] == []
    rename(p, "missing", "absent")
    page = open_home(chromium, walk_desk)
    said = 'Images were scored with call "missing", which the criteria no longer have.'
    page.locator(".step", has_text="Every image is scored.").get_by_text(said).wait_for()
    page.locator("[data-k=finished]").check()
    page.locator("[data-k=step4]").click()
    page.locator(".dialog").get_by_text(said).wait_for()
    assert "no percentage and no test" in page.locator(".dialog .m-warn").inner_text()
    page.close()


def test_leaving_changed_answers_says_what_counts_and_can_be_left_alone(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (srv, url):
        page = opened(chromium, url)
        ask, here = page.locator("#leaveDlg"), page.locator("#leaveHere")
        focus = lambda: page.evaluate("document.activeElement.id")
        fill(page)
        page.locator("#nextBtn").click()
        ask.wait_for()
        assert "Save this score first?" in ask.inner_text() and "earlier answers" not in ask.inner_text()
        order = [focus()]
        for _ in range(3):
            page.keyboard.press("Tab")
            order.append(focus())
        assert order == ["leaveStay", "leaveGo", "leaveHere", "leaveStay"]
        page.keyboard.press("Shift+Tab")
        assert focus() == "leaveHere"
        here.click()
        assert ask.is_hidden() and page.evaluate("st.code") == "W0001" and srv.project.load("scores.json", {}) == {}
        page.locator("#nextBtn").click()
        page.get_by_role("button", name="Save and go on").click()
        at(page, "W0002")
        page.evaluate("void openWorm('W0001')")
        at(page, "W0001")
        page.locator("[name=n1_call][value=missing]").check()
        page.evaluate("void openWorm('W0003')")
        ask.wait_for()
        assert "the results use the earlier answers" in ask.inner_text()
        page.get_by_role("button", name="Go on without saving").click()
        at(page, "W0003")
        assert srv.project.load("scores.json", {})["W0001"]["n1_call"] == "normal"          # as it was saved
        # outlines: the question is the one it was, with two buttons
        page.evaluate("void confirmLeave()")
        assert here.is_hidden() and "Leave without saving the outlines?" in ask.inner_text()
        page.keyboard.press("Escape")
        assert page.locator("#answerKeys").evaluate("e => e.textContent.replace(/\\s+/g, ' ')") == "Answer0 to 9"          # 0 cells is the key 0
        page.close()


def test_no_brightness_was_compared_when_one_genotype_has_outlines(fresh_project):
    score_as_seen(fresh_project)
    kind = {r["code"]: r["genotype"] for r in read_csv(fresh_project / "key" / "key.csv")}
    control, mutant = (sorted(c for c, g in kind.items() if g == want) for want in ("control", "mutant"))
    said = "Brightness was compared only between images"
    outlined(fresh_project, control[:2])
    assert said not in results(fresh_project)[2]
    outlined(fresh_project, mutant[:1])
    assert said in results(fresh_project)[2]


def test_counts_of_answers_that_are_numbers_can_be_read(fresh_project):
    assert counts_said({"normal": 3, "missing": 1}) == "normal 3, missing 1"
    assert counts_said({"0": 1, "1": 1, "2": 4}) == "0: 1, 1: 1, 2: 4" and counts_said({"stage 2": 3}) == "stage 2: 3"
    score_as_seen(fresh_project)
    rep = interim.report(Project(fresh_project).path)
    assert any(x.startswith("Calls: normal ") for x in interim.lines(rep))
