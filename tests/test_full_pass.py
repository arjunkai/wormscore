"""Full pass of 2026-12-31 on 1.32.1: what somebody found who took two projects from New project to the Methods draft, and measured
the outlined cells again from the raw files. Each test fails without its repair."""
import http.client
import io
import json
import re
import shutil
import socket
import time
import urllib.error

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import looks_right, may_copy, copied, walk_desk  # noqa: E402, F401
from test_analysis_plan import edit_config  # noqa: E402
from test_answers_left_behind import score_as_seen  # noqa: E402
from test_every_control_home import open_home  # noqa: E402
from test_first_day import fill, opened, serving  # noqa: E402
from test_review_part3_methods import draft, outline_one_cell, summary  # noqa: E402
from test_review_part3_page import chromium  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore import home, update as U  # noqa: E402
from wormscore.pipeline import inventory, prepare, read_csv  # noqa: E402
from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None
GENE = "L1 larvae (flp-17::GFP); egl-13(ku194)"


# ------------------------------------------------------------------ the update check says it in a sentence

def refused(code, words):
    return urllib.error.HTTPError("https://api.github.com", code, words, {}, io.BytesIO(b""))


@pytest.mark.parametrize("answer, said", [
    (refused(429, "Too Many Requests"), "Could not check for updates."),
    (refused(503, "Service Unavailable"), "Could not check for updates."),
    (urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed")), "Could not check for updates. Check your internet connection."),
    (urllib.error.URLError(ConnectionRefusedError(10061, "refused")), "Could not check for updates. Check your internet connection."),
    (TimeoutError("timed out"), "Could not check for updates. Check your internet connection."),
    (http.client.IncompleteRead(b"x" * 131, 500), "Could not check for updates."),
    (b"<html>log in to the network of the hospital</html>", "Could not check for updates."),
    (b"[]", "Could not check for updates."),
    (b'{"tag_name": "latest"}', "Could not check for updates."),
])
def test_a_failed_update_check_has_a_plain_sentence_and_the_log_the_reason(monkeypatch, answer, said):
    """Preferences said "Could not reach GitHub: HTTP Error 429: Too Many Requests", or "Expecting value: line 1 column 1 (char 0)"."""
    class Answer(io.BytesIO):
        headers = {}

    def urlopen(*a, **k):
        if isinstance(answer, bytes):
            return Answer(answer)
        raise answer
    monkeypatch.setattr(U.urllib.request, "urlopen", urlopen)
    logged = []
    monkeypatch.setattr(home, "log_event", logged.append)
    app = home.HomeApp(open_windows=False)
    app.upd["info"] = {"version": U.__version__, "notes": "", "page": "", "asset": None}       # an earlier check that worked
    app.check_for_update(wait=True)
    assert (app.upd["error"], app.upd["checking"]) == (said, False)
    assert len(logged) == 1 and logged[0].startswith("update check failed: UpdateError: ")


def test_a_release_in_another_form_is_no_python_error(monkeypatch):
    monkeypatch.setattr(U, "install_kind", lambda: "windows")
    monkeypatch.setattr(U.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b'{"tag_name": "v9.0.0", "body": null, "assets": null}'))
    assert (U.check()["version"], U.check()["asset"]) == ("9.0.0", None)


def test_a_failed_download_has_a_plain_sentence(monkeypatch, tmp_path):
    def urlopen(*a, **k):
        raise urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed"))
    monkeypatch.setattr(U.urllib.request, "urlopen", urlopen)
    with pytest.raises(U.UpdateError) as e:
        U.download({"digest": "sha256:00", "url": "https://github.com/x"}, tmp_path / "x.zip")
    assert e.value.plain == "Download failed. Check your internet connection, then try again." and "getaddrinfo" in str(e.value)


def test_preferences_link_to_the_download_page(chromium, walk_desk, monkeypatch):  # noqa: F811
    asked = []
    monkeypatch.setattr(home, "open_in_browser", lambda url, part: asked.append(url))

    def check():
        raise U.UpdateError("Could not reach GitHub: HTTP Error 429: Too Many Requests", "Could not check for updates.")
    monkeypatch.setattr(U, "check", check)
    page = open_home(chromium, walk_desk)
    page.locator("#settingsBtn").click()
    row = page.locator(".s-row:not(.s-col)", has_text=re.compile("^Version"))
    row.get_by_role("button", name="Check now").click()
    row.get_by_text("Could not check for updates.").wait_for()
    assert "HTTP" not in row.inner_text()
    looks_right(page, "an update check that failed", widths=(1440, 420))
    row.get_by_role("button", name="Open download page").click()
    page.wait_for_timeout(300)
    assert asked == [U.RELEASES_PAGE] and row.is_visible()
    monkeypatch.setattr(U, "check", lambda: {"version": U.__version__, "notes": "", "page": "", "asset": None})
    row.get_by_role("button", name="Check now").click()
    row.get_by_text("You have the latest version.").wait_for()
    assert row.get_by_role("button", name="Open download page").count() == 0
    walk_desk.app.upd.update(phase="error", message="Download failed. The disk is full.")
    page.locator("#mCancel").click()
    page.evaluate("refresh(true)")
    page.locator("#updModal").get_by_text("Download failed. The disk is full.").wait_for()
    page.locator("#updModal").get_by_role("button", name="Open download page").click()
    page.wait_for_timeout(300)
    assert asked == [U.RELEASES_PAGE] * 2
    page.close()


# ------------------------------------------------------------------ what the Methods draft says of the measuring

def test_the_draft_says_that_the_values_are_of_the_unfiltered_image(fresh_project):
    """It said "Each plane was median-filtered (3 x 3 pixels)". The filter only chooses the sharpest plane: on a real cell of 5 um^2 the mean of
    the filtered plane is 8% lower than the value reported. docs/METHODS.md had it right."""
    score_as_seen(fresh_project)
    outline_one_cell(fresh_project)
    text = draft(unblind(fresh_project, finished=True, log=quiet))
    assert "Each plane was median-filtered" not in text
    assert ("Reported values are the background-subtracted mean in the sharpest plane and the background-subtracted sum over all planes, both from "
            "the unfiltered image; saturated pixels were counted. The sharpest plane was the one with the region's highest mean after a median "
            "filter (3 x 3 pixels).") in text


def repeats_and_a_question(project, primary):
    def change(c):
        c["reliability"] = {"repeat_fraction": 0.34}
        c["unblinding"].update(question_outcomes=[{"name": "no dendrite", "questions": ["dendrite"], "defect_answers": ["no"], "unclear_answers": ["can't tell"]}], primary_outcome=primary)
    edit_config(project, change)
    prepare(project, reassign=True, log=quiet)
    score_as_seen(project, n1_call=("normal", "dim"), n1_dendrite=("yes", "no"), n2_dendrite=("yes", "can't tell"))
    return unblind(project, finished=True, log=quiet)


@pytest.mark.parametrize("primary, said", [("no dendrite", "animal affected 2/2"), ("calls", "animal affected (primary) 2/2"), ("", "animal affected (primary) 2/2")])
def test_only_one_outcome_is_called_primary(fresh_project, primary, said):
    """With a question named as the primary outcome the draft had two: "animal affected (primary) 2/2" and "The primary outcome was no dendrite"."""
    out = repeats_and_a_question(fresh_project, primary)
    assert said in draft(out) and said.replace(" 2/2", ": 2/2") in summary(out)
    assert read_csv(out / "reliability.csv")[1]["measure"] == "animal affected (primary)"       # the table keeps its name


# ------------------------------------------------------------------ the results on the page

def test_the_results_page_speaks_plainly(chromium, walk_desk):  # noqa: F811
    """Beside "Last step: Unblind" stood the last line of summary.txt ("OME-TIFF (instrument not named) | mutant: sure 10"), the draft had
    _underscores_ for italics, also when copied, and a study of 6 images had "8 of 8 images were scored"."""
    project = walk_desk.project
    edit_config(project, lambda c: c["sources"][0]["genotypes"][0].update(genotype=GENE))
    inventory(project, log=quiet)
    f = repeats_and_a_question(project, "no dendrite") / "methods_text.md"
    f.write_text(f.read_text(encoding="utf-8").replace("**Statistics.** ", "**Statistics.** Of L1 larvae (_flp-17::GFP_) the _p_-value is given. ", 1), encoding="utf-8")
    walk_desk.select()
    walk_desk.app.job.start("Unblind", str(project), lambda: walk_desk.app.job.say("OME-TIFF (instrument not named) | mutant: sure 10"))
    page = open_home(chromium, walk_desk)
    page.wait_for_selector(".results-card")
    assert page.locator(".activity .a-last").inner_text() == "Results are in outputs\\unblinded."
    assert page.locator(".stat-top p").inner_text() == "8 of 8 images were scored, 2 of them hidden repeats."
    page.get_by_role("button", name="Show more").click()
    text = page.locator(".r-text").inner_text()
    assert "_flp" not in text and "_p_" not in text and "question_answers.csv" in text and "[object" not in text
    assert "Of L1 larvae (flp-17::GFP) the p-value is given." in text
    assert "flp-17::GFP" in page.locator(".r-text i").all_inner_texts()
    may_copy(page)
    page.locator("[data-k=methods-copy]").click()
    page.wait_for_timeout(200)
    assert "_flp" not in copied(page) and "question_answers.csv" in copied(page) and "**" not in copied(page)
    looks_right(page, "results with gene names", widths=(1440, 420))
    page.close()


def test_a_bracket_stays_with_its_gene(chromium, walk_desk):  # noqa: F811
    """"L1 larvae (" ended one line and "flp-17::GFP)" began the next, or a line began with a semicolon."""
    page = open_home(chromium, walk_desk)
    got = page.evaluate("""name => { const x = h("div", {}, wsGeno.nodes(h, name)); return [x.textContent, [...x.querySelectorAll(".g")].map(e => e.textContent), [...x.querySelectorAll("i")].map(e => e.textContent)]; }""", GENE)
    assert got == [GENE, ["(flp-17::GFP);"], ["flp-17::GFP", "egl-13(ku194)"]]
    lines = page.evaluate("""name => { document.body.innerHTML = '<table class="r-table" style="width:130px"><tbody><tr><th></th></tr></tbody></table>'; const th = document.querySelector("th");
        th.append(...wsGeno.nodes(h, name)); const g = th.querySelector(".g").getBoundingClientRect(), i = th.querySelector(".g i").getBoundingClientRect(); return [g.height, i.height]; }""", "L1 larvae (flp-17::GFP)")
    assert lines[0] < 1.6 * lines[1]
    page.close()


def test_the_longest_genotype_name_stays_in_a_narrow_window(chromium, walk_desk):  # noqa: F811
    long = "egl-13(ku194) outcrossed_4x_line_3_and_one_long_word_without_any_place_where_it_could_be_broken_into_two"
    edit_config(walk_desk.project, lambda c: c["sources"][0]["genotypes"][1].update(genotype=long))
    inventory(walk_desk.project, log=quiet)
    prepare(walk_desk.project, log=quiet)
    score_as_seen(walk_desk.project)
    unblind(walk_desk.project, finished=True, log=quiet)
    walk_desk.select()
    page = open_home(chromium, walk_desk)
    page.wait_for_selector(".results-card")
    looks_right(page, "a very long genotype name", widths=(420,))
    page.set_viewport_size({"width": 420, "height": 790})
    assert page.evaluate("document.querySelector('.r-vs').getBoundingClientRect().right <= document.querySelector('.r-tests').getBoundingClientRect().right + 1")
    page.close()


# ------------------------------------------------------------------ one next step, and nothing in the way

def test_changed_rules_leave_one_green_button_and_build_says_so(chromium, walk_desk, tmp_path):  # noqa: F811
    """Scan again and Build blind set were both green; built then, the page asked for the scan after all, and for another build."""
    for x in ("blind", "key"):
        shutil.rmtree(walk_desk.project / x)
    page = open_home(chromium, walk_desk)
    for card, change in (("form", None), ("settings", "N2")):
        page.locator(f"[data-k={card}]").click()
        page.wait_for_selector(".ps-foot")
        if change:
            page.get_by_label("Genotype, rule 1").fill(change)
        page.locator(".ps-foot").get_by_role("button", name="Save").click()
        page.wait_for_selector(".steps")
        page.wait_for_timeout(300)
    green = page.locator("#main button.primary:visible").all_inner_texts()
    assert green == ["Scan again"]
    page.locator("[data-k=step2]").click()
    assert "The image folders or rules changed. Scan again to use them." in page.locator("#modal").inner_text()
    page.close()


def test_an_error_is_not_covered_by_the_message_before_it(chromium, walk_desk):  # noqa: F811
    page = open_home(chromium, walk_desk)
    page.locator("[data-k=form]").click()
    page.wait_for_selector(".sf")
    page.evaluate("toast('Saved and recorded in log.md.', 'ok')")
    page.get_by_label("Test this question at unblinding").check()
    page.locator(".ps-foot").get_by_role("button", name="Save").click()
    page.locator(".ps-foot .m-err").wait_for()
    said = page.locator(".ps-foot .m-err").inner_text()
    assert said == 'Question "dendrite visible?": tick the answers that count as a defect, or untick "Test this question at unblinding".'
    assert page.locator("#toast").is_hidden()
    page.close()


def test_a_quick_scorer_has_a_pace(chromium, walk_desk):  # noqa: F811
    """20 s for an image was "0.3 min per image", and 2 s "0 min"."""
    from wormscore import interim
    score_as_seen(walk_desk.project)
    f = walk_desk.project / "scoring" / "scores.json"
    s = json.loads(f.read_text(encoding="utf-8"))
    for i, c in enumerate(s):
        s[c]["saved"] = f"2099-01-01 12:0{i // 3}:{20 * (i % 3):02d}"
    f.write_text(json.dumps(s), encoding="utf-8")
    assert interim.report(walk_desk.project)["seconds_per_image"] == 20
    walk_desk.select()
    page = open_home(chromium, walk_desk)
    page.locator("[data-k=interim]").click()
    page.locator("#modal").get_by_text("20 s per image").wait_for()
    page.close()


# ------------------------------------------------------------------ the scoring window

def test_not_blind_is_still_said_when_every_image_is_scored(chromium, fresh_project):  # noqa: F811
    """After Unblind every image is scored, so "Every image is scored." took the place of "marked as not blind" at once, on both tabs."""
    score_as_seen(fresh_project)
    unblind(fresh_project, finished=True, log=quiet)
    time.sleep(1.1)
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        fill(page)
        page.locator("#scoreForm button[type=submit]").click()
        page.wait_for_function("st.tab === 'mark'")
        page.wait_for_timeout(400)
        assert page.locator("#roiMsg").inner_text() == "Saved, marked as not blind. Every image is scored."
        page.locator("[data-tab=score]").first.click()
        assert page.locator("#saveMsg").inner_text().endswith(", marked as not blind. Every image is scored.")
        page.close()


def test_keys_can_be_reached_with_something_unsaved(chromium, fresh_project):  # noqa: F811
    """With "unsaved" beside a tab, Keys stood outside the window, and General rules too at 1000 px."""
    score_as_seen(fresh_project)
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.locator("label", has_text="Unsure").click()
        page.locator("[data-tab=mark]").first.click()
        for width in (1440, 1280, 1000):
            page.set_viewport_size({"width": width, "height": 790})
            page.wait_for_timeout(100)
            right = page.evaluate("[...document.querySelectorAll('.tabs summary')].map(e => e.getBoundingClientRect().right)")
            assert "unsaved" in page.locator(".tabs").inner_text() and max(right) <= width - 8, (width, right)
        page.close()


def test_all_fields_can_be_read_in_a_narrow_window(chromium, fresh_project):  # noqa: F811
    from wormscore import metadata, pages
    page = chromium.new_context(viewport={"width": 420, "height": 790}).new_page()
    page.set_content(pages.page("x", '<table id="summary"><thead><tr><th>Setting</th><th>Read as</th><th>Where Zeiss ZEN shows it</th></tr></thead><tbody><tr><td>Microscope</td>'
                                '<td>Zeiss LSM 880, AxioObserver</td><td>Info view, channel table, Channel Name</td></tr></tbody></table>', css=metadata.CSS))
    assert page.evaluate("document.querySelectorAll('#summary td')[1].getBoundingClientRect().width") > 110
    page.close()


# ------------------------------------------------------------------ what a newcomer saw who left images and answers empty

def test_an_answer_that_was_left_empty_is_not_said_to_be_given(fresh_project):
    """"For each neuron the scorer also answered 'dendrite visible?'", of which 3 of 12 were empty."""
    score_as_seen(fresh_project, n1_dendrite=("yes", ""), n2_dendrite=("yes", "no"))
    text = draft(unblind(fresh_project, finished=True, log=quiet))
    assert '"dendrite visible?" was left unanswered for 3 of 12 neurons.' in text


def test_every_answer_given_adds_no_sentence(fresh_project):
    score_as_seen(fresh_project, n1_dendrite=("yes", "no"), n2_dendrite=("yes", "no"))
    assert "left unanswered" not in draft(unblind(fresh_project, finished=True, log=quiet))


def test_counts_of_numbers_are_told_from_the_numbers(fresh_project):
    """"control: 2 3": two cells in three images. 1.31.0 mended it in every place but this one."""
    score_as_seen(fresh_project)
    said = summary(unblind(fresh_project, finished=True, log=quiet))
    assert re.search(r"\| control: 2: 3$", said, re.M) and "sure 3" in said


def test_a_question_that_may_be_skipped_says_so(chromium, fresh_project):  # noqa: F811
    """The side and the notes said "(optional)", "dendrite visible?" nothing, and one that has to be answered had a star without a word."""
    edit_config(fresh_project, lambda c: c["scoring"]["neuron_questions"].append({"id": "must", "label": "round?", "options": ["yes", "no"], "required": True}))
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        said = page.locator("#neurons .nq-text").all_inner_texts()
        assert said == ["Side (optional)", "dendrite visible? (optional)", "round?"] * 2
        page.close()


def test_score_has_no_tick_while_images_are_left(chromium, walk_desk):  # noqa: F811
    score_as_seen(walk_desk.project)
    f = walk_desk.project / "scoring" / "scores.json"
    s = json.loads(f.read_text(encoding="utf-8"))
    s.pop("W0002")
    f.write_text(json.dumps(s), encoding="utf-8")
    edit_config(walk_desk.project, lambda c: c["unblinding"].update(min_scored_worms=1))
    unblind(walk_desk.project, finished=True, anyway=True, log=quiet)
    page = open_home(chromium, walk_desk)
    page.wait_for_selector(".five")
    assert page.evaluate("[...document.querySelectorAll('.f5 > span')].map(e => [e.textContent, !!e.querySelector('svg')])") == [
        ["Scan data", True], ["Set scoring criteria", True], ["Build blind set", True], ["Score", False], ["Unblind", True]]
    page.close()


# ------------------------------------------------------------------ hidden repeats stay hidden

def with_repeats(project):
    edit_config(project, lambda c: c.update(reliability={"repeat_fraction": 0.34}))
    said = []
    prepare(project, reassign=True, log=said.append)
    key = read_csv(project / "key" / "key.csv")
    return said, [r["code"] for r in key if r["repeat_of"]], len(key)


def test_the_build_does_not_tell_which_codes_are_hidden_repeats(fresh_project):
    """"Show log" listed each code as it was made. The repeats are copied afterwards, so the codes missing from the list were the repeats:
    a newcomer read them off before scoring one image. docs/METHODS.md says that only the key has them."""
    said, repeats, coded = with_repeats(fresh_project)
    assert len(repeats) == 2 and coded == 8
    assert not re.search(r"W\d{4}", "\n".join(str(x) for x in said)), said
    assert [x for x in said if x.startswith("Image coded (")] == [f"Image coded ({n}/6)" for n in range(1, 7)]       # the bar still moves
    assert not re.search(r"W\d{4}", (fresh_project / "log.md").read_text(encoding="utf-8"))


def test_the_page_says_how_many_repeats_there_are(chromium, walk_desk):  # noqa: F811
    """One screen had "6 images coded" and "8 images coded"."""
    edit_config(walk_desk.project, lambda c: c.update(reliability={"repeat_fraction": 0.34}))
    walk_desk.select()
    walk_desk.app.job.start("Rebuild with new codes", str(walk_desk.project), lambda: prepare(walk_desk.project, reassign=True, log=walk_desk.app.job.say))
    while walk_desk.app.job.running:
        time.sleep(0.1)
    page = open_home(chromium, walk_desk)
    assert page.locator(".activity .a-last").inner_text() == "6 images and 2 hidden repeats coded, 0 left out."
    assert "8 images coded, 2 of them hidden repeats." in page.locator(".steps").inner_text()
    page.close()


def test_interim_totals_count_images(chromium, walk_desk):  # noqa: F811
    """"6 of 16 animals" of a study with 14: a repeat is an image more, and no animal more."""
    from wormscore import interim
    with_repeats(walk_desk.project)
    score_as_seen(walk_desk.project)
    rep = interim.report(walk_desk.project)
    assert rep["judged"] == 8 and any(re.match(r"Images with a defect call: \d of 8 ", x) for x in interim.lines(rep))
    page = open_home(chromium, walk_desk)
    page.locator("[data-k=interim]").click()
    page.locator("#modal").get_by_text(re.compile(r"^\d of 8 images")).wait_for()
    assert "animals" not in page.locator("#modal").inner_text()
    page.close()


def test_check_the_reading_names_the_project(demo_project, fresh_project):
    """It had the folder's name, "empty folder", after the project had got one."""
    from wormscore import checkreading
    edit_config(fresh_project, lambda c: c.update(project_name="egl-13 GFP"))
    text = checkreading.text_for(next(demo_project.rglob("*control*01*.tif")), project=fresh_project)
    assert "(project egl-13 GFP)" in text


# ------------------------------------------------------------------ what the maintainer saw on a real screen

def test_the_box_beside_the_rules_is_there_when_the_page_opens(chromium, walk_desk):  # noqa: F811
    """It came in beside the genotype rules a moment after Project settings had opened."""
    page = open_home(chromium, walk_desk)
    page.route("**/api/project-settings", lambda r: r.continue_() if '"load"' in (r.request.post_data or "") else None)      # the count never answers
    page.locator("[data-k=settings]").click()
    page.wait_for_selector(".ps")
    assert "hidden while you score blind" in page.locator(".src > .pv").inner_text()
    page.close()


def test_a_blind_set_without_recorded_criteria_has_one_green_button(chromium, walk_desk):  # noqa: F811
    """The demo of an early version had two: Set criteria and Start scoring. The criteria lock at the first score, so they come first."""
    page = open_home(chromium, walk_desk)
    page.evaluate("() => { const d = structuredClone(st.data); d.project.form = { ...d.project.form, recorded: false, locked: null }; clearTimeout(st.timer); renderMain(d); }")
    assert page.locator("#main button.primary:visible").all_inner_texts() == ["Set criteria"]
    assert page.locator("[data-k=step3]").is_enabled()
    page.close()


def test_the_help_of_the_display_range_does_not_lie_on_the_controls(chromium, fresh_project):  # noqa: F811
    with serving(fresh_project) as (_, url):
        page = opened(chromium, url)
        page.locator("#rangeHelp .tip-btn").click()
        page.wait_for_selector("#rangeHelp .tip-bubble.on")
        gap = page.evaluate("document.querySelector('.toolbar').querySelector('.seg').getBoundingClientRect().top - document.querySelector('#rangeHelp .tip-bubble').getBoundingClientRect().bottom")
        assert gap >= 8
        page.close()


def test_a_message_with_a_long_path_can_be_closed(chromium, walk_desk):  # noqa: F811
    """In the engine of the Windows app a path without a space went on past its box, and the X of the message with it."""
    path = "C:\\\\Users\\\\somebody\\\\" + "AppData\\\\a_folder_with_a_long_name_2026\\\\" * 5 + "empty"
    page = open_home(chromium, walk_desk)
    for width in (1280, 420):
        page.set_viewport_size({"width": width, "height": 790})
        page.evaluate("p => toast(p + ' has no config.json. Use New project to make one.')", path)
        page.wait_for_timeout(250)
        right = page.evaluate("document.querySelector('.t-x').getBoundingClientRect().right")
        assert right <= width, (width, right)
        out = page.evaluate("""p => { const b = h("div", { class: "dialog", style: "width:340px" }, warnNote(p), h("div", { class: "m-err" }, p), h("p", { class: "ud-msg" }, p), h("div", { class: "m-body" }, p));
            document.body.append(b); const r = b.getBoundingClientRect().right, out = [...b.querySelectorAll("*")].filter(e => !e.closest(".sr") && e.scrollWidth > e.clientWidth + 1 && e.clientWidth).map(e => e.className); b.remove(); return out; }""", path)
        assert out == [], out
        page.locator(".t-x").click()
        assert page.locator("#toast").is_hidden()
    page.close()
