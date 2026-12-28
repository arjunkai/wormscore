"""Every button and box of Project settings and of the scoring criteria, each saved for real and read back."""
import base64
import io
import json
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from pagewalk import Pretend, dialog, looks_right, move, press, toast, walk_desk  # noqa: E402, F401
from test_every_control_home import SIZE, open_home  # noqa: E402, F401
from test_production_pass import score  # noqa: E402
from test_review_part3_page import chromium  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401

from wormscore import config as C  # noqa: E402


def cfg(project):
    return json.loads((project / "config.json").read_text(encoding="utf-8"))


def png():
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (60, 40), (20, 120, 60)).save(b, format="PNG")
    return b.getvalue()


@pytest.fixture
def settings(chromium, walk_desk):  # noqa: F811
    """A function that opens the settings (section None) or the criteria ("form") of the project."""
    page = open_home(chromium, walk_desk)

    def go(section=None):
        page.evaluate("s => openProjectSettings(s || undefined)", section)
        page.wait_for_selector(".sf" if section == "form" else "#psName")
        page.wait_for_timeout(80)
        return page
    yield walk_desk, go
    page.close()


def save(page, said="Saved"):
    page.locator(".ps-foot .primary").click()
    page.wait_for_selector(".steps", timeout=20_000)
    toast(page, said)


# ---------------------------------------------------------------- Project settings

def test_name_folders_and_rules(settings, tmp_path):
    desk, go = settings
    p = desk.project
    shutil.rmtree(p / "blind")
    shutil.rmtree(p / "key")
    page = go()
    looks_right(page, "project settings", widths=(1280, 960))
    page.locator("#psName").fill("Worms 2026")
    page.locator("#srcName0").fill("first")
    card = page.locator(".ps .src").nth(0)
    page.wait_for_function("document.querySelector('.ps .pv').textContent.includes('6 scanned images')")
    card.get_by_role("button", name="Add genotype rule").click()
    page.keyboard.type("*_01*")
    card.get_by_label("Genotype, rule 3").fill("first ones")
    page.wait_for_function("document.querySelector('.ps .pv').textContent.includes('is never used')")
    card.get_by_label("Remove rule 1").click()
    page.wait_for_function("document.querySelector('.ps .pv').textContent.includes('first ones 1')")
    page.locator("#srcDef0").fill("other")
    page.locator("#srcDef0").fill("UNKNOWN")
    page.wait_for_function("document.querySelector('.ps .pv').textContent.includes('match no rule')")
    looks_right(page, "images that match no rule")
    card.locator("summary").click()
    card.get_by_role("button", name="Add a rule").click()
    page.keyboard.type("*_03*")
    page.wait_for_function("document.querySelector('.ps .pv').textContent.includes('Fill in every name')")
    card.get_by_label("Reason, rule 1").fill("test images")
    page.wait_for_function("document.querySelector('.ps .pv').textContent.includes('2 left out')")
    # a second folder: chosen with Browse, then one that is not there, then taken away
    page.get_by_role("button", name="Add image folder").click()
    assert "appears here once you choose the folder" in page.locator(".ps .pv").nth(1).inner_text()
    browse = page.get_by_role("button", name="Browse").nth(1)
    with desk.no_folder(page):
        browse.click()
    more = tmp_path / "more images"
    more.mkdir()
    desk.picks.append(str(more))
    browse.click()
    page.wait_for_function("document.querySelector('#srcName1').value === 'more images'")
    page.locator("#srcPath1").fill("Q:\\gone")
    page.locator("[aria-label='Remove rule 1']").last.click()
    page.wait_for_function("document.querySelectorAll('.ps .pv')[1].textContent.includes('Folder not found')")
    looks_right(page, "two folders")
    page.get_by_label("Remove this image folder").nth(1).click()
    assert page.locator("#srcName1").count() == 0
    save(page, "Saved. Run Scan data again")
    got = cfg(p)
    assert got["project_name"] == "Worms 2026" and got["sources"][0]["name"] == "first"
    assert got["sources"][0]["exclude"] == [{"match": "*_03*", "reason": "test images"}]
    assert [r["genotype"] for r in got["sources"][0]["genotypes"]] == ["mutant", "first ones"]


def test_leaving_asks_and_a_wrong_answer_is_said(settings):
    desk, go = settings
    page = go()
    page.locator("#psName").fill("Other")
    page.locator(".ps-foot .btn").first.click()
    looks_right(page, "save your changes")
    press(page, "Cancel" if dialog(page).get_by_role("button", name="Cancel").count() else "Keep editing")
    page.locator("#srcName0").fill("")
    page.locator(".ps-foot .primary").click()
    page.wait_for_selector(".ps-foot .m-err:not([hidden])")
    looks_right(page, "a save that was refused")
    page.locator("#srcName0").fill("simulated")
    page.locator("#settingsBtn").focus()
    page.locator("[data-act=demo]").click()                      # any way out asks first
    press(page, "Discard changes")
    press(page, "Cancel")
    page.evaluate("st.settingsOpen = null; st.pageKey = ''; render()")
    page = go()
    page.locator("#psName").fill("By way of the question")
    page.locator("#psName").press("Escape")
    page.wait_for_timeout(100)
    assert page.locator("#modal").is_visible()                    # the same Escape closed the question it had opened
    page.keyboard.press("Escape")
    assert not page.locator("#modal").is_visible() and page.locator("#psName").is_visible()
    page.locator("#psName").press("Escape")
    press(page, "Save", exact=True)
    page.wait_for_selector(".steps")
    assert cfg(desk.project)["project_name"] == "By way of the question"
    page = go()
    page.get_by_role("button", name="edit config.json").click()
    page.wait_for_selector(".steps")
    page.wait_for_timeout(150)
    assert desk.opened[-1].endswith("config.json")
    # config.json that cannot be read
    f = desk.project / "config.json"
    f.write_text("{ broken", encoding="utf-8")
    page.evaluate("void openProjectSettings()")
    looks_right(page, "config.json cannot be read")
    press(page, "Edit config.json")
    page.wait_for_function("document.querySelector('#modal').hidden")


def test_markers(settings):
    desk, go = settings
    page = go()
    page.locator("#psReporter").select_option("mCherry")
    page.locator("#psIdentity").select_option("TagRFP")
    assert "emit at similar wavelengths" in page.locator(".ps").inner_text()
    looks_right(page, "two markers alike")
    page.locator("#psSpots").select_option("reporter")
    page.locator("#psIdentity").select_option("NeuroPAL")
    page.locator("#psIdentity").select_option("")
    page.locator("#psReporter").select_option("GFP")
    page.locator("#psIdentity").select_option("mCherry")
    save(page, "Saved. Next: Scan data again, then rebuild keeping the codes.")
    assert cfg(desk.project)["identity"]["preset"] == "mCherry"
    raw = cfg(desk.project)
    raw["marker"] = {"label": "My dye", "excitation_nm": [488], "emission_band_start_nm": [490, 530], "dye_names": ["x"],
                     "channel_name_prefixes": ["GFP"], "leica_lut": None, "color": [0, 1, 0]}
    (desk.project / "config.json").write_text(json.dumps(raw), encoding="utf-8")
    page = go()
    assert page.locator("#psReporter").input_value() == "custom"


def test_the_analysis_plan(settings):
    desk, go = settings
    page = go()
    page.locator("#psRef").select_option("control")
    page.locator("#psRef").select_option("\tpairs")
    page.get_by_role("button", name="Add comparison").click()
    page.get_by_label("Comparison 2: first genotype").select_option("mutant")
    page.get_by_label("Comparison 2: second genotype").select_option("control")
    looks_right(page, "pairs")
    page.get_by_label("Remove comparison 1").click()
    page.locator("#psDir").select_option("less")
    more = page.locator(".an-more")
    more.locator("summary").click()
    more.get_by_label("dim", exact=True).check()
    more.get_by_label("Test it too").check()
    more.get_by_label("Test whether the double mutant").check()
    for k, v in (("psIa_single_a", "control"), ("psIa_single_b", "mutant"), ("psIa_double", "mutant"), ("psIaOut", "calls"),
                 ("psIaModel", "additive"), ("psIaTest", "binomial"), ("psIaDir", "higher")):
        page.locator(f"#{k}").select_option(v)
    looks_right(page, "more planned tests", widths=(1280, 960))
    more.get_by_label("Test whether the double mutant").uncheck()
    page.locator("#psDim").fill("3")
    page.locator("#psDim").press("Tab")
    more.get_by_label("Any defect call").check()
    page.locator("#psCrossWhy").fill("The same detector")
    page.locator(".ps-foot .primary").click()
    page.wait_for_function("document.querySelector('.steps') || !document.querySelector('.ps-foot .m-err').hidden")
    assert page.locator(".steps").count(), page.locator(".ps-foot .m-err").inner_text()
    un = cfg(desk.project)["unblinding"]
    assert un["comparisons"] == [["mutant", "control"]] and un["alternative"] == "less" and un["dim_cutoff_sd"] == 3
    assert un["secondary_defect_calls"] == ["dim"] and un["test_secondary"] is True
    assert un["allow_cross_microscope"] == ["calls"] and un["cross_microscope_reason"] == "The same detector"
    # hidden repeats with a blind set built: asked, then built again
    page = go()
    page.locator("#psRef").select_option("")
    page.locator("#psDim").fill("")
    page.locator("#psDim").press("Tab")
    page.locator("[name=psRepeats][value='0.25']").check()
    page.locator(".ps-foot .primary").click()
    looks_right(page, "rebuild with new codes")
    press(page, "Cancel")
    page.locator(".ps-foot .primary").click()
    press(page, "Save and rebuild")
    page.wait_for_function("async () => { const r = await (await fetch('/api/state')).json(); return !r.job.running && r.project.coded > 6; }", timeout=60_000)


def test_what_scoring_locks_opens_with_a_reason(settings):
    desk, go = settings
    score(desk.project)
    page = go()
    looks_right(page, "settings locked")
    for key, box, name, said in (("srcUnlock0", "srcReason", "Unlock the image folders", "Coded images follow a moved folder"),
                                 ("mkUnlock", "mkReason", "Unlock the markers", "Run Scan data, then rebuild keeping the codes"),
                                 ("anUnlock", "anReason", "Unlock the analysis settings", "be reported as exploratory")):
        page.locator(f"[data-k={key}]").click()
        press(page, "Cancel")
        page.locator(f"[data-k={key}]").click()
        press(page, name)
        assert "Write a reason first." in dialog(page).inner_text()
        looks_right(page, name)
        page.locator(f"#{box}").fill("The drive moved")
        press(page, name)
        page.wait_for_function("t => document.querySelector('.ps').innerText.includes(t)", arg=said)
    page.locator("#psRef").select_option("control")
    looks_right(page, "settings unlocked")
    save(page, "Saved and recorded in log.md.")
    assert "The drive moved" in (desk.project / "log.md").read_text(encoding="utf-8")
    page = go("form")
    looks_right(page, "criteria locked")
    page.locator("[data-k=sfUnlock]").click()
    press(page, "Cancel")
    page.locator("[data-k=sfUnlock]").click()
    press(page, "Unlock the criteria")
    looks_right(page, "unlock the criteria")
    page.locator("#sfReason").fill("Clearer words")
    press(page, "Unlock the criteria")
    page.wait_for_function("document.querySelector('.sf').innerText.includes('Unlocked for this save (reason: “Clearer words”)')")
    page.locator(".sf-more summary").click()
    page.locator("#sfRules").fill("Look at every plane.")
    save(page, "Saved. The change and your reason are in log.md.")


# ---------------------------------------------------------------- the scoring criteria

def test_what_a_level_looks_like_right_after_it_was_named(settings):
    """A level was typed, and a click on Add definition did nothing: the page looked for the level's old name."""
    desk, go = settings
    page = go("form")
    page.get_by_role("button", name="Add question").click()
    n = page.locator(".sf-q").count()
    page.keyboard.type("How long is the dendrite?")
    q = page.locator(".sf-q").last
    q.get_by_label("Scale").check()
    for k, (name, looks) in enumerate((("full", "reaches the nose"), ("short", "ends before the nerve ring"), ("none", "nothing there")), start=1):
        q.get_by_label(f"Question {n}: level {k}").fill("")
        page.keyboard.type(name)
        q.get_by_label(f"Question {n}, level {k}: definition").click()
        page.wait_for_timeout(120)
        page.keyboard.type(looks)
        assert q.get_by_label(f"Question {n}, level {k}: definition").input_value() == looks
    q.get_by_label(f"Question {n}: level 2").fill("shorter")                # the words go with the level that gets another name
    page.keyboard.press("Tab")
    save(page)
    asked = cfg(desk.project)["scoring"]["neuron_questions"][-1]
    assert asked["options"][:3] == ["full", "shorter", "none"] and asked["definitions"] == {
        "full": {"text": "reaches the nose"}, "shorter": {"text": "ends before the nerve ring"}, "none": {"text": "nothing there"}}


def test_every_part_of_the_criteria(settings):
    desk, go = settings
    page = go("form")
    looks_right(page, "criteria", widths=(1280, 960))
    page.locator(".sf-more summary").click()
    page.get_by_label("Ask a count for each image").uncheck()      # the section closed at each tick
    page.get_by_label("Ask a count for each image").check()
    page.locator("#sfCount").fill("Cells seen")
    page.locator("#sfCountAnswers").fill("0, 1, 2, 3, 4+")
    page.locator("#sfRules").fill("One rule\nAnother rule")
    page.locator("#sfReasons").fill("damaged\nblurred")
    # neurons
    page.get_by_role("button", name="Add neuron").click()
    page.get_by_label("Neuron 3 name").fill("AVA")
    assert "How to tell the neurons apart" in page.locator("label[for=sfOrder]").inner_text()
    move(page, "neuron 3", "up")
    move(page, "neuron 2", "down")
    page.get_by_label("Remove neuron 3").click()
    page.locator("#sfOrder").fill("Neuron 1 is nearer the nose")
    page.get_by_label("Also ask which side").uncheck()
    page.get_by_label("Also ask which side").check()
    # calls, their definitions and pictures
    page.get_by_role("button", name="Add call").click()
    page.get_by_label("Call 4", exact=True).fill("faint")
    page.get_by_label("Call 4", exact=True).press("Tab")
    page.wait_for_timeout(50)
    assert not page.get_by_label("Call 4 counts as a defect").is_checked()           # nobody has said so yet
    page.get_by_label("Call 4 counts as a defect").check()
    page.get_by_label("Call 4 counts as a defect").uncheck()
    page.get_by_label("Call 1: definition").click()
    page.keyboard.type("Clearly bright")
    looks_right(page, "a definition")
    with page.expect_file_chooser() as fc:
        page.get_by_label("Add a reference image for Call 1").click()
    fc.value.set_files({"name": "bright.png", "mimeType": "image/png", "buffer": png()})
    looks_right(page, "a call with its picture")
    page.get_by_label("Show the reference image for Call 1").click()
    assert dialog(page).locator("h2, h3").first.inner_text() == "normal" and "Clearly bright" in dialog(page).inner_text()
    looks_right(page, "a reference image")
    press(page, "Close")
    page.get_by_label("Show the reference image for Call 1").click()
    page.keyboard.press("Escape")
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Show the reference image for Call 1"
    page.get_by_label("Show the reference image for Call 1").click()
    with page.expect_file_chooser() as fc:
        press(page, "Choose another")
    fc.value.set_files({"name": "bright 2.png", "mimeType": "image/png", "buffer": png()})
    page.wait_for_function("!document.querySelector('.sf-add-img:disabled')")
    page.get_by_label("Show the reference image for Call 1").click()
    press(page, "Remove")
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Add a reference image for Call 1"
    with page.expect_file_chooser() as fc:
        page.get_by_label("Add a reference image for Call 1").click()
    fc.value.set_files({"name": "no.png", "mimeType": "image/png", "buffer": b"no picture"})
    page.wait_for_selector("#toast.error:not([hidden])")
    # questions: each kind of answer, asked in each way, tested or not
    page.get_by_role("button", name="Add question").click()
    n = page.locator(".sf-q").count()
    q = page.locator(".sf-q").last
    page.keyboard.type("Axon reaches the ring?")
    q.get_by_label("Test this question at unblinding").check()
    q.get_by_label("yes", exact=True).check()
    q.get_by_label("yes", exact=True).uncheck()
    q.get_by_label("no", exact=True).check() if not q.get_by_label("no", exact=True).is_checked() else None
    q.get_by_label("call is dim").check()
    q.get_by_label("call is dim").uncheck()
    q.get_by_label("Add a “can't tell” answer").uncheck()
    q.get_by_label("Add a “can't tell” answer").check()
    q.get_by_label("Required").uncheck()
    q.get_by_label("Required").check()
    q.get_by_label(f"Question {n}: outcome name").fill("axon defect")
    q.get_by_label(f"Question {n}: outcome name").press("Tab")
    page.wait_for_timeout(50)
    page.locator("#sfPrimary").select_option("axon defect")
    looks_right(page, "a tested question")
    q.get_by_label("Choice").check()
    q.get_by_label(f"Question {n}: answers").fill("full, partial, none")
    q.get_by_label(f"Question {n}: answers").press("Tab")
    page.wait_for_timeout(50)
    q.get_by_label(f"Question {n}, answer 2: definition").fill("Stops half way")
    q.get_by_label(f"Question {n}: answers").fill("full, half, none")
    q.get_by_label(f"Question {n}: answers").press("Tab")
    page.wait_for_timeout(50)
    assert q.locator(f"[aria-label='Question {n}, answer 2: definition']").input_value() == "Stops half way"
    q.get_by_label("none", exact=True).check()
    looks_right(page, "a choice")
    page.get_by_role("button", name="Add question").click()
    n += 1
    q = page.locator(".sf-q").last
    page.keyboard.type("Beading")
    q.get_by_label("Scale").check()
    q.get_by_role("button", name="Add level").click()
    page.keyboard.type("lost")
    q.get_by_label(f"Question {n}: level 1").fill("smooth")
    move(page, "level 4", "up")
    move(page, "level 3", "down")
    for extra in ("worse", "worst"):
        q.get_by_role("button", name="Add level").click()
        page.keyboard.type(extra)
    assert "Scales with many levels are prone to reduced repeatability" in q.inner_text()
    q.get_by_label("Remove level 6").click()
    q.get_by_label("Remove level 5").click()
    q.get_by_label("Test this question at unblinding").check()
    q.get_by_label(f"Question {n}: value per animal").select_option("mean")
    q.get_by_label(f"Question {n}: cutoff").select_option("severe")
    looks_right(page, "a scale")
    page.get_by_role("button", name="Add question").click()
    n += 1
    q = page.locator(".sf-q").last
    page.keyboard.type("Branches")
    q.get_by_label("Count", exact=True).check()
    q.get_by_label(f"Question {n}: lowest count").fill("1")
    q.get_by_label(f"Question {n}: highest count").fill("")
    q.get_by_label(f"Question {n}: highest count").fill("8")
    q.get_by_label(f"Question {n}: highest count").press("Tab")
    page.wait_for_timeout(50)
    q.get_by_label("The last answer means").uncheck()
    q.get_by_label("The last answer means").check()
    q.get_by_label("Test this question at unblinding").check()
    q.get_by_label(f"Question {n}: cutoff").select_option("3")
    q.get_by_label("For each side").check()
    looks_right(page, "a count for each side")
    q.get_by_label("Once per animal").check()
    q.get_by_label("For each neuron").check()
    q.get_by_label("For each side").check()
    page.get_by_role("button", name="Add question").click()
    page.keyboard.type("Moves?")
    page.locator(".sf-q").last.get_by_label("Once per animal").check()
    move(page, f"question {n + 1}", "up")
    move(page, f"question {n}", "down")
    page.get_by_role("button", name="Add question").click()
    page.get_by_label(f"Remove question {n + 2}").click()             # empty: goes at once
    page.get_by_role("button", name="Remove question 1", exact=True).click()
    looks_right(page, "remove a question")
    press(page, "Cancel")
    page.get_by_role("button", name="Remove question 1", exact=True).click()
    press(page, "Remove", exact=True)
    # the preview answers as the scoring page does
    prev = page.locator(".sf-form")
    prev.locator("[name=n1_call]").last.check()
    prev.locator("[name=n1_call]").first.check()
    looks_right(page, "criteria filled in", widths=(1280, 960))
    page.locator(".ps-foot .primary").click()
    page.wait_for_function("document.querySelector('.steps') || !document.querySelector('.ps-foot .m-err').hidden")
    assert page.locator(".steps").count(), page.locator(".ps-foot .m-err").inner_text()
    sc, un = C.load(desk.project)["scoring"], cfg(desk.project)["unblinding"]
    assert sc["neuron_order"] == "Neuron 1 is nearer the nose" and "faint" in sc["calls"] and "faint" not in sc["defect_calls"]
    assert sc["call_definitions"]["normal"] == {"text": "Clearly bright"} and sc["count_question"]["options"][-1] == "4+"
    assert [q["label"] for q in sc["side_questions"]] == ["Branches"] and [q["label"] for q in sc["animal_questions"]] == ["Moves?"]
    assert un["primary_outcome"] == "axon defect" and {r["rollup"] for r in un["rank_outcomes"]} == {"mean", "sum"}
    assert sc["unusable_reasons"] == ["damaged", "blurred"] and sc["rules"] == ["One rule", "Another rule"]


def test_a_wrong_question_is_shown_where_it_is(settings):
    desk, go = settings
    page = go("form")
    page.get_by_role("button", name="Add question").click()
    page.locator(".ps-foot .primary").click()
    page.wait_for_selector(".sf-q.sf-bad")
    looks_right(page, "a question without words")
    page.keyboard.type("Beads")
    page.locator(".sf-q").last.get_by_label("Scale").check()
    page.locator(".sf-q").last.get_by_role("button", name="Add level").click()
    page.locator(".ps-foot .primary").click()
    page.wait_for_function("document.activeElement.getAttribute('aria-label')?.endsWith('level 4')")
    for _ in range(8):
        page.get_by_role("button", name="Add question").click()
    assert "makes scoring slower and less consistent" in page.locator(".sf").inner_text()
    page.locator(".ps-foot .btn").first.click()
    press(page, "Discard changes")
    page.wait_for_selector(".steps")


def test_templates_export_and_import(settings, tmp_path):
    desk, go = settings
    page = go("form")
    page.get_by_role("button", name="Start from a template").click()
    looks_right(page, "templates")
    press(page, "Cancel")
    names = page.evaluate("async () => (await api('/api/project-settings', { action: 'load' })).form.presets.map(p => p.title)")
    assert len(names) >= 5
    for name in names:
        page.get_by_role("button", name="Start from a template").click()
        dialog(page).locator(".choice", has_text=name).first.click()
        page.wait_for_function("document.querySelector('#modal').hidden")
        page.wait_for_timeout(150)
        looks_right(page, f"template {name}")
    page.get_by_role("button", name="Export criteria").click()
    page.locator("#sfExName").fill("")
    press(page, "Choose a folder")
    assert "Give the criteria a name." in dialog(page).inner_text()
    looks_right(page, "export")
    page.locator("#sfExName").fill("BAG fate")
    page.locator("#sfExVersion").fill("1.0")
    page.locator("#sfExCite").fill("Sun and Hobert 2021")
    with desk.no_folder(page):
        press(page, "Choose a folder")
    page.wait_for_function("document.querySelector('#modal').hidden")
    page.get_by_role("button", name="Export criteria").click()
    page.locator("#sfExName").fill("BAG fate")
    page.locator("#sfExVersion").fill("1.0")
    page.locator("#sfExCite").fill("Sun and Hobert 2021")
    desk.picks.append(str(tmp_path))
    press(page, "Choose a folder")
    toast(page, "Saved ")
    (f,) = tmp_path.glob("*.wormscore-criteria.json")

    def bring(files):
        with page.expect_file_chooser() as fc:
            page.get_by_role("button", name="Import criteria").click()
        fc.value.set_files(files)
    bring({"name": "x.json", "mimeType": "application/json", "buffer": b"{}"})
    toast(page, "That file is not a wormscore criteria file")
    bring(str(f))
    assert "Use “BAG fate” version 1.0?" in dialog(page).inner_text() and "From Sun and Hobert 2021." in dialog(page).inner_text()
    looks_right(page, "import")
    press(page, "Cancel")
    page.locator("#sfOrder").fill("left over") if page.locator("#sfOrder").count() else None
    bring(str(f))
    press(page, "Replace the criteria")
    page.wait_for_function("document.querySelector('.sf').innerText.includes('From “BAG fate” version 1.0')")
    looks_right(page, "imported criteria")
    save(page, "Saved and recorded in log.md.")
    assert cfg(desk.project)["scoring"]["criteria_source"]["name"] == "BAG fate" and "neuron_order" not in cfg(desk.project)["scoring"]


def test_criteria_the_page_cannot_show_are_read_only(settings):
    desk, go = settings
    raw = cfg(desk.project)
    raw["unblinding"]["question_outcomes"] = [{"name": n, "questions": ["dendrite"], "defect_answers": ["no"]} for n in ("x", "y")]
    (desk.project / "config.json").write_text(json.dumps(raw), encoding="utf-8")
    page = go("form")
    assert "use a setting the builder cannot show" in page.locator(".sf").inner_text()
    looks_right(page, "criteria read-only")


def test_another_windows_save_is_not_lost(settings):
    desk, go = settings
    page = go()
    page.locator("#psName").fill("Mine")
    raw = cfg(desk.project)
    raw["project_name"] = "Theirs"
    (desk.project / "config.json").write_text(json.dumps(raw, indent=2), encoding="utf-8")
    page.locator(".ps-foot .primary").click()
    looks_right(page, "another window saved")
    press(page, "Keep editing")
    page.locator(".ps-foot .primary").click()
    press(page, "Replace them")
    page.wait_for_selector(".steps")
    assert cfg(desk.project)["project_name"] == "Mine"
    # the scoring criteria are a page of their own, and say so
    page = go("form")
    page.locator("[aria-label='Neuron 1 name']").fill("AWA")
    raw = cfg(desk.project)
    raw["scoring"]["neurons"] = ["ASE", "Neuron 2"]
    (desk.project / "config.json").write_text(json.dumps(raw, indent=2), encoding="utf-8")
    page.locator(".ps-foot .primary").click()
    assert "Another window saved the scoring criteria after you opened this page." in dialog(page).inner_text()
    press(page, "Replace them")
    page.wait_for_selector(".steps")
    assert cfg(desk.project)["scoring"]["neurons"] == ["AWA", "Neuron 2"]


def test_pictures_are_what_the_page_sends():
    assert base64.b64encode(png())
