"""Gut autofluorescence check after unblinding (1.22.0)."""
import numpy as np
import pytest
import tifffile

from wormscore import autofluor as AF
from wormscore import methods  # noqa: F401
from wormscore.demo import PX_UM, Z_UM, make_demo
from wormscore.pipeline import inventory, prepare, read_csv
from wormscore.unblind import unblind

from test_results_options import write_scores

QUIET = {"log": lambda *a: None}


def with_blue(project, bright):
    """Rewrite the demo's images with a third, unlabelled DAPI channel: flat noise, plus the GFP signal
    itself in the images named in bright (as if the 'cell' were a gut granule glowing in every channel)."""
    rng = np.random.default_rng(1)
    for f in sorted((project / "data").glob("*.ome.tif")):
        gfp, bf = tifffile.imread(f).astype(np.float64)
        blue = 200 + rng.normal(0, 8, gfp.shape)
        if f.name in bright:
            blue += gfp - np.median(gfp)
        tifffile.imwrite(f, np.clip(np.stack([gfp, bf, blue]), 0, 65535).astype(np.uint16), photometric="minisblack",
                         ome=True, metadata={"axes": "CZYX", "PhysicalSizeX": PX_UM, "PhysicalSizeY": PX_UM,
                                             "PhysicalSizeZ": Z_UM, "Channel": {"Name": ["GFP", "Brightfield", "DAPI"]}})


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    p = tmp_path_factory.mktemp("af") / "p"
    make_demo(p, n_per_group=2, **QUIET)
    with_blue(p, {"demo_control_01.ome.tif"})
    inventory(p, **QUIET)
    prepare(p, **QUIET)
    rows = [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "n1_call": "normal", "n2_call": "normal"}
            for r in read_csv(p / "key" / "key.csv")]
    write_scores(p, rows)
    return p


def test_it_runs_only_after_unblinding(project):
    assert AF.available(project) == "DAPI"
    with pytest.raises(SystemExit, match="after Unblind"):
        AF.check(project, **QUIET)


def test_a_cell_bright_in_the_unlabelled_channel_is_flagged(project):
    unblind(project, finished=True, anyway=True, **QUIET)
    s = AF.check(project, **QUIET)
    rows = read_csv(project / "outputs" / "unblinded" / AF.RESULTS)
    flagged = {r["code"] for r in rows if r["possibly_gut_autofluorescence"] == "True"}
    key = {r["code"]: r for r in read_csv(project / "key" / "key.csv")}
    assert flagged and all(key[c]["file"].startswith("demo_control_01") for c in flagged)
    assert s["channel"] == "DAPI" and s["flagged"] == len([r for r in rows if r["possibly_gut_autofluorescence"] == "True"])
    assert AF.LOG_TITLE in (project / "log.md").read_text(encoding="utf-8")
    text = (project / "outputs" / "unblinded" / "methods_text.md").read_text(encoding="utf-8")
    assert text.count(AF.METHODS_HEAD) == 1
    AF.check(project, **QUIET)                       # run again: the paragraph is replaced, not added twice
    text = (project / "outputs" / "unblinded" / "methods_text.md").read_text(encoding="utf-8")
    assert text.count(AF.METHODS_HEAD) == 1
    assert text.index(AF.METHODS_HEAD) < text.index("## Images per genotype")
    unblind(project, finished=True, anyway=True, **QUIET)       # Unblind again writes it in the same place
    again = (project / "outputs" / "unblinded" / "methods_text.md").read_text(encoding="utf-8")
    assert again.count(AF.METHODS_HEAD) == 1
    para = lambda t: t.split(AF.METHODS_HEAD)[1].split("\n\n")[0]
    assert para(again) == para(text)
    # review of 1.26.31: "brightest in blue" is Coburn et al.'s finding (gut granules, maximal at 340/430 nm);
    # Pincus et al. show the spectrum is broad and overlaps GFP
    assert para(text).startswith(" Gut granules fluoresce across the spectrum (Pincus et al. 2016, Aging (Albany NY) "
                                 "8:889), brightest with a DAPI-type filter set (Coburn et al. 2013, PLoS Biol "
                                 "11:e1001613), while the reporter does not.")


def test_the_home_page_offers_it_after_unblinding(project):
    from wormscore.home import project_status
    af = project_status(project)["autofluor"]
    assert af["channel"] == "DAPI" and af["result"]["regions"] >= 1


def test_images_without_an_unlabelled_channel_are_not_offered(tmp_path):
    p = tmp_path / "plain"
    make_demo(p, n_per_group=1, **QUIET)
    inventory(p, **QUIET)
    assert AF.available(p) is None
    assert AF.methods_sentence(p) == ""


def test_browse_shows_the_flag_after_unblinding(project):
    from wormscore import browse as B
    b = B.Browse(project)
    rows = read_csv(project / "outputs" / "unblinded" / AF.RESULTS)
    flagged = {r["code"] for r in rows if r["possibly_gut_autofluorescence"] == "True"}
    checked = {r["code"] for r in rows}
    worms = {w["code"]: w for w in (b.summary(it) for it in b.items.values())}
    assert {c for c, w in worms.items() if w.get("autofluor")} == flagged
    info = lambda c: {x["k"]: x["v"] for x in b.info(b.items[c])}
    c = sorted(flagged)[0]
    assert info(c)["Gut autofluorescence"].startswith("Possibly, in ") and "(DAPI channel)" in info(c)["Gut autofluorescence"]
    calm = sorted(checked - flagged)
    if calm:
        assert info(calm[0])["Gut autofluorescence"] == "Not flagged (DAPI channel)"
    unchecked = sorted(set(worms) - checked)
    if unchecked:
        assert "Gut autofluorescence" not in info(unchecked[0])


# ---------------------------------------------------------------- a check older than the outlines

@pytest.fixture
def checked(project, tmp_path):
    """A copy with one cell outlined in every image, unblinded and checked: (project, the codes flagged)."""
    import shutil
    from wormscore.server import Project
    p = tmp_path / "p"
    shutil.copytree(project, p)
    srv = Project(p)
    for r in read_csv(p / "outputs" / "auto_measurements.csv"):
        if r["candidate"] == "1":
            srv.save_rois(r["code"], [circle(r)])
    unblind(p, finished=True, anyway=True, **QUIET)
    AF.check(p, **QUIET)
    return p, sorted({r["code"] for r in read_csv(p / "outputs" / "unblinded" / AF.RESULTS) if r["possibly_gut_autofluorescence"] == "True"})


def circle(spot, moved=0):
    return {"label": "Neuron 1", "source": "drawn", "type": "ellipse", "cx": float(spot["x_px"]) + moved, "cy": float(spot["y_px"]), "rx": 6, "ry": 6}


def said(p, name):
    return (p / "outputs" / "unblinded" / name).read_text(encoding="utf-8")


def test_a_check_made_before_the_outlines_changed_says_so_everywhere(checked):
    """The flagged outlines were removed as advised, and after Unblind again the draft still said "4 of 24 regions", the card
    still warned and nothing said that the check was older than the outlines."""
    from wormscore import browse as B
    from wormscore.home import project_status
    from wormscore.server import Project
    p, (code,) = checked
    result = lambda: project_status(p)["autofluor"]["result"]
    assert result()["old"] is False and "made_from" not in result() and "(1 of 4 regions" in said(p, "methods_text.md")
    unblind(p, finished=True, anyway=True, **QUIET)
    assert "(1 of 4 regions" in said(p, "methods_text.md") and "autofluorescence check" not in said(p, "summary.txt")
    Project(p).save_rois(code, [])
    assert result()["old"] is True                                        # at once, before Unblind
    unblind(p, finished=True, anyway=True, **QUIET)
    draft = said(p, "methods_text.md")
    assert draft.count(AF.METHODS_HEAD) == 1 and "regions" not in draft.split(AF.METHODS_HEAD)[1].split("\n\n")[0]
    assert "was made before outlines, or the images in the results, changed, so its numbers are left out here. Run it again" in draft
    assert f"was made before outlines, genotypes or the images in the results changed ({code}). Its table, autofluorescence.csv, does " \
           "not belong to these results" in said(p, "summary.txt")
    assert "is older than these results." in (p / "log.md").read_text(encoding="utf-8")
    b = B.Browse(p)
    info = lambda c: {x["k"]: x["v"] for x in b.info(b.items[c])}["Gut autofluorescence"]
    assert info(code) == "Checked before its outlines changed. Run the check again on the home page." and "autofluor" not in b.summary(b.items[code])
    assert {info(c) for c in b.items if b.items[c]["coded"] and c != code} == {"Not flagged (DAPI channel)"}
    # checked again: everything is as after a first check, in the draft too, and Browse, still open, shows it
    AF.check(p, **QUIET)
    assert result()["old"] is False and " of 4 regions" in said(p, "methods_text.md").split(AF.METHODS_HEAD)[1]
    assert info(code) != "Checked before its outlines changed. Run the check again on the home page."
    unblind(p, finished=True, anyway=True, **QUIET)
    assert "gut autofluorescence check" not in said(p, "summary.txt") and " of 4 regions" in said(p, "methods_text.md").split(AF.METHODS_HEAD)[1]


def test_an_image_scored_as_not_usable_after_the_check(checked):
    """Then the results rest on other images than the check. The draft is written before the new tables are in place."""
    from wormscore.server import Project
    p, (code,) = checked
    Project(p).save_score(code, {"usable": "no", "unusable_reason": "damaged", "count_this_image": "yes", "flag_answers": {}})
    unblind(p, finished=True, anyway=True, **QUIET)
    assert "so its numbers are left out here" in said(p, "methods_text.md") and f"changed ({code})" in said(p, "summary.txt")


def test_what_makes_a_check_older(checked):
    from wormscore.server import Project
    p, (code,) = checked
    s, srv = AF.summary(p), Project(p)
    other = next(r for r in read_csv(p / "outputs" / "auto_measurements.csv") if r["candidate"] == "1" and r["code"] != code)
    old = lambda s, **counted: AF.older(p, s, {**AF.in_results(p), **counted} if counted else None)
    by_1_30_1 = {k: v for k, v in s.items() if k != "made_from"}
    assert old(s) == [] == old(by_1_30_1)
    srv.save_rois(other["code"], [circle(other)])                    # saved again as it was
    assert old(s) == []
    srv.save_rois(other["code"], [circle(other, moved=2)])
    assert old(s) == [other["code"]] and old(by_1_30_1) == []        # an earlier version's check cannot tell that one
    srv.save_rois(other["code"], [])
    assert old(s) == [other["code"]] == old(by_1_30_1)               # its table names a region that is gone
    srv.save_rois(other["code"], [circle(other)])
    assert old(s) == []
    # another genotype, or left out of the results
    assert old(s, **{code: "wild type"}) == [code] == old(by_1_30_1, **{code: "wild type"})
    fewer = {c: g for c, g in AF.in_results(p).items() if c != code}
    assert AF.older(p, s, fewer) == [code] == AF.older(p, by_1_30_1, fewer)
    # a build that measures the suggested cells otherwise
    f = p / "outputs" / "auto_measurements.csv"
    f.write_text(f.read_text(encoding="utf-8").replace(f"\n{code},1,", f"\n{code},1,9"), encoding="utf-8")
    assert old(s) == [code]


def test_a_table_without_every_column_is_read(checked):
    """Browse lists the images with this table: one it cannot read must not keep it from opening."""
    from wormscore import browse as B
    from wormscore.files import write_csv
    p, (code,) = checked
    (p / "outputs" / "unblinded" / AF.SUMMARY).unlink()
    write_csv(p / "outputs" / "unblinded" / AF.RESULTS, [
        {"code": code, "region": "Neuron 1", "possibly_gut_autofluorescence": "True", "channel": "DAPI"}, {"region": "Neuron 2"}])
    b = B.Browse(p)
    assert AF.older(p, {}) == [] and b.summary(b.items[code])["autofluor"] == 1
    write_csv(p / "outputs" / "unblinded" / AF.RESULTS, [{"code": code, "region": "Neuron 7", "possibly_gut_autofluorescence": "True"}])
    assert AF.older(p, {}) == [code] and "autofluor" not in B.Browse(p).summary(b.items[code])


def test_a_check_of_suggested_cells_is_older_once_cells_are_outlined(project, tmp_path):
    import shutil
    from wormscore.server import Project
    p = tmp_path / "p"
    shutil.copytree(project, p)
    unblind(p, finished=True, anyway=True, **QUIET)
    AF.check(p, **QUIET)
    s = AF.summary(p)
    spot = next(r for r in read_csv(p / "outputs" / "auto_measurements.csv") if r["candidate"] == "1")
    assert AF.older(p, s) == []
    Project(p).save_rois(spot["code"], [circle(spot)])
    assert AF.older(p, s) == [spot["code"]] == AF.older(p, {k: v for k, v in s.items() if k != "made_from"})
