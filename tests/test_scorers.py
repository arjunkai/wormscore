"""Second-scorer packages: what leaves the project, what comes back, and what unblinding adds."""
import csv
import json
import shutil
import urllib.request

import pytest

from wormscore import config as C
from wormscore import scorers
from wormscore.pipeline import inventory, prepare, read_csv
from wormscore.server import make_server, score_fields
from wormscore.unblind import unblind
from test_results_options import write_scores

quiet = lambda *a: None


def primary_rows(key):
    return [{"code": r["code"], "usable": "yes", "count_this_image": "yes", "cells_seen": "2",
             "n1_call": "missing" if r["genotype"] == "mutant" else "normal", "n2_call": "normal"} for r in key]


def score_package(pkg, change=None):
    """Score every image of a package the way the primary scorer did (from the demo's design),
    optionally changing some answers, as the second scorer's app would save them."""
    codes = json.loads((pkg / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"]
    rows = [{"code": c, "usable": "yes", "count_this_image": "yes", "cells_seen": "2",
             "n1_call": "normal", "n2_call": "normal"} for c in codes]
    if change:
        change(rows)
    write_scores(pkg, rows, saved="2099-01-02 10:00:00")
    return rows


@pytest.fixture
def made(fresh_project, tmp_path):
    pkg = tmp_path / "for_sam"
    scorers.export_package(fresh_project, "Sam K", pkg, fraction=0.5, log=quiet)
    return fresh_project, pkg


def text_of(folder):
    out = []
    for p in folder.rglob("*"):
        if p.is_file() and p.suffix in (".json", ".txt", ".csv", ".md"):
            out.append(p.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(out)


def test_new_codes_are_refused_while_a_package_exists_and_adding_images_keeps_it_usable(made, tmp_path):
    """A rebuild with new codes was offered as long as nothing was scored here. The second scorer's work then came back to
    other images: "The project's own images of W0009 changed since the package was made", and hours were lost."""
    from wormscore.pipeline import prepare
    from test_add_images import add_new_worms
    project, pkg = made
    before = {f.relative_to(project).as_posix(): f.read_bytes() for d in ("key", "blind") for f in (project / d).rglob("*") if f.is_file()}
    add_new_worms(project, tmp_path)
    with pytest.raises(SystemExit, match="Nothing was changed. A second scorer has a package of this blind set") as e:
        prepare(project, reassign=True, log=quiet)
    assert "Use Add new images" in str(e.value) and "move scorers/Sam_K_" in str(e.value)
    assert {f: (project / f).read_bytes() for f in before} == before
    prepare(project, add=True, log=quiet)
    score_package(pkg)
    scorers.import_scores(project, pkg, log=quiet)
    assert scorers.packages(project)[0]["imported"]
    # the package taken out of the project, as the message says: new codes are possible again
    import shutil
    shutil.rmtree(project / "scorers")
    prepare(project, reassign=True, log=quiet)


def test_package_holds_coded_images_and_the_form_only(made):
    project, pkg = made
    assert sorted(x.name for x in pkg.iterdir()) == ["README.txt", "blind", "config.json"]
    cfg = json.loads((pkg / "config.json").read_text(encoding="utf-8"))
    assert set(cfg) <= {"project_name", "marker", "identity", "scoring", "display", "measurement",
                        "unblinding", "scorer_package"}
    assert "sources" not in cfg and set(cfg.get("unblinding", {})) <= {"dim_cutoff_sd"}
    text = text_of(pkg)
    for leak in ("control", "mutant", "genotype", str(project), "key.csv", "sha256"):
        assert leak not in text, leak
    key = read_csv(project / "key" / "key.csv")
    for r in key:                       # no checksum of any source file or of any coded folder
        for k in ("file_sha256", "pixel_sha256"):
            assert not r.get(k) or r[k] not in text
    rec = json.loads((project / "scorers" / scorers.scorer_ids(project)[0] / "package.json").read_text())
    assert set(rec["blind_sha256"]) == set(cfg["scorer_package"]["order"])
    assert sorted(x.name for x in (pkg / "blind").iterdir()) == sorted(cfg["scorer_package"]["order"])


def test_share_is_taken_from_every_genotype_and_logged(made):
    project, pkg = made
    key = {r["code"]: r["genotype"] for r in read_csv(project / "key" / "key.csv")}
    codes = json.loads((pkg / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"]
    picked = [key[c] for c in codes]
    assert picked.count("control") == 2 and picked.count("mutant") == 2       # round(0.5 * 3) of each
    log = (project / "log.md").read_text(encoding="utf-8")
    assert "second-scorer package made" in log and "Scorer: Sam K. 4 of 6 included images (50% of each genotype" in log


def test_package_scoring_page_lists_images_in_the_scorers_own_order(made):
    _, pkg = made
    order = json.loads((pkg / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"]
    srv = make_server(pkg, port=0)
    import threading
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/worms", timeout=30) as r:
            worms = json.loads(r.read())
    finally:
        srv.shutdown()
        srv.server_close()
    listed = [w["code"] for w in (worms["worms"] if isinstance(worms, dict) else worms)]
    assert listed == order


def test_a_package_can_only_be_scored(made, tmp_path):
    project, pkg = made
    for step in (lambda: inventory(pkg, log=quiet), lambda: prepare(pkg, log=quiet),
                 lambda: unblind(pkg, finished=True, log=quiet),
                 lambda: scorers.export_package(pkg, "Lee", tmp_path / "x", log=quiet)):
        with pytest.raises(SystemExit, match="second-scorer package"):
            step()


@pytest.mark.parametrize("name, fraction, where, message", [
    ("", 0.3, "new", "short name"),
    ("Sam/../x", 0.3, "new", "short name"),
    ("Sam", 0, "new", "more than 0"),
    ("Sam", 1.5, "new", "more than 0"),
    ("Sam", 0.3, "inside", "part of the project's own files"),
    ("Sam", 0.3, "full", "not empty"),
])
def test_export_refuses_bad_requests(fresh_project, tmp_path, name, fraction, where, message):
    dest = {"new": tmp_path / "pkg", "inside": fresh_project / "blind" / "pkg", "full": tmp_path / "full"}[where]
    if where == "full":
        dest.mkdir()
        (dest / "something.txt").write_text("x")
    with pytest.raises(SystemExit, match=message):
        scorers.export_package(fresh_project, name, dest, fraction=fraction, log=quiet)
    assert not (fresh_project / "scorers").exists()


def test_export_needs_a_blind_set(tmp_path):
    from wormscore.demo import make_demo
    make_demo(tmp_path / "p", n_per_group=2, log=quiet)
    with pytest.raises(SystemExit, match="Build the blind set first"):
        scorers.export_package(tmp_path / "p", "Sam", tmp_path / "pkg", log=quiet)


def test_import_keeps_the_scores_apart_from_the_primary_ones(made):
    project, pkg = made
    score_package(pkg)
    before = {p.name: p.read_bytes() for p in (project / "scoring").glob("*")} if (project / "scoring").is_dir() else {}
    own = scorers.import_scores(project, pkg, log=quiet)
    assert (own / "scoring" / "scores.csv").read_bytes() == (pkg / "scoring" / "scores.csv").read_bytes()
    after = {p.name: p.read_bytes() for p in (project / "scoring").glob("*")} if (project / "scoring").is_dir() else {}
    assert after == before
    assert "second-scorer scores imported" in (project / "log.md").read_text(encoding="utf-8")
    (info,) = scorers.packages(project)
    assert info["imported"] and info["scored"] == info["images"] == 4


def test_importing_again_says_what_it_replaces(made):
    """1.26.22: a second import of the same package replaced the first without a word (found in the
    end-to-end run on the released 1.26.21 app). It still replaces it, and says so with the count."""
    project, pkg = made
    score_package(pkg)
    said = []
    scorers.import_scores(project, pkg, log=said.append)
    assert not any(x.startswith("Warning:") for x in said)
    scorers.import_scores(project, pkg, log=said.append)           # the same answers again: no warning
    assert not any(x.startswith("Warning:") for x in said)
    log = (project / "log.md").read_text(encoding="utf-8")
    assert log.count("Imported before from this package: the answers are the same.") == 1

    def two(rows):
        rows[0]["n1_call"] = "dim"
        rows[1]["cells_seen"] = "1"
    score_package(pkg, change=two)
    said.clear()
    own = scorers.import_scores(project, pkg, log=said.append)
    assert "Warning: These scores replace the ones imported before from this package: 2 answers differ." in said
    assert "2 answers differ." in (project / "log.md").read_text(encoding="utf-8")

    def one(rows):
        rows[0]["n1_call"] = "dim"
        rows[1]["cells_seen"] = "1"
        rows[2]["n2_call"] = "dim"
    score_package(pkg, change=one)
    said.clear()
    scorers.import_scores(project, pkg, log=said.append)
    assert "Warning: These scores replace the ones imported before from this package: 1 answer differs." in said
    assert (own / "scoring" / "scores.csv").read_bytes() == (pkg / "scoring" / "scores.csv").read_bytes()


def test_changed_answers_counts_answers_not_save_times():
    a = [{"code": "W1", "saved": "1", "n1_call": "normal", "notes": ""}]
    assert scorers._changed_answers(a, [{"code": "W1", "saved": "2", "n1_call": "normal", "notes": ""}]) == 0
    assert scorers._changed_answers(a, [{"code": "W1", "saved": "2", "n1_call": "dim", "notes": "x"}]) == 2
    assert scorers._changed_answers(a, a + [{"code": "W2", "n1_call": "dim"}]) == 1
    # an image scored in one copy only: an unanswered flag_answers ("{}") is not an answer
    assert scorers._changed_answers(a, a + [{"code": "W2", "n1_call": "dim", "flag_answers": "{}"}]) == 1


def damage_image(pkg):
    f = next(p for p in (pkg / "blind").rglob("*") if p.is_file() and p.suffix != ".json")
    data = f.read_bytes()
    f.write_bytes(data[:-1] + bytes([data[-1] ^ 0xFF]))     # a changed last byte (one that was already 0 stayed the same)


def add_code(pkg):
    first = next((pkg / "blind").iterdir())
    shutil.copytree(first, pkg / "blind" / "W9999")


def extra_row(pkg):
    rows = read_csv(pkg / "scoring" / "scores.csv")
    rows.append(dict(rows[0], code="W9999"))
    rewrite(pkg, rows)


def odd_answer(pkg):
    rows = read_csv(pkg / "scoring" / "scores.csv")
    rows[0]["n1_call"] = "=HYPERLINK(\"x\")"
    rewrite(pkg, rows)


def odd_column(pkg):
    rows = read_csv(pkg / "scoring" / "scores.csv")
    rewrite(pkg, [dict(r, genotype="control") for r in rows], extra=["genotype"])


def changed_form(project):
    path = project / "config.json"
    cfg = json.loads(path.read_text())
    cfg.setdefault("scoring", {})["calls"] = ["normal", "faint", "missing"]
    path.write_text(json.dumps(cfg))


def rewrite(pkg, rows, extra=()):
    fields = score_fields(C.load(pkg)) + list(extra)
    with open(pkg / "scoring" / "scores.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


@pytest.mark.parametrize("spoil, message", [
    (damage_image, "were changed"),
    (add_code, "codes added or removed"),
    (extra_row, "codes it never had"),
    (odd_answer, "the scoring criteria do not allow"),
    (odd_column, "columns the scoring criteria do not"),
])
def test_import_refuses_a_changed_package(made, spoil, message):
    project, pkg = made
    score_package(pkg)
    spoil(pkg)
    with pytest.raises(SystemExit, match=message):
        scorers.import_scores(project, pkg, log=quiet)
    assert not (project / "scorers" / scorers.scorer_ids(project)[0] / "scoring").exists()


def test_import_refuses_other_projects_packages_and_a_changed_form(made, demo_project, tmp_path):
    project, pkg = made
    score_package(pkg)
    other = tmp_path / "other"
    shutil.copytree(demo_project, other)
    with pytest.raises(SystemExit, match="not made from this project"):
        scorers.import_scores(other, pkg, log=quiet)
    with pytest.raises(SystemExit, match="not a second-scorer package"):
        scorers.import_scores(project, other, log=quiet)
    changed_form(project)
    with pytest.raises(SystemExit, match="scoring criteria changed"):
        scorers.import_scores(project, pkg, log=quiet)


def test_import_needs_scores(made):
    project, pkg = made
    with pytest.raises(SystemExit, match="no scores yet"):
        scorers.import_scores(project, pkg, log=quiet)


def test_form_hash_ignores_settings_that_do_not_change_answers(fresh_project):
    cfg = C.load(fresh_project)
    h = scorers.form_hash(cfg)
    cfg["scoring"]["a_future_display_setting"] = True
    cfg["scoring"]["rules_text"] = "new wording"
    assert scorers.form_hash(cfg) == h
    cfg["scoring"]["calls"] = cfg["scoring"]["calls"] + ["faint"]
    assert scorers.form_hash(cfg) != h


def unblinded_files(out):
    return {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}


def test_unblinding_compares_scorers_and_leaves_primary_results_alone(made, tmp_path):
    project, pkg = made
    key = read_csv(project / "key" / "key.csv")
    write_scores(project, primary_rows(key))
    plain = tmp_path / "plain"
    shutil.copytree(project, plain)
    shutil.rmtree(plain / "scorers")
    out_plain = unblind_files_after(plain)

    genotype = {r["code"]: r["genotype"] for r in key}
    # the second scorer agrees with the primary scorer except on one mutant
    def like_primary(rows):
        first = True
        for r in rows:
            if genotype[r["code"]] == "mutant":
                r["n1_call"] = "missing" if not first else "dim"
                first = False
    score_package(pkg, like_primary)
    scorers.import_scores(project, pkg, log=quiet)
    out = unblind(project, finished=True, log=quiet)
    files = unblinded_files(out)
    for name, data in out_plain.items():
        if name not in ("methods_text.md", "summary.txt", "made_from.json"):     # the last: checksums, also of theirs
            assert files[name] == data, name           # every primary table is unchanged
    assert set(files) - set(out_plain) == {"between_scorers.csv", "scorer_disagreements.csv"}
    calls = {r["measure"]: r for r in read_csv(out / "between_scorers.csv")}["neuron call"]
    assert calls["pairs"] == "8" and calls["same_answer"] == "7"
    (d,) = read_csv(out / "scorer_disagreements.csv")
    assert (d["second_scorer"], d["answer"], d["primary"], d["second"]) == ("Sam K", "Neuron 1 call", "missing", "dim")
    assert "genotype" not in d and "control" not in json.dumps(d) and "mutant" not in json.dumps(d)
    methods = (out / "methods_text.md").read_text(encoding="utf-8")
    assert "A second scorer (Sam K) was given 4 of the included images (50% of each genotype, chosen at random) and scored all of them" in methods
    assert "Results use the first scorer's answers only" in methods
    assert "Agreement between scorers" in (out / "summary.txt").read_text(encoding="utf-8")


def unblind_files_after(project):
    return unblinded_files(unblind(project, finished=True, log=quiet))


def test_nothing_changes_for_projects_without_a_second_scorer(fresh_project):
    write_scores(fresh_project, primary_rows(read_csv(fresh_project / "key" / "key.csv")))
    out = unblind(fresh_project, finished=True, log=quiet)
    assert not (fresh_project / "scorers").exists()
    assert not (out / "between_scorers.csv").exists() and not (out / "scorer_disagreements.csv").exists()
    assert "second scorer" not in (out / "methods_text.md").read_text(encoding="utf-8").lower()
    assert scorers.packages(fresh_project) == []


def test_disagreements_name_every_answer_as_the_form_does():
    # 1.26.27: "neuron 1 call" became the neuron's name, and the form's other questions are compared too
    cfg = {"scoring": {"neurons": ["AWC", "ASE"], "sides": True,
                       "neuron_questions": [{"id": "axon", "label": "Axon", "options": ["normal", "short"]}],
                       "side_questions": [{"id": "dendrite", "label": "Dendrite", "options": ["yes", "no"]}],
                       "animal_questions": [{"id": "posture", "options": ["straight", "curled"]}]}}
    assert scorers.disagreement_fields(cfg) == [
        ("usable", "score_usable"), ("cells seen", "score_cells_seen"),
        ("AWC call", "score_n1_call"), ("AWC side", "score_n1_side"), ("AWC: Axon", "score_n1_axon"),
        ("ASE call", "score_n2_call"), ("ASE side", "score_n2_side"), ("ASE: Axon", "score_n2_axon"),
        ("Dendrite (left)", "score_left_dendrite"), ("Dendrite (right)", "score_right_dendrite"),
        ("posture", "score_a_posture")]


# ---------------------------------------------------------------- two people who number the neurons the other way round

LEFT = {"n1_call": "missing", "n1_dendrite": "no"}
RIGHT = {"n1_call": "normal", "n1_dendrite": "yes"}


def both_sides(first, second, sides=("left", "right")):
    """The answers of one image: `first` about neuron 1 and `second` about neuron 2, with their sides."""
    return {**first, "n1_side": sides[0], **{k.replace("n1", "n2"): v for k, v in second.items()}, "n2_side": sides[1]}


def test_differences_are_listed_by_side_when_two_people_number_the_neurons_the_other_way_round(made):
    """Every call the same, and between_scorers.csv said so: beside it the list named 32 differences, "Neuron 1 call" and more."""
    project, pkg = made
    base = {"usable": "yes", "count_this_image": "yes", "cells_seen": "2"}
    write_scores(project, [{"code": r["code"], **base, **both_sides(LEFT, RIGHT)} for r in read_csv(project / "key" / "key.csv")])
    codes = json.loads((pkg / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"]
    sams = [{"code": c, **base, **both_sides(RIGHT, LEFT, ("right", "left"))} for c in codes]
    write_scores(pkg, sams)
    scorers.import_scores(project, pkg, log=quiet)
    out = unblind(project, finished=True, log=quiet)
    calls = next(r for r in read_csv(out / "between_scorers.csv") if r["measure"] == "neuron call")
    assert (calls["same_answer"], calls["pairs"]) == ("8", "8")
    assert [dict(r) for r in read_csv(out / "scorer_disagreements.csv")] == [{"note": "no disagreements"}]
    # one call and one answer that do differ, on one image: named by the primary scorer's neuron, with the side and Sam's number
    sams[0].update(n2_call="dim", n2_dendrite="can't tell")
    write_scores(pkg, sams)
    scorers.import_scores(project, pkg, log=quiet)
    unblind(project, finished=True, log=quiet)
    assert [(r["code"], r["answer"], r["primary"], r["second"]) for r in read_csv(out / "scorer_disagreements.csv")] == [
        (codes[0], "Neuron 1 call (left; the second scorer's Neuron 2)", "missing", "dim"),
        (codes[0], "Neuron 1: dendrite visible? (left; the second scorer's Neuron 2)", "no", "can't tell")]


def test_differences_go_by_number_when_the_sides_do_not_settle_it(made):
    project, pkg = made
    base = {"usable": "yes", "count_this_image": "yes", "cells_seen": "2"}
    write_scores(project, [{"code": r["code"], **base, **both_sides(LEFT, RIGHT)} for r in read_csv(project / "key" / "key.csv")])
    codes = json.loads((pkg / "config.json").read_text(encoding="utf-8"))["scorer_package"]["order"]
    write_scores(pkg, [{"code": c, **base, **both_sides(RIGHT, LEFT, ("right", "unknown"))} for c in codes[:1]])
    scorers.import_scores(project, pkg, log=quiet)
    out = unblind(project, finished=True, log=quiet)
    assert [r["answer"] for r in read_csv(out / "scorer_disagreements.csv")] == [
        "Neuron 1 call", "Neuron 1 side", "Neuron 1: dendrite visible?", "Neuron 2 call", "Neuron 2 side", "Neuron 2: dendrite visible?"]


# ---------------------------------------------------------------- two packages for one person

def test_two_packages_for_one_person_each_give_their_own_numbers(made, tmp_path):
    """The draft gave each package the numbers of both: "given 4 of the included images... usable 4/4... usable 6/6"."""
    project, first = made
    write_scores(project, primary_rows(read_csv(project / "key" / "key.csv")))
    scorers.export_package(project, "Sam K", tmp_path / "all", fraction=1.0, log=quiet)
    for pkg in (first, tmp_path / "all"):
        score_package(pkg)
        scorers.import_scores(project, pkg, log=quiet)
    out = unblind(project, finished=True, log=quiet)
    draft, summary = [(out / n).read_text(encoding="utf-8") for n in ("methods_text.md", "summary.txt")]
    assert draft.count("usable 4/4") == draft.count("usable 6/6") == 1
    # one sentence for each package, in the order of their names (which hold a random part)
    said = draft[draft.index("A second scorer (Sam K) was given"):].splitlines()[0].split("A second scorer (Sam K")[1:]
    assert [s.startswith(", in another package) was given ") for s in said] == [False, True]
    for s in said:
        n = 4 if "was given 4 of the included images (50% of each genotype" in s else 6
        assert s.count("usable ") == 1 and f"usable {n}/{n}" in s and f"was given {n} of" in s and "neuron call " in s
    ids = scorers.scorer_ids(project)
    assert len(ids) == 2 and all(f"  Sam K ({i}) | usable: " in summary for i in ids)
    # one package needs no such name, as before
    shutil.rmtree(project / "scorers" / ids[1])
    unblind(project, finished=True, log=quiet)
    summary, draft = [(out / n).read_text(encoding="utf-8") for n in ("summary.txt", "methods_text.md")]
    assert "  Sam K | usable: " in summary and "in another package" not in draft


# ---------------------------------------------------------------- images added after a package was made

def test_the_share_a_package_holds_is_of_the_images_there_were_when_it_was_made(made, tmp_path):
    """With 6 images added later the draft still said "given 4 of the included images (50% of each genotype)": they are 4 of 12."""
    from test_add_images import add_new_worms
    project, pkg = made
    said = lambda: [(project / "outputs" / "unblinded" / n).read_text(encoding="utf-8") for n in ("methods_text.md", "summary.txt")]
    write_scores(project, primary_rows(read_csv(project / "key" / "key.csv")))
    score_package(pkg)
    scorers.import_scores(project, pkg, log=quiet)
    unblind(project, finished=True, log=quiet)
    draft, summary = said()
    assert "was given 4 of the included images (50% of each genotype, chosen at random) and scored all of them" in draft
    assert "4 images scored by both (package of 4, 50% of each genotype)" in summary
    add_new_worms(project, tmp_path, n=3)
    prepare(project, add=True, log=quiet)
    write_scores(project, primary_rows(read_csv(project / "key" / "key.csv")))
    unblind(project, finished=True, log=quiet)
    draft, summary = said()
    assert "was given 4 of the 12 included images (50% of each genotype in the set as it was when the package was made, chosen at " \
           "random) and scored all of them" in draft
    assert "4 images scored by both (package of 4, 50% of each genotype when it was made; now 4 of 12 included images)" in summary


def test_images_added_after_a_package_count_by_the_time_too(made, tmp_path):
    """Half of 5 is drawn as 2, as half of 3 was: the time says that the set grew."""
    from test_add_images import add_new_worms
    project, pkg = made
    add_new_worms(project, tmp_path)
    prepare(project, add=True, log=quiet)
    key = [r for r in read_csv(project / "key" / "key.csv")]
    write_scores(project, primary_rows(key))
    score_package(pkg)
    scorers.import_scores(project, pkg, log=quiet)
    rec_file = project / "scorers" / scorers.scorer_ids(project)[0] / scorers.PACKAGE_FILE
    rec = json.loads(rec_file.read_text(encoding="utf-8"))
    rows = [{"code": r["code"], "repeat_of": "", "score_saved": "x"} for r in key]
    for made_at, of in (("2020-01-01 10:00", 10), ("2099-01-01 10:00", 0)):
        rec_file.write_text(json.dumps({**rec, "made": made_at}), encoding="utf-8")
        assert scorers.between_scorers(project, rows, C.load(project), key)[2][0]["of"] == of


# ---------------------------------------------------------------- files the computer leaves in a folder somebody looks at

def test_a_package_opened_in_finder_or_explorer_is_still_used(made):
    """One .DS_Store in one image folder, and "The images of W0003 in the package were changed, so its scores cannot be used."."""
    project, pkg = made
    write_scores(project, primary_rows(read_csv(project / "key" / "key.csv")))
    score_package(pkg)
    codes = sorted(d.name for d in (pkg / "blind").iterdir())
    for code, name in zip(codes, (".DS_Store", "Thumbs.db", "desktop.ini", "._mip.png")):
        (pkg / "blind" / code / name).write_bytes(b"left by the computer")
    (pkg / "blind" / codes[0] / "planes" / ".DS_Store").write_bytes(b"left by the computer")
    (pkg / "blind" / ".DS_Store").write_bytes(b"left by the computer")
    (project / "blind" / codes[1] / ".DS_Store").write_bytes(b"left by the computer")        # and in the project's own folder
    scorers.import_scores(project, pkg, log=quiet)
    assert scorers.packages(project)[0]["imported"]
    out = unblind(project, finished=True, log=quiet)
    assert next(r for r in read_csv(out / "between_scorers.csv") if r["measure"] == "usable")["same_answer"] == "4"
    # nothing of it reaches the project
    assert not [f for f in (project / "scorers").rglob("*") if f.name.lower() in scorers.SYSTEM_FILES or f.name.startswith("._")]


@pytest.mark.parametrize("change, named", [
    (lambda d: (d / "mip.png").write_bytes(b"another picture"), "mip.png"),
    (lambda d: (d / "planes" / "z01.png").unlink(), "planes/z01.png"),
    (lambda d: (d / "notes.txt").write_text("the left one is a mutant"), "notes.txt"),
])
def test_an_image_that_was_changed_is_still_refused_and_the_file_is_named(made, change, named):
    project, pkg = made
    score_package(pkg)
    code = sorted(d.name for d in (pkg / "blind").iterdir())[0]
    change(pkg / "blind" / code)
    (pkg / "blind" / code / ".DS_Store").write_bytes(b"left by the computer")
    with pytest.raises(SystemExit) as e:
        scorers.import_scores(project, pkg, log=quiet)
    assert str(e.value) == f"The images of {code} in the package were changed ({named}), so its scores cannot be used."


def test_a_package_made_where_finder_had_left_a_file(fresh_project, tmp_path):
    """Then the file is in the package's own list of files, made by 1.30.1 or by this version, and gone later."""
    code = read_csv(fresh_project / "key" / "key.csv")[0]["code"]
    left = [fresh_project / "blind" / r["code"] / ".DS_Store" for r in read_csv(fresh_project / "key" / "key.csv")]
    for f in left:
        f.write_bytes(b"left by the computer")
    scorers.export_package(fresh_project, "Sam", tmp_path / "p", fraction=1.0, log=quiet)
    score_package(tmp_path / "p")
    for f in left:
        f.unlink()
    scorers.import_scores(fresh_project, tmp_path / "p", log=quiet)
    assert scorers.packages(fresh_project)[0]["imported"]
    (fresh_project / "blind" / code / "mip.png").write_bytes(b"another picture")
    with pytest.raises(SystemExit, match=rf"The project's own images of {code} changed since the package was made \(mip\.png\)\."):
        scorers.import_scores(fresh_project, tmp_path / "p", log=quiet)
