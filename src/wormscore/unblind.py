"""Unblind, only after scoring is finished.

Joins scores, measurements and the key into outputs/unblinded/merged.csv (every row
carries the original path, local copy, location in file and checksum of its image)
and writes a summary, results tables and Fisher's exact tests (see stats.py). It never
classifies a cell; every call in these tables is the scorer's.
"""
import datetime as dt
import json
import os
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from . import config as C
from . import analysis, methods, ranks, scoreform, stats
from .files import (OUTLINED_LATE, REVEALED_LOG, append_log, first_revealed, local_time, patiently, plural, read_csv,  # noqa: F401
                    recorded, refuse_if_open, saved_after, score_history, never_saved, unsaved_changes, write_csv)       # (recorded re-exported)
from .pipeline import INTERACTION_LOG, PLAN_LOG
from .shares import share


# The results files unblinding writes besides merged.csv, summary.txt and methods_text.md (other steps, such as
# the autofluorescence check, write their own files here too and are left alone).
UNBLIND_FILES = ("per_neuron.csv", "penetrance.csv", "fisher_tests.csv", "summary_by_genotype.csv",
                 "question_answers.csv", "question_outcomes.csv", "question_outcome_tests.csv", "rank_outcomes.csv",
                 "rank_outcome_tests.csv", "interaction_test.csv", "reliability.csv", "between_scorers.csv",
                 "scorer_disagreements.csv", "dim_check.csv")
MAKING = ".unblinding"       # in outputs: where an unblinding's files are made, until all of them are there


def stack_shapes(rows):
    """Count of each (planes x z-step) per settings group. A sum over planes depends on both."""
    shapes = defaultdict(Counter)
    for r in rows:
        shapes[r["settings_group"]][f"{r['n_z']} x {r['z_step_um']}"] += 1
    return shapes


def excluded_after_scoring(project, cfg, rows, rules=False):
    """{code: reason} for coded images matching an exclusion rule: rules added after the image was coded
    (Build keeps such images coded). 1.21.2 applied them only in projects whose image folders were changed
    in the app after scoring began; a rule written into config.json by hand was counted with a warning.
    From 1.26.27 every project leaves them out and lists them, however the rule was added."""
    srcs = {s.get("name"): s for s in cfg["sources"]}
    # the path inside its folder as Build matches rules (inventory.csv), so the build's warning and this agree
    # even when a folder's path in config.json no longer starts the image's path (found by review)
    inv = Path(project) / "outputs" / "inventory.csv"
    rels = {(x.get("local_path"), x.get("location_in_file")): x.get("relative_path")
            for x in read_csv(inv)} if inv.is_file() else {}
    out = {}
    for r in rows:
        s = srcs.get(r.get("source"))
        if not s or not s.get("exclude"):
            continue
        rel = rels.get((r.get("local_path"), r.get("location_in_file")))
        if not rel:
            try:
                rel = str(Path(r.get("local_path", "")).relative_to(Path(s["path"]))).replace("\\", "/")
            except ValueError:
                continue
        rule = C.exclude_rule_for(cfg, r["source"], rel)
        if rule:
            out[r["code"]] = (r["source"], rule) if rules else rule.get("reason", "")
    return out


def _exclude_records(project):
    """[(section time, section title, {folder: [match]})] of every exclusion-rule record in log.md."""
    log_path = Path(project) / "log.md"
    out, ts, title = [], "", ""
    for line in (log_path.read_text(encoding="utf-8").splitlines() if log_path.is_file() else []):
        if line.startswith("## "):
            ts, title = line[3:19], line[20:].strip()
        elif line.startswith("- " + C.EXCLUDE_LOG):
            try:
                out.append((ts, title, json.loads(line[2 + len(C.EXCLUDE_LOG):])))
            except ValueError:
                pass
    return out


def rule_added(project, history, source, match, earlier):
    """When an exclusion rule matching coded images was added, from log.md's records (review of 1.26.31):
    (relative to the first score, relative to the first unblinding), each "before", "after" or "?" (not
    recorded). Unblinding records the rules each time, the scoring page at the first score, the app at each
    folder change; a rule written by hand shows in the next record."""
    recs = _exclude_records(project)
    has = lambda rec: match in rec[2].get(source, [])
    first = min((local_time(r["saved"]) for r in history if r.get("saved")), default="")[:16]

    def at(when, title):
        upto = [r for r in recs if r[0] <= when]
        # log times are to the minute: within it the log's own order decides, and what stands after that moment's
        # section came after it (a rule added in the minute after Unblind read as added before)
        there = next((i for i, r in enumerate(upto) if r[0] == when and r[1].startswith(title)), None)
        upto = upto if there is None else upto[:there + 1]
        if upto and has(upto[-1]):
            return "before"
        if upto and upto[-1][1].startswith(title):     # recorded at that moment, without the rule
            return "after"
        return "?"
    scoring = at(first, "first score") if first else "before"
    unblinding = at(earlier, "unblinded") if earlier else "before"
    if unblinding == "after":
        scoring = "after"
    elif scoring == "before":
        unblinding = "before"
    return scoring, unblinding


LATE_WHEN = {("before", "before"): "before scoring began", ("after", "before"): "after scoring began",
             ("after", "after"): "after the first unblinding"}


def late_mark(timings):
    """The test files' late_exclusion value: images left out by rules added after scoring began, or at a time
    not recorded ("" when every such rule was added before scoring)."""
    late = [t for t in timings if t != ("before", "before")]
    if not late:
        return ""
    worst = ("after", "after") if ("after", "after") in late else ("after", "before") if ("after", "before") in late \
        else late[0]
    n = len(late)
    return (f"{n} image{'s' if n != 1 else ''} left out by {'an exclusion rule' if n == 1 else 'exclusion rules'} added "
            + LATE_WHEN.get(worst, "at a time not recorded"))


def first_unblinded(project):
    """When log.md first records an unblinding ("YYYY-MM-DD HH:MM"), or "" if this is the first."""
    import re
    log_path = Path(project) / "log.md"
    if not log_path.is_file():
        return ""
    found = re.findall(r"^## (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) unblinded$", log_path.read_text(encoding="utf-8"), re.M)
    return min(found) if found else ""


def added_batches(rows, history):
    """[(day, images, whether scoring had begun)] for the images added to a blind set that was built already."""
    first = min((local_time(r["saved"]) for r in history if r.get("saved")), default="")
    clock = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:8]} {d[9:11]}:{d[11:13]}:{d[13:15]}"
    n = Counter((clock(d)[:10], bool(first) and len(d) >= 15 and clock(d) > first) for d in (r.get("added_on") for r in rows) if d)
    return [(day, k, late) for (day, late), k in sorted(n.items())]


def names_only(rows):
    """{old name: name now} of the genotypes of which only the name changed after scoring began, also those the analysis plan does not
    name (it does not when every pair is compared). rows: every coded image, with genotype_changed_after_scoring."""
    from .editconfig import only_renamed
    now = {r["code"]: r["genotype"] for r in rows}
    before = {r["code"]: r["genotype_changed_after_scoring"].split(" -> ")[0] if r.get("genotype_changed_after_scoring") else r["genotype"] for r in rows}
    return {a: b for a, b in only_renamed(before, now).items() if a != b and a != "UNKNOWN"}


def counts_said(counts):
    """"normal 3, missing 1"; "0: 1, 1: 1" where an answer is itself a number, or ends in one."""
    sep = ": " if any(re.search(r"^\d|\d$", str(k)) for k in counts) else " "
    return ", ".join(f"{k}{sep}{n}" for k, n in counts.items())


def genotype_changes(project, earlier):
    """Genotype changes made in the app after scoring began (key/changes_after_scoring.csv, written by
    editconfig.folder_changes): ({code: "before -> after (date)"}, [(date, reason, after_first_unblinding,
    codes)] per change). Found by review: unblinding never read the file, so results used the new genotypes
    with no trace. Rows written before the review have no reason or unblinding column: the reason is read from
    the log.md section of that change, and "after the first unblinding" from the dates."""
    path = Path(project) / "key" / "changes_after_scoring.csv"
    if not path.is_file():
        return {}, []
    sections, reason_now, ts = [], None, ""
    log_path = Path(project) / "log.md"
    from .editconfig import FOLDERS_TITLE
    for line in (log_path.read_text(encoding="utf-8").splitlines() if log_path.is_file() else []):
        if line.startswith("## "):
            ts, reason_now = line[3:19], line.rstrip().endswith(FOLDERS_TITLE)
        elif reason_now and line.startswith("- Reason given: "):
            sections.append((ts, line[len("- Reason given: "):]))
    first, events = {}, {}
    for r in read_csv(path):
        if r.get("field") != "genotype" or not r.get("code"):
            continue
        s = r.get("changed") or ""
        when = f"{s[:4]}-{s[4:6]}-{s[6:8]} {s[9:11]}:{s[11:13]}" if len(s) >= 13 else ""
        why = r.get("reason")
        if why is None:          # written before the review: the first log section at or after the change
            why = next((w for t, w in sections if t >= when), "")
        after = r.get("after_first_unblinding")
        after = after == "yes" if after in ("yes", "no") else bool(earlier and when > earlier)
        before = first.get(r["code"], (r.get("before", ""),))[0]
        first[r["code"]] = (before, r.get("after", ""), when[:10])
        events.setdefault((when[:10], why, after), []).append(r["code"])
    marks = {c: f"{b} -> {a} ({d})" for c, (b, a, d) in first.items() if a != b}       # not when its first genotype came back
    events = {k: [c for c in dict.fromkeys(codes) if c in marks] for k, codes in events.items()}
    return marks, [(d, why, after, codes) for (d, why, after), codes in events.items() if codes]


def rules_differ(cfg, rows):
    """(coded images whose genotype in the key is not the one the genotype rules in config.json give now,
    coded images an exclusion rule in config.json now matches). Both are 0 in a project whose rules were
    not changed after Scan data, or were changed in the app after scoring began (the key then follows)."""
    srcs = {s.get("name"): s for s in cfg["sources"]}
    genotype = excluded = 0
    for r in rows:
        s = srcs.get(r.get("source"))
        if not s or not isinstance(s.get("path"), str):
            continue
        try:
            rel = str(Path(r.get("local_path", "")).relative_to(Path(s["path"]))).replace("\\", "/")
        except ValueError:
            continue
        if C.exclude_rule_for(cfg, r["source"], rel):
            excluded += 1
        elif C.genotype_for(s, rel) != r.get("genotype"):
            genotype += 1
    return genotype, excluded


def plan_status(project, cfg, history):
    """'yes' if the analysis plan matches the one recorded before scoring began, 'changed' if it
    differs (then no test runs), 'NO (...)' if it was never recorded, '' if no plan is set.
    A plan recorded before scoring and deleted since is 'changed' too (found by review: deleting the keys
    from config.json, or clearing them in the app, ran two-sided tests on every pair unmarked)."""
    plan = C.analysis_plan(cfg)
    first = min((local_time(r["saved"]) for r in history if r.get("saved")), default="")
    rec = analysis.recorded_plan(project, first, PLAN_LOG)
    if not plan:
        # "{}": a plan cleared before scoring (interaction_log_lines records that once a plan was recorded)
        return "changed" if rec not in (None, "{}") else ""
    if rec is not None:
        return "yes" if rec == json.dumps(plan, sort_keys=True) else "changed"
    old = analysis.recorded_plan(project, first, INTERACTION_LOG)        # projects prepared with wormscore 0.3 to 0.4
    ia = {k: v for k, v in C.interaction(cfg).items() if not (k == "expected_direction" and not v)}
    if old is not None and old != json.dumps(ia, sort_keys=True):
        return "changed"
    return "NO (not in log.md before scoring)"


def verdict(t, ia):
    """Whether the result supports the direction stated in advance (interaction.expected_direction)."""
    if not ia.get("expected_direction"):
        return ""
    if t["p_bonferroni"] >= 0.05:
        return "not supported (not significant)"
    return "supported" if t["observed_vs_expected"] == ia["expected_direction"] else \
        "not supported: significant in the other direction"


def of_animals(p):
    """'3/4 (75%, 95% CI 30 to 95)' from a row of a penetrance table; '0/0' for a group with no animals."""
    k, n, left = p["animals_any_affected"], p["animals"], p.get(ranks.LEFT_BEHIND)
    if left:
        return (f"no percentage: {plural(left, 'animal')} with an answer the criteria no longer have ({p[ranks.WHICH_LEFT]}); "
                f"{k} of the other {n} affected")
    return f"{k}/{n}" + (f" ({share(k, n)})" if n else "")


def fmt_p(t):
    key = next(k for k in t if k.startswith("p_") and k != "p_bonferroni")
    return f"p ({key[2:].replace('_', ' ')}) = {t[key]}, corrected p = {t['p_bonferroni']}"


def images_said(codes, key):
    """'12 images and 4 hidden repeats': a hidden repeat is an image shown twice, not one more image."""
    again = sum(1 for c in codes if key[c].get("repeat_of"))
    return " and ".join(([plural(len(codes) - again, "image")] if again < len(codes) or not again else [])
                        + ([plural(again, "hidden repeat")] if again else []))


UNSURE = " (log.md does not tell which)"


def left_behind(counted, cfg):
    """({(question or "call", answer): times}, images) of the counted images whose saved answers the criteria now in
    config.json do not have (ranks.unlisted_answers)."""
    found = {r["code"]: got for r in counted if (got := ranks.unlisted_answers(r, cfg))}
    return Counter(x for got in found.values() for x in got), sorted(found)


def left_text(behind, cfg):
    """'call "missing" (4 times), "axon normal?" "no" (2 times)'."""
    label = {qid: '"' + (q.get("label") or qid) + '"' for qid, (q, _) in ranks.questions(cfg).items()} | {"call": "the call"}
    return ", ".join(f"{label[what]} \"{answer}\" ({plural(n, 'time')})" for (what, answer), n in behind.most_common())


def left_pairs(pairs, cfg):
    """(the pairs of an agreement with a saved answer the criteria no longer have, all of them, which answers, the images). The figures
    that need such an answer leave the pair out; only the images in the results were looked at, and a hidden repeat is none of them."""
    behind, codes = left_behind([r for pair in pairs for r in pair], cfg)
    return sum(a["code"] in codes or b["code"] in codes for a, b in pairs), len(pairs), left_text(behind, cfg), codes


def left_pairs_line(n, of, what, codes):
    return [f"  WARNING: {n} of the {of} pairs ({', '.join(codes)}) {'have' if n != 1 else 'has'} an answer that the scoring criteria no longer "
            f"have: {what}. {'They are' if n != 1 else 'It is'} left out of the figures that need that answer. Change the criteria back, or "
            f"score the image{'s' if n != 1 else ''} again, then unblind again."] if n else []


def not_in_results(originals):
    """The coded images the results leave out: scored as not usable, set not to count, or not scored."""
    done = [r for r in originals if r.get("score_saved")]
    return {"unusable": [r for r in done if r.get("score_usable") != "yes"],
            "not_counted": [r for r in done if r.get("score_usable") == "yes" and r.get("score_count_this_image") != "yes"],
            "unscored": [r for r in originals if not r.get("score_saved")]}


def reasons_text(rows):
    """'damaged animal 3, out of focus or moving 1' for images scored as not usable."""
    why = Counter(r.get("score_unusable_reason") or "no reason given" for r in rows)
    return ", ".join(f"{w} {n}" for w, n in why.most_common())


def unblind(project, finished=False, anyway=False, log=print):
    """1.30.1: the results are made in a folder of their own, the unblinding is written in log.md, and only then are
    they put in place, together. An unblinding that stopped half way left merged.csv, with every code's genotype,
    in a project whose log still called it blind, and new files beside old ones."""
    work = Path(project) / "outputs" / MAKING
    shutil.rmtree(work, ignore_errors=True)
    try:
        return _unblind(Path(project), work, finished, anyway, log)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _unblind(project, out, finished, anyway, log):
    if not finished:
        raise SystemExit("Unblinding reveals genotypes. Confirm you have finished scoring "
                         "(--i-have-finished-scoring, or the checkbox in the launcher).")
    from . import scorers
    scorers.refuse_in_package(project, "Unblinding")
    cfg = C.load(project)
    C.check(cfg)
    sc = cfg["scoring"]
    opt = lambda p: read_csv(p) if p.exists() else []
    from . import freshness                          # what the home page compares, to say when results are old
    from . import older_neurons
    from .files import read_scores
    from .neurons import ANSWER, WHOSE
    made = freshness.made_from(project, cfg)         # before the scores are read: one saved meanwhile is not in them
    f = project / "scoring" / "scores.csv"
    scores = {r["code"]: r for r in (read_scores(f) if f.exists() else [])}
    from .server import scores_of                    # an image that has its first list again is as it was saved (older_neurons.py)
    for c, s in scores_of(project).items():
        if c in scores and (s.get(older_neurons.AS_SAVED) or s.get(WHOSE)):
            scores[c].update({k: s.get(k, "") for k in scores[c] if ANSWER.fullmatch(k)})
    need = cfg["unblinding"]["min_scored_worms"]
    key = {r["code"]: r for r in read_csv(project / "key" / "key.csv")}
    # 1.26.4: with every coded image scored there is nothing left to score, so a project with fewer images
    # than the planned minimum no longer needs the override (and is not logged as having used it).
    all_scored = bool(key) and all(c in scores for c in key)
    if len(scores) < need and not anyway and not all_scored:
        raise SystemExit(f"Only {len(scores)} images scored; {C.minimum_said(project, need, len(key))} before "
                         "comparing calls to numbers. Use --anyway to override (recorded in the log).")
    # 1.26.4: scores saved or changed after the genotypes were first revealed were not blind
    earlier, revealed = first_unblinded(project), first_revealed(project)
    after_unblinding = sorted(c for c, s in scores.items() if c in key and saved_after(s.get("saved"), revealed))
    f = project / "scoring" / OUTLINED_LATE              # outlines drawn, changed or removed since then
    outlined_late = sorted(c for c in (json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}) if c in key)
    from .rescan import made_on_another_image, made_on_another_reporter, replaced_images
    other_image = {c: made for c, made in sorted(made_on_another_image(project).items()) if c in key}
    # scores given, and outlines measured, on the reporter before the last rebuild
    scored_on, other_channel = ({c: v for c, v in on.items() if c in key} for on in made_on_another_reporter(project))
    rois = defaultdict(dict)
    for r in opt(project / "scoring" / "roi_measurements.csv"):
        rois[r["code"]][r["region"]] = r
    # calls and outlines from before an earlier version changed the neurons (older_neurons.py)
    *noted, left = older_neurons.noted(project, cfg)
    calls_then, drawn_then = ({c: got for c, got in xs.items() if c in key} for xs in noted)
    images = lambda codes: images_said(codes, key)
    # outlines of a neuron the criteria do not have: taken out, or renamed by a version that left its outlines behind
    no_neuron = {c: sorted(x for x in got if x != "background" and x not in sc["neurons"]) for c, got in sorted(rois.items()) if c in key}
    no_neuron = {c: names for c, names in no_neuron.items() if names}
    no_names = " and ".join(sorted({f'"{n}"' for names in no_neuron.values() for n in names}))
    renamed = " If it only got another name, outline the cell again under that name" if any(left & {*names} for names in no_neuron.values()) else ""
    auto = defaultdict(dict)
    for r in opt(project / "outputs" / "auto_measurements.csv"):
        auto[r["code"]][r.get("candidate", "")] = r

    roi_cols = ("source", "area_um2", "peak_filtered", "mean_mip_minus_bg", "mean_best_minus_bg",
                "integrated_best_minus_bg", "stack_sum_minus_bg", "best_z_at_stack_edge", "saturated_px_mip")         + (("background_sd_best_plane",) if C.dim_cutoff(cfg) else ())
    rows = []
    for code, k in sorted(key.items()):
        s = scores.get(code, {})
        row = {**k, **{f"score_{x}": v for x, v in s.items() if x != "code"}}
        if str(row.get("original_path") or "").startswith(C.ORIGINAL_HINT):     # a key from 1.28.1 or before
            row["original_path"] = row.get("local_path", "")
        for i, name in enumerate(sc["neurons"], start=1):
            for f in roi_cols:
                row[f"n{i}_roi_{f}"] = rois[code].get(name, {}).get(f, "")
        for f in ("prominence", "peak_filtered", "mean_mip_minus_bg", "area_um2"):
            row[f"auto1_{f}"] = auto[code].get("1", {}).get(f, "")
        rows.append(row)
    final = project / "outputs" / "unblinded"
    late_rules = excluded_after_scoring(project, cfg, [r for r in rows if not r.get("repeat_of")], rules=True)  # 1.21.2
    late_excl = {c: rule.get("reason", "") for c, (_, rule) in late_rules.items()}
    history = score_history(project)
    late_when = {c: rule_added(project, history, src, rule["match"], earlier) for c, (src, rule) in late_rules.items()}
    late_note = late_mark(list(late_when.values()))
    if late_excl:          # the column only when there are any, so other projects' merged.csv stays as before
        for r in rows:
            r["left_out_after_scoring"] = late_excl.get(r["code"]) or late_excl.get(r.get("repeat_of"), "")
    if after_unblinding:   # 1.26.4; the column only when there are any
        for r in rows:
            r["score_saved_after_unblinding"] = "yes" if r["code"] in after_unblinding else ""
    if outlined_late:      # the column only when there are any
        for r in rows:
            r["outlined_after_unblinding"] = "yes" if r["code"] in outlined_late else ""
    geno_marks, geno_events = genotype_changes(project, earlier)
    originals_now = {r["code"] for r in rows if not r.get("repeat_of")}
    geno_events = [(d, why, after, [c for c in codes if c in originals_now]) for d, why, after, codes in geno_events]
    geno_events = [e for e in geno_events if e[3]]
    if geno_marks and any(c in key for c in geno_marks):   # the column only when there are any
        for r in rows:
            r["genotype_changed_after_scoring"] = geno_marks.get(r["code"], "")
    # files that hold another image than the one coded, at the last scan
    replaced = [r for r in replaced_images(project) if r["code"] in originals_now]
    if other_channel:
        for r in rows:
            r["outlines_measured_on"] = other_channel.get(r["code"], "")
    if scored_on:
        for r in rows:
            r["calls_given_on"] = scored_on.get(r["code"], "")
    if no_neuron:
        for r in rows:
            r["outlines_of_no_neuron"] = "; ".join(no_neuron.get(r["code"], ()))
    if other_image:
        for r in rows:
            r["made_on_another_image"] = "; ".join(other_image.get(r["code"], ()))
    if calls_then or drawn_then:
        for r in rows:
            names = ", ".join(drawn_then.get(r["code"], ()))
            r["neurons_changed_since"] = "; ".join(x for x in (calls_then.get(r["code"]), names and f"Outlines of {names} may be another neuron's") if x)
    if replaced:           # the column only when there are any
        moved = {r["code"] for r in replaced}
        for r in rows:
            r["file_holds_another_image_now"] = "yes" if r["code"] in moved or r.get("repeat_of") in moved else ""
    refuse_if_open([final / n for n in ("merged.csv", "summary.txt", "methods_text.md", *UNBLIND_FILES)]
                   + [project / "log.md"], "unblind again")
    write_csv(out / "merged.csv", rows)

    # Hidden repeats are only for the consistency check; they never count as animals.
    originals = [r for r in rows if not r.get("repeat_of")]
    counted = [r for r in originals if r.get("score_count_this_image") == "yes" and r.get("score_usable") == "yes"]
    counted = [r for r in counted if r["code"] not in late_excl]
    lines = [f"Scored {len(scores)} of {len(rows)} images."]
    left_out = not_in_results([r for r in originals if r["code"] not in late_excl])
    unusable = left_out["unusable"]
    if unusable:
        per = Counter(r["genotype"] for r in unusable)
        lines.append(f"Not usable, so left out of every table below: {plural(len(unusable), 'image')} "
                     f"({reasons_text(unusable)}). By genotype: {', '.join(f'{g} {n}' for g, n in sorted(per.items()))}.")
    unknown = sum(1 for r in counted if r["genotype"] == "UNKNOWN")
    if unknown:
        lines.append(f"WARNING: {plural(unknown, 'image')} matched no genotype rule and {'are' if unknown != 1 else 'is'} "
                     "counted below as the genotype UNKNOWN. Write the rules in Project settings, then unblind again.")
    planned_names = analysis.renamed_since(project, cfg, history)
    new_names = {**names_only(rows), **planned_names}
    same_plan = "changed" not in (plan_status(project, cfg, history), analysis.ref_status(project, cfg, history))
    if new_names:
        lines.append("NOTE: " + ", ".join(f"the genotype {a} was renamed {b}" for a, b in sorted(new_names.items())) + " after scoring "
                     "began. Only the name changed" + (", so the analysis plan recorded before scoring is used with the new name." if same_plan and planned_names
                                                                    else "."))
    if after_unblinding:
        n = len(after_unblinding)
        lines.append(f"WARNING: {images_said(after_unblinding, key)} {'were' if n != 1 else 'was'} scored, or had {'their' if n != 1 else 'its'} "
                     f"score changed, after this project was first unblinded ({earlier}): {', '.join(after_unblinding)}. "
                     "Those scores were not blind. They are counted below and marked in merged.csv "
                     "(score_saved_after_unblinding); report them as not blind.")
    unsaved = [c for c in unsaved_changes(project) if c in key]
    if unsaved:
        n = len(unsaved)
        lines.append(f"WARNING: {images_said(unsaved, key)} {'have' if n != 1 else 'has'} answers that were changed after "
                     f"{'their' if n != 1 else 'its'} last Save and never saved: {', '.join(unsaved)}. These results use the "
                     f"saved answers. To use the changed ones, open {'each image' if n != 1 else 'the image'} in the scoring "
                     "window and click Save score, then unblind again (they then count as changed after the first unblinding).")
    begun = [c for c in never_saved(project) if c in key]
    if begun:
        n = len(begun)
        lines.append(f"WARNING: {images_said(begun, key)} {'were' if n != 1 else 'was'} answered and never saved: {', '.join(begun)}. "
                     f"{'They are' if n != 1 else 'It is'} not in these results. To use the answers, open {'each image' if n != 1 else 'the image'} "
                     "in the scoring window and click Save score, then unblind again (they then count as given after the first unblinding).")
    if outlined_late:
        lines.append(f"WARNING: {images_said(outlined_late, key)} had cells outlined, or outlines changed or removed, after this project was "
                     f"first unblinded ({earlier}): {', '.join(outlined_late)}. Which cell was outlined, and where its edge was "
                     "put, was not blind. The brightness of those regions is in the tables and marked in merged.csv and "
                     "per_neuron.csv (outlined_after_unblinding); report it as not blind.")
    _, built_with, _ = methods.built_markers(project, cfg)
    if built_with:
        lines.append(f"WARNING: the images were built and shown with {methods.markers_said(built_with, methods._markers_of(cfg))}, not with the "
                     f"markers now in Project settings ({methods.markers_said(methods._markers_of(cfg), built_with)}): the blind set was not built again after they "
                     "were changed. The Methods draft describes what was shown. To use the new markers, run Scan data, rebuild "
                     "keeping the codes, and unblind again.")
    if other_image:
        n = len(other_image)
        lines.append(f"WARNING: {images_said(other_image, key)} {'were' if n != 1 else 'was'} scored or outlined while {'their codes' if n != 1 else 'its code'} "
                     f"showed another image than now: {', '.join(other_image)}. An earlier build was made from image files that had swapped "
                     f"names, or were others. Score and outline {'these images' if n != 1 else 'this image'} again, then unblind again.")
    for channel in sorted(set(scored_on.values())):
        mine = sorted(c for c, v in scored_on.items() if v == channel)
        lines.append(f"WARNING: {images_said(mine, key)} {'were' if len(mine) != 1 else 'was'} scored while {channel} was shown, the reporter before "
                     f"the blind set was built again{UNSURE if ' or ' in channel else ''}: {', '.join(mine)}. They are counted below with the ones scored on {cfg['marker']['label']} "
                     "(merged.csv, calls_given_on). Report them apart. Scores given from now on are not blind.")
    for channel in sorted(set(other_channel.values())):
        mine = sorted(c for c, v in other_channel.items() if v == channel)
        lines.append(f"WARNING: the outlines of {images_said(mine, key)} were measured on {channel}, the reporter before the "
                     f"blind set was built again{UNSURE if ' or ' in channel else ''}: {', '.join(mine)}. Their brightness in these tables is {channel}'s, not "
                     f"{cfg['marker']['label']}'s (merged.csv, outlines_measured_on). Open each image, save its outlines again, "
                     "and unblind again.")
    if no_neuron:
        n = len(no_neuron)
        lines.append(f"WARNING: {images_said(no_neuron, key)} {'have' if n != 1 else 'has'} outlines named {no_names}, and the scoring criteria "
                     f"have no such neuron: {', '.join(no_neuron)}. Their brightness is not in these results. That is as it should be "
                     "for a neuron that was taken out, or a cell that was outlined again under its new name."
                     + (f"{renamed}, then unblind again." if renamed else ""))
    lines += ["WARNING: " + x for x in older_neurons.sentences(calls_then, drawn_then, images, lambda codes: ": " + ", ".join(codes), ", then unblind again")]
    if replaced:
        n = len(replaced)
        lines.append(f"WARNING: the file{'s' if n != 1 else ''} of {plural(n, 'coded image')} hold{'' if n != 1 else 's'} another "
                     f"image now than when {'they were' if n != 1 else 'it was'} coded, or {'have' if n != 1 else 'has'} another "
                     "name (found by the last Scan data): " + "; ".join(
                         f"{r['code']} was made from {Path(r['local_path']).name}"
                         + (f", and that image is now {r['coded_image_is_now']}" if r["coded_image_is_now"] else "") for r in replaced)
                     + ". The genotypes in these results do not follow the names the files have now. If the old names were wrong, put the files "
                     "back as they were, with their old names, Scan data again, change the genotype rules (Project settings, with a "
                     "reason) and unblind again.")
    from . import autofluor                          # its files stay here from one Unblind to the next
    gut = autofluor.summary(project)
    gut_old = autofluor.older(project, gut, {r["code"]: r["genotype"] for r in counted}) if gut else []
    if gut_old:
        lines.append(f"WARNING: the gut autofluorescence check ({gut.get('checked') or 'no date'}) was made before outlines, genotypes or the "
                     f"images in the results changed ({', '.join(gut_old)}). Its table, {autofluor.RESULTS}, does not belong to these "
                     "results, and the Methods draft leaves its numbers out. Run it again: Check again, on the home page.")
    behind, behind_codes = left_behind(counted, cfg)
    if behind:
        n = len(behind_codes)
        lines.append(f"WARNING: {plural(n, 'counted image')} {'have' if n != 1 else 'has'} saved answers that the scoring "
                     f"criteria no longer have: {left_text(behind, cfg)}. They were renamed or removed after "
                     f"{'these images were' if n != 1 else 'this image was'} scored ({', '.join(behind_codes)}), so they can "
                     "be read neither as affected nor as not affected: genotypes with such an image get no percentage, and "
                     "no test is run on them. Change the criteria back, or score the images again, then unblind again.")
    rules_g, _ = rules_differ(cfg, [r for r in rows if not r.get("repeat_of") and r["code"] not in late_excl])
    if rules_g:
        lines.append(f"WARNING: {rules_g} coded image{'s have' if rules_g != 1 else ' has'} another genotype under the "
                     "genotype rules now in config.json than in the key: the rules were changed after Scan data. "
                     "These results use the key. To use the new rules, run Scan data, rebuild keeping the codes, "
                     "and unblind again.")
    named_only = {r["code"] for r in rows if (r.get("genotype_changed_after_scoring") or "").split(" -> ")[0] in new_names}
    if geno_events:
        plain = all(named_only.issuperset(codes) for _, _, _, codes in geno_events)
        lines.append(f"{'NOTE' if plain else 'WARNING'}: the genotype rules were changed in the app after scoring began: " + "; ".join(
            (f"the genotype of {plural(len(codes), 'coded image')} got another name" if named_only.issuperset(codes) else
             f"{len(codes)} coded image{'s' if len(codes) != 1 else ''} got another genotype") + f" on {d} (reason: "
            f"{why or 'none given'}), {'after' if after else 'before'} the first unblinding"
            for d, why, after, codes in geno_events)
            + f". These results use the new {'names' if plain else 'genotypes'} (merged.csv, genotype_changed_after_scoring; each change is "
            "listed in key/changes_after_scoring.csv).")
    if late_excl:
        lines.append(f"WARNING: {len(late_excl)} coded image(s) left out by exclusion rules added after they were "
                     "coded: " + "; ".join(f"{c} ({why}) (added {LATE_WHEN.get(late_when[c], 'at a time not recorded')})"
                                           for c, why in sorted(late_excl.items())) + "."
                     + (" Rules added after scoring began were not set in advance; the tests are marked (late_exclusion)."
                        if late_note else ""))
    unscored = [r["code"] for r in rows if not r.get("score_saved")]
    if unscored:
        lines.append(f"Unscored: {', '.join(unscored)}")
    per_field = Counter((r["local_path"], r["same_field_group"]) for r in counted)
    doubles = sum(1 for n in per_field.values() if n > 1)
    double_images = sum(n for n in per_field.values() if n > 1)
    if doubles:
        lines.append(f"WARNING: {doubles} animals have more than one image counted (same stage position).")

    summary = []
    groups = defaultdict(list)
    for r in counted:
        groups[(r["system"], r["genotype"])].append(r)
    lines.append("")
    lines.append(f"Calls by microscope and genotype (usable, counted images; defect = any neuron "
                 f"{' or '.join(sc['defect_calls'])}):")
    for (system, geno), rs in sorted(groups.items()):
        calls = [r.get(f"score_n{i}_call", "") for r in rs for i in range(1, len(sc["neurons"]) + 1)]
        defect = sum(1 for r in rs if any(r.get(f"score_n{i}_call") in sc["defect_calls"]
                                          for i in range(1, len(sc["neurons"]) + 1)))
        # review of 1.26.31: animals with a neuron uncalled are counted here but left out of penetrance; say so
        uncalled = sum(1 for r in rs if not all(r.get(f"score_n{i}_call") for i in range(1, len(sc["neurons"]) + 1)))
        unlisted = sum(1 for r in rs if ranks.unlisted_answers(r, cfg, []))
        lines.append(f"  {system} | {geno}: {len(rs)} animals, {defect} with a defect"
                     + (f", {uncalled} with a neuron uncalled (left out of penetrance)" if uncalled else "")
                     + (f", {unlisted} with a call the criteria no longer have" if unlisted else "")
                     + f"; neuron calls: {counts_said(Counter(calls))}")
        summary.append({"system": system, "genotype": geno, "animals": len(rs), "animals_with_defect": defect,
                        "animals_with_a_neuron_uncalled": uncalled,
                        **{f"neuron_calls_{c}": n for c, n in Counter(calls).items()}})

    if summary and C.only_numbered(cfg):
        lines.append(f"  {methods._and(sc['neurons'])} are numbered in the order the scorer chose: the scoring criteria do "
                     "not say which cell is which, so do not read the percentages per neuron (penetrance.csv) as one cell's.")
    if not any(s["animals_with_a_neuron_uncalled"] for s in summary):     # the column only when there are any
        for s in summary:
            del s["animals_with_a_neuron_uncalled"]
    lines.append("")
    # every neuron under its own name: only the first one's stood here, as "Neuron 1", whatever the criteria call it
    for i, name in enumerate(sc["neurons"], 1):
        tab = defaultdict(list)
        for r in counted:
            v = r.get(f"n{i}_roi_mean_best_minus_bg")
            if v not in ("", None):
                tab[(r["settings_group"], r.get(f"score_n{i}_call", ""))].append(float(v))
        if i > 1 and not tab:
            continue
        lines.append(f"{name} drawn-region mean above background (sharpest plane), by settings group and call;")
        lines.append("compare only within a settings group (same microscope and settings). median [min-max] (n)")
        for (grp, call), vals in sorted(tab.items()):
            lines.append(f"  group {grp} {call:10s} {median(vals):10.1f} [{min(vals):.1f}-{max(vals):.1f}] (n={len(vals)})")
    # 1.27.0: one line for every group that mixes stack shapes, and only when a sum over planes is reported (an outlined
    # region's stack_sum_minus_bg, per_neuron.csv); it was one long line per group, also when no region was outlined
    from .confounds import stack_shape_line
    lines += stack_shape_line(stack_shapes(counted), counted, len(sc["neurons"]))
    # 1.27.0: spots and regions at the detector maximum were counted but never reported; clipped spots make brightness
    # differences look smaller than they are (saturation.py)
    from . import saturation
    sat = saturation.by_group(project, counted, len(sc["neurons"]))
    lines += saturation.summary_lines(sat)
    # 1.27.0: genotypes of a settings group imaged on different days, and brightest spots at the stack's edge (confounds.py)
    from . import confounds
    from .report import scan_record
    inv_version = next((r.get("scanned_with") for r in opt(project / "outputs" / "inventory.csv") if r.get("scanned_with")), "")
    day_summary, day_sentence = confounds.day_lines(project, counted, inv_version or scan_record(project)[0])
    lines += day_summary
    lines += confounds.edge_line(project, counted)

    un = cfg["unblinding"]
    ref, alt, cross = un["reference_genotype"], un["alternative"], set(un["allow_cross_microscope"])
    comps = [tuple(c) for c in un["comparisons"]]
    status = plan_status(project, cfg, history)
    if analysis.ref_status(project, cfg, history) == "changed":      # 1.15.0
        status = "changed"
    late = analysis.recorded_change(project, cfg) if status == "changed" else None
    if late:                    # 1.21.2: changed in the app with a reason; tests run, marked as exploratory
        status = analysis.CHANGED_STATUS
    fstatus = scoreform.form_status(project, cfg, history)
    # an answer the criteria no longer have also stops the tests where the change itself is not on record
    tested_now = {"call"} | stats.tested_questions(cfg)
    lost = any(what in tested_now for what, _ in behind)
    run = status != "changed" and fstatus != "changed" and not lost
    stop_note = " ".join(
        (["NOT RUN: the scoring criteria (neurons, answers, required or skipped questions, or what counts as a "
          "defect) in config.json differs from the one recorded in log.md when scoring began. Only "
          "descriptive tables are written; restore the criteria to run the planned tests."] if fstatus == "changed" else [])
        + (["NOT RUN: the analysis plan or reference genotype in config.json differs from the one recorded in "
            "log.md before scoring began. Restore it to run the planned tests."] if status == "changed" else [])
        + ([f"NOT RUN: saved answers are no longer in the scoring criteria ({left_text(behind, cfg)}). Change the criteria "
            "back, or score those images again."] if lost and fstatus != "changed" else []))
    primary = un.get("primary_outcome") or ""
    notes = {src.get("name"): src["note"] for src in cfg["sources"] if src.get("note")}

    def sources(genotype, system):
        names = sorted({r["source"] for r in counted if r["genotype"] == genotype
                        and system in (stats.POOLED, r["system"])})
        return "; ".join(n + ("*" if n in notes else "") for n in names)

    def mark(rows, a="genotype_a", b="genotype_b"):
        for t in rows:
            if notes:
                t["sources_a"], t["sources_b"] = sources(t[a], t["system"]), sources(t[b], t["system"])
            if status:
                t["set_before_scoring"] = status
            if late_note:
                t["late_exclusion"] = late_note
            if fstatus.startswith("NO"):
                t["form_recorded_before_scoring"] = "NO"
            if primary:
                measure = t.get("outcome", C.interaction(cfg).get("outcome", "calls") if a == "single_a" else "calls")
                first = t.get("definition", "primary") == "primary"
                t["outcome_role"] = "primary" if measure == primary and first else "secondary"
        return rows

    pen = stats.with_ci(stats.penetrance(counted, cfg))     # every share with its interval, not only with a second definition
    extra = bool(un["secondary_defect_calls"] or cross)
    if extra:
        pen = [{"definition": "primary", **r} for r in pen]
    pen_test = pen
    if "calls" in cross:
        pen_test = [{"definition": "primary, pooled over microscopes", **r}
                    for r in stats.with_ci(stats.penetrance(counted, cfg, pool=True))]
    tests = mark(stats.fisher_tests(pen_test, ref, comps, alt)) if run else []
    sec, sec_tests = [], []
    if un["secondary_defect_calls"]:
        sec = [{"definition": "secondary (within one microscope)", **r}
               for r in stats.with_ci(stats.penetrance(counted, cfg, defect=un["secondary_defect_calls"]))]
        if un["test_secondary"] and run:
            sec_tests = mark([{"definition": "secondary", **t} for t in stats.fisher_tests(sec, ref, comps, alt)])
        tests = [{"definition": "primary", **t} for t in tests] + sec_tests
    pen_rows = pen + (pen_test if pen_test is not pen else []) + sec
    if notes:
        for r in pen_rows:
            r["sources"] = sources(r["genotype"], r["system"])

    lines.append("")
    lines.append("Penetrance (animals with at least one affected neuron; outputs/unblinded/penetrance.csv):")
    for p in pen_rows:
        label = f"[{p['definition']}] " if extra else ""
        lines.append(f"  {label}{p['system']} | {p['genotype']}: {of_animals(p)}"
                     + (f", {p['animals_incomplete']} with a neuron uncalled" if p["animals_incomplete"] else "")
                     + (f"; microscopes {p['microscopes']}" if "microscopes" in p else ""))
    if un["secondary_defect_calls"] and not un["test_secondary"]:
        lines.append("  The secondary definition is descriptive only (no test) and is never pooled over microscopes.")
    lines.append(f"Fisher's exact tests ({alt}), Bonferroni-corrected (outputs/unblinded/fisher_tests.csv)"
                 + (": genotypes POOLED over microscopes (allowed for this measure in config); a test is marked "
                    "when its genotypes come from different microscopes:" if "calls" in cross
                    else " within each microscope:"))
    for t in tests:
        lines.append(f"  {t['system']} | {t['genotype_a']} {t['a_affected']} vs {t['genotype_b']} "
                     f"{t['b_affected']}: {fmt_p(t)}" + (f"  [{t['warning']}]" if t.get("warning") else ""))
    if not run:
        lines.append("  " + stop_note)
    elif not tests:
        lines.append("  none (need two genotypes with scored animals to compare)")
    # 1.26.4: a misspelled genotype used to give "no comparison possible" with no reason
    have = {r["genotype"] for r in counted}
    named = ({g for c in comps for g in c} if comps else {ref} if ref else set()) - have
    if run and counted and named:
        lines.append(f"  WARNING: no counted image has the genotype {', '.join(sorted(repr(g) for g in named))}, named "
                     + ("in the planned comparisons" if comps else "as the genotype to compare with")
                     + f", so tests with it were not run. Genotypes here: {', '.join(sorted(have))}.")

    outcome_rows, outcome_tests, by_outcome = [], [], {"calls": pen_test}
    for oc in un["question_outcomes"]:
        t = stats.with_ci(stats.outcome_table(counted, cfg, oc))
        t_test = stats.with_ci(stats.outcome_table(counted, cfg, oc, pool=True)) if oc["name"] in cross else t
        by_outcome[oc["name"]] = t_test
        rows_oc = t + (t_test if t_test is not t else [])
        if notes:
            for r in rows_oc:
                r["sources"] = sources(r["genotype"], r["system"])
        outcome_rows += rows_oc
        oc_tests = mark([{"outcome": oc["name"], **x} for x in stats.fisher_tests(t_test, ref, comps, alt)]) \
            if run else []
        outcome_tests += oc_tests
        lines.append("")
        # review of 1.26.31: an outcome from a question asked once per animal read "from the per-neuron questions"
        source = {"side": "the questions for each side", "animal": "the question asked once per animal"}.get(
            stats.outcome_scope(cfg, oc), "the per-neuron questions")
        lines.append(f"{oc['name']} (from {source}; outputs/unblinded/question_outcomes.csv)"
                     + (": tests POOL genotypes over microscopes (allowed in config); a test is marked when "
                        "its genotypes come from different microscopes:" if t_test is not t else ":"))
        for p in rows_oc:
            lines.append(f"  {p['system']} | {p['genotype']}: {of_animals(p)}; "
                         f"left out: {p['left_out_no_visible_neuron']} no visible "
                         f"neuron, {p['left_out_unclear']} unclear, {p['animals_incomplete']} incomplete"
                         + (f"; microscopes {p['microscopes']}" if "microscopes" in p else ""))
        shares = [p[stats.UNASSESSED_COLUMN] / p["animals"] for p in t_test if p["animals"] and stats.UNASSESSED_COLUMN in p]
        if shares and max(shares) - min(shares) > 0.2:
            lines.append("  WARNING: the share of animals with a neuron not assessed differs by more than 20 points between "
                         f"groups ({stats.unassessed_parts(t_test)}). An animal with fewer neurons assessed has fewer "
                         "chances to be counted defective, so the groups' penetrance is not comparable as it stands; "
                         "report it as a limitation.")
        for x in oc_tests:
            lines.append(f"  Fisher ({alt}): {x['system']} | {x['genotype_a']} {x['a_affected']} vs "
                         f"{x['genotype_b']} {x['b_affected']}: {fmt_p(x)}"
                         + (f"  [{x['warning']}]" if x.get("warning") else ""))
        if not run:
            lines.append("  " + stop_note)

    rank_rows, rank_tests = [], []
    for ro in un.get("rank_outcomes") or []:
        q, where = ranks.questions(cfg)[ro["question"]]
        table, values = ranks.outcome_table(counted, cfg, ro)
        if notes:
            for r in table:
                r["sources"] = sources(r["genotype"], r["system"])
        lvkey = ranks.level_key(q, ro)
        if lvkey:
            for r in table:
                r["levels"] = lvkey
        rank_rows += table
        mw = mark(ranks.tests(table, values, ro, ref, comps, alt)) if run else []
        cut = mark(ranks.cutoff_tests(table, ro, q, ref, comps, alt)) if run and ranks.cutoff_value(q, ro) is not None else []
        rank_tests += mw + cut
        lines.append("")
        lines.append(f"{ro['name']}: {ranks.describe(ro, cfg)}; outputs/unblinded/rank_outcomes.csv"
                     + (f" ({lvkey})" if lvkey else "") + ":")
        for p in table:
            left = ", ".join(f"{p['left_out_' + x]} {x.replace('_', ' ')}" for x in ranks.REASONS if p["left_out_" + x])
            if p.get(ranks.LEFT_BEHIND):
                lines.append(f"  {p['system']} | {p['genotype']}: no median: {plural(p[ranks.LEFT_BEHIND], 'animal')} with an "
                             f"answer the criteria no longer have ({p[ranks.WHICH_LEFT]})")
                continue
            lines.append(f"  {p['system']} | {p['genotype']}: {p['animals']} animals, median {p['median']} "
                         f"(IQR {p['q1']} to {p['q3']})" + (f", mean {p['mean']}" if "mean" in p else "")
                         + (f", {p['animals_at_or_above_cutoff']} at {p['cutoff']} ({p['pct_at_or_above_cutoff']}%)"
                            if "cutoff" in p else "") + (f"; left out: {left}" if left else ""))
        kept = ranks.kept_at_worst(table)
        if kept:
            n_kept = sum(r.get(ranks.KEPT_COLUMN, 0) for r in table)
            lines.append(f"  WARNING: {n_kept} animal{'s' if n_kept != 1 else ''} with a neuron not assessed "
                         f"{'were' if n_kept != 1 else 'was'} kept only because another neuron was at the worst level "
                         f"({kept}); such animals at a lower level were left out. This pushes a group with more neurons "
                         "not assessed toward the worst level and can make a test significant with no real difference; "
                         "compare the shares left out, and report it as a limitation.")
        if ranks.top_bin(q, ro):
            lines.append(f"  Answers of {ranks.top_bin(q, ro)} are counted as {ranks.count_value(ranks.top_bin(q, ro))}"
                         " (a lower bound).")
        shares = [p["animals"] / (p["animals"] + sum(p["left_out_" + x] for x in ranks.REASONS))
                  for p in table if p["animals"] + sum(p["left_out_" + x] for x in ranks.REASONS)]
        if shares and max(shares) - min(shares) > 0.2:
            lines.append("  WARNING: the share of animals left out differs by more than 20 points between groups; "
                         "uneven exclusion can bias the comparison.")
        for x in mw:
            lines.append(f"  Mann-Whitney ({alt}, {x['p_method']} p): {x['system']} | {x['genotype_a']} (n={x['n_a']}) vs "
                         f"{x['genotype_b']} (n={x['n_b']}): {x['genotype_a']} "
                         + ("has the higher count" if "prob_a_higher" in x else "scores worse")
                         + f" in {round(100 * x.get('prob_a_higher', x.get('prob_a_worse')))}% of animal pairs (ties half), "
                         f"Cliff's delta "
                         f"{x['cliffs_delta']}; {fmt_p(x)}" + (f"  [{x['note']}]" if x.get("note") else ""))
        for x in cut:
            lines.append(f"  Fisher ({alt}), {x['definition']}: {x['system']} | {x['genotype_a']} {x['a_affected']} vs "
                         f"{x['genotype_b']} {x['b_affected']}: {fmt_p(x)}")
        if not run:
            lines.append("  " + stop_note)

    ia, itests, inote, wild_type = C.interaction(cfg), [], "", {}
    if ia:
        pooled = ia["outcome"] in cross
        lines.append("")
        tname = "likelihood-ratio" if ia.get("test") == "likelihood_ratio" else "binomial"
        lines.append(f"Genetic interaction ({ia['model']} model, {alt} {tname} test, outcome: {ia['outcome']}"
                     + (", genotypes pooled over microscopes" if pooled else ", within each microscope")
                     + "; outputs/unblinded/interaction_test.csv):")
        if not run:
            inote = stop_note
            lines.append("  " + inote)
        else:
            itests = mark(stats.interaction_tests(by_outcome[ia["outcome"]], ia, alt), "single_a", "single_b")
            for t in itests:
                if notes:
                    t["sources_double"] = sources(t["double"], t["system"])
                if ia["expected_direction"]:
                    t["hypothesis"] = verdict(t, ia)
                lines.append(f"  {t['system']}: {t['single_a']} {t['single_a_affected']}, {t['single_b']} "
                             f"{t['single_b_affected']}; expected double {t['expected_double_pct']}%, observed "
                             f"{t['double_affected']} ({t['observed_double_pct']}%), {t['observed_vs_expected']}; "
                             f"{fmt_p(t)}" + (f"  [{t['warning']}]" if t.get("warning") else ""))
                if ia["expected_direction"]:
                    lines.append(f"  The hypothesis was stated in advance as: observed double {ia['expected_direction']} "
                                 f"than expected. Result: {t['hypothesis']}.")
            wild_type = stats.wild_type_affected(by_outcome[ia["outcome"]], ia, ref)
            if wild_type:
                lines.append(f"  WARNING: the reference genotype {ref} has affected animals ("
                             + ", ".join(f"{s}: {k}" for s, k in sorted(wild_type.items()))
                             + "). The models assume the wild type is never affected (Mani et al.'s are relative to the "
                             "wild type), so the expected values are not theirs; discuss it.")
            if not itests:
                inote = ("none (need all three genotypes with assessed animals "
                         + ("in the data" if pooled else "on the same microscope") + ")")
                lines.append("  " + inote)
    by_code = {r["code"]: r for r in rows}
    # images left out by a rule added after they were coded are left out here too, with their hidden
    # repeats, and from the second scorer's comparison (found by review: they still counted in the kappas)
    kept = [r for r in rows if r["code"] not in late_excl and r.get("repeat_of") not in late_excl]
    pairs = [(by_code[r["repeat_of"]], r) for r in kept if r.get("repeat_of")]
    rel, rel_left = [], (0, 0, "", [])
    if pairs:
        scored = [(a, b) for a, b in pairs if a.get("score_saved") and b.get("score_saved")]
        rel = stats.reliability(scored, cfg)
        lines.append("")
        lines.append(f"Scorer consistency: {len(pairs)} hidden repeats, {len(scored)} scored with their original "
                     "(outputs/unblinded/reliability.csv; repeats are not counted in any other table):")
        for x in rel:
            lines.append(f"  {stats.measure_said(x['measure'], cfg)}: {x['same_answer']}/{x['pairs']} same ({x['percent_agreement']}%), "
                         f"kappa {x['kappa'] if x['kappa'] != '' else 'undefined'} ({x['kappa_type']})")
        rel_left = left_pairs(scored, cfg)
        lines += left_pairs_line(*rel_left)
    key_orig = [r for r in key.values() if not r.get("repeat_of")]
    between, differ, second = scorers.between_scorers(project, kept, cfg, key_orig)
    for s in second:
        s["left"] = left_pairs(s.pop("pairs"), cfg)
    if second:
        lines.append("")
        lines.append("Agreement between scorers (outputs/unblinded/between_scorers.csv; the primary results above "
                     "use only the primary scorer's answers):")
        named = Counter(s["scorer"] for s in second)       # with the package's name for a person who had more than one
        which = {s["id"]: s["scorer"] + (f" ({s['id']})" if named[s["scorer"]] > 1 else "") for s in second}
        for s in second:
            lines.append(f"  {which[s['id']]}: {s['n_pairs']} images scored by both (package of {s['n_package']}, "
                         f"{round(100 * s['fraction'])}% of each genotype"
                         + (f" when it was made; now {s['n_package']} of {s['of']} included images" if s["of"] else "") + ")")
        for x in between:
            lines.append(f"  {which[x['package']]} | {stats.measure_said(x['measure'], cfg)}: {x['same_answer']}/{x['pairs']} same "
                         f"({x['percent_agreement']}%), kappa {x['kappa'] if x['kappa'] != '' else 'undefined'} "
                         f"({x['kappa_type']})")
        lines += [x for s in second for x in left_pairs_line(*s["left"])]
    weights = analysis.weights_change(project, cfg, history)
    if weights and (rel or second):
        lines.append(f"  WARNING: the kappa weights for neuron calls are {weights[1]}, but log.md recorded {weights[0]} "
                     "before scoring began (Cohen 1968: weights are set before the data are collected). Set "
                     "reliability.call_weights back, or say in the Methods why they changed.")
    dims, dim_skipped, dim_unmeasured = [], 0, 0
    if C.dim_cutoff(cfg):
        dims = stats.dim_check(counted, cfg)
        lines.append("")
        lines.append(f"Measured check of the calls (outputs/unblinded/dim_check.csv): signal / noise of each drawn "
                     f"region, cutoff {C.dim_cutoff(cfg)}"
                     + (" set before scoring" if status == "yes" else " (the analysis plan was not recorded before scoring, or changed after it)")
                     + "; compare only within a settings group. "
                     "Calls are the scorer's and were not changed:")
        for x in dims:
            lines.append(f"  group {x['settings_group']} {x['call'] or '(no call)'}: {x['below_cutoff']} of "
                         f"{x['neurons_measured']} below the cutoff; signal/noise median {x['signal_to_noise_median']} "
                         f"[{x['signal_to_noise_min']}-{x['signal_to_noise_max']}]")
        dim_skipped = stats.dim_check_skipped(counted, cfg)
        if dim_skipped:
            lines.append(f"  {dim_skipped} drawn region{'s' if dim_skipped != 1 else ''} could not be checked: "
                         "the background ring had no measurable noise (robust SD 0).")
        dim_unmeasured = stats.dim_check_unmeasured(counted, cfg)
        if dim_unmeasured:
            lines.append(f"  {dim_unmeasured} drawn region{'s were' if dim_unmeasured != 1 else ' was'} outlined before the "
                         "cutoff was set, so the background noise was not measured; save the outlines again to check "
                         f"{'them' if dim_unmeasured != 1 else 'it'}.")
        if not dims:
            lines.append("  none (no drawn regions with a measured background)")
    # 1.26.31: every other question's answers, counted by genotype (descriptive, not tested); until then the
    # answers to questions not named as an outcome were only in merged.csv
    answers = stats.question_answers(counted, cfg)
    tested = stats.tested_questions(cfg)
    lines.append("")
    lines.append("Answers to the other questions (usable, counted images; counts only, no test; "
                 "outputs/unblinded/question_answers.csv):")
    asked_how = {"image": "for each image", "neuron": "for each neuron", "side": "for each side",
                 "animal": "once per animal"}
    heads = {}                                  # one heading per question, not per neuron or side
    for q, kind, _, _ in stats.answered_questions(cfg):
        heads.setdefault((q["id"], kind), q)
    for (qid, kind), q in heads.items():
        lines.append(f"  {q.get('label') or qid} ({asked_how[kind]}"
                     + ("; also tested as a planned outcome" if kind != "image" and qid in tested else "") + "):")
        for system, geno in sorted({(a["system"], a["genotype"]) for a in answers}):
            mine = [a for a in answers if (a["question_id"], a["asked"]) == (qid, kind)
                    and (a["system"], a["genotype"]) == (system, geno)]
            parts = []
            for target in dict.fromkeys(a["asked_for"] for a in mine):
                said = counts_said({a["answer"]: a["images"] for a in mine if a["asked_for"] == target})     # "2: 5", not "2 5"
                parts.append(said if kind in ("image", "animal") else f"{target}: {said}")
            lines.append(f"    {system} | {geno}: " + "; ".join(parts))
    if not answers:
        lines.append("  none (no usable counted images)")
    if status.startswith("NO"):
        lines.append("")
        lines.append("WARNING: the analysis plan was not recorded in log.md before scoring began.")
    if late:
        lines.append("")
        lines.append(f"WARNING: the analysis plan was changed after scoring began ({late[0][:10]}; reason: {late[1]}). "
                     "The tests were run on the new plan and are marked set_before_scoring = "
                     f"\"{analysis.CHANGED_STATUS}\": report them as exploratory.")
    if fstatus.startswith("NO"):
        lines.append("")
        lines.append(f"WARNING: the scoring criteria were not recorded in log.md before scoring began ({fstatus[4:-1]}); "
                     "tests were run and are marked form_recorded_before_scoring = NO.")
    elif fstatus == "changed":
        lines.append("")
        lines.append("WARNING: the scoring criteria changed after scoring began, so no test was run.")
    form_changes = scoreform.changes_after_lock(project)
    if form_changes:
        lines.append("")
        lines.append("Scoring criteria changes made in the app after scoring began (reasons as typed; see log.md):")
        lines += [f"  {when}: {'wording only' if wording else 'beyond wording'}. Reason: {why or '(none given)'}"
                  for when, why, wording in form_changes]
        if fstatus == "yes" and not all(wording for _, _, wording in form_changes):
            lines.append("  " + methods.AS_BEFORE)
    if primary:
        lines.append("")
        lines.append(f"Primary outcome (named before scoring): {primary}. Every other test is secondary "
                     "(outcome_role column).")
    if notes:
        lines.append("")
        lines += [f"* {name}: {note}" for name, note in sorted(notes.items())]

    # review of 1.26.31: a results file an earlier unblinding wrote and this one does not (an interaction test or
    # outcome since removed) used to stay, looking current. Only unblinding's own files are removed.
    written = set()

    def put(path, rows):
        write_csv(path, rows)
        written.add(path.name)
    put(out / "per_neuron.csv", stats.per_neuron_rows(counted, cfg) or [{"note": "no usable counted images"}])
    put(out / "penetrance.csv", pen_rows or [{"note": "no usable counted images"}])
    put(out / "fisher_tests.csv", tests or [{"note": stop_note if not run else "no comparison possible"}])
    put(out / "summary_by_genotype.csv", summary or [{"note": "no usable counted images"}])
    put(out / "question_answers.csv", answers or [{"note": "no usable counted images"}])
    if un["question_outcomes"]:
        put(out / "question_outcomes.csv", outcome_rows or [{"note": "no usable counted images"}])
        put(out / "question_outcome_tests.csv",
                  outcome_tests or [{"note": stop_note if not run else "no comparison possible"}])
    if un.get("rank_outcomes"):
        put(out / "rank_outcomes.csv", rank_rows or [{"note": "no usable counted images"}])
        put(out / "rank_outcome_tests.csv",
                  rank_tests or [{"note": stop_note if not run else "no comparison possible"}])
    if ia:
        put(out / "interaction_test.csv", itests or [{"note": inote}])
    if pairs:
        put(out / "reliability.csv", rel)
    if second:
        put(out / "between_scorers.csv", between or [{"note": "no image scored by both"}])
        put(out / "scorer_disagreements.csv", differ or [{"note": "no disagreements"}])
    if C.dim_cutoff(cfg):
        put(out / "dim_check.csv", dims or [{"note": "no drawn regions with a measured background"}])
    stale = sorted(n for n in UNBLIND_FILES if n not in written and (final / n).is_file())
    if stale:
        lines.append("")
        lines.append(f"Removed results this unblinding no longer writes: {', '.join(stale)}.")
    excluded = [r for r in opt(project / "outputs" / "excluded.csv") if r.get("local_path")]
    # review of 1.26.31: "after N images had been scored" counted hidden repeats as images
    n_orig_scored = sum(1 for c in scores if c in key and not key[c].get("repeat_of"))
    (out / "methods_text.md").write_text(methods.statement(
        project, cfg, len(key_orig), len(excluded), history, n_orig_scored, tests,
        repeats_scored=sum(1 for c in scores if c in key and key[c].get("repeat_of")), repeats_shown=len(key) - len(key_orig),
        outcome_tests=outcome_tests, interaction_tests=itests, rank_tests=rank_tests,
        added=added_batches(key_orig, history), named_only=named_only,
        key_rows=key_orig, excluded_rows=excluded, reliability=rel, n_repeats=len(pairs), rel_left=rel_left, dim_rows=dims,
        dim_skipped=dim_skipped, dim_unmeasured=dim_unmeasured, second_scorers=second, between=between, form_status=fstatus,
        form_changes=form_changes, late_excluded=Counter((late_excl[c], late_when[c]) for c in late_excl),
        after_unblinding=(len(after_unblinding), earlier[:10], images_said(after_unblinding, key)), genotype_changes=geno_events, first_unblinding=earlier[:10], new_names=planned_names, same_plan=same_plan,
        only_names={a: b for a, b in new_names.items() if a not in planned_names},
        tests_run=run, plan_status=status, rank_tables=rank_rows, wild_type=wild_type,
        same_animal=(doubles, double_images), saturation=sat, day_sentence=day_sentence,
        outcome_tables=[r for name, t in by_outcome.items() if name != "calls" for r in t],
        counted=counted, left_out={k: len(v) for k, v in left_out.items()}, unusable_reasons=reasons_text(unusable),
        behind=(len(behind_codes), left_text(behind, cfg)), replaced=len(replaced), outlined_late=(len(outlined_late), images_said(outlined_late, key)),
        **{name: sorted((len(mine), images_said(mine, key), channel) for channel in set(on.values())
                        for mine in [[c for c, v in on.items() if v == channel]])
           for name, on in (("other_channel", other_channel), ("scored_on", scored_on))},
        no_neuron=(len(no_neuron), images_said(no_neuron, key), no_names, renamed),
        listed_otherwise=older_neurons.sentences(calls_then, drawn_then, images, then=", or say so (summary.txt names them)"),
        other_image=(len(other_image), images_said(other_image, key))),
        encoding="utf-8")
    (out / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    from .browse import stamp_key      # review of 1.26.31: what Browse checks (not file times)
    stamp_key(project, out)
    freshness.record(made, out)
    append_log(project, "unblinded", [*([lines[-1]] if stale else []),
        f"{len(scores)} images scored at unblinding"
        + ("" if len(scores) >= need else
           (f" (every coded image; fewer than the planned minimum of {need})" if all_scored
            else " (below the planned minimum; override used)") if C.minimum_set(project) else
           " (every coded image)" if all_scored else
           f" (below wormscore's minimum of {min(need, len(key))}; override used)"),
        *([f"{len(after_unblinding)} of them scored or changed after the first unblinding ({earlier}): not blind."]
          if after_unblinding else []),
        *([f"{plural(len(behind_codes), 'image')} with saved answers the scoring criteria no longer have "
           f"({left_text(behind, cfg)}): no percentage and no test for their genotypes."] if behind else []),
        *([f"{images_said(unsaved, key)} with answers changed after the last Save and never saved: the saved ones were used."]
          if unsaved else []),
        *([f"{images_said(begun, key)} answered and never saved: not in the results."] if begun else []),
        *([f"Images built with {methods.markers_said(built_with, methods._markers_of(cfg))}; Project settings now say "
           f"{methods.markers_said(methods._markers_of(cfg), built_with)}."] if built_with else []),
        *([f"{images_said(other_channel, key)} with outlines measured on the reporter before the last build "
           "(merged.csv, outlines_measured_on)."] if other_channel else []),
        *([f"{images_said(scored_on, key)} scored while another reporter was shown (merged.csv, calls_given_on)."] if scored_on else []),
        *([f"{images_said(other_image, key)} scored or outlined while another image was shown (merged.csv, made_on_another_image)."] if other_image else []),
        *([f"{images_said(no_neuron, key)} with outlines named {no_names}, which the scoring criteria do not have: not in the "
           "results (merged.csv, outlines_of_no_neuron)."] if no_neuron else []),
        *([f"{images_said({**calls_then, **drawn_then}, key)} scored or outlined when the neurons were, or may have been, listed differently "
           "(merged.csv, neurons_changed_since)."] if calls_then or drawn_then else []),
        *([f"{images_said(outlined_late, key)} with cells outlined, or outlines changed, after the first unblinding "
           f"({earlier}): not blind."] if outlined_late else []),
        *([f"The gut autofluorescence check ({gut.get('checked') or 'no date'}) is older than these results."] if gut_old else []),
        *([f"{plural(len(replaced), 'image')} whose file holds another image now than when it was coded, or has another name "
           "(merged.csv, file_holds_another_image_now)."] if replaced else []),
        C.EXCLUDE_LOG + C.exclude_record(cfg),
        "Merged table: outputs/unblinded/merged.csv; summary: outputs/unblinded/summary.txt; "
        "results tables: per_neuron.csv, penetrance.csv, fisher_tests.csv, question_answers.csv; "
        "draft Methods text: methods_text.md",
        f"{REVEALED_LOG}{dt.datetime.now():%Y-%m-%d %H:%M:%S}. A score saved later is not blind.",
    ])
    final.mkdir(parents=True, exist_ok=True)
    for made_file in sorted(out.iterdir()):
        patiently(lambda f=made_file: os.replace(f, final / f.name))
    for n in stale:
        (final / n).unlink()
    for line in lines:
        log(line)
    return final
