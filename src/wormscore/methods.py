"""A Methods paragraph written at unblinding, built from what the project files record.

Covers what reporting checklists ask about blinding (ARRIVE 2.0 item 5: who knew the group at
each stage; the MDAR checklist, https://osf.io/bj3mu: whether and how blinding was done) plus software, parameters and
statistics. Facts wormscore cannot know (names, whether imaging was blind) come from the
"blinding" section of config.json, or are left as [brackets] for the author to fill in.
"""
import datetime as dt
from collections import Counter
from pathlib import Path

from . import __version__
from . import config as C
from . import ranks, stats
from .nomenclature import as_markdown as gmd
from .rescan import same_reading


def _date(path):
    return dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d") if path.exists() else "[date]"


def coded_date(project):
    """The day the codes were assigned: key/coded_on.txt (written by Build from 1.26.21), else the modified
    time of key/seed.txt, as before (a copy that does not keep file times changes that one)."""
    try:
        day = (Path(project) / "key" / "coded_on.txt").read_text(encoding="utf-8").strip()
        dt.date.fromisoformat(day)
        return day
    except (OSError, ValueError):
        return _date(Path(project) / "key" / "seed.txt")


def versions_used(project, current=__version__):
    """Every wormscore version log.md records from the build of the current blind set on, plus the one
    running now (1.26.9). Scan data, Build and Add new images each write a "Software:" line. An update
    between Build and Unblind used to leave the earlier version out of the Methods draft."""
    import json
    import re
    project = Path(project)
    log = project / "log.md"
    sections, title, ts = [], "", ""
    for line in (log.read_text(encoding="utf-8").splitlines() if log.exists() else []):
        if line.startswith("## "):
            ts, title = line[3:19], line[20:].strip()
        elif line.startswith("- Software: ") and title != "browse images":
            text = line[len("- Software: "):]
            try:
                v = json.loads(text).get("wormscore")
            except (ValueError, AttributeError):
                m = re.match(r"wormscore (\S+)", text)
                v = m.group(1) if m else None
            if v:
                sections.append((ts, title, str(v)))
    builds = [i for i, x in enumerate(sections) if x[1].startswith("prepare")]
    # The build that assigned the current codes: the first one logged, or the first after the last time
    # the codes were assigned again (the old key is then kept in key/superseded_<date>_<time>). The time
    # is read from that folder's name, not from a file's date, which copying a project can reset (1.26.10).
    start = builds[0] if builds else len(sections)
    stamps = sorted(d.name[len("superseded_"):] for d in (project / "key").glob("superseded_*") if d.is_dir())
    if stamps and re.fullmatch(r"\d{8}_\d{6}", stamps[-1]):
        s = stamps[-1]
        again = f"{s[:4]}-{s[4:6]}-{s[6:8]} {s[9:11]}:{s[11:13]}"
        start = next((i for i in builds if sections[i][0] >= again), start)
    found = {x[2] for x in sections[start:]} | {current}
    order = lambda v: [int(n) for n in re.findall(r"\d+", v)]
    return sorted(found, key=order)


def software_phrase(project):
    """'wormscore 1.26.7', or every version when log.md records more than one for this blind set."""
    used = versions_used(project)
    if len(used) == 1:
        return f"wormscore {used[0]}"
    return (f"wormscore {', '.join(used[:-1])} and {used[-1]} (the versions log.md records from building the "
            f"blind set to unblinding; the results were computed with {__version__})")


FORMULAS = {"product": "1 - (1 - P1)(1 - P2)", "additive": "P1 + P2 (capped at 1, a cap of wormscore's own)",
            "min": "the larger of P1 and P2"}


def _or(items):
    items = list(items) or ["[none]"]
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} or {items[-1]}"


def outcome_sentences(cfg, outcome_tests, run=True, tables=()):
    sc = cfg["scoring"]
    labels = {q["id"]: q.get("label", q["id"])
              for q in sc["neuron_questions"] + (sc.get("side_questions") or []) + (sc.get("animal_questions") or [])}
    out = []
    for oc in cfg["unblinding"]["question_outcomes"]:
        qs = " / ".join(f'"{labels[q]}"' for q in oc["questions"])
        unclear = oc.get("unclear_answers", [])
        n = sum(1 for t in outcome_tests if t["outcome"] == oc["name"])
        # review of 1.26.31: no test sentence for tests that did not run
        mine = [r for r in tables if r.get("outcome") == oc["name"] and stats.UNASSESSED_COLUMN in r]
        if mine:        # review of 1.26.31: penetrance depends on how many neurons were assessed
            k, n_all = sum(r[stats.UNASSESSED_COLUMN] for r in mine), sum(r["animals"] for r in mine)
            unit = "side" if stats.outcome_scope(cfg, oc) == "side" else "neuron"
            compared_limit = (f" {k} of {n_all} animals had a {unit} not assessed ({stats.unassessed_parts(mine, gmd)}). An "
                              f"animal with fewer {unit}s assessed has fewer chances to be counted defective, so this "
                              f"share depends on how many {unit}s were assessed [discuss as a limitation].")
        else:
            compared_limit = ""
        compared = ("" if not run else " No test could be made for it with the counted animals (summary.txt)." if not n
                    else f" Groups were compared by the same Fisher's exact tests (Bonferroni for {n} test{'s' if n != 1 else ''}).")
        compared = compared_limit + compared
        if stats.is_animal_outcome(cfg, oc):
            out.append(
                f"For {oc['name']}, asked once per animal, an animal was defective if the answer to {qs} was "
                f"{_or(oc['defect_answers'])}"
                + (f"; an answer of {_or(unclear)} left the animal out"
                   + (" unless another of these questions had a defect answer" if len(oc["questions"]) > 1 else "")
                   if unclear else "")
                + "." + compared)
            continue
        if stats.outcome_scope(cfg, oc) == "side":
            out.append(
                f"For {oc['name']}, asked for the left and the right side of each animal, a side was defective if "
                f"the answer to {qs} was {_or(oc['defect_answers'])}"
                + (f", and an answer of {_or(unclear)} left out the "
                   f"{'animal unless another side was defective' if oc.get('unclear', 'exclude_neuron') == 'exclude_animal' else 'side'}" if unclear else "")
                + ". An animal was defective if either assessed side was; animals with no assessed side were left "
                "out." + compared)
            continue
        skip = oc.get("not_visible_calls", ["missing"])          # empty for a question that is asked whatever the call
        out.append(
            f"For {oc['name']}, a neuron was defective if the answer to {qs} was {_or(oc['defect_answers'])}"
            + (f"; neurons called {_or(skip)} were not assessed" if skip else "")
            + (f", and an answer of {_or(unclear)} left out the "
               f"{'animal unless another neuron was defective' if oc.get('unclear', 'exclude_neuron') == 'exclude_animal' else 'neuron'}" if unclear else "")
            + ". An animal was defective if any assessed neuron was; animals with no assessed neuron were left "
            "out." + compared)
    return out


def _where(cfg, measure):
    if measure in cfg["unblinding"]["allow_cross_microscope"]:
        return ("pooling each genotype's animals over the microscopes it was imaged on (genotypes imaged on "
                "different microscopes were compared)")
    return "only between animals imaged on the same microscope"


def interaction_sentence(cfg, interaction_tests, run=True, wild_type=None):
    """wild_type: {microscope: "k/n"} where the reference genotype, outside the three tested, had affected
    animals (stats.wild_type_affected)."""
    ia = C.interaction(cfg)
    if not ia:
        return []
    if not run:          # review of 1.26.31: the draft described this test as run
        return [f"A genetic interaction test ({ia['model']} model) was planned but not run."]
    alt = cfg["unblinding"]["alternative"]
    what = "share of affected animals" if ia["outcome"] == "calls" else f"share of animals with {ia['outcome']}"
    pre = ("chosen before scoring and recorded in the project log" if interaction_tests
           and all(t.get("set_before_scoring") == "yes" for t in interaction_tests) else "[state when the model was chosen]")
    n = len(interaction_tests)
    above = ("the observed share is above the expected one", "the observed share is below the expected one")
    # review of 1.26.31: Mani's models are relative to the wild type; here the wild type is taken as unaffected
    ref = cfg["unblinding"]["reference_genotype"]
    wt = ("Mani et al. define the models for fitness relative to the wild type; here they were applied to the share "
          "of unaffected animals (1 - P), taking the wild type as never affected"
          + (f" [{gmd(ref)}: " + ", ".join(f"{k} affected on {s}" for s, k in sorted(wild_type.items()))
             + ", so the expected value there is not Mani et al.'s; discuss]" if wild_type else "") + ". ")
    corrected = (f", Bonferroni-corrected for {n} test{'s' if n != 1 else ''} (one per microscope)" if n > 1 else "")
    out = [f"Genetic interaction was {'tested' if interaction_tests else 'to be tested'} with the {ia['model']} model "
           "(Mani et al. 2008, PNAS 105:3461), "
           f"{pre}. The {what} expected in {gmd(ia['double'])} was {FORMULAS[ia['model']]}, where P1 and P2 are the "
           f"observed shares in {gmd(ia['single_a'])} and {gmd(ia['single_b'])}. " + wt
           + ("It could not be tested: the three genotypes did not all have assessed animals"
              + (" in the data." if ia["outcome"] in cfg["unblinding"]["allow_cross_microscope"]
                 else " on the same microscope.") if not interaction_tests else
              f"The model was tested by a {one_sided(alt, *above, before=' likelihood-ratio test')}, with 1 degree of "
              "freedom, that fits the three genotypes together, so the sampling error of P1 and P2 is taken into "
              f"account, {_where(cfg, ia['outcome'])}{corrected}. The test is a large-sample approximation: with few "
              "affected animals it rejects a true model more often than 5% (9% of 2,000 simulated runs with 5% of "
              "each single mutant affected and 20 animals per genotype)."
              if ia.get("test") == "likelihood_ratio" else
              f"The observed share was compared with this value by a {one_sided(alt, *above, before=' one-sample binomial test')}, "
              f"{_where(cfg, ia['outcome'])}{corrected}. The expected value treats P1 and P2 as exact and ignores their "
              "sampling error.")]
    if ia["expected_direction"] and interaction_tests:
        # review of 1.26.31: every microscope's result, not only the first
        many = len({t["system"] for t in interaction_tests}) > 1
        said = [t["observed_vs_expected"] + (f" on {t['system']}" if many else "")
                + (f" ({t['hypothesis']})" if t.get("hypothesis") else "") for t in interaction_tests]
        out.append(f"The hypothesis counted as supported only if the observed share was significantly "
                   f"{ia['expected_direction']} than expected; it was {_and(said)}.")
    return out


def one_sided(alt, greater, less, before=""):
    """Review of 1.26.31: a test's direction as the draft names it: "two-sided" + before, or
    "one-sided" + before + " (whether <what>)". The scipy names "greater" and "less" never appear."""
    if alt == "two-sided":
        return "two-sided" + before
    return f"one-sided{before} (whether {greater if alt == 'greater' else less})"


def fisher_sentence(cfg, tests, run=True):
    un = cfg["unblinding"]
    n = len([t for t in tests if t.get("definition", "primary") == "primary"])
    if not run:          # review of 1.26.31: said "compared by ... Fisher's exact test ... for 0 tests"
        return ""
    if not n:
        return ("The share of affected animals could not be compared: no planned pair of genotypes had counted "
                "animals to compare (summary.txt).")
    who = ("; ".join(f"{gmd(a)} vs {gmd(b)}" for a, b in un["comparisons"]) if un["comparisons"] else
           f"each genotype vs {gmd(un['reference_genotype'])}" if un["reference_genotype"] else "every pair of genotypes")
    alt = un["alternative"]
    if alt == "two-sided":
        how = f"two-sided Fisher's exact test ({who})"
    else:       # review of 1.26.31: "greater Fisher's exact test" did not say one-sided, nor which way
        how = (f"one-sided Fisher's exact test (whether the first genotype of each pair is "
               f"{'more' if alt == 'greater' else 'less'} often affected; {who})")
    return (f"The share of affected animals was compared by {how}, "
            f"{_where(cfg, 'calls')}, with Bonferroni correction for {n} test{'s' if n != 1 else ''}.")


def definition_sentences(cfg):
    un, sc = cfg["unblinding"], cfg["scoring"]
    out = [f"An animal was affected if at least one neuron was called {_or(sc['defect_calls'])}"
           + (" (primary definition)." if un["secondary_defect_calls"] else ".")
           + " The share of affected animals (penetrance) is given with its 95% Wilson score interval (Wilson 1927)."]
    if un["secondary_defect_calls"]:
        out.append(f"A secondary definition counted an animal as affected if any neuron was called "
                   f"{_or(un['secondary_defect_calls'])}; it was reported within each "
                   "microscope only, because brightness-based calls are not comparable between microscopes"
                   + ("." if not un["test_secondary"] else ", and tested only within one microscope."))
    if un["allow_cross_microscope"]:
        out.append(f"Comparisons across microscopes were allowed for {_or(un['allow_cross_microscope'])}"
                   + (f" because {un['cross_microscope_reason']}" if un.get("cross_microscope_reason")
                      else " [state why]")
                   + "; this was set before scoring, and the results tables mark every such comparison.")
    return out


def microscope_models(project):
    """1.26.21: the model a file names where the project's microscope name is shorter (a Leica TCS SP5 file
    is keyed "Leica"), per image, from inventory.csv's model column. Empty for an inventory from before."""
    path = Path(project) / "outputs" / "inventory.csv"
    if not path.is_file():
        return {}
    from .files import read_csv
    return {(r["local_path"], r["location_in_file"]): r["model"] for r in read_csv(path) if r.get("model")}


def images_table(key_rows, excluded_rows, notes, models=None, counted=None):
    """Per genotype and microscope: objective, source, images included and excluded. models: the model each
    image's file names, where the microscope's name is shorter (microscope_models)."""
    models = models or {}
    # a column for the images the results rest on, only when some included images are not among them
    used = Counter((r["genotype"], r["system"]) for r in counted or ())
    more = counted is not None and len(counted) != sum(1 for r in key_rows if not r.get("repeat_of"))
    inc = Counter((r["genotype"], r["system"]) for r in key_rows)
    exc = Counter((r["genotype"], r["system"]) for r in excluded_rows)

    def named(g, s):
        # the included images' models; the excluded ones' only for a row with no included image (found by
        # review: an SP2 image left out named its model in the SP5 row)
        mine = lambda rows: [r for r in rows if (r["genotype"], r["system"]) == (g, s)]
        rows = mine(key_rows) or mine(excluded_rows)
        return "; ".join(sorted({models.get((r.get("local_path"), r.get("location_in_file"))) or s for r in rows})) or s
    rows = ["| Genotype | Microscope | Objective | Source | Included | Excluded |", "|---|---|---|---|---|---|"]
    if more:
        rows = [rows[0] + " In the results |", rows[1] + "---|"]
    for g, s in sorted(set(inc) | set(exc)):
        objs = sorted({r["objective"].strip() for r in key_rows if (r["genotype"], r["system"]) == (g, s)}) or ["[see excluded.csv]"]
        # 1.26.16: one objective the key holds in two wordings (images added after a 1.26.13 scan) is named once
        objs = [o for o in objs if same_reading("", o) == o or same_reading("", o) not in objs]
        srcs = sorted({r["source"] for r in key_rows if (r["genotype"], r["system"]) == (g, s)})
        src = "; ".join(x + ("*" if x in notes else "") for x in srcs) or "[source]"
        rows.append(f"| {gmd(g)} | {named(g, s)} | {'; '.join(' '.join(o.split()) for o in objs)} | {src} | {inc[(g, s)]} | {exc[(g, s)]} |"
                    + (f" {used[(g, s)]} |" if more else ""))
    rows += [""] + [f"*{name}: {note}" for name, note in sorted(notes.items())]
    return rows


def scanned_by_1_26_24(project):
    """Whether the project's inventory.csv was written by 1.26.24 or later: its oldest scanned_with version.
    False without an inventory or without a version in it (found by review: such a project was not)."""
    import re
    from .files import read_csv
    path = Path(project) / "outputs" / "inventory.csv"
    try:
        rows = read_csv(path) if path.is_file() else []
    except Exception:
        return False
    versions = [v for v in (tuple(int(x) for x in re.findall(r"\d+", r.get("scanned_with") or "")[:3]) for r in rows)
                if len(v) == 3]
    return bool(versions) and min(versions) >= (1, 26, 24)


def _planes(r):
    """The image's number of planes from key.csv, 1 when it is not a number."""
    try:
        return int(float(r.get("n_z") or 1))
    except (TypeError, ValueError, OverflowError):
        return 1


def imaging_table(project, key_rows):
    """1.26.24: the imaging parameters of each settings group, as journals' reporting checklists ask for
    them (objective, zoom, light source and power, detector and gain, exposure, averaging, scan settings,
    pixel size, z-step), one row per group, from key.csv and inventory.csv. A group has one settings text by
    definition; the other values are listed each time they differ within a group. The settings are labelled
    as Check the reading labels them (checkreading.reporter_parts), so each can be held against the
    microscope software. Only in a project scanned by 1.26.24 or later, so others report as before; []
    without coded images."""
    from .checkreading import reporter_parts
    from .files import read_csv
    from .readers import NOT_CALIBRATED
    rows = [r for r in key_rows if not r.get("repeat_of")]
    if not rows or not scanned_by_1_26_24(project):
        return []
    inv_path = Path(project) / "outputs" / "inventory.csv"
    inv = {(r["local_path"], r["location_in_file"]): r for r in read_csv(inv_path)} if inv_path.is_file() else {}
    groups = {}
    for r in rows:
        groups.setdefault(r.get("settings_group", ""), []).append((r, inv.get((r.get("local_path"), r.get("location_in_file")), {})))

    def each(values):
        seen = list(dict.fromkeys(" ".join(str(v).split()) for v in values if str(v).strip()))
        return "; ".join(seen) or "not recorded"
    out = ["## Imaging parameters per settings group", "",
           "| Group | Microscope | Objective | Zoom | Laser or light, power | Detector or camera | Exposure | Averaging "
           "| Scan | Pixel size (um) | Z-step (um) | Images |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for g in sorted(groups, key=lambda x: (len(x), x)):
        members = groups[g]
        first, inv0 = members[0]
        parts = [(what, value.lstrip("'"), key) for what, value, key in       # one settings text per group
                 reporter_parts(first.get("settings"), inv0.get("format"), first.get("system"), inv0.get("camera_fields"))]
        cell = lambda *keys: "; ".join(value if what in ("Exposure", "Averaging") else f"{what} {value}"
                                       for what, value, key in parts if key in keys) or "not recorded"
        other = [f"{what} {value}" for what, value, key in parts if key not in ("laser", "light", "gain", "exposure", "averaging")]
        cells = ([
            g or "[group]",
            each(i.get("model") or r.get("system") for r, i in members),
            each(r.get("objective") for r, i in members),
            each(i.get("zoom") for r, i in members),
            cell("laser", "light"), "; ".join(([cell("gain")] if cell("gain") != "not recorded" else []) + other)
            if other else cell("gain"),
            cell("exposure"), cell("averaging"),
            each(i.get("scan_settings") for r, i in members),
            # an uncalibrated file reads as 1 um per pixel, a placeholder (Check the reading says so too)
            each("not calibrated in the file" if NOT_CALIBRATED in (i.get("flags") or "") else r.get("pixel_um")
                 for r, i in members),
            "; ".join(([each(r.get("z_step_um") for r, i in members if _planes(r) > 1)]
                       if any(_planes(r) > 1 for r, i in members) else [])
                      + (["one plane"] if any(_planes(r) <= 1 for r, i in members) else [])),
            str(len(members))])
        out.append("| " + " | ".join(" ".join(c.split()).replace("|", r"\|") for c in cells) + " |")
    return out + ["", "Values as wormscore reads them from each file (Check the reading shows where the microscope "
                      "software shows each one). \"Not recorded\": the file does not hold the value, or wormscore "
                      "does not read it for that format."]


MEASURE_KEYS = ("median_filter_px", "background_ring_gap_um", "background_ring_width_um")


def built_measurement(project, cfg):
    """Review of 1.26.31: (the filter size and ring the build that made the current codes used, from the parameters
    it wrote to log.md; a note when config.json now says otherwise). The draft read them from config.json at
    Unblind, so a hand edit after scoring was reported as what was done. Outlines saved after such an edit are
    measured with the new values, so the note asks the user to check."""
    import json
    import re
    mc = cfg["measurement"]
    now_vals = {k: mc[k] for k in MEASURE_KEYS}
    log_path = Path(project) / "log.md" if project else None
    text = log_path.read_text(encoding="utf-8") if log_path and log_path.is_file() else ""
    built = None
    for section in text.split("\n## "):
        title, _, body = section.partition("\n")
        if not re.fullmatch(r"\S+ \S+ prepare(: images added)?", title.strip()) or "```json\n" not in body:
            continue
        try:
            got = json.loads(body.split("```json\n", 1)[1].split("\n```", 1)[0]).get("measurement", {})
            built = {k: got[k] for k in MEASURE_KEYS}
        except (ValueError, KeyError, AttributeError):
            continue
    if not built or built == now_vals:
        return now_vals, ""
    said = ", ".join(f"{k} {built[k]} -> {now_vals[k]}" for k in MEASURE_KEYS if built[k] != now_vals[k])
    return built, (f" [The measurement settings in config.json were changed after the last Build ({said}): the values "
                   "above are the Build's; outlines saved after the change were measured with the new values. Check "
                   "log.md and say which were used.]")


def _markers_of(cfg):
    """(reporter, identity channel or None, where suggested cells came from) of a merged config, by their names."""
    ident = cfg.get("identity") or None
    names = [ident.get("label", "")] + [x.get("label", "") for x in cfg.get("identity_extra") or []] if ident else []
    return (cfg.get("marker") or {}).get("label", ""), _and(names) if names else None, ident.get("spots_from") if ident else None


def markers_said(markers, others):
    """'reporter GFP, identity channel mCherry', from _markers_of; and where suggested cells came from if the others have the same names."""
    spots = f", suggested cells from the {'reporter' if markers[2] == 'reporter' else 'identity channel'}" if markers[:2] == others[:2] else ""
    return f"reporter {markers[0]}, " + (f"identity channel {markers[1]}" if markers[1] else "no identity channel") + spots


def builds(project):
    """[(minute, title, the settings it was made with, its lines)] of each Build and Add new images in log.md whose settings can be read."""
    import json
    log_path, out = Path(project) / "log.md" if project else None, []
    for section in (log_path.read_text(encoding="utf-8") if log_path and log_path.is_file() else "").split("\n## "):
        head, _, body = section.partition("\n")
        title = head[17:].strip()
        if title not in ("prepare", "prepare: images added") or "```json\n" not in body:
            continue
        try:
            got = json.loads(body.split("```json\n", 1)[1].split("\n```", 1)[0])
            _markers_of(got)[0] or got["marker"]["label"]
        except (ValueError, KeyError, AttributeError, TypeError):
            continue
        out.append((head[:16], title, got, body))
    return out


def built_markers(project, cfg):
    """(cfg with the reporter and identity channel the blind set was built with, those markers if they are not the ones
    in config.json now, those of images added later with other ones), from the parameters Build and Add new images write
    to log.md. The draft described the markers of config.json at Unblind: a marker chosen in Project settings and never
    built with was reported as shown during scoring, and images without it as left out."""
    built, later = None, []
    for _, title, got, _ in builds(project):
        if title == "prepare":
            built, later = got, []
        else:
            later.append(_markers_of(got))
    if built is None:
        return cfg, None, []
    used = _markers_of(built)
    shown = {**cfg, "marker": built["marker"], "identity": built.get("identity"), "identity_extra": built.get("identity_extra") or []}
    return (cfg if used == _markers_of(cfg) else shown), (None if used == _markers_of(cfg) else used), \
        [m for m in dict.fromkeys(later) if m != used]


def built_repeat_fraction(project, cfg):
    """Review of 1.26.31: the share of hidden repeats the build that made the current codes used, from its log.md
    line; the current config's share otherwise (it was always read from the config, which a hand edit changes)."""
    import re
    log_path = Path(project) / "log.md" if project else None
    found = re.findall(r"^- Hidden repeats for scorer consistency: .*?\(repeat_fraction ([0-9.]+) of each genotype",
                       log_path.read_text(encoding="utf-8"), re.M) if log_path and log_path.is_file() else []
    try:
        return float(found[-1]) if found else C.repeat_fraction(cfg)
    except ValueError:
        return C.repeat_fraction(cfg)


def pairs_left_out(n, of, what, codes=()):
    """The draft's words for unblind.left_pairs, "" when there are none."""
    return (f" [{n} of the {of} pairs {'are' if n != 1 else 'is'} left out where {'they have' if n != 1 else 'it has'} an answer the criteria "
            f"no longer have: {what}.]") if n else ""


def reliability_sentences(cfg, n_repeats, reliability, project=None, shown=0, of=0, left=(0, 0, "")):
    """n_repeats: the repeats the agreement rests on. shown: all there are, with those of images a later rule left out.
    of: the included images, given when some were added after the build that drew the repeats. left: unblind.left_pairs."""
    shown = max(shown, n_repeats)
    if not shown:
        return [], []
    blind = (f"To measure scoring consistency, {shown} {f'of the {of} ' if of else ''}included image{'s' if shown != 1 or of else ''} "
             f"{'were' if shown != 1 else 'was'} shown a second time under a new code, mixed among the others "
             f"({round(100 * built_repeat_fraction(project, cfg))}% of each genotype's images"
             f"{' in the set as it was first built' if of else ''}, at least one, chosen at random); "
             "these repeats were not counted in any result. "
             + (f"{shown - n_repeats} of them {'was' if shown - n_repeats == 1 else 'were'} left out by the later exclusion rule, so "
                f"the agreement rests on {n_repeats}. " if shown > n_repeats else ""))
    parts = [f"{stats.measure_said(r['measure'], cfg)} {r['same_answer']}/{r['pairs']} ({r['percent_agreement']}%"
             + (f", {'weighted ' if r['kappa_type'] != 'unweighted' else ''}kappa {r['kappa']}" if r["kappa"] != "" else "")
             + ")" for r in reliability if r["pairs"]]
    stat = [("Agreement between each repeat and its original (same scorer), as percent agreement and Cohen's "
             + ("kappa (linear weights for ordered answers): " if cfg["reliability"].get("call_weights", "linear") == "linear"
                else "kappa (" + ("quadratic weights for neuron calls, linear weights for cells seen"
                                  if cfg["reliability"]["call_weights"] == "quadratic" else
                                  "no weights for neuron calls, linear weights for cells seen") + "): ")
             + "; ".join(parts) + "."
             + (" Because kappa can be low when most animals get the same answer (Feinstein and Cicchetti 1990), "
                "95% bootstrap intervals for kappa, PABAK and Gwet's AC1 are also given in reliability.csv; for "
                "neuron calls the interval that resamples images is the one to report, since the one that resamples "
                "neurons treats the neurons of an image as independent; an interval is left blank where kappa was "
                "undefined (every answer the same) in more than 10% of the 2,000 resamples."
                if cfg["reliability"].get("extra_statistics") else " No confidence interval was computed for kappa.")
             + pairs_left_out(*left)) if parts
            else "[No repeat was scored together with its original.]"]
    return [blind], stat


def second_scorer_sentences(second, between, cfg):
    """Agreement with second scorers, who scored a package of the blind set (no key) on their own."""
    out, met = [], set()
    for s in second:
        # by the package, not the name: two packages for one person each got the numbers of both
        rows = [r for r in between if r["package"] == s["id"] and r["pairs"]]
        again = ", in another package" if s["scorer"] in met else ""
        met.add(s["scorer"])
        when = ("[dates]" if not s["first"] else f"on {s['first']}" if s["first"] == s["last"]
                else f"between {s['first']} and {s['last']}")
        parts = "; ".join(f"{stats.measure_said(r['measure'], cfg)} {r['same_answer']}/{r['pairs']} ({r['percent_agreement']}%"
                          + (f", {'weighted ' if r['kappa_type'] != 'unweighted' else ''}kappa {r['kappa']}"
                             if r["kappa"] != "" else "") + ")" for r in rows)
        # review of 1.26.31: the package's size was given as the number scored
        scored = s.get("n_scored", s["n_package"])
        out.append(f"A second scorer ({s['scorer']}{again}) was given {s['n_package']} of the {f'{s["of"]} ' if s.get('of') else ''}included images "
                   f"({round(100 * s['fraction'])}% of each genotype"
                   f"{' in the set as it was when the package was made' if s.get('of') else ''}, chosen at random) and scored "
                   f"{'all of them' if scored == s['n_package'] else f'{scored} of them'} {when}, blind to genotype, "
                   "from a copy of the coded images without the key, in a different random order and without "
                   "seeing the first scorer's answers"
                   + (", after the primary analysis had been unblinded" if s["after_unblinding"] else "")
                   + ". Results use the first scorer's answers only. Agreement between scorers: "
                   + (parts or "[no image scored by both]") + "." + pairs_left_out(*s.get("left", (0, 0, ""))))
    return out


def dim_sentence(cfg, dim_rows, skipped=0, set_before=True, unmeasured=0):
    k = C.dim_cutoff(cfg)
    if not k:
        return []
    below = sum(r["below_cutoff"] for r in dim_rows if r["call"] in cfg["scoring"]["calls"][:-1])
    n = sum(r["neurons_measured"] for r in dim_rows if r["call"] in cfg["scoring"]["calls"][:-1])
    rule = (("Before scoring, a measured cutoff was recorded" if set_before else
             "A measured cutoff was used [the analysis plan was not recorded before scoring, or changed after it; "
             "state when this cutoff was set]")
            + ": a drawn region was above background if its "
            f"background-subtracted mean in the sharpest plane was at least {k} times the background noise "
            "(1.4826 times the median absolute deviation of the ring in that plane). ")
    if not n:
        return [rule + f"No neuron called {_or(cfg['scoring']['calls'][:-1])} was outlined with a measured "
                "background, so this check could not be made; calls were made by eye."]
    return [rule + "Calls were made by eye and "
            f"not changed; afterwards, {below} of {n} measured neurons called "
            f"{_or(cfg['scoring']['calls'][:-1])} fell below the cutoff (dim_check.csv, by settings group)."
            + (f" {skipped} outlined region{'s' if skipped != 1 else ''} with no measurable background noise "
               "could not be checked." if skipped else "")
            + (f" {unmeasured} region{'s' if unmeasured != 1 else ''} outlined before the cutoff was set "
               f"{'were' if unmeasured != 1 else 'was'} not checked (the noise was not measured)." if unmeasured else "")]


def identity_sentence(cfg):
    """How the identity channel was used, or nothing if the project has none."""
    ident = cfg.get("identity")
    if not ident:
        return []
    rep, lab = cfg["marker"]["label"], ident["label"]
    where = (f"Suggested cell positions were found on the {lab} channel, and the {rep} reporter was measured in "
             f"those regions, so cells were located without using the reporter being scored."
             if ident["spots_from"] == "identity" else
             f"Suggested cell positions were found on the {rep} reporter.")
    missing = (f"Images without a {lab} channel were excluded." if ident["required"]
               else f"Images without a {lab} channel were kept and scored on the {rep} reporter alone.")
    return [f"A second marker, {lab}, labelled the cells independently of the {rep} reporter and could be shown "
            f"during scoring alone or with the reporter; it was displayed with each image scaled on its own, so its "
            f"brightness could not hint at the genotype, and it was never measured. {where} {missing}"]


def criteria_sentence(cfg, project):
    from .criteriafile import methods_sentence
    try:
        return methods_sentence(cfg, project)
    except ValueError:      # criteria the builder cannot check (written by hand): no checksum
        return ""


def practice_sentence(project):
    """The practice sets recorded with Add a practice result, or "" (the Methods then read as before)."""
    from .practice import methods_sentence
    return methods_sentence(project)


def bleed_sentence(project):
    """The bleed-through measured on single-label controls (1.20.0), or "" (the Methods then read as before)."""
    from .bleed import methods_sentence
    return methods_sentence(project)


def flat_field_sentence(project, cfg):
    """The flat-field correction made before scoring (1.21.0), or "" (the Methods then read as before)."""
    from .flatfield import methods_sentence
    return methods_sentence(project, cfg)


def autofluor_paragraph(project, counted=None):
    """The gut autofluorescence check (1.22.0), or "" if it was not run (the Methods then read as before)."""
    from .autofluor import methods_sentence
    return methods_sentence(project, counted)


def interim_sentence(project):
    """The interim looks taken during scoring (1.17.0), or "" (the Methods then read as before)."""
    from .interim import methods_sentence
    return methods_sentence(project)


def results_rest_on(n_included, counted, left_out, reasons, late_excluded=None):
    """How many of the included images the results rest on, and why the others are not in them; "" when all are.
    The draft gave only the number included, also when images were scored as not usable or never scored."""
    if counted is None or len(counted) == n_included:
        return ""
    left_out, late = left_out or {}, sum((late_excluded or {}).values())
    why = [f"{left_out['unusable']} scored as not usable ({reasons})" if left_out.get("unusable") else "",
           f"{left_out['unscored']} not scored" if left_out.get("unscored") else "",
           f"{left_out['not_counted']} set not to count" if left_out.get("not_counted") else "",
           f"{late} left out by the later exclusion rule" if late else ""]
    return f" The results rest on {len(counted)} of the {n_included} included images: {_and([x for x in why if x])}."


RANGES = {"full": "Standard", "enhanced": "Enhanced", "faint": "Extra bright"}


def _marks(project):
    from .pipeline import blind_set_marks
    return blind_set_marks(project)


def shown_range(rows, had=None):
    """The brightness range the images were shown at, from the view recorded with each score. had: how many the blind set
    was built with (2 or 3), which says how many the scorer could switch between; a score saved with one that is not
    there any more is still named."""
    seen = Counter(RANGES[r["score_display_preset_when_saved"]] for r in rows or ()
                   if r.get("score_display_preset_when_saved") in RANGES)
    count = max(had or 0, len(seen))
    if len(seen) < 2:
        # named only when every score holds its view
        return "the same fixed brightness range" + (
            f" ({next(iter(seen))} when each score was saved)" if seen and sum(seen.values()) == len(rows) else "")
    return (f"the same {'two' if count == 2 else 'three'} fixed brightness ranges, between which the scorer could switch ("
            + _and([f"{n} score{'s were' if n != 1 else ' was'} saved with {name} shown" for name, n in sorted(seen.items())]) + ")")


def centre_rule(project, rows):
    """True or False: the outline rule of the blind set (server.roi_mask), None when no cell was drawn by hand
    (an accepted suggestion has its own pixels)."""
    from .pipeline import blind_set_marks
    drawn = any(v == "drawn" for r in rows or () for k, v in r.items() if k.endswith("_roi_source"))
    return blind_set_marks(project)["centre"] if drawn else None


def cells_outlined(cfg, rows):
    """(outlined neurons, images with one) among the images the results rest on."""
    n = [sum(1 for i in range(1, len(cfg["scoring"]["neurons"]) + 1) if r.get(f"n{i}_roi_source")) for r in rows]
    return sum(n), sum(1 for x in n if x)


def outlined_genotypes(cfg, rows):
    """How many genotypes have an outlined cell: with one, no brightness was compared. None: not known."""
    if rows is None:
        return None
    return len({r.get("genotype") for r in rows if any(r.get(f"n{i}_roi_source") for i in range(1, len(cfg["scoring"]["neurons"]) + 1))})


def neuron_order_sentence(cfg):
    """Which cell each numbered neuron was, or that the numbers are the scorer's own order."""
    names, said = cfg["scoring"]["neurons"], C.neuron_order(cfg)
    if len(names) > 1 and said:
        return f"The neurons ({_and(names)}) were told apart by this written rule: \"{said}\"{'' if said[-1:] in '.!?' else '.'} "
    if C.only_numbered(cfg):
        return (f"The scoring criteria did not say which cell was {_or(names)}, so the numbers are the order the scorer "
                "chose. ")
    return ""


def click_sentence(cfg, rows, used_mc):
    """How regions found from a click were made (measure.cell_at), when some were (1.30.0), with how many of each kind."""
    from . import measure as M
    made = [v for r in rows or () for i in range(1, len(cfg["scoring"]["neurons"]) + 1) if (v := r.get(f"n{i}_roi_source"))]
    n = sum(v == "click" for v in made)
    if not n:
        return ""
    drawn = sum(v == "drawn" for v in made)
    others = [f"{k} {said}" for k, said in ((drawn, "drawn by hand"), (len(made) - n - drawn, "accepted from suggested spots")) if k]
    r_in, r_out = used_mc["spot_ring_um"]
    return (f"{'The region was' if n == len(made) == 1 else 'All regions were' if n == len(made) else f'{n} of the {len(made)} regions ' + ('was' if n == 1 else 'were')} "
            "found by wormscore from the scorer's click on the cell"
            + (f" ({_and(others)})" if others else "") + ": every connected pixel at least half as high above the local background "
            f"(the median of a ring {r_in:g} to {r_out:g} um away) as the cell's brightest part, on the image smoothed with a "
            f"Gaussian of {M.CLICK_EDGE_UM:g} um; a cell touching another was divided from it at the narrowing or the dip in "
            "brightness between them, and processes thinner than half the cell body were left out. ")


def region_sentences(cfg, rows, used_mc, mc_note, centre=None):
    """How outlined cells were measured. Written only when some were: the draft described a measurement also
    when no cell had been outlined."""
    cells, images = cells_outlined(cfg, rows) if rows is not None else (None, None)
    if cells == 0:
        return "No cell was outlined in the images the results rest on, so no brightness of a cell is reported."
    px = used_mc["median_filter_px"]
    return ("For each scored region, background was the median of a ring starting "
            f"{used_mc['background_ring_gap_um']} um outside the region and {used_mc['background_ring_width_um']} um wide, "
            "excluding other regions. "
            + ("" if centre is None else "A pixel belonged to a drawn region if its centre was inside the line. " if centre else
               "Pixels under the line of a drawn region were counted as part of it. ")
            + click_sentence(cfg, rows, cfg["measurement"])       # a click comes after the build, so the ring is the config's
            # until 1.32.1 the draft said that each plane was median-filtered, and nothing of the values being from the unfiltered
            # image: who measured again as it was written got up to 8% less for a small cell (measure.measure_region)
            + "Reported values are the background-subtracted mean in the sharpest plane "
            "and the background-subtracted sum over all planes, both from the unfiltered image; saturated pixels were counted. "
            f"The sharpest plane was the one with the region's highest mean after a median filter ({px} x {px} pixels)."
            + ("" if outlined_genotypes(cfg, rows) == 1 else
               " Brightness was compared only between images taken on the same microscope with the same settings.") + mc_note
            + (f" Regions were outlined for {cells} neuron{'s' if cells != 1 else ''} in {images} of the {len(rows)} images "
               "in the results." if rows is not None and images < len(rows) else ""))


def questions_sentence(cfg, rows=None):
    """1.26.31: everything asked besides the calls (the count for each image, each neuron's side and extra
    questions, each side's and the animal's questions, the confidence), with the answers offered, and which of
    them a planned outcome tests; every answer is counted in question_answers.csv. Until then the draft left
    them out, though ARRIVE 2.0 asks for every outcome assessed."""
    sc = cfg["scoring"]
    name = lambda q: '"' + (q.get("label") or q["id"]) + '"'
    asked = lambda q: f"{name(q)} ({_or(q['options']) if q.get('options') else 'a number'})"
    said = []
    # the side is optional on the page ("side ?"), so it is named only when some were given
    sides = [r.get(f"score_n{i}_side") for r in rows or () for i in range(1, len(sc["neurons"]) + 1)]
    given = sum(1 for s in sides if s and s != "unknown")
    side = f"gave its side ({_or(sc['sides'])}" + (f"; given for {given} of {len(sides)}" if 0 < given < len(sides) else "") + ")" if sc.get("sides") else ""
    neuron = ([side] if side and (rows is None or given) else [])         + ([f"answered {_and([asked(q) for q in sc['neuron_questions']])}"] if sc["neuron_questions"] else [])
    if neuron:
        said.append(f"For each neuron the scorer also {' and '.join(neuron)}.")
    for who, qs in (("For each side", sc.get("side_questions") or []), ("Once per animal", sc.get("animal_questions") or [])):
        if qs:
            said.append(f"{who} the scorer answered {_and([asked(q) for q in qs])}.")
    count = sc.get("count_question") or {}
    conf = f"a confidence ({_or(stats.CONFIDENCE['options'])})"
    said.append(f"For each image the scorer counted {asked(count)} and gave {conf}." if count.get("options")
                else f"For each image the scorer gave {conf}.")
    every = sc["neuron_questions"] + (sc.get("side_questions") or []) + (sc.get("animal_questions") or [])
    tested = [q for q in every if q["id"] in stats.tested_questions(cfg)]
    said.append("All of these answers were counted by genotype (question_answers.csv)"
                + (f"; only {_and(map(name, tested))} {'was' if len(tested) == 1 else 'were'} also tested (see Statistics)."
                   if tested else " and not tested."))
    # "For each neuron the scorer also answered" was also said of a question that may be skipped and was
    for q in every:
        blank, asked_of, kind = left_empty(cfg, q["id"], rows or [])
        if blank:
            said.append(f"{name(q)} was left unanswered for {blank} of {asked_of} {kind}s.")
    return " ".join(said) + " "


def left_empty(cfg, qid, rows):
    """(how many neurons, sides or animals have no answer to this question, how many it was asked for, "neuron", "side" or "animal").
    A neuron whose call skips the question was not asked."""
    blank = asked = 0
    what = ""
    for q, kind, _, col in stats.answered_questions(cfg):
        if q["id"] != qid or kind == "image":
            continue
        what = kind
        skip = set(q.get("skip_when_calls") or []) if kind == "neuron" else set()
        call = col.replace("score_n", "").split("_")[0] if skip else ""
        for r in rows:
            if skip and r.get(f"score_n{call}_call") in skip:
                continue
            asked += 1
            blank += not (r.get(col) or "").strip()
    return blank, asked, what


def _saturation_sentence(rows):
    from .saturation import methods_sentence
    return methods_sentence(rows or [])


def _and(items):
    items = list(items) or ["[none]"]
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def definitions_sentence(cfg):
    """How the scorer was shown what each answer means, or "" when no answer had its own definition."""
    from .scoreform import definition_counts
    n_text, n_img = definition_counts(cfg)
    if not (n_text or n_img):
        return ""
    cats = lambda n: f"{n} answer categor{'y' if n == 1 else 'ies'}"
    said = " and ".join(x for x in (f"a written definition for {cats(n_text)}" if n_text else "",
                                     f"a reference image for {cats(n_img)}" if n_img else "") if x)
    return (f"While scoring, the scorer could look up {said} on the scoring page; the definitions and a checksum of each image "
            "were recorded in the project log with the scoring criteria. ")


def late_plan_sentence(project, cfg, tests):
    """1.21.2: the analysis plan changed in the app after scoring began, with the reason; "" otherwise."""
    from . import analysis
    if not any(t.get("set_before_scoring") == analysis.CHANGED_STATUS for t in tests):
        return ""
    when, why = analysis.recorded_change(project, cfg) or ("", "")
    return (f" The analysis plan was changed after scoring began{' (' + when[:10] + ')' if when else ''}"
            + (f", because {why.rstrip('.')}" if why else "")
            + "; the tests were therefore not set in advance and are reported as exploratory.")


AS_BEFORE = "After the last of these changes the neurons, answers, questions and what counts as a defect were again those recorded before scoring."


def form_sentences(cfg, form_status, form_changes=()):
    """The primary outcome and whether the score form was locked (nothing for older forms that match)."""
    out = []
    primary = cfg["unblinding"].get("primary_outcome")
    if form_status == "changed":
        out.append("The scoring criteria were changed after scoring began, so no statistical test was run and only "
                   "descriptive results are reported.")
    elif form_status.startswith("NO"):
        out.append("[The scoring criteria were not recorded in the project log before scoring began; say how the "
                   "questions were fixed in advance.]")
    for when, why, wording in form_changes:
        # bracketed for the author: say what changed and how it affects the results
        out.append(f"[On {when[:10]} the scoring criteria were changed after scoring began "
                   f"({'wording only; the planned tests still ran' if wording else 'beyond wording'}). Reason recorded: "
                   f"{why or 'none given'}. Describe what changed and how it affects the results.]")
    if form_status == "yes" and not all(wording for _, _, wording in form_changes):          # a change that was taken back
        out.append(AS_BEFORE)
    if primary:
        name = "the neuron calls" if primary == "calls" else f"\"{primary}\""
        out.append(f"The primary outcome, named before scoring and recorded with the scoring criteria, was {name}; "
                   "all other tests are secondary.")
    return out


def browsed_sentence(project):
    """[sentence, table row] when images were viewed with genotypes visible before coding (Browse
    images), else []. ARRIVE 2.0 item 5 asks who knew the groups at each stage."""
    from .browse import BROWSED, browsed_how, browsed_summary
    b = browsed_summary(project)
    if not b:
        return []
    n, _, first, last = b
    tools, shown = browsed_how(project)
    span = f"on {first}" if first == last else f"between {first} and {last}"
    imgs = f"{n} image{'s were' if n != 1 else ' was'}"
    return [f"Before the images were coded, {imgs} viewed with {shown} visible {span} "
            f"(wormscore {tools}; each is listed in outputs/{BROWSED}) [state why, for example to check "
            "image quality and set the scoring criteria].",
            f"| Before coding | {imgs} viewed with {shown} visible (outputs/{BROWSED}) |"]


def wider_than_frame(project, cfg, key_rows):
    """Review of 1.26.31: the coded images wider than the scoring page's frame (frame_px x display_um_per_px,
    188 um by default). The page shrinks such an image to fit the window, so it is not shown at the common
    scale. From inventory.csv (width and pixel size); 0 without one."""
    from .files import read_csv
    inv_path = Path(project) / "outputs" / "inventory.csv"
    if not inv_path.is_file():
        return 0
    frame = cfg["display"]["frame_px"] * cfg["display"]["display_um_per_px"]
    inv = {(r.get("local_path"), r.get("location_in_file")): r for r in read_csv(inv_path)}
    n = 0
    for r in key_rows:
        if r.get("repeat_of"):
            continue
        i = inv.get((r.get("local_path"), r.get("location_in_file")), {})
        try:
            n += float(i.get("width") or 0) * float(i.get("pixel_um") or r.get("pixel_um") or 0) > frame * 1.0001
        except ValueError:
            continue
    return n


def frame_sentence(project, cfg, key_rows):
    n = wider_than_frame(project, cfg, key_rows)
    if not n:
        return ""
    d = cfg["display"]
    return (f"Images were drawn at a common scale of {d['display_um_per_px']:g} um per screen pixel in a frame "
            f"{d['frame_px'] * d['display_um_per_px']:g} um wide; {n} image{'s' if n != 1 else ''} wider than the frame "
            f"{'were' if n != 1 else 'was'} scaled down to fit it, so {'they were' if n != 1 else 'it was'} shown smaller "
            "than the others. ")


def kept_below_minimum(project, cfg, key_rows):
    """1.26.23: ". N coded images have an objective below the minimum magnification ... " when a build kept
    them (inclusion.include_reason: the minimum applies when images are coded; a TCS SP5 file's objective was
    read only from 1.26.23). Only in a project scanned by 1.26.23 or later, so others report as before."""
    from .flatfield import lasaf_from_scan
    from .inclusion import below_minimum
    n = sum(1 for r in key_rows if not r.get("repeat_of") and below_minimum(r.get("objective"), cfg))
    if not n or not lasaf_from_scan(project):
        return ""
    many = n != 1
    return (f". {n} coded image{'s have' if many else ' has'} an objective below the minimum magnification "
            f"({cfg['inclusion']['min_objective_magnification']}x): {'their' if many else 'its'} objective was read, or "
            f"the minimum raised, only after {'they were' if many else 'it was'} coded, and {'they' if many else 'it'} "
            f"kept {'their codes' if many else 'its code'}")


def late_when_phrase(when, first_unblinding=""):
    """Review of 1.26.31: when an exclusion rule that left out coded images was added (unblind.rule_added)."""
    revealed = "the genotypes were first revealed" + (f" on {first_unblinding}" if first_unblinding else "")
    return {("before", "before"): "after coding, before scoring began",
            ("after", "before"): "after scoring began, before the genotypes were first revealed",
            ("after", "after"): f"after {revealed}, so not blind to genotype",
            ("?", "before"): "after coding [state whether before or after scoring began]",
            ("after", "?"): f"after scoring began [state whether before or after {revealed}]",
            }.get(tuple(when), f"after coding [state whether before or after scoring began and {revealed}]")


def genotype_change_phrase(changes, first_unblinding="", new_names=None, same_plan=True, only_names=None, named_only=()):
    """Review of 1.26.31: ". After scoring began, the genotype rules were changed and N images were assigned
    another genotype on DATE because REASON, before the genotypes were first revealed (...)", one clause per
    change (unblind.genotype_changes); "" when there was none, so other projects read as before.
    new_names: {old: new} of genotypes of the analysis plan of which only the name changed (analysis.renamed_since).
    same_plan: the plan was not changed otherwise. only_names: the same for genotypes the plan does not name.
    named_only: the codes of all their images."""
    if not changes:
        return ""
    parts = []
    for d, why, after, codes in changes:
        n = len(codes)
        parts.append((f"the genotype of {n} image{'s' if n != 1 else ''} got another name" if named_only and set(codes) <= set(named_only) else
                      f"{n} image{'s were' if n != 1 else ' was'} assigned another genotype") + f" on {d or '[date]'} "
                     + (f"because {why.rstrip('.')}" if why else "[reason]")
                     + (f", after the genotypes had first been revealed on {first_unblinding or '[date]'}" if after
                        else ", before the genotypes were first revealed"))
    return (". After scoring began, the genotype rules were changed and " + "; ".join(parts)
            + " (merged.csv, column genotype_changed_after_scoring)"
            + (f"; {_and([f'{a} was only given the name {b}' for a, b in sorted(new_names.items())])}"
               + (", so the tests planned before scoring are the same" if same_plan else "") if new_names else "")
            + (f". Only the name changed: {_and([f'{a} is now called {b}' for a, b in sorted(only_names.items())])}" if only_names else ""))


def statement(project, cfg, n_included, n_excluded, history, n_scored, tests, outcome_tests=(),
              interaction_tests=(), added=(), key_rows=(), excluded_rows=(), reliability=(), n_repeats=0,
              dim_rows=(), dim_skipped=0, dim_unmeasured=0, second_scorers=(), between=(), form_status="yes", rank_tests=(), rel_left=(0, 0, ""),
              form_changes=(), late_excluded=None, after_unblinding=(0, "", ""), genotype_changes=(), first_unblinding="",
              tests_run=True, plan_status="", repeats_scored=0, rank_tables=(), outcome_tables=(), wild_type=None, same_animal=(0, 0),
              saturation=(), day_sentence="", counted=None, left_out=None, unusable_reasons="", behind=(0, ""),
              replaced=0, outlined_late=(0, ""), other_channel=(), no_neuron=(0, "", "", ""), repeats_shown=0, new_names=None, scored_on=(),
              same_plan=True, listed_otherwise=(), other_image=(0, ""), only_names=None, named_only=()):
    """added: (date, number of images, whether scoring had begun) for each batch added to an existing key.
    key_rows, excluded_rows: for the table of images per genotype and microscope.
    reliability, n_repeats: agreement of hidden repeats. repeats_shown: all of them, also of images left out later. rel_left:
    unblind.left_pairs of them.
    after_unblinding: (codes scored late, the day, "3 images and 1 hidden repeat"). dim_rows: the measured check of calls.
    counted: the images the results rest on. left_out, unusable_reasons: how many included images they leave out, and why.
    behind: (images, which answers) with saved answers the criteria no longer have. replaced: images whose file holds
    another image now than when they were coded. outlined_late: (codes, in words) outlined, or whose outlines were changed,
    after the genotypes were first revealed. other_channel: (codes, in words, channel) whose outlines were measured on another
    channel than the reporter the blind set was last built with; scored_on: the same for scores. no_neuron: (codes, in words,
    names, what to do) with outlines of a neuron the criteria do not have. listed_otherwise: what is said of the images scored or outlined
    before an earlier version changed the neurons (older_neurons.sentences). other_image: (codes, in words) scored or outlined while another image was shown."""
    b = cfg["blinding"]
    who = lambda k, default: b.get(k) or default
    mc, sc = cfg["measurement"], cfg["scoring"]
    used_mc, mc_note = built_measurement(project, cfg)
    shown, _, added_with = built_markers(project, cfg)
    from .files import local_time
    saved = sorted(local_time(r["saved"])[:10] for r in history if r.get("saved"))
    span = ("[dates]" if not saved else f"on {saved[0]}" if saved[0] == saved[-1]
            else f"between {saved[0]} and {saved[-1]}")
    calls = sc["calls"][:-1] and f"{', '.join(sc['calls'][:-1])} or {sc['calls'][-1]}" or sc["calls"][0]
    imaging = {"yes": "The person who imaged the animals knew their genotype.",
               "no": "The person who imaged the animals did not know their genotype."}.get(
        str(b.get("imager_knew_genotype", "")).lower(),
        "[State whether the person who imaged the animals knew their genotype.]")
    ref = cfg["unblinding"]["reference_genotype"]
    rel_blind, rel_stat = reliability_sentences(cfg, n_repeats, reliability, project, repeats_shown, n_included if added else 0, rel_left)
    from . import analysis
    weights = analysis.weights_change(project, cfg, history) if (reliability or second_scorers) else None
    if weights:         # review of 1.26.31 (Cohen 1968, p. 215: weights are set before the data are collected)
        rel_stat = rel_stat + [f"[The kappa weights for neuron calls were changed after scoring began, from {weights[0]} "
                               f"to {weights[1]}; say why.]"]
    looked = browsed_sentence(project)
    gut = autofluor_paragraph(project, None if counted is None else {r["code"]: r["genotype"] for r in counted})
    params = imaging_table(project, key_rows)       # not `imaging`: that is the sentence above
    lines = [
        "# Methods text (draft; check every statement before use)",
        "",
        "**Blinded scoring.** "
        f"{imaging} " + "".join(x + " " for x in looked[:1]) + f"Images were then coded and scored blind with {software_phrase(project)} "
        "(https://github.com/arjunkai/wormscore). Inclusion rules were set before "
        + ("scoring" if all(w == ("before", "before") for _, w in (late_excluded or {})) else "the images were coded")
        + f" and applied without regard to genotype: {n_included} of {n_included + n_excluded} images were included"
        + (" (the reason for each exclusion is listed in excluded.csv)" if n_excluded else "")
        + (". After the images were coded, " + "; ".join(
            f"{n} image{'s were' if n != 1 else ' was'} left out because {why.rstrip('.') or '[reason]'}, by an "
            f"exclusion rule added {late_when_phrase(when, first_unblinding)}"
            for (why, when), n in sorted(late_excluded.items())) if late_excluded else "")
        + kept_below_minimum(project, cfg, key_rows)
        + genotype_change_phrase(genotype_changes, first_unblinding, new_names, same_plan, only_names, named_only)
        + (f". [The file{'s' if replaced != 1 else ''} of {replaced} coded image{'s' if replaced != 1 else ''} "
           f"hold{'' if replaced != 1 else 's'} another image now than when {'they were' if replaced != 1 else 'it was'} coded, or "
           f"{'have' if replaced != 1 else 'has'} another name (summary.txt names them): check their genotypes before you "
           "report these results]" if replaced else "")
        + f". On {coded_date(project)}, "
        f"{who('coded_by', '[name]')} assigned every included image a random code; the key linking codes to "
        "files and genotypes was kept in a separate folder that the scoring software does not read. "
        + "".join(f"{n} image{'s' if n != 1 else ''} added on {d}{', after scoring had begun,' if any(late) else ''} received new codes after the existing ones, "
                  "shuffled among themselves, without changing any existing code. " for d, n, *late in added)
        + "".join(rel_blind)
        + f"{who('scored_by', '[name]')} scored the coded images {span}, seeing no file names, genotypes or "
        "brightness measurements, with every image from the same microscope shown at "
        f"{shown_range(counted, 3 if _marks(project)['faint'] else 2)}. " + frame_sentence(project, cfg, key_rows) + f"Each neuron was called {calls}; "
        f"{' or '.join(sc['defect_calls'])} counted as affected. " + neuron_order_sentence(cfg) + questions_sentence(cfg, counted) + definitions_sentence(cfg) + criteria_sentence(cfg, project) + practice_sentence(project) + interim_sentence(project) + bleed_sentence(project) + "Codes were "
        # review of 1.26.31: unblinding again wrote that day as the day the codes were linked back
        + (f"first linked back to genotypes on {first_unblinding}; these results were computed again on "
           f"{dt.date.today():%Y-%m-%d}" if first_unblinding else f"linked back to genotypes on {dt.date.today():%Y-%m-%d}")
        + f", after {n_scored} image{'s' if n_scored != 1 else ''}"
        + (f" (and {repeats_scored} hidden repeat{'s' if repeats_scored != 1 else ''})" if repeats_scored else "")
        + " had been scored."
        # 1.26.4: scores saved after the genotypes were first revealed
        + (f" [{after_unblinding[2]} {'were' if after_unblinding[0] != 1 else 'was'} scored, or had "
           f"{'their' if after_unblinding[0] != 1 else 'its'} score changed, after the genotypes were first revealed on "
           f"{after_unblinding[1]}; those scores were not blind (merged.csv, column score_saved_after_unblinding). "
           "Say so, and report them separately.]" if after_unblinding[0] else "")
        + "".join(f" [{said} {'were' if n != 1 else 'was'} scored while the {channel} channel was shown, before the reporter was changed and "
                  f"the blind set was built again (merged.csv, column calls_given_on). Say so, and report {'them' if n != 1 else 'it'} separately.]"
                  for n, said, channel in scored_on)
        + results_rest_on(n_included, counted, left_out, unusable_reasons, late_excluded),
        "",
        "**Measurement.** "
        + flat_field_sentence(project, cfg)
        + "".join(x + " " for x in identity_sentence(shown))
        + (f"[Images added later were coded with other markers ({'; '.join(markers_said(m, _markers_of(shown)) for m in added_with)}): say which images "
           "were shown with which.] " if added_with else "")
        + region_sentences(cfg, counted, used_mc, mc_note, centre_rule(project, counted))
        + "".join(f" [The cells of {said} were measured on the {channel} channel, before the reporter was changed "
                  "and the blind set was built again (merged.csv, column outlines_measured_on). Save their outlines again to "
                  "measure them on the reporter, or say so.]" for _, said, channel in other_channel)
        + (f" [{no_neuron[1]} {'have' if no_neuron[0] != 1 else 'has'} outlines named {no_neuron[2]}, which the scoring criteria do "
           f"not have, so their brightness is not in these results.{no_neuron[3] and no_neuron[3] + '.'}]" if no_neuron[0] else "")
        + (f" [{other_image[1]} {'were' if other_image[0] != 1 else 'was'} scored or outlined while another image was shown. Score and outline "
           f"{'them' if other_image[0] != 1 else 'it'} again (summary.txt).]" if other_image[0] else "")
        + "".join(f" [{said}]" for said in listed_otherwise)
        + (f" [Cells of {outlined_late[1]} were outlined, or their outlines changed or removed, after the "
           f"genotypes were first revealed on {first_unblinding}; those regions were not blind (merged.csv, column "
           "outlined_after_unblinding). Say so, and report their brightness separately.]" if outlined_late[0] else "")
        # 1.27.0: how many spots and regions reached the detector maximum, by settings group and genotype
        + "".join(" " + x for x in [_saturation_sentence(saturation), day_sentence] if x)
        + "".join(" " + x for x in dim_sentence(cfg, dim_rows, dim_skipped, set_before=plan_status == "yes", unmeasured=dim_unmeasured)),
        "",
        "**Statistics.** "
        # review of 1.26.31: the summary warned about animals with two counted images; the draft did not
        + ("Each animal was one image and the unit of analysis. " if not same_animal[0] else
           f"Each animal was meant to be one image and the unit of analysis, but {same_animal[0]} animal"
           f"{'s' if same_animal[0] != 1 else ''} had more than one image counted ({same_animal[1]} images at the same "
           f"stage position in one file), so {'they' if same_animal[0] != 1 else 'it'} counted more than once [say why, "
           "or count one image per animal]. ")
        + "Penetrance was the share of animals with at "
        "least one affected neuron. "
        + " ".join(x for x in definition_sentences(cfg) + [fisher_sentence(cfg, tests, tests_run)]
                   + (["No statistical test was run: the analysis plan in config.json differs from the one recorded in "
                       "the project log before scoring began, so only descriptive results are reported."]
                      if plan_status == "changed" else [])
                   + outcome_sentences(cfg, outcome_tests, tests_run, outcome_tables) + ranks.methods_sentences(cfg, rank_tests, tests_run, rank_tables)
                   + interaction_sentence(cfg, interaction_tests, tests_run, wild_type)
                   + rel_stat + second_scorer_sentences(second_scorers, between, cfg) if x)
        + (" The analysis plan (definitions, comparisons, test direction, cross-microscope measures and "
           "interaction model) was recorded in the project log before scoring began."
           if C.analysis_plan(cfg) and all(t.get("set_before_scoring") == "yes"
                                           for t in list(tests) + list(interaction_tests)) and
           (tests or interaction_tests) else "")
        + (f" [{behind[0]} image{'s were' if behind[0] != 1 else ' was'} scored with answers that the scoring criteria no "
           f"longer have: {behind[1]}. No share of affected animals is given for the genotypes of such images. Change the "
           "criteria back, or score them again, before you report these results.]" if behind[0] else "")
        + "".join(" " + x for x in form_sentences(cfg, form_status, form_changes))
        + late_plan_sentence(project, cfg, list(tests) + list(interaction_tests)),
        "",
        *([gut, ""] if gut else []),     # 1.22.0, if it was run
        *([f"**Limitations.** {' '.join(cfg['unblinding']['methods_notes'])}", ""]
          if cfg["unblinding"].get("methods_notes") else []),
        "## Images per genotype and microscope",
        "",
        *images_table(key_rows, excluded_rows, {s.get("name"): s["note"] for s in cfg["sources"] if s.get("note")},
                      microscope_models(project), counted),
        "",
        *([*params, ""] if params else []),
        "## Who knew the genotype at each stage (ARRIVE 2.0 item 5)",
        "",
        "| Stage | Blinded? |",
        "|---|---|",
        f"| Imaging | {imaging} |",
        *looked[1:],
        f"| Coding | {who('coded_by', '[name]')} ran the coding step; codes were random (seed kept in the key) |",
        f"| Scoring (outcome assessment) | Blind: {who('scored_by', '[name]')} saw coded images only"
        + (f", except {after_unblinding[2]} scored or changed after the genotypes were "
           "revealed" if after_unblinding[0] else "") + " |",
        "| Analysis | Measurements were computed automatically and joined to genotypes only at unblinding"
        + (f"; the cells of {outlined_late[1]} were outlined, or their outlines changed, after "
           "the genotypes were revealed, so not blind" if outlined_late[0] else "") + " |",
    ]
    return "\n".join(lines) + "\n"
