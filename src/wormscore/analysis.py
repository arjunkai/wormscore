"""Analysis settings in Project settings (1.15.0): the reference genotype and the share of hidden repeats.

They are recorded and locked the way the scoring criteria are:
- Each save in Project settings, each Build blind set and the first score write them to log.md; the
  last record before the first score is the one unblinding checks.
- From the first score (or once a second-scorer package exists) the app refuses to change them. A
  change made by hand in config.json is caught at unblinding: no planned test runs.

The reference genotype decides which pairs of genotypes are tested, but it was never part of the
recorded analysis plan (config.analysis_plan), so it gets its own line, "Reference genotype set before
scoring". Projects that scored before this line existed have none, and are checked as before.

The share of hidden repeats decides the codes, so it is used when the blind set is built. Changing it
once a blind set exists is only saved together with a rebuild with new codes (allowed before scoring),
so the blind set and the Methods draft never disagree about it.
"""
import json
from pathlib import Path

from . import config as C

REF_LOG = "Reference genotype set before scoring: "
# 1.21.2: a change made in the app after scoring began, with a reason. Unblinding then runs the tests on
# the new plan, marked as not set before scoring (exploratory); a hand edit of config.json still runs none.
CHANGE_TITLE = "analysis settings changed after scoring began"
REASON_LOG = "Reason given: "
PLAN_AFTER_LOG = "Analysis plan after this change: "
REF_AFTER_LOG = "Reference genotype after this change: "
CHANGED_STATUS = "no: changed after scoring began"
# A genotype given another name after scoring began: the plan names the same animals, so it is still the plan set before
# scoring. {old name: new name}, written with the changed rule.
RENAMED_LOG = "Genotype names changed, and the analysis plan follows them: "
REPEAT_CHOICES = (0, 0.05, 0.1, 0.15, 0.2, 0.25)


def with_names(plan, names):
    """An analysis plan (config.json's "unblinding", or a record of the plan, the interaction test or the reference genotype)
    with genotypes' new names, {old: new}."""
    if isinstance(plan, str):
        return names.get(plan, plan)
    to = lambda g: names.get(g, g) if isinstance(g, str) else g
    return {k: to(v) if k in ("reference_genotype", "single_a", "single_b", "double")
            else [[to(g) for g in pair] for pair in v] if k == "comparisons" and v
            else with_names(v, names) if k == "interaction" and v else v for k, v in plan.items()}


def named(plan):
    """The genotypes a plan names."""
    ia = plan.get("interaction") or {}
    return {g for g in [plan.get("reference_genotype"), *(g for pair in plan.get("comparisons") or [] for g in pair),
                        *(ia.get(k) for k in ("single_a", "single_b", "double"))] if g}


def follow_names(raw, names):
    """(raw with the plan's genotypes under their new names, the names it follows). A new name the plan already uses for
    other animals is not followed: the plan would compare a genotype with itself."""
    used = named(raw.get("unblinding") or {})
    names = {a: b for a, b in names.items() if a in used and b not in used}
    return ({**raw, "unblinding": with_names(raw["unblinding"], names)} if names else raw), names


def recorded_plan(project, first_score, prefix):
    """files.recorded for the analysis plan or the reference genotype, with the names genotypes were given since."""
    from .files import recorded_then
    rec, later = recorded_then(Path(project), first_score, prefix, RENAMED_LOG)
    if rec is None or not later:
        return rec
    try:
        plan = json.loads(rec)
        for names in later:
            plan = with_names(plan, json.loads(names))
        return json.dumps(plan, sort_keys=True)
    except (ValueError, AttributeError):          # a line somebody edited: the record as it stands
        return rec


def renamed_since(project, cfg, history):
    """{old name: name now} of the genotypes of the plan that got another name after scoring began."""
    from .files import local_time, recorded_then
    first = min((local_time(r["saved"]) for r in history if r.get("saved")), default="")
    out = {}
    for line in recorded_then(Path(project), first, REF_LOG, RENAMED_LOG)[1]:
        try:
            names = json.loads(line)
        except ValueError:
            continue
        now = set(out.values())
        out = {a: names.get(b, b) for a, b in out.items()} | {a: b for a, b in names.items() if a not in now}
    used = named(cfg["unblinding"])
    return {a: b for a, b in out.items() if a != b and b in used}


def ref_record(cfg):
    """The reference genotype as log.md records it: a JSON string, "" for every pair."""
    return json.dumps(cfg["unblinding"]["reference_genotype"] or "")


def unlock_reason(body):
    """The reason typed for changing the settings after scoring began, or ""."""
    r = (body or {}).get("unlock_reason")
    return " ".join(r.split())[:MAX_TEXT] if isinstance(r, str) else ""


def change_log_lines(cfg, reason):
    """log.md lines for a change made after scoring began: the reason and the plan it leads to."""
    return [REASON_LOG + reason, PLAN_AFTER_LOG + json.dumps(C.analysis_plan(cfg), sort_keys=True),
            REF_AFTER_LOG + ref_record(cfg)]


def recorded_change(project, cfg):
    """(date, reason) of the last change made in the app after scoring began, if config.json still holds
    the plan and reference genotype it recorded; otherwise None (for example a later hand edit)."""
    log_path = Path(project) / "log.md"
    if not log_path.is_file():
        return None
    last, cur, when = None, None, ""
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if cur:
                last = cur
            when = line[3:19]
            cur = {"when": when} if line.rstrip().endswith(CHANGE_TITLE) else None
        elif last and line.startswith("- " + RENAMED_LOG):       # a genotype renamed after that change
            for key in ("plan", "ref"):
                try:
                    last[key] = json.dumps(with_names(json.loads(last[key]), json.loads(line[2 + len(RENAMED_LOG):])), sort_keys=True)
                except (KeyError, ValueError, AttributeError):
                    pass
        elif cur is not None:
            for key, prefix in (("reason", "- " + REASON_LOG), ("plan", "- " + PLAN_AFTER_LOG), ("ref", "- " + REF_AFTER_LOG)):
                if line.startswith(prefix):
                    cur[key] = line[len(prefix):]
    if cur:
        last = cur
    if not last or last.get("plan") != json.dumps(C.analysis_plan(cfg), sort_keys=True) or last.get("ref") != ref_record(cfg):
        return None
    return last["when"], last.get("reason", "")


def ref_log_lines(cfg):
    return [REF_LOG + ref_record(cfg)]


# Review of 1.26.31 (sources): Cohen 1968 (Psychol Bull 70:213, p. 215) says weights "must be set prior to the
# collection of the data". call_weights is not part of the analysis plan (no test depends on it), so a change after
# scoring began does not stop the tests; it is recorded before scoring and a later change is reported.
WEIGHTS_LOG = "Kappa weights for neuron calls set before scoring: "


def weights_log_lines(cfg):
    return [WEIGHTS_LOG + cfg["reliability"].get("call_weights", "linear")]


def weights_change(project, cfg, history):
    """(weights recorded before scoring began, weights now) when they differ, else None (also when never recorded,
    as in projects built before this record existed)."""
    from .files import local_time, recorded
    first = min((local_time(r["saved"]) for r in history if r.get("saved")), default="")
    rec = recorded(Path(project), first, WEIGHTS_LOG)
    now = cfg["reliability"].get("call_weights", "linear")
    return (rec, now) if rec is not None and rec != now else None


def ref_status(project, cfg, history):
    """'changed' if a reference genotype was recorded before scoring and config.json now names
    another, '' otherwise (also for projects that never recorded one)."""
    from .files import local_time
    first = min((local_time(r["saved"]) for r in history if r.get("saved")), default="")
    rec = recorded_plan(project, first, REF_LOG)
    return "changed" if rec is not None and rec != ref_record(cfg) else ""


def _genotypes(project, cfg):
    """The genotypes the project's images have: from the key once built, otherwise from the last
    scan sorted by the current rules (images left out by a rule are not counted). While the project is scored blind: the
    ones the rules name, whether an image has them or not. The first image of a genotype put its name on this list."""
    from .files import read_csv
    from .rescan import scored_blind
    from .rulecheck import UNKNOWN
    project = Path(project)
    if (project / "key" / "key.csv").is_file() and scored_blind(project):
        named = {r["genotype"] for s in cfg["sources"] for r in s.get("genotypes", [])}
        return sorted(named | {s.get("default_genotype", UNKNOWN) for s in cfg["sources"]} - {UNKNOWN})
    key = project / "key" / "key.csv"
    if key.is_file():
        return sorted({r["genotype"] for r in read_csv(key) if r.get("genotype")})
    inv = project / "outputs" / "inventory.csv"
    if not inv.is_file():
        return []
    sources = {s.get("name"): s for s in cfg["sources"]}
    out = set()
    for r in read_csv(inv):
        s = sources.get(r.get("source"))
        rel = r.get("relative_path", "")
        if s is None or any(C.matches(x["match"], rel) for x in s.get("exclude", [])):
            continue
        out.add(C.genotype_for(s, rel))
    return sorted(out)


def repeats_in_key(project):
    """How many hidden repeats the blind set has, or None if no blind set is built."""
    from .files import read_csv
    key = Path(project) / "key" / "key.csv"
    return sum(1 for r in read_csv(key) if r.get("repeat_of")) if key.is_file() else None


# ------------------------------------------------------------------ the rest of the plan (part 2)

# Settings of the analysis plan (config.analysis_plan) set on the card, by config.json key under
# "unblinding". Each is written only when its value changes, so a recorded plan stays byte for byte
# the same when nothing was changed on the card.
PLAN_FIELDS = ("comparisons", "alternative", "interaction", "secondary_defect_calls", "test_secondary",
               "dim_cutoff_sd", "allow_cross_microscope", "cross_microscope_reason")
MAX_TEXT = 500


def _line(v, what, limit=200, required=True):
    if not isinstance(v, str) or len(v) > limit or any(ord(c) < 32 for c in v):
        raise ValueError(f"{what} must be one line of text.")
    v = v.strip()
    if required and not v:
        raise ValueError(f"{what} is empty.")
    return v


def outcome_names(cfg):
    """The yes/no outcomes a share of affected animals can be built from: "calls" and each
    question outcome (scale and count outcomes are tested with a rank test instead)."""
    return ["calls"] + [oc["name"] for oc in cfg["unblinding"]["question_outcomes"]]


def _norm(key, v, cfg):
    """A setting as the card sends it, checked and in the form compared and stored."""
    calls = cfg["scoring"]["calls"]
    if key == "comparisons":
        if not isinstance(v, list):
            raise ValueError("Planned comparisons: expected a list of pairs.")
        out = []
        for j, pair in enumerate(v, 1):
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ValueError(f"Planned comparison {j}: pick two genotypes.")
            a, b = (_line(x, f"Planned comparison {j}") for x in pair)
            if a == b:
                raise ValueError(f"Planned comparison {j}: pick two different genotypes.")
            if [a, b] in out:
                raise ValueError(f"Planned comparison {j}: {a} vs {b} is listed twice.")
            out.append([a, b])
        return out
    if key == "alternative":
        if v not in C.ALTERNATIVES:
            raise ValueError("Pick a test direction.")
        return v
    if key == "interaction":
        if not v:
            return {}
        if not isinstance(v, dict):
            raise ValueError("Interaction test: not filled in.")
        g = {k: _line(v.get(k, ""), f"Interaction test: the {what}") for k, what in
             (("single_a", "first single mutant"), ("single_b", "second single mutant"), ("double", "double mutant"))}
        if len(set(g.values())) < 3:
            raise ValueError("Interaction test: pick three different genotypes.")
        out = {**g, "model": v.get("model", "product"), "outcome": v.get("outcome", "calls"),
               "expected_direction": v.get("expected_direction", ""), "test": v.get("test", "binomial")}
        if out["model"] not in C.INTERACTION_MODELS:
            raise ValueError("Interaction test: pick a model.")
        if out["test"] not in C.INTERACTION_TESTS:
            raise ValueError("Interaction test: pick a test.")
        if out["expected_direction"] not in ("", "higher", "lower"):
            raise ValueError("Interaction test: pick the expected direction, or none.")
        if out["outcome"] not in outcome_names(cfg):
            raise ValueError("Interaction test: pick what counts as affected.")
        return out
    if key == "secondary_defect_calls":
        if not isinstance(v, list) or any(c not in calls for c in v):
            raise ValueError("Second definition of affected: pick calls from the scoring criteria.")
        return [c for c in calls if c in v]
    if key == "test_secondary":
        if not isinstance(v, bool):
            raise ValueError("Second definition of affected: test it or not.")
        return v
    if key == "dim_cutoff_sd":
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 100:
            raise ValueError("Check of dim calls: give a number from 0 (off) to 100.")
        return v
    if key == "allow_cross_microscope":
        names = outcome_names(cfg)
        if not isinstance(v, list) or any(m not in names for m in v):
            raise ValueError("Pooling across microscopes: pick from the neuron calls and the yes/no outcomes.")
        return [m for m in names if m in v]
    if key == "cross_microscope_reason":
        return _line(v, "The reason for pooling microscopes", MAX_TEXT, required=False)
    raise KeyError(key)


def _old(key, cfg):
    """The current value in the form _norm returns, for comparing."""
    v = cfg["unblinding"][key]
    if key == "interaction":
        return {**C.interaction(cfg), "test": v.get("test", "binomial")} if v else {}
    if key == "comparisons":
        return [list(c) for c in v]
    return v


def current(project, cfg):
    """What the Analysis card shows."""
    from .scoreform import locked, packages_exist
    un = cfg["unblinding"]
    ref = un["reference_genotype"] or ""
    genotypes = _genotypes(project, cfg)
    named = {ref} | {g for c in un["comparisons"] for g in c} \
        | {un["interaction"].get(k) for k in ("single_a", "single_b", "double")}
    genotypes += sorted(g for g in named if g and g not in genotypes)   # never lost, even if no image has it yet
    frac = C.repeat_fraction(cfg)
    return {"reference_genotype": ref, "genotypes": genotypes, "repeat_fraction": frac,
            "repeat_choices": sorted(set(REPEAT_CHOICES) | {frac}),
            "repeats_in_key": repeats_in_key(project), "locked": locked(project),
            "packages": packages_exist(project),
            **{k: _old(k, cfg) for k in PLAN_FIELDS},
            "calls": list(cfg["scoring"]["calls"]), "defect_calls": list(cfg["scoring"]["defect_calls"]),
            "outcomes": outcome_names(cfg)}


def clean(body, cfg):
    """The card's answers, checked: {setting: value} for the settings the card sent."""
    if not isinstance(body, dict):
        raise ValueError("No analysis settings were sent.")
    out = {}
    if "reference_genotype" in body:
        out["reference_genotype"] = _line(body["reference_genotype"], "The reference genotype", required=False)
    if "repeat_fraction" in body:
        frac = body["repeat_fraction"]
        if isinstance(frac, bool) or not isinstance(frac, (int, float)) or not 0 <= frac <= 0.5:
            raise ValueError("The share of hidden repeats must be between 0 and 50%.")
        out["repeat_fraction"] = frac
    for k in PLAN_FIELDS:
        if k in body:
            out[k] = _norm(k, body[k], cfg)
    return out


def _changed(new, cfg):
    """The settings whose value differs from config.json's."""
    out = set()
    for k, v in new.items():
        if k == "reference_genotype":
            old = cfg["unblinding"]["reference_genotype"] or ""
        elif k == "repeat_fraction":
            old = C.repeat_fraction(cfg)
        else:
            old = _old(k, cfg)
        if v != old:
            out.add(k)
    return out


def apply(raw, new, changed):
    """raw with the changed settings written; nothing else in config.json is touched."""
    out = json.loads(json.dumps(raw))
    for k in sorted(changed):
        section = "reliability" if k == "repeat_fraction" else "unblinding"
        sec = dict(out.get(section) or {})
        v = new[k]
        if k == "interaction" and v:     # only what differs from the defaults, as written by hand
            v = {key: val for key, val in v.items()
                 if key in ("single_a", "single_b", "double") or val not in ("", "product", "calls", "binomial")}
        sec[k] = v
        out[section] = sec
    return out


def change(project, old_raw, raw, body):
    """(raw with the analysis settings applied, the names of the settings that changed).
    Refused once scoring started or a package exists. A new share of hidden repeats with a blind set
    already built is refused unless body["rebuild"] is true (the page then rebuilds with new codes)."""
    if body is None:
        return raw, set()
    from .scoreform import _cfg_from_raw, locked
    old = _cfg_from_raw(old_raw)
    new = clean(body, old)
    changed = _changed(new, old)
    if not changed:
        return raw, changed
    why = locked(project)
    if why:
        if not unlock_reason(body):
            raise ValueError(why.replace("scoring criteria are", "analysis settings are")
                             .replace("these criteria", "these settings")
                             + " Use Change anyway... to change them with a reason, which goes into log.md.")
        if "repeat_fraction" in changed:
            raise ValueError("The share of hidden repeats decides the codes, so it stays as it is once scoring has begun.")
    if "repeat_fraction" in changed and repeats_in_key(project) is not None and body.get("rebuild") is not True:
        raise ValueError("The blind set is already built. A new share of hidden repeats needs a rebuild with new codes.")
    return apply(raw, new, changed), changed
