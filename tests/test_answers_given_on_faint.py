"""Answers given on Extra bright are saved as given on Extra bright, also when the image was left and opened again.

The next image opens on Enhanced after Extra bright. An image left before it was saved, or one scored on Extra bright and opened again to add
a note, opened on Enhanced too, so its answers were stored, and described in the Methods draft, as given on Enhanced."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_answers_left_behind import score_as_seen  # noqa: E402
from test_every_control_scoring import fill  # noqa: E402
from test_review_part3_page import chromium, opened, serving, show  # noqa: E402, F401
from test_scoring_page import playwright  # noqa: E402, F401
from wormscore.unblind import unblind  # noqa: E402

quiet = lambda *a, **k: None


def shown(page):
    """The range the picture is on, by the page's state and by its buttons, which must agree; and the line about Extra bright by the calls."""
    on = page.evaluate("st.range")
    assert page.locator("[data-range][aria-pressed=true]").get_attribute("data-range") == on
    assert (page.evaluate("getComputedStyle(document.querySelector('.neuron > .qname'), '::after').content").strip('"') == "Extra bright is on") == (on == "faint")
    return on


def save(page):
    page.locator("#scoreForm button[type=submit]").click()
    page.wait_for_function("!st.saving && !st.formDirty")


def test_an_image_answered_on_faint_opens_on_it_again(chromium, fresh_project):  # noqa: F811
    score_as_seen(fresh_project, display_preset_when_saved=("enhanced", "enhanced"))
    with serving(fresh_project) as (srv, url):
        kept = lambda code: srv.project.load("scores.json", {})[code]["display_preset_when_saved"]
        page = opened(chromium, url)
        page.locator("[data-range=faint]").click()
        fill(page)
        show(page, "W0002")                         # not saved: the answers wait as a draft
        assert shown(page) == "enhanced" and srv.project.drafts()["W0001"]["range"] == "faint"
        show(page, "W0001")
        assert shown(page) == "faint" and page.locator("#saveMsg").inner_text().startswith("Restored answers you had not saved (")
        page.reload()                               # also in a window opened anew
        page.wait_for_function("typeof st !== 'undefined' && st.code === 'W0001' && st.drawn && !st.loading")
        assert shown(page) == "faint"
        save(page)
        assert kept("W0001") == "faint"
        # scored on Extra bright, opened later from Standard to add a note: Extra bright again, and Standard after it
        show(page, "W0003")
        assert shown(page) == "enhanced"
        page.locator("[data-range=full]").click()
        show(page, "W0001")
        assert shown(page) == "faint"
        page.locator(".tabs button[data-tab=score]").click()
        page.locator("#scoreForm textarea[name=notes]").fill("two cells, both faint")
        save(page)
        assert kept("W0001") == "faint"
        show(page, "W0004")
        assert shown(page) == "full"
        # judged again on Enhanced: that is what is saved
        show(page, "W0001")
        page.locator("[data-range=enhanced]").click()
        page.locator(".tabs button[data-tab=score]").click()
        page.locator("[name=n2_call][value=normal]").check()
        save(page)
        assert kept("W0001") == "enhanced"
        show(page, "W0002")
        assert shown(page) == "enhanced"
        # one more, left on Extra bright and saved after coming back, carried through to Unblind
        page.locator("[data-range=faint]").click()
        page.locator(".tabs button[data-tab=score]").click()
        page.locator("#scoreForm textarea[name=notes]").fill("faint")
        show(page, "W0003")
        show(page, "W0002")
        page.locator(".tabs button[data-tab=score]").click()
        save(page)
        page.close()
    out = unblind(fresh_project, finished=True, log=quiet)
    assert "(5 scores were saved with Enhanced shown and 1 score was saved with Extra bright shown)" in (out / "methods_text.md").read_text(encoding="utf-8")


def test_a_copy_kept_by_an_earlier_version_says_no_range(chromium, fresh_project):  # noqa: F811
    """Then the saved score says it; and an image never saved opens on Enhanced, as before."""
    score_as_seen(fresh_project, display_preset_when_saved=("faint", "faint"))
    with serving(fresh_project) as (srv, url):
        srv.project.set_draft("W0002", {"usable": "yes", "notes": "again"})
        scores = srv.project.load("scores.json", {})
        srv.project.save("scores.json", {c: s for c, s in scores.items() if c != "W0003"})
        srv.project.set_draft("W0003", {"usable": "yes"})
        page = opened(chromium, url, code="W0003")
        assert shown(page) == "enhanced"
        show(page, "W0002")
        assert shown(page) == "faint"
        # a blind set without Extra bright has nothing to come back to
        page.route("**/api/worm/W0001", lambda r: r.fulfill(json=(lambda x: (x["meta"].pop("faint_range"), x)[1])(r.fetch().json())))
        show(page, "W0001")
        assert shown(page) == "enhanced" and page.locator("[data-range=faint]").is_hidden()
        page.close()
