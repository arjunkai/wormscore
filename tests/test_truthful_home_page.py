"""What the home page says about results, when saying nothing would mislead: answers the criteria no longer have, and more."""
import json

import pytest

from wormscore import config as C
from wormscore.unblind import unblind

pytest.importorskip("playwright.sync_api")
from pagewalk import dialog, looks_right, move, press, toast, walk_desk  # noqa: E402, F401
from test_answers_left_behind import score_as_seen  # noqa: E402
from test_every_control_home import open_home, opened, step  # noqa: E402, F401
from test_review_part3_page import chromium  # noqa: E402, F401
from test_scorers import score_package  # noqa: E402
from test_scoring_page import playwright  # noqa: E402, F401

quiet = lambda *a, **k: None


def card(page):
    return page.locator(".results-card").first


def finish(page, project):
    unblind(project, finished=True, log=quiet)
    page.evaluate("refresh(true)")
    page.wait_for_selector(".results-card")


# ---------------------------------------------------------------- a call renamed after scoring began

def test_a_renamed_call_is_said_before_after_and_on_the_results_card(opened):
    desk, page = opened
    score_as_seen(desk.project)
    page.evaluate("refresh(true)")
    page.locator("[data-k=form]").click()
    page.locator("[data-k=sfUnlock]").click()
    assert "A call or an answer you rename or remove no longer counts for them" in dialog(page).inner_text()
    page.locator("#sfReason").fill("a clearer word")
    press(page, "Unlock the criteria")
    # the third call, "missing"
    page.locator("[aria-label='Call 3']").fill("off")
    page.locator(".ps-foot button", has_text="Save").click()
    toast(page, 'Images were scored with call "missing", which the criteria no longer have.')
    assert json.loads((desk.project / "config.json").read_text(encoding="utf-8"))["scoring"]["calls"] == ["normal", "dim", "off"]
    finish(page, desk.project)
    said = card(page).inner_text()
    assert "3 animals were scored with a call the criteria no longer have (missing), so their genotypes have no percentage." in said
    assert "not counted" in said and "100%\t" not in said and "0 of 3" in said           # the controls keep theirs
    looks_right(page, "results with a call that was renamed")
    # one animal reads as one
    page.evaluate("""() => { const r = st.data.project.results.penetrance; r[1].left = 1; document.body.append(resultsCard(st.data.project)); }""")
    assert "1 animal was scored with a call the criteria no longer have (missing), so its genotype has no percentage. " \
           "Change the criteria back, or score it again" in page.locator(".results-card").last.inner_text()


def test_each_line_of_the_results_says_which_definition_of_affected_it_is(opened):
    desk, page = opened
    page.evaluate("openProjectSettings()")
    page.locator(".an-more summary").click()
    page.locator(".an-more .sf-check", has_text="missing").first.locator("input").check()
    page.locator(".an-more .sf-check", has_text="Test it too").locator("input").check()
    page.locator(".ps-foot button", has_text="Save").click()
    page.wait_for_selector(".steps")
    score_as_seen(desk.project, n2_call=("dim", "normal"))
    finish(page, desk.project)
    lines = card(page).locator(".r-table tbody tr").all_inner_texts()
    lines = [[c.strip() for c in x.split("\t")] for x in lines]
    assert [[*x[0].split("\n"), x[-1]] for x in lines] == [["control", "First definition", "3 of 3"], ["mutant", "First definition", "3 of 3"],
                                                           ["control", "Second definition", "0 of 3"], ["mutant", "Second definition", "3 of 3"]]
    said = card(page).inner_text()
    assert "The second definition of affected is the one under Analysis in Project settings." in said
    assert [" ".join(x.split()) for x in card(page).locator(".r-tests li").all_inner_texts()] == [
        "control vs mutant First definition, Fisher's exact test p = 1", "control vs mutant Second definition, Fisher's exact test p = 0.1"]
    looks_right(page, "results with two definitions of affected")
    # an animal with a call that was renamed is one animal, however many definitions it stands under
    said = shown_with(page, penetrance=[{**x, "left": 1, "which": "gone 1"} for x in page.evaluate("st.data.project.results.penetrance")])
    assert "2 animals were scored with a call the criteria no longer have (gone)" in said


# ---------------------------------------------------------------- a neuron renamed after scoring began

def test_a_renamed_neuron_keeps_what_was_scored_and_outlined(opened):
    desk, page = opened
    score_as_seen(desk.project)
    page.evaluate("refresh(true)")

    def unlocked():
        page.locator("[data-k=form]").click()
        page.locator("[data-k=sfUnlock]").click()
        said = dialog(page).inner_text()
        page.locator("#sfReason").fill("their real names")
        press(page, "Unlock the criteria")
        return said
    saved = lambda: [json.loads((desk.project / "config.json").read_text(encoding="utf-8"))["scoring"]["neurons"],
                     {tuple(s.get(f"n{i}_call") for i in (1, 2)) for s in json.loads((desk.project / "scoring" / "scores.json").read_text(
                         encoding="utf-8")).values()}]
    assert "A neuron you rename or move keeps its calls and outlines." in unlocked()

    def save(said):
        page.locator(".ps-foot button", has_text="Save").click()
        page.wait_for_selector(".steps")               # the criteria page is left once they are saved
        toast(page, said)
    page.locator("[aria-label='Neuron 1 name']").fill("AWA")
    save("Saved. What was scored and outlined for Neuron 1 now stands under AWA.")
    assert saved() == [["AWA", "Neuron 2"], {("normal", "normal"), ("missing", "normal")}]
    # moved up, its calls go with it
    unlocked()
    move(page, "neuron 2", "up")
    looks_right(page, "a neuron that moved")
    save("Saved. The change and your reason are in log.md.")
    assert saved() == [["Neuron 2", "AWA"], {("normal", "normal"), ("normal", "missing")}]
    # one taken out and another one added in its place, in one save: that is no new name, so it has no calls
    unlocked()
    page.locator("[aria-label='Remove neuron 2']").click()
    page.get_by_role("button", name="Add neuron").click()
    page.locator("[aria-label='Neuron 2 name']").fill("ASEL")
    save("Saved. The change and your reason are in log.md.")
    assert saved() == [["Neuron 2", "ASEL"], {("normal", None)}]
    # its name typed over another neuron's: refused beside the buttons, with what to do
    unlocked()
    page.locator("[aria-label='Neuron 1 name']").fill("AWA")
    page.locator(".ps-foot button", has_text="Save").click()
    page.wait_for_function("document.body.innerText.includes('To have the other one back, use Add neuron and call it \"AWA\".')")
    looks_right(page, "the name of a neuron that was taken out")
    page.locator(".ps-foot .btn").first.click()
    press(page, "Discard changes")
    unlocked()
    page.locator("[aria-label='Remove neuron 2']").click()
    page.get_by_role("button", name="Add neuron").click()
    page.locator("[aria-label='Neuron 2 name']").fill("AWA")
    save("Saved. The change and your reason are in log.md.")
    assert saved() == [["Neuron 2", "AWA"], {("normal", "normal"), ("normal", "missing")}]
    # outlines that belong to no neuron of the criteria: a neuron taken out, or one renamed by an earlier version
    finish(page, desk.project)
    assert "outlines named" not in card(page).inner_text()
    assert "6 images have outlines named Neuron 1 and Neuron 2, and the scoring criteria have no such neuron, so their brightness is not in " \
           "the results." in shown_with(page, outlines_left=6, outlines_named=["Neuron 1", "Neuron 2"])
    assert "1 image has outlines named Neuron 2, and the" in shown_with(page, outlines_left=1, outlines_named=["Neuron 2"])
    # scored or outlined before an earlier version changed the neurons
    said = shown_with(page, listed_otherwise=["1 image was scored when the neurons were listed differently.", "Another sentence."])
    assert "1 image was scored when the neurons were listed differently." in said and "Another sentence." in said
    assert "so their brightness is not in the results. If it only got another name, outline the cell again under that name, then Unblind again." \
        in shown_with(page, outlines_left=6, outlines_named=["Neuron 1"], outlines_renamed=True)
    # while its code showed another image
    assert "2 images were scored or outlined while another image was shown. Score and outline them again, then Unblind again. summary.txt names them." \
        in shown_with(page, other_image=2)
    assert "1 image was scored or outlined while another image was shown. Score and outline it again, then Unblind again. summary.txt names it." \
        in shown_with(page, other_image=1)
    # saved with the genotypes on screen
    codes = [f"W{i:04d}" for i in range(1, 8)]
    assert "1 score in these results was saved after the genotypes were revealed, so not blind: W0001." in shown_with(page, not_blind=1, not_blind_codes=codes[:1])
    assert "7 scores in these results were saved after the genotypes were revealed, so not blind: W0001, W0002, W0003, W0004, W0005 and 2 more." \
        in shown_with(page, not_blind=7, not_blind_codes=codes)
    assert "3 scores in these results were saved after the genotypes were revealed, so not blind." in shown_with(page, not_blind=3)       # results of an earlier version
    # scored on the reporter there was before a rebuild
    assert "5 images were scored while GFP was shown, the reporter before the blind set was built again. They count here with the others. " \
           "summary.txt names them." in shown_with(page, scored_on=[["GFP", 5]])
    assert "1 image was scored while GFP was shown, the reporter before the blind set was built again. It counts here with the others. " \
           "summary.txt names it." in shown_with(page, scored_on=[["GFP", 1]])


# ---------------------------------------------------------------- a genotype renamed after scoring began

def test_a_renamed_genotype_keeps_its_planned_test(opened):
    desk, page = opened
    page.evaluate("openProjectSettings()")
    page.locator("#psRef").select_option("control")
    page.locator(".ps-foot button", has_text="Save").click()
    page.wait_for_selector(".steps")
    score_as_seen(desk.project)
    page.evaluate("refresh(true)")
    page.evaluate("openProjectSettings()")
    page.locator("[data-k=srcUnlock0]").click()
    page.locator("#srcReason").fill("its proper name")
    press(page, "Unlock the image folders")
    page.locator("[aria-label='Genotype, rule 1']").fill("wild type")
    page.locator(".ps-foot button", has_text="Save").click()
    toast(page, "Saved. The analysis plan now says wild type where it said control.")
    finish(page, desk.project)
    said = card(page).inner_text()
    assert "wild type vs mutant" in said and "0 of 3 affected" in said and "3 of 3 affected" in said and "p = 0.1" in said and "(exploratory)" not in said
    looks_right(page, "results after a genotype was renamed")


def test_a_rule_changed_after_unblind_asks_for_unblind_again(opened):
    """The message asked for a scan, which nothing needed: the coded images follow, and only the results are old."""
    desk, page = opened
    score_as_seen(desk.project)
    page.evaluate("refresh(true)")

    def another_rule(pattern, said):
        page.evaluate("openProjectSettings()")
        page.locator("[data-k=srcUnlock0]").click()
        page.locator("#srcReason").fill("the strain has another name")
        press(page, "Unlock the image folders")
        page.locator("[aria-label='Pattern, e.g. *ctrl*, rule 2']").fill(pattern)          # the same images by another rule
        page.locator(".ps-foot button", has_text="Save").click()
        toast(page, said)
    another_rule("*mutant*.tif", "Saved. The coded images follow.")                         # still scored blind: there are no results
    finish(page, desk.project)
    another_rule("*mutant_0*.tif", "Saved. Click Unblind again, so the results use it.")


# ---------------------------------------------------------------- Project settings while a project is scored blind

def test_project_settings_tell_no_count_by_genotype_while_blind(opened):
    desk, page = opened
    page.evaluate("openProjectSettings()")
    page.wait_for_function("document.querySelector('.ps .pv').textContent.includes('hidden while you score blind')")
    said = page.locator(".ps .pv").inner_text()
    assert " ".join(said.split()) == "What the rules make of the images How many images this folder holds and how the rules sort them is hidden while you score blind."
    with page.expect_response(lambda r: r.url.endswith("/api/project-settings")):          # a rule that fits nothing is asked about, and says nothing
        page.locator("[aria-label='Pattern, e.g. *ctrl*, rule 1']").fill("*ctrl*")
    page.wait_for_timeout(200)
    assert page.locator(".ps .pv").inner_text() == said
    looks_right(page, "project settings while blind")
    page.locator(".ps-foot .btn").first.click()
    press(page, "Discard changes")


# ---------------------------------------------------------------- a rebuild while a second scorer has a package

def test_new_codes_are_not_offered_while_a_second_scorer_has_a_package(opened, tmp_path):
    from wormscore import scorers
    desk, page = opened
    button = "[data-k=step2]"
    page.locator(button).click()
    assert "Rebuild with NEW codes" in dialog(page).inner_text()
    press(page, "Cancel")
    scorers.export_package(desk.project, "Sam", tmp_path / "pack", log=quiet)
    page.evaluate("refresh(true)")
    page.wait_for_function("st.data.project.second_scorers.length === 1")
    page.locator(button).click()
    said = dialog(page).inner_text()
    assert "A second scorer has a package of this blind set" in said and "They are not in the package." in said
    assert "Add new images" in said and "NEW codes" not in said
    looks_right(page, "rebuild with a package out")
    press(page, "Cancel")
    # both choices leave the codes as they are, so the second scorer's work can still come back
    codes = (desk.project / "key" / "key.csv").read_text(encoding="utf-8")
    for choice in ("Rebuild, keeping the current codes", "Add new images"):
        page.locator(button).click()
        with desk.step(page):
            press(page, choice)
    assert (desk.project / "key" / "key.csv").read_text(encoding="utf-8") == codes
    score_package(tmp_path / "pack")
    scorers.import_scores(desk.project, tmp_path / "pack", log=quiet)
    assert scorers.packages(desk.project)[0]["imported"]


# ---------------------------------------------------------------- files that hold another image now

def shown_with(page, **results):
    """The Results card drawn again with other counts, as a project with them would show it; its text."""
    page.evaluate("""x => { const p = structuredClone(st.data.project); Object.assign(p.results, x);
      document.querySelectorAll(".extra-card").forEach(e => e.remove());
      const e = document.createElement("div"); e.className = "extra-card"; e.append(resultsCard(p)); document.body.append(e); }""", results)
    return page.locator(".extra-card").inner_text()


def test_the_results_card_says_when_files_hold_another_image_now(opened):
    desk, page = opened
    score_as_seen(desk.project)
    finish(page, desk.project)
    assert "another image" not in card(page).inner_text()
    assert "The files of 2 coded images hold another image now than when they were coded, or have another name, so their genotypes may be wrong. " \
           "summary.txt names them." in shown_with(page, files_changed=2)
    assert "The file of 1 coded image holds another image now than when it was coded, or has another name, so its genotype may be wrong. " \
           "summary.txt names it." in shown_with(page, files_changed=1)
    # outlines drawn once the genotypes were known
    assert "Cells of 2 images were outlined, or their outlines changed, after the genotypes were revealed, so not blind." \
        in shown_with(page, outlined_late=2)
