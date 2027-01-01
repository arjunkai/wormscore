"""Desktop app: a home screen in the same design as the scoring page.

This is what the Windows download opens. A small server on 127.0.0.1 serves the home
screen, which is shown in its own app window (Microsoft Edge in app mode when present,
otherwise the default browser). Every button calls the same functions as the command
line, so nothing here changes blinding, codes, scoring or statistics. The home screen
shows counts only; it never reads the key's contents.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import __version__
from . import update as U
from .shares import share
from .server import CODE, LOCAL_HOSTS, STATIC, LocalServer, first_save_imports, heavy_imports, read_body_first

SETTINGS = Path.home() / ".wormscore.json"
HOME_FILES = {"home.js": "text/javascript; charset=utf-8", "form.js": "text/javascript; charset=utf-8", "terms.js": "text/javascript; charset=utf-8", "home.css": "text/css; charset=utf-8",
              "form.css": "text/css; charset=utf-8", "geist.woff2": "font/woff2",
              "icon.svg": "image/svg+xml",
              "icon-192.png": "image/png", "icon-512.png": "image/png",
              "manifest.webmanifest": "application/manifest+json"}
GUIDE_URL = "https://github.com/arjunkai/wormscore/blob/main/docs/GUIDE.md"     # the manual; the README is the front page
IDLE_EXIT_S = 1800        # without window tracking: close this long after the page last checked in
WINDOW_GONE_S = 45        # with window tracking: close this long after the last app window closed
# Fixed ports: a window left open while wormscore was not running reconnects by itself the next
# time it starts, because it is still looking at the same address. Another free port is used
# when one of these is taken by a different program.
HOME_PORT = 47311
SCORE_PORT = 47312
UPDATING = "wormscore is updating. Try again when it has restarted."
HOME_TITLE = "wormscore"         # the home window's title
SCORE_TITLE = "Scoring"          # scoring windows' titles start with this
BROWSE_TITLE = "Browse"          # the same window, browsing images (browse.py)
PROGRESS_LINE = re.compile(r"\((\d+)/(\d+)\)\s*$")


# ------------------------------------------------------------------ settings

def log_event(text):
    """One line in app.log (next to the update files): when the app started and why it closed,
    so a window that lost its connection can be explained afterwards. Kept small."""
    try:
        f = U.data_dir() / "app.log"
        f.parent.mkdir(parents=True, exist_ok=True)
        if f.exists() and f.stat().st_size > 200_000:
            f.write_text(f.read_text(encoding="utf-8")[-100_000:], encoding="utf-8")
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {__version__} {text}\n")
    except OSError:
        pass


def same_path(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def load_settings():
    try:
        s = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        s = {}
    # Paths are kept in one spelling (C:\a\b, not C:/a/b), so the page can send them back and match.
    recent = []
    for p in s.get("recent", []):
        if isinstance(p, str) and p and not any(same_path(p, q) for q in recent):
            recent.append(str(Path(p)))
    project = str(Path(s["project"])) if isinstance(s.get("project"), str) and s["project"] else ""
    if project and not any(same_path(project, q) for q in recent):
        recent.insert(0, project)
    return {"project": project, "recent": recent[:8],
            "theme": s.get("theme") if s.get("theme") in ("dark", "light") else "dark",
            "update_check": s.get("update_check") is not False,
            "skip_version": s.get("skip_version") if isinstance(s.get("skip_version"), str) else "",
            "windows": window_sizes(s.get("windows"))}


def window_sizes(raw):
    """How each window was left: {"home"/"scoring": {"w", "h", "max"}}, invalid entries dropped."""
    out = {}
    if isinstance(raw, dict):
        for kind, v in raw.items():
            if kind in ("home", "scoring") and isinstance(v, dict) and isinstance(v.get("max"), bool) \
                    and all(isinstance(v.get(k), int) and 400 <= v[k] <= 10000 for k in ("w", "h")):
                out[kind] = {"w": v["w"], "h": v["h"], "max": v["max"]}
    return out


def remember_window(kind, size):
    s = load_settings()
    s["windows"][kind] = size
    save_settings(s)


def save_settings(s):
    try:
        SETTINGS.write_text(json.dumps(s, indent=1), encoding="utf-8")
    except OSError:
        pass


def remember(path):
    s = load_settings()
    path = str(Path(path))
    s["recent"] = [path] + [p for p in s["recent"] if os.path.normcase(p) != os.path.normcase(path)]
    s["recent"] = s["recent"][:8]
    s["project"] = path
    save_settings(s)


def start_folder():
    """Folder pickers open outside OneDrive: synced folders lag with large image files."""
    last = load_settings()["project"]
    if last and "onedrive" not in last.lower() and Path(last).parent.is_dir():
        return str(Path(last).parent)
    return str(Path.home())


# ------------------------------------------------------------------ project status

def _rows(csv_path):
    with open(csv_path, encoding="utf-8") as fh:
        return max(sum(1 for _ in fh) - 1, 0)


def project_status(path):
    """Counts for the step cards. Reads file listings and counts only, never the key's contents."""
    from . import config as C
    p = Path(path)
    st = {"path": str(p), "exists": p.is_dir(), "has_config": (p / "config.json").is_file()}
    if not st["has_config"]:
        return st
    try:
        cfg = C.load(p)
        C.check(cfg)
        st.update(name=cfg["project_name"], min_scored=cfg["unblinding"]["min_scored_worms"], config_error=None,
                  min_set=C.minimum_set(p))         # set in config.json, or wormscore's own default
        # how many image folders exist, so a new project is sent to Set image folders first
        folders = {s["path"]: Path(s["path"]).is_dir() for s in cfg["sources"] if isinstance(s.get("path"), str)}
        st["folders_found"] = sum(folders.values())
        # folders that were chosen and are not there now (a drive not plugged in); config.json's example is not one
        from .browse import browse_state
        st["folders_missing"] = [] if browse_state(p)[0] == "locked" else [
            f for f, there in folders.items() if f.strip() and f != C.TEMPLATE_FOLDER and not there]
        from .scoreform import form_summary
        st["form"] = form_summary(p, cfg)
    except (Exception, SystemExit) as exc:
        st.update(name=p.name, min_scored=0, config_error=str(exc), form=None)
    from .scorers import package_info, packages
    info = package_info(p)
    # A second scorer's package: only its own images and scores, so the page shows just Score.
    st["package"] = {"scorer": str(info.get("scorer", "")), "practice": bool(info.get("practice"))} if info else None
    # a practice set: how far along, and (only once every image is scored) the comparison with its key
    st["practice_set"] = None
    st["practice"] = None
    from . import practice as PR
    if info and info.get("practice"):
        try:
            st["practice_set"] = PR.result(p, verify=False)
        except (Exception, SystemExit) as exc:
            st["practice_set"] = {"error": str(exc)}
    elif not info:
        st["practice"] = PR.summary(p)
    # bleed-through check (1.20.0): only in projects with an identity channel
    from . import bleed as BL
    try:
        bcfg = C.load(p) if not info else None
    except (Exception, SystemExit):
        bcfg = None          # a config.json that cannot be read is reported elsewhere on the page
    st["bleed"] = BL.results(p) if bcfg and bcfg.get("identity") else None
    if st["bleed"] is not None:
        st["marker_label"], st["identity_label"] = bcfg["marker"]["label"], bcfg["identity"]["label"]
    # flat-field correction (1.21.0): any project's own folder (not a package)
    from . import flatfield as FF
    st["flat_field"] = None if info or not bcfg else {
        "on": FF.settings_of(bcfg), "summary": FF.summary(p), "locked": FF.lock_reason(p), "build": FF.build_note(p)}
    from .rescan import scored_blind
    if st["flat_field"] and st["flat_field"]["build"]:       # while scored blind without the images added later (FF.record_build)
        first = st["flat_field"]["build"].pop("first", None)
        if scored_blind(p):            # none in the record of an earlier version, which can count added ones: then nothing is said
            st["flat_field"]["build"] = first
    if st["flat_field"] and st["flat_field"]["on"]:
        st["flat_field"]["on"] = {k: v for k, v in st["flat_field"]["on"].items() if k != "checksum"}
    # markers changed in Project settings after Scan data or Build (1.24.0): those steps need a new run
    from .markers import stale
    st["markers_stale"] = None if info else stale(p)
    from .editconfig import stale as folders_stale      # 1.26.4: the same for image folders and rules
    st["folders_stale"] = None if info else folders_stale(p)
    # 1.26.7: a new scan reads coded images differently than the key records (settings groups or bit depth):
    # the Build card says what a rebuild would change. Counts and group letters only.
    st["scan_changes"] = []
    if not info:
        from .rescan import scan_change_lines, scan_changes
        try:
            st["scan_changes"] = scan_change_lines(p, scan_changes(p))
        except (Exception, SystemExit):
            pass
    inv = p / "outputs" / "inventory.csv"
    st["scanned"] = _rows(inv) if inv.is_file() else None
    blind = p / "blind"
    st["coded"] = (len([d for d in blind.iterdir() if d.is_dir() and CODE.match(d.name)])
                   if blind.is_dir() and (info or (p / "key" / "key.csv").is_file()) else None)
    st["repeats"] = 0
    st["uncoded"], st["answers_left"] = False, []        # images found and not coded yet; saved answers the criteria no longer have
    if st["coded"] is not None and not info and not st["config_error"]:
        from .rescan import uncoded
        from .scoreform import saved_answers_left
        try:
            st["uncoded"], st["answers_left"] = uncoded(p, cfg), saved_answers_left(p, cfg)
            st["repeats"] = sum(bool(r.get("repeat_of")) for r in _csv_rows(p / "key" / "key.csv"))       # how many, as log.md says; never which
        except (Exception, SystemExit):
            pass
    st["second_scorers"] = [] if info else packages(p)
    # how the genotype rules sort the scanned images: counts, and rules that match nothing
    st["groups"], st["rule_warnings"] = {}, []         # "groups": this state never says genotype while blind
    if not info:
        from .rulecheck import of_project, unread_of
        try:
            rules = of_project(p) or {}
            st["groups"], st["rule_warnings"] = rules.get("genotypes", {}), rules.get("warnings", [])
            missed = unread_of(p)            # image files the scan could not read, before the rules' own notes
            if missed:
                st["rule_warnings"] = [missed, *st["rule_warnings"]]
        except (Exception, SystemExit):
            pass         # a config.json that cannot be read is reported elsewhere on the page
    scores = p / "scoring" / "scores.json"
    saved = {}
    try:
        saved = json.loads(scores.read_text(encoding="utf-8")) if scores.is_file() else {}
        st["scored"] = len(saved)
    except (OSError, ValueError):
        st["scored"] = 0
    from .files import never_saved, unsaved_changes          # scored images whose answers were changed later, and images answered, never saved
    st["unsaved"], st["begun"] = unsaved_changes(p), [c for c in never_saved(p) if (p / "blind" / c).is_dir()]
    st["scoring_started"] = (p / "scoring").is_dir() and any((p / "scoring").iterdir())
    st["unblinded"] = (p / "outputs" / "unblinded" / "summary.txt").is_file()
    # asked about before Unblind: an image scored again after it is not blind any more
    st["listed_otherwise"] = []
    if not info and not st["unblinded"] and not st["config_error"]:
        from .older_neurons import on_page
        try:
            st["listed_otherwise"] = on_page(p, C.load(p), " before you unblind")
        except (Exception, SystemExit):
            pass
    from .browse import browse_state
    st["browse"] = browse_state(p)[0]       # the wording is in home.js, so this state never names genotypes
    # images were added, or the set was built again, after an Unblind: until the next one the page shows no result by genotype
    st["blind_again"] = st["unblinded"] and st["browse"] == "locked" and (p / "key" / "key.csv").is_file()
    st["results"] = results_summary(p, st["scored"], st["coded"]) if st["unblinded"] else None
    # beside the results, not in them: they hold only what the results tables say
    st["results_changed"], st["unusable"] = [], 0
    if st["results"]:
        from . import freshness
        try:
            st["results_changed"] = freshness.changed_since(p, C.load(p))
        except (Exception, SystemExit):
            pass
        try:        # as summary.txt counts them: a hidden repeat is not another image
            st["unusable"] = sum(1 for r in _csv_rows(p / "outputs" / "unblinded" / "merged.csv")
                                 if r.get("score_saved") and r.get("score_usable") != "yes" and not r.get("repeat_of"))
        except OSError:
            pass
    # gut autofluorescence check (1.22.0): after unblinding, when the images have a channel without a label
    st["autofluor"] = None
    if st["unblinded"] and not info:
        from . import autofluor as AF
        try:
            ch = AF.available(p)
        except (Exception, SystemExit):
            ch = None
        try:
            r = AF.summary(p) if ch else None
            r = r and {**{k: v for k, v in r.items() if k != "made_from"}, "old": bool(AF.older(p, r))}
        except (Exception, SystemExit):
            r = None
        st["autofluor"] = {"channel": ch, "result": r} if ch else None
    return st


def _p(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v)
    return f"{x:.1e}" if 0 < x < 0.001 else f"{x:.3g}"


def _csv_rows(path):
    import csv
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _number(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def calls_by_genotype(p, out):
    """How often each call was given, by microscope and genotype, as summary_by_genotype.csv has it: the criteria's
    calls in their own order, then any that the criteria no longer have."""
    from . import config as C
    try:
        rows = [r for r in _csv_rows(out / "summary_by_genotype.csv") if r.get("genotype")]
    except OSError:
        return None
    given = [k[len("neuron_calls_"):] for k in (rows[0] if rows else {}) if k.startswith("neuron_calls_")]
    try:
        known = C.load(p)["scoring"]["calls"]
    except (Exception, SystemExit):
        known = []
    names = known + [c for c in given if c and c not in known]
    return {"names": names, "rows": [{"system": r["system"], "genotype": r["genotype"],
                                      "counts": [int(_number(r.get(f"neuron_calls_{c}")) or 0) for c in names]} for r in rows]}


def brightness(p, out, order=()):
    """The outlined cells' brightness for the page, from per_neuron.csv: every cell on its own, for each settings group (brightness is compared
    only within one) and genotype (in the order of the other figures), with the median. None when no cell was outlined."""
    from statistics import median

    from . import config as C
    try:
        rows = [r for r in _csv_rows(out / "per_neuron.csv") if r.get("genotype")]
    except OSError:
        return None
    try:
        calls = C.load(p)["scoring"]["calls"]
    except (Exception, SystemExit):
        calls = []
    groups = {}
    for r in rows:
        g = groups.setdefault((r.get("settings_group", ""), r.get("system", "")), {})
        cells = g.setdefault(r["genotype"], {"all": 0, "cells": []})
        cells["all"] += 1
        value = _number(r.get("roi_mean_best_minus_bg"))
        if value is not None:
            cells["cells"].append([value, calls.index(r["call"]) if r.get("call") in calls else -1, f"{r['code']}, {r['neuron']}",
                                   (_number(r.get("roi_saturated_px_mip")) or 0) > 0])
    shown = [{"group": g, "system": s, "rows": [{"genotype": name, "all": x["all"], "cells": sorted(x["cells"]),
                                                  "median": median([c[0] for c in x["cells"]]) if x["cells"] else None} for name, x in
                       sorted(of.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else len(order))]}
             for (g, s), of in sorted(groups.items()) if any(x["cells"] for x in of.values())]
    return {"groups": shown, "calls": len(calls)} if shown else None


def methods_draft(out):
    """The running text of the Methods draft, to read and copy: up to its first table (the file has the rest)."""
    try:
        text = (out / "methods_text.md").read_text(encoding="utf-8")
    except OSError:
        return ""
    lines = text.splitlines()
    end = next((i for i, x in enumerate(lines) if x.startswith("## ")), len(lines))
    return "\n".join(x for x in lines[:end] if not x.startswith("# ")).strip()


def regrouped(merged):
    """The codes whose genotype was changed after scoring began (merged.csv, "control -> mutant (date)"), without those of a genotype that only
    got another name: every image of it has the new one, and nothing else has."""
    was = {r["code"]: (r.get("genotype_changed_after_scoring") or "").split(" -> ")[0] or r.get("genotype", "") for r in merged}
    now = {r["code"]: r.get("genotype", "") for r in merged}
    to, fro = {}, {}
    for c in was:
        to.setdefault(was[c], set()).add(now[c])
        fro.setdefault(now[c], set()).add(was[c])
    return sorted(c for c in was if was[c] != now[c] and not (len(to[was[c]]) == 1 and len(fro[now[c]]) == 1))


def _shares(rows, which=lambda r: ""):
    """The rows of penetrance.csv or question_outcomes.csv for the page. "left": animals whose saved answer the criteria no longer
    have; their genotype has no share then. "again": a row for animals that have one already, by the second definition or pooled
    over microscopes."""
    from .ranks import LEFT_BEHIND, WHICH_LEFT
    return [{"definition": which(r), "again": r.get("definition", "primary") != "primary",
             "system": r["system"], "genotype": r["genotype"], "animals": int(r["animals"]),
             "pct": _number(r.get("penetrance_pct")), "low": _number(r.get("ci95_low_pct")), "high": _number(r.get("ci95_high_pct")),
             "affected": int(r["animals_any_affected"]), "left": int(r.get(LEFT_BEHIND) or 0), "which": r.get(WHICH_LEFT) or "",
             "share": "" if r.get(LEFT_BEHIND) not in (None, "", "0") else
             share(int(r["animals_any_affected"]), int(r["animals"]))}
            for r in rows if r.get("genotype")]


def _tests(path, which=lambda r: "", only=lambda r: True):
    """The planned tests in one of the results tables (Fisher's exact test, Mann-Whitney), for the page."""
    tests = []
    for r in (_csv_rows(path) if path.is_file() else []):
        pk = next((k for k in r if k.startswith("p_") and k not in ("p_bonferroni", "p_method") and r[k] not in (None, "")), None)
        if not pk or not r.get("genotype_a") or not only(r):
            continue
        a, b = ((r.get(f"{x}_affected") or "") for x in "ab")
        tests.append({"definition": which(r), "system": r["system"], "a": f"{r['genotype_a']} {a}".strip(),
                      "b": f"{r['genotype_b']} {b}".strip(), "p": _p(r[pk]),
                      "p_corr": _p(r.get("p_bonferroni", "")), "n": int(float(r.get("n_tests") or 1)),
                      "role": r.get("outcome_role", ""), "kind": "Mann-Whitney test" if "mann" in pk else "Fisher's exact test"})
    return tests


def question_results(p, out):
    """The questions that were ticked "Test this question at unblinding": for each outcome its table and its tests, read from the
    results tables. [] when there is none. What was asked, and which answers count, is said from the criteria as they are now."""
    from . import config as C, ranks, stats
    try:
        cfg = C.load(p)
        asked, un = ranks.questions(cfg), cfg["unblinding"]
        shares, medians = (_csv_rows(out / f) if (out / f).is_file() else [] for f in ("question_outcomes.csv", "rank_outcomes.csv"))
    except (Exception, SystemExit):
        return []
    named = lambda q: asked[q][0].get("label") or q
    found = []
    for oc in un["question_outcomes"]:
        rows = [r for r in shares if r.get("outcome") == oc["name"] and r.get("genotype")]
        if rows and all(q in asked for q in oc["questions"]):
            once = {(r["system"], r["genotype"]): r for r in rows if not r.get("microscopes")}
            found.append({"name": oc["name"], "kind": "share", "questions": [named(q) for q in oc["questions"]], "answers": list(oc["defect_answers"]),
                          "asked": stats.outcome_scope(cfg, oc), "rows": _shares(rows),
                          "left_out": sum(int(r.get(k) or 0) for r in once.values() for k in ("left_out_no_visible_neuron", "left_out_unclear", "animals_incomplete")),
                          "tests": _tests(out / "question_outcome_tests.csv", only=lambda r, n=oc["name"]: r.get("outcome") == n)})
    for ro in un.get("rank_outcomes") or []:
        rows = [r for r in medians if r.get("outcome") == ro["name"] and r.get("genotype")]
        if rows and ro["question"] in asked:
            mine = lambda r, n=ro["name"]: r.get("outcome") == n
            found.append({"name": ro["name"], "kind": "median", "questions": [named(ro["question"])], "asked": asked[ro["question"]][1],
                          "levels": rows[0].get("levels") or "", "cutoff": rows[0].get("cutoff") or "",
                          "rows": [{"system": r["system"], "genotype": r["genotype"], "animals": int(r["animals"]), "median": r["median"], "q1": r["q1"], "q3": r["q3"],
                                    "left": int(r.get(ranks.LEFT_BEHIND) or 0), "past": r.get("pct_at_or_above_cutoff") or "",
                                    "past_n": r.get("animals_at_or_above_cutoff") or ""} for r in rows],
                          "left_out": sum(int(r.get(f"left_out_{x}") or 0) for r in rows for x in ranks.REASONS),
                          "tests": _tests(out / "rank_outcome_tests.csv", only=mine)})
    return found


def results_summary(p, scored, coded):
    """Headline numbers for the home screen once a project is unblinded: penetrance per microscope
    and genotype, and the planned Fisher tests. Read from the results tables, never from the key."""
    out = Path(p) / "outputs" / "unblinded"
    try:
        rows = _csv_rows(out / "penetrance.csv")
        two = any((r.get("definition") or "").startswith("secondary") for r in rows)       # a second definition of affected
        which = lambda r: "" if not two else "second" if (r.get("definition") or "").startswith("secondary") else "first"
        pen, tests, asked = _shares(rows, which), _tests(out / "fisher_tests.csv", which), question_results(p, out)
    except (OSError, KeyError, ValueError):
        return None
    calls, methods = calls_by_genotype(p, out), methods_draft(out)
    # scores saved after the genotypes were revealed are in these numbers: the card says so, as summary.txt does
    try:
        merged = _csv_rows(out / "merged.csv")
    except OSError:
        merged = []
    repeats = sum(bool(r.get("repeat_of")) for r in merged)       # "6 of 6 images were scored" of a study with 4 images
    merged = [r for r in merged if not r.get("repeat_of")]        # a hidden repeat is no image more, and in no result
    late = sum(r.get("score_saved_after_unblinding") == "yes" for r in merged)
    moved = sum(r.get("file_holds_another_image_now") == "yes" for r in merged)
    outlined = sum(r.get("outlined_after_unblinding") == "yes" for r in merged)
    named = [r["outlines_of_no_neuron"].split("; ") for r in merged if r.get("outlines_of_no_neuron")]
    # said of the project as it is, so also with results that an earlier version made
    from . import config as C, older_neurons
    try:
        cfg = C.load(p)
        otherwise, left = older_neurons.on_page(p, cfg, ", then Unblind again", {r["code"] for r in merged}), older_neurons.noted(p, cfg)[2]
    except (Exception, SystemExit):
        otherwise, left = [], set()
    on = [r["calls_given_on"] for r in merged if r.get("calls_given_on")]        # the reporter before the last rebuild
    return {"penetrance": pen, "tests": tests, "questions": asked, "scored": scored, "coded": coded, "repeats": repeats, "not_blind": late,
            "not_blind_codes": sorted(r["code"] for r in merged if r.get("score_saved_after_unblinding") == "yes"), "regrouped": regrouped(merged),
            "files_changed": moved, "outlined_late": outlined, "scored_on": [[x, on.count(x)] for x in sorted(set(on))], "outlines_left": len(named),
            "outlines_named": sorted({x for names in named for x in names}), "outlines_renamed": any(left & {*names} for names in named),
            "other_image": sum(bool(r.get("made_on_another_image")) for r in merged),
            "listed_otherwise": otherwise, "calls": calls, "brightness": brightness(p, out, list(dict.fromkeys(x["genotype"] for x in pen))), "methods": methods} if pen else None


# ------------------------------------------------------------------ background steps

BUILD_TITLES = {"new": "Build blind set", "keep": "Rebuild, keeping codes",
                "reassign": "Rebuild with new codes", "add": "Add new images"}
BLINDING = set(BUILD_TITLES.values())


class Job:
    """One step at a time, run on a thread; the page polls its log and progress."""

    def __init__(self):
        self.lock = threading.Lock()
        self.running = False
        self.title = ""
        self.project = ""
        self.lines = []
        self.first = 0               # where the log shown now starts (see start)
        self.frac = None
        self.started = 0.0
        self.ended = 0.0
        self.outcome = ""
        self.warnings = []           # lines starting "Warning:", shown with the finished step (1.21.2)
        # review of 1.26.31: why no step may start now (an update under way), checked under the lock
        self.refuse = lambda: None

    def say(self, text):
        for line in str(text).splitlines() or [""]:
            self.lines.append(line)
            if line.startswith("Warning:"):
                w = line[len("Warning:"):].strip()
                self.warnings.append(w[:1].upper() + w[1:])       # shown as a sentence
            m = PROGRESS_LINE.search(line)
            if m and int(m.group(2)):
                self.frac = int(m.group(1)) / int(m.group(2))

    def progress(self, done, total):
        self.frac = done / total if total else None

    def start(self, title, project, fn):
        with self.lock:
            if self.running:
                return False
            why = self.refuse()
            if why:
                raise ValueError(why)
            # Show log lists the steps of the project at hand, not of the one before it. It starts again when the
            # blind set is built: a scan before it, and Unblind, name genotypes in their lines.
            if str(project) != self.project or title in BLINDING:
                self.first = len(self.lines)
            self.running, self.title, self.project = True, title, str(project)
            self.frac, self.started, self.ended, self.outcome = None, time.time(), 0.0, ""
            self.warnings = []
        self.say(f"--- {title} ---")

        def work():
            try:
                fn()
                self.say(f"--- {title}: done ---")
                self.outcome = "done"
            except SystemExit as exc:
                self.say(f"Stopped: {exc}")
                self.outcome = "stopped"
            except Exception as exc:  # shown to the user rather than lost
                self.say(f"Error: {type(exc).__name__}: {exc}")
                self.outcome = "error"
            finally:
                self.ended = time.time()
                self.running = False
        threading.Thread(target=work, daemon=True).start()
        return True

    def snapshot(self, since):
        # a finished step keeps the time it took (it used to keep counting, so "Done in" grew and
        # the home page redrew on every poll)
        elapsed = ((self.ended if not self.running and self.ended else time.time()) - self.started) if self.started else 0
        eta = elapsed * (1 - self.frac) / self.frac if self.running and self.frac and self.frac > 0.02 else None
        return {"running": self.running, "title": self.title, "project": self.project, "outcome": self.outcome,
                "lines": self.lines[max(since, self.first):], "first": self.first, "next": len(self.lines), "frac": self.frac,
                "elapsed_s": round(elapsed), "eta_s": None if eta is None else round(eta),
                "warnings": list(self.warnings)}


# ------------------------------------------------------------------ windows and dialogs

def edge_path():
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            exe = Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if exe.is_file():
                return exe
    return None


# When an app window was last seen (Windows). The app closes when its windows are gone, not when
# a page goes quiet: Edge pauses minimized and hidden windows, so a quiet page can still be open.
WINDOWS = {"tracking": False, "last": 0.0}
DESKTOP = None   # wormscore's own windows (desktop.py), when this computer can show them
# Right after a window is opened the watch looks 10 times a second: until it gives the window
# wormscore's taskbar ID, the taskbar shows it as a separate button.
WATCH_FAST = {"until": 0.0}
WATCH_WAKE = threading.Event()    # set when a window is opened, so the watch looks at once


def watch_new_window():
    WATCH_FAST["until"] = time.time() + 8
    WATCH_WAKE.set()


def open_window(url, size=(1200, 820)):
    """Open url in its own app window (no tabs or address bar); fall back to the default browser."""
    watch_new_window()
    exe = edge_path()
    if exe:
        profile = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "wormscore" / "window"
        try:
            # Started from the home folder: a window started from the app folder would hold
            # that folder open, and an update could not replace it.
            subprocess.Popen([str(exe), f"--app={url}", f"--window-size={size[0]},{size[1]}",
                                  f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
                                  # keep the pages running when the window is minimized or covered
                                  "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                                  "--disable-backgrounding-occluded-windows"],
                                 cwd=str(Path.home()))
            _start_icon_keeper()
            return
        except OSError:
            pass
    webbrowser.open(url)


_icon_keeper = None
APP_ID = "arjunkai.wormscore"


def app_window_kind(hwnd):
    """'home' or 'scoring' for a wormscore app window, else None. A wormscore window is a
    visible Edge top-level window (class Chrome_WidgetWin_1, owned by msedge.exe) titled
    "wormscore" (home) or "Scoring: <project> - wormscore". Ordinary Edge windows add
    " - Microsoft Edge" to their titles, so they never match. Identifying windows this way
    needs no list of processes, which can come back incomplete (for example while the
    network changes)."""
    import ctypes
    from ctypes import wintypes
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    if not user32.IsWindowVisible(hwnd):
        return None
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    title = buf.value
    kind = "home" if title == HOME_TITLE else "scoring" if (
        title.startswith((SCORE_TITLE + ":", BROWSE_TITLE + ":")) and title.endswith(" - wormscore")) else None
    # Before its page has loaded, Edge titles a new app window with its address.
    if kind is None and title.startswith("127.0.0.1:"):
        port = title.split(":", 1)[1].split("/", 1)[0]
        kind = "home" if port == str(HOME_PORT) else "scoring" if port == str(SCORE_PORT) else None
    if kind is None:
        return None
    cls = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(hwnd, cls, 64)
    if cls.value != "Chrome_WidgetWin_1":
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    proc = kernel32.OpenProcess(0x1000, False, pid.value)      # PROCESS_QUERY_LIMITED_INFORMATION
    if not proc:
        return None
    try:
        path = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        ok = kernel32.QueryFullProcessImageNameW(proc, 0, path, ctypes.byref(size))
    finally:
        kernel32.CloseHandle(proc)
    return kind if ok and path.value.lower().endswith("\\msedge.exe") else None


def find_app_windows(title):
    """Visible wormscore app windows: home (HOME_TITLE) or scoring (SCORE_TITLE). Windows only."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes
    want = "home" if title == HOME_TITLE else "scoring"
    found = []

    def each(hwnd, _):
        if app_window_kind(hwnd) == want:
            found.append(hwnd)
        return True
    ctypes.windll.user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(each), 0)
    return found


def raise_window(hwnd):
    """Bring a window to the front. Windows lets only the program the user last clicked raise
    a window; joining the input of the window in front borrows that right."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    hwnd = wintypes.HWND(hwnd)
    fg_thread = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
    me = ctypes.windll.kernel32.GetCurrentThreadId()
    attached = fg_thread and fg_thread != me and user32.AttachThreadInput(me, fg_thread, True)
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)   # SW_RESTORE
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(me, fg_thread, False)


def _relaunch_command():
    """What a pinned taskbar button runs: the app itself, not Edge."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pythonw if pythonw.exists() else sys.executable}" -c "from wormscore.home import main; main()"'


def _set_window_identity(hwnd, ico):
    """Give an app window wormscore's own taskbar identity: its own app ID (so wormscore windows
    group as one app instead of under Edge), the name, and the icon file. Without this the
    taskbar draws the button from Edge's 32-pixel copy of the page icon, which looks blurry
    on scaled displays. Uses the window's property store (System.AppUserModel.*)."""
    import ctypes
    import uuid
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("data", ctypes.c_ubyte * 16)]

    class PKEY(ctypes.Structure):
        _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

    class PROPVARIANT(ctypes.Structure):
        _fields_ = [("vt", ctypes.c_ushort), ("reserved", ctypes.c_ushort * 3),
                    ("value", ctypes.c_void_p), ("pad", ctypes.c_void_p)]

    def guid(s):
        g = GUID()
        ctypes.memmove(g.data, uuid.UUID(s).bytes_le, 16)
        return g
    store = ctypes.c_void_p()
    if ctypes.windll.shell32.SHGetPropertyStoreForWindow(
            wintypes.HWND(hwnd), ctypes.byref(guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")), ctypes.byref(store)):
        return False
    vtable = ctypes.cast(ctypes.cast(store, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    set_value = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PKEY),
                                   ctypes.POINTER(PROPVARIANT))(vtable[6])         # IPropertyStore::SetValue
    commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtable[7])
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
    fmtid = guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3")                             # System.AppUserModel
    try:
        for pid, text in ((5, APP_ID), (3, f"{ico},0"), (4, "wormscore"), (2, _relaunch_command())):
            buf = ctypes.create_unicode_buffer(text)
            value = PROPVARIANT(vt=31, value=ctypes.addressof(buf))                   # VT_LPWSTR
            set_value(store, ctypes.byref(PKEY(fmtid, pid)), ctypes.byref(value))
        commit(store)
    finally:
        release(store)
    return True


def _start_icon_keeper():
    """Sharp icons for the app windows. Edge gives an app window at most a 32-pixel icon, which
    the taskbar stretches. Each new window gets wormscore's own taskbar identity and icon file,
    plus title-bar icons from wormscore.ico at the size the screen needs."""
    global _icon_keeper
    if sys.platform != "win32" or _icon_keeper is not None:
        return
    ico = STATIC / "wormscore.ico"
    if not ico.is_file():
        return

    def keep():
        import ctypes
        from ctypes import wintypes
        ctypes.windll.ole32.CoInitialize(None)
        user32 = ctypes.windll.user32
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                      ctypes.c_int, ctypes.c_int, wintypes.UINT]
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        handles, done = {}, set()

        def icon(px):
            if px not in handles:   # loaded once per size; Windows picks the best image in the .ico
                handles[px] = user32.LoadImageW(None, str(ico), 1, px, px, 0x10)   # IMAGE_ICON, LR_LOADFROMFILE
            return handles[px]

        def each(hwnd, _):
            if app_window_kind(hwnd):
                WINDOWS["last"] = time.time()
                if hwnd not in done:
                    try:
                        if _set_window_identity(hwnd, ico):
                            done.add(hwnd)
                    except OSError:
                        pass
                dpi = user32.GetDpiForWindow(hwnd) or 96
                user32.SendMessageW(hwnd, 0x80, 1, icon(user32.GetSystemMetricsForDpi(11, dpi)))  # ICON_BIG
                user32.SendMessageW(hwnd, 0x80, 0, icon(user32.GetSystemMetricsForDpi(49, dpi)))  # ICON_SMALL
            return True

        callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(each)
        rounds = 0
        while True:
            try:
                user32.EnumWindows(callback, 0)
            except OSError:
                pass
            rounds += 1
            WATCH_WAKE.wait(0.1 if time.time() < WATCH_FAST["until"] else 3)
            WATCH_WAKE.clear()

    _icon_keeper = threading.Thread(target=keep, daemon=True)
    WINDOWS["tracking"] = True
    _icon_keeper.start()


_dialog_lock = threading.Lock()


def pick_folder(title, file=False, types=None):
    """The system folder picker (file=True: a file picker). Windows and Linux: Tk's native dialog on its
    own thread. macOS allows Tk windows only on the main thread, so there the Finder dialog is used.
    types: [(label, "*.lif *.czi")] for the file picker's list of file types (Windows and Linux; All files is added)."""
    if sys.platform == "darwin":
        # Title and folder go in as arguments, never into the script text, so a folder name
        # with quotes in it cannot change the script.
        r = subprocess.run(["osascript", "-e", "on run argv",
                            "-e", f"POSIX path of (choose {'file' if file else 'folder'} with prompt (item 1 of argv) "
                                  "default location (POSIX file (item 2 of argv)))",
                            "-e", "end run", title, start_folder()], capture_output=True, text=True)
        return r.stdout.strip().rstrip("/") or None if r.returncode == 0 else None
    result = {}

    def run():
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        kinds = {"filetypes": [*types, ("All files", "*.*")]} if types else {}
        result["path"] = (filedialog.askopenfilename(parent=root, title=title, initialdir=start_folder(), **kinds) if file else
                          filedialog.askdirectory(parent=root, title=title, initialdir=start_folder(), mustexist=False))
        root.destroy()
    with _dialog_lock:
        t = threading.Thread(target=run)
        t.start()
        t.join()
    return str(Path(result["path"])) if result.get("path") else None


def open_in_browser(url, title_part):
    """Open url in the default browser and bring that window to the front. Windows lets only
    the program the user last clicked raise a window, so the browser on its own opens the
    page behind the app window. Joining the input of the app window (which was just clicked)
    lets this process raise the browser window whose title shows the page."""
    webbrowser.open(url)
    if sys.platform != "win32":
        return

    def raise_it():
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        found = []

        def each(hwnd, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if user32.IsWindowVisible(hwnd) and not app_window_kind(hwnd):
                buf = ctypes.create_unicode_buffer(512)
                user32.GetWindowTextW(hwnd, buf, 512)
                if title_part in buf.value:
                    found.append(hwnd)
                    return False
            return True
        callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(each)
        for _ in range(40):                  # the page title appears once it has loaded
            time.sleep(0.25)
            user32.EnumWindows(callback, 0)
            if found:
                break
        if found:
            raise_window(found[0])
    threading.Thread(target=raise_it, daemon=True).start()


def open_path(p):
    """Open a folder or file with the system's default program."""
    if hasattr(os, "startfile"):
        os.startfile(p)
    elif sys.platform == "darwin":
        # a Mac often has no program set for .json files; -t opens the default text editor
        subprocess.Popen(["open", "-t", str(p)] if Path(p).suffix == ".json" else ["open", str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p)])


def dpi_aware():
    """Sharp text on high-resolution screens (folder picker and any Tk window)."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


# ------------------------------------------------------------------ the app

class HomeApp:
    def __init__(self, open_windows=True, pick=pick_folder, opener=open_path, check_updates=False):
        self.job = Job()
        self.scoring = None          # (project path, server, url): the scoring or browse window's server
        self.viewer = "score"        # what that server is: "score", "browse" (Browse images) or "image" (Open image)
        self.unsaved = {}            # what the scoring window has that is not saved, also once its server stopped (server.py)
        self.last_seen = time.time()
        self.open_windows = open_windows
        self.pick = pick
        self.opener = opener
        self.exit_app = lambda: None   # set by main(): closes the app so an update can replace it
        self.can_start = False         # set by main(): a wormscore://start link starts this app
        # Project settings open with unsaved changes (the page says so). wormscore's own window
        # closes without asking the page, so the window asks before closing (desktop.py).
        self.settings_dirty = False
        self.ask = None              # what another window asked this page to open (show_home)
        self.home_url = ""
        self.upd = {"info": None, "error": None, "checking": False, "dismissed": False,
                    "phase": "", "frac": None, "message": "", "result": None}
        self.update_starting = False   # an install or Go back is being checked (review of 1.26.31)
        # review of 1.26.31: a step could start while an update downloaded, and the app then closed mid-step
        self.job.refuse = lambda: UPDATING if self.updating() else None
        if check_updates:
            self.start_updates()

    def start_updates(self):
        """Read the last update's result and check for a newer version (only the copy that runs)."""
        self.upd["result"] = U.last_result()
        if load_settings()["update_check"]:
            self.check_for_update()

    # ---------------------------------------------------------------- updates

    def check_for_update(self, wait=False):
        """Ask GitHub for the latest release (no data about the user is sent)."""
        def run():
            try:
                self.upd.update(info=U.check(), error=None)
            except Exception as exc:        # the page says it in a sentence, app.log has the reason
                self.upd["error"] = getattr(exc, "plain", U.CHECK_FAILED)
                log_event(f"update check failed: {type(exc).__name__}: {exc}")
            finally:
                self.upd["checking"] = False
        self.upd["checking"] = True
        t = threading.Thread(target=run, daemon=True)
        t.start()
        if wait:
            t.join(10)

    def updating(self):
        return self.update_starting or self.upd["phase"] in ("downloading", "restarting")

    def update_view(self, statuses):
        s = load_settings()
        u, info = self.upd, self.upd["info"]
        kind = U.install_kind()
        newer = bool(info and U.is_newer(info["version"]))
        projects = U.unfinished_projects(statuses) if newer else []
        previous = U.previous_version() if kind in U.ASSETS else None
        return {"kind": kind, "enabled": s["update_check"], "checking": u["checking"], "error": u["error"],
                "latest": info["version"] if info else None, "newer": newer,
                "show": newer and not u["dismissed"] and s["skip_version"] != info["version"],
                "notes": info["notes"] if newer else "", "page": info["page"] if info else U.RELEASES_PAGE,
                "can_install": newer and kind in U.ASSETS and bool(info.get("asset")),
                "pip_command": U.PIP_COMMAND, "warning": U.warning_text(projects, info["version"]) if newer else "",
                "phase": u["phase"], "frac": u["frac"], "message": u["message"], "result": u["result"],
                "previous": previous,
                # review of 1.26.31: Go back between Build and Unblind gets the same warning as an update
                "back_warning": U.warning_text(U.unfinished_projects(statuses), previous, back=True) if previous else ""}

    def update_blocked(self):
        if self.job.running:
            return "A step is still running. Update when it is done."
        if self.scoring and time.time() - self.scoring[1].project.last_seen < 45:
            return "Close the scoring window first, then update."
        if self.updating():
            return "An update is already under way."
        return None

    def update_action(self, body):
        action = body.get("action")
        if action == "later":
            self.upd["dismissed"] = True
        elif action == "skip":
            if self.upd["info"]:
                s = load_settings()
                s["skip_version"] = self.upd["info"]["version"]
                save_settings(s)
        elif action == "check":
            self.upd["dismissed"] = False
            self.check_for_update(wait=True)
        elif action == "dismiss":
            self.upd["result"] = None
            if self.upd["phase"] == "error":
                self.upd.update(phase="", message="")
        elif action == "releases":
            open_in_browser(U.RELEASES_PAGE, "arjunkai/wormscore")
        elif action in ("install", "rollback"):
            if action == "install":
                info = self.upd["info"]
                if not (info and U.is_newer(info["version"])):
                    raise ValueError("No newer version found.")
            elif not U.previous_version():
                raise ValueError("There is no previous version to go back to.")
            # review of 1.26.31: a double click started two installs (both passed the check during the slow
            # project check below); the check and the phase are now set together, under the step lock
            with self.job.lock:
                blocked = self.update_blocked()
                if blocked:
                    raise ValueError(blocked)
                self.update_starting = True       # updating() from here on
            try:
                # review of 1.26.31: Go back between Build and Unblind is confirmed like an update
                s = load_settings()
                if U.unfinished_projects([project_status(p) for p in s["recent"]]) and body.get("confirmed") is not True:
                    raise ValueError("Confirm the update first: a project's Methods would cite two versions."
                                     if action == "install" else
                                     "Confirm going back first: a project's Methods would cite two versions.")
                self.upd.update(phase="downloading" if action == "install" else "restarting", frac=None, message="")
            finally:
                self.update_starting = False
            threading.Thread(target=self._run_update, args=(action,), daemon=True).start()
        else:
            return None
        return {"ok": True}

    def _run_update(self, action):
        def say(text):
            self.upd["message"] = text

        def progress(done, total):
            self.upd["frac"] = done / total if total else None
        try:
            if action == "install":
                U.install(self.upd["info"], say=say, progress=progress)
            else:
                back = U.rollback()
                s = load_settings()
                s["skip_version"] = __version__      # the older copy should not offer this one again
                save_settings(s)
                say(f"Going back to wormscore {back}.")
        # review of 1.26.31: only UpdateError and OSError were caught; any other error left "downloading" for good
        except Exception as exc:
            log_event(f"{action} failed: {type(exc).__name__}: {exc}")
            self.upd.update(phase="error", message=getattr(exc, "plain", U.TRY_AGAIN))
            return
        self.upd["phase"] = "restarting"
        time.sleep(2)            # lets the page show "Restarting" before the app closes
        # review of 1.26.31: never close in the middle of a step (none can start during an update)
        while self.job.running:
            time.sleep(0.5)
        self.stop_scoring()
        self.exit_app()

    def current(self):
        return load_settings()["project"]

    def state(self, since):
        s = load_settings()
        recent = [project_status(p) for p in s["recent"]]
        return {"version": __version__, "theme": s["theme"], "recent": recent, "can_start": self.can_start,
                "own_window": DESKTOP is not None,
                "ask": self.ask if self.ask and self.ask["project"] == s["project"] else None,
                "update": self.update_view(recent),
                "project": project_status(s["project"]) if s["project"] else None,
                "scoring_url": self.scoring[2] if self.scoring and self.scoring[0] == s["project"] else None,
                "job": self.job.snapshot(since)}

    def need_project(self):
        p = self.current()
        if not p or not (Path(p) / "config.json").is_file():
            raise ValueError("Choose a project folder that has a config.json, or make a new one.")
        return Path(p)

    def run_step(self, body):
        from .pipeline import inventory, prepare
        from .unblind import unblind
        p = self.need_project()
        step = body.get("step")
        if self.viewer == "browse" and self.scoring and self.scoring[0] == str(p):
            self.stop_scoring()       # Browse lists what Scan, Build and Unblind change
        if step == "scan":
            fn = lambda: inventory(p, log=self.job.say, progress=self.job.progress)
            title = "Scan data"
        elif step == "build":
            mode = body.get("mode", "new")
            if mode not in ("new", "keep", "reassign", "add"):
                raise ValueError("unknown build mode")
            if self.scoring and self.scoring[0] == str(p):
                self.stop_scoring()   # no scoring while the blind set is rebuilt
            fn = lambda: prepare(p, reassign=mode == "reassign", add=mode == "add", log=self.job.say)
            title = BUILD_TITLES[mode]
        elif step == "unblind":
            if body.get("finished") is not True:
                raise ValueError("Tick 'I have finished scoring' first. Unblinding reveals genotypes.")
            fn = lambda: unblind(p, finished=True, anyway=body.get("anyway") is True, log=self.job.say)
            title = "Unblind"
        else:
            raise ValueError("unknown step")
        if not self.job.start(title, p, fn):
            raise ValueError("Another step is still running.")
        return {"ok": True}

    def second_scorer(self, body):
        """Make a package for a second scorer, or bring their scores back. Both run as a step."""
        from . import scorers
        p = self.need_project()
        if scorers.package_info(p):
            raise ValueError("This folder is itself a second scorer's package.")
        if body.get("action") == "export":
            name = body.get("scorer")
            pct = body.get("percent")
            if not isinstance(name, str) or not scorers.NAME.fullmatch(name.strip()):
                raise ValueError("Give the second scorer a short name (letters, digits, spaces, . _ -; up to 40 characters).")
            if isinstance(pct, bool) or not isinstance(pct, (int, float)) or not 1 <= pct <= 100:
                raise ValueError("The share of images must be from 1 to 100%.")
            d = self.pick(f"Choose a new, empty folder for {name.strip()}'s package (outside the project)")
            if not d:
                return {"ok": False}
            fn = lambda: scorers.export_package(p, name.strip(), d, fraction=pct / 100, log=self.job.say)
            title = "Create second-scorer package"
        elif body.get("action") == "import":
            d = self.pick("Choose the package folder the second scorer sent back")
            if not d:
                return {"ok": False}
            fn = lambda: scorers.import_scores(p, d, log=self.job.say)
            title = "Import second scorer's scores"
        else:
            raise ValueError("unknown second-scorer action")
        if not self.job.start(title, p, fn):
            raise ValueError("Another step is still running.")
        return {"ok": True}

    def bleed(self, body):
        """Measure bleed-through on a folder of single-label control images (1.20.0)."""
        from . import bleed as BL
        p = self.need_project()
        kind = body.get("kind")
        if kind not in BL.KINDS:
            raise ValueError("unknown kind of control")
        d = self.pick("Choose the folder with the " + ("identity-only" if kind == "identity-only" else "reporter-only")
                      + " control images")
        if not d:
            return {"ok": False}
        if not self.job.start("Bleed-through check", p, lambda: BL.measure(p, d, kind, log=self.job.say)):
            raise ValueError("Another step is still running.")
        return {"ok": True}

    def flat_field(self, body):
        """Set or turn off the flat-field correction (1.21.0). With a blind set already built (allowed only
        before scoring), it is rebuilt keeping its codes, so the coded images match the setting."""
        from . import flatfield as FF
        from .pipeline import prepare
        p = self.need_project()
        if body.get("action") == "off":
            fn0 = lambda: FF.turn_off(p, log=self.job.say)
            title = "Turn off flat-field correction"
        elif body.get("action") == "set":
            across, between = body.get("across_field") is True, body.get("between_sessions") is True
            if not (across or between):
                raise ValueError("Choose what to correct.")
            d = self.pick("Choose the folder with the slide images")
            if not d:
                return {"ok": False}
            dark = None
            if body.get("dark") is True:
                dark = self.pick("Choose the folder with the dark images")
                if not dark:
                    return {"ok": False}
            fn0 = lambda: FF.measure(p, d, dark, across, between, log=self.job.say)
            title = "Flat-field correction"
        elif body.get("action") == "add":
            # 1.21.1: allowed after scoring began; nothing already coded changes, so no rebuild
            d = self.pick("Choose the folder with the slide images of the new sessions")
            if not d:
                return {"ok": False}
            fn, title = (lambda: FF.add_sessions(p, d, log=self.job.say)), "Add slide images"
            if not self.job.start(title, p, fn):
                raise ValueError("Another step is still running.")
            return {"ok": True}
        else:
            raise ValueError("unknown flat-field action")

        def fn():
            fn0()
            if (p / "key" / "key.csv").is_file():
                self.job.say("Rebuilding the blind set, keeping its codes...")
                prepare(p, log=self.job.say)
        if self.scoring and self.scoring[0] == str(p) and (p / "key" / "key.csv").is_file():
            self.stop_scoring()
        if not self.job.start(title, p, fn):
            raise ValueError("Another step is still running.")
        return {"ok": True}

    def interim(self):
        """Interim totals of the answers saved so far (1.17.0), recorded in log.md as an interim look.
        Pooled over all images: nothing by genotype, nothing about hidden repeats."""
        from . import interim as I
        p = self.need_project()
        if (p / "outputs" / "unblinded" / "summary.txt").is_file():
            raise ValueError("The project is unblinded: the results are in outputs\\unblinded.")
        rep = I.report(p)
        if not rep["scored"]:
            raise ValueError("Nothing is scored yet.")
        I.record(p, rep)
        return {"ok": True, "report": rep}

    def practice(self, body):
        """Make a practice set from this (finished) project, or record a finished practice set."""
        from . import practice as PR
        from .scorers import package_info
        p = self.need_project()
        if package_info(p):
            raise ValueError("This folder is a package or practice set: it can only be scored.")
        if body.get("action") == "make":
            n, sure = body.get("n"), body.get("sure_only", True)
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= PR.MAX_IMAGES:
                raise ValueError(f"A practice set has 1 to {PR.MAX_IMAGES} images.")
            d = self.pick("Choose a new, empty folder for the practice set (outside the project)")
            if not d:
                return {"ok": False}
            fn = lambda: PR.make_practice_set(p, d, n=n, sure_only=sure is not False, log=self.job.say)
            if not self.job.start("Create practice set", p, fn):
                raise ValueError("Another step is still running.")
            return {"ok": True}
        if body.get("action") == "add":
            d = self.pick("Choose the practice set folder you scored")
            if not d:
                return {"ok": False}
            try:
                rec = PR.add_result(p, d, log=lambda *a: None)
            except SystemExit as exc:
                raise ValueError(str(exc))
            return {"ok": True, "result": rec}
        raise ValueError("unknown practice action")

    def start_scoring(self, viewer="score"):
        """Open the scoring window, or (viewer="browse") the same window browsing images."""
        if viewer == "browse":
            from .browse import make_server
        else:
            from .server import make_server
        p = str(self.need_project())
        if self.job.running:
            raise ValueError(f"A step is still running. Open {'Browse images' if viewer == 'browse' else 'scoring'} when it is done.")
        return self.open_viewer(p, viewer, lambda port: make_server(p, port=port))

    def open_viewer(self, key, viewer, make, show=True):
        """Start (or keep) the viewer window's server: one at a time, for one project or file (key)."""
        started = time.time()
        same = bool(self.scoring and self.scoring[0] == key and self.viewer == viewer)
        if not same:
            self.stop_scoring()
            try:
                try:
                    srv = make(SCORE_PORT if self.open_windows else 0)
                except OSError:        # the fixed port is taken by another program
                    srv = make(0)
            except SystemExit as exc:
                raise ValueError(str(exc))
            srv.project.can_start = self.can_start
            srv.project.unsaved = self.unsaved
            srv.project.show_home = self.show_home
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.scoring = (key, srv, f"http://127.0.0.1:{srv.server_address[1]}")
            self.viewer = viewer
        if self.open_windows and show:
            self.show_scoring_window(started, new_server=not same)
        return {"ok": True, "url": self.scoring[2]}

    def open_image(self, body):
        """Open image (1.28.0, single.py): one microscope file in the Browse viewer, without a project. The first
        call picks the file; a file with several fluorescence channels comes back with them, and the page asks which
        to show and calls again with path and channel."""
        from . import single
        if self.job.running:
            raise ValueError("A step is still running. Open the image when it is done.")
        if self.scoring and self.viewer == "score" and time.time() - self.scoring[1].project.last_seen <= 25:
            raise ValueError("The scoring window is open. Close it first: the image opens in the same window.")
        path = str(body.get("path") or "")
        if not path:
            path = self.pick("Choose a microscope image", file=True,
                             types=[("Microscope images", " ".join(single.FORMATS))]) or ""
            if not path:
                return {"ok": False}
        channel = body.get("channel")
        if channel is None:
            ask = single.choices(path)
            if ask["channels"]:
                return {"ok": True, "path": path, "name": ask["name"], "choose": ask["channels"]}
            channel = ask["suggested"]
        if not isinstance(channel, int) or isinstance(channel, bool):
            raise ValueError("unknown channel")
        projects = load_settings().get("recent") or []
        return {**self.open_viewer(f"{path}#{channel}", "image",
                                   lambda port: single.make_server(path, channel, projects, port=port)),
                "recorded_in": self.scoring[1].project.recorded_in}

    def show_home(self, ask=None):
        """The way back from the scoring window: the home window comes to the front, on the project that is scored. A page
        with changes in Project settings that are not saved stays as it is. ask: a genotype rule to begin there (Browse images, "Change")."""
        if self.scoring and self.viewer != "image" and not self.settings_dirty:
            remember(self.scoring[0])
        if ask and self.scoring and self.viewer == "browse":
            self.ask = {**ask, "id": time.time_ns() // 1000, "project": self.scoring[0]}
        if DESKTOP:
            DESKTOP.open("home", self.home_url, HOME_TITLE, (1200, 820))
        elif self.open_windows and self.home_url:       # an Edge or browser window: finding it can take a few seconds
            threading.Thread(target=show_home_window, args=(self, self.home_url, time.time()), daemon=True).start()

    def show_scoring_window(self, started, new_server=False):
        """Bring an open scoring window of this project forward instead of opening a second one.
        A window left open while wormscore was not running checks in every few seconds; a
        window of another project is refused by the server and never counts as checking in."""
        project = self.scoring[1].project
        if DESKTOP:
            # the app's own scoring window: reloaded when its server is new (another project)
            DESKTOP.open("scoring", self.scoring[2], f"{BROWSE_TITLE if self.viewer in ('browse', 'image') else SCORE_TITLE}: "
                         f"{project.cfg['project_name']} - wormscore",
                         (1500, 900), reload=new_server)
            return
        windows = find_app_windows(SCORE_TITLE)
        if windows:
            end = started + 6
            while time.time() < end and time.time() - project.last_seen > 25:
                time.sleep(0.25)
            if time.time() - project.last_seen <= 25:
                raise_window(windows[0])
                return
        open_window(self.scoring[2], (1500, 900))

    def scoring_follows(self):
        """The criteria changed: the scoring window that is open goes on at the same address. It notices the new criteria at its next
        check-in, offers to keep what is not saved and loads them (app.js, outOfDate). Its server used to stop here, so until
        somebody pressed Continue scoring the window said that wormscore is not running, and took answers it could not keep."""
        key, srv, _ = self.scoring
        port, seen, viewer = srv.server_address[1], srv.project.last_seen, self.viewer
        self.stop_scoring()
        if viewer != "score":
            return
        from .server import make_server
        try:
            self.open_viewer(key, viewer, lambda _: make_server(key, port=port), show=False)
        except (OSError, ValueError):
            return                      # as before: Continue scoring opens it again
        self.scoring[1].project.last_seen = seen

    def stop_scoring(self):
        if self.scoring:
            self.scoring[1].shutdown()
            self.scoring[1].server_close()
            self.scoring = None

    def quiet_for(self):
        seen = self.last_seen
        if self.scoring:
            seen = max(seen, self.scoring[1].project.last_seen)
        return time.time() - seen

    # Actions that never touch the image libraries: they answer at once, even while numpy and scipy
    # are still loading in the background.
    LIGHT_ROUTES = {"select", "asked", "dirty", "forget", "guide", "theme", "show", "settings", "update", "open"}
    # review of 1.26.31: routes that start a step or a scoring server, refused while an update is under way
    WORK_ROUTES = {"demo", "run", "second-scorer", "practice", "bleed", "flat-field", "autofluor", "score", "browse",
                   "open-image"}

    def post(self, route, body):
        if route not in self.LIGHT_ROUTES:
            heavy_imports()   # pipeline loads numpy and scipy; one thread at a time, instant once loaded
        if route in self.WORK_ROUTES and self.updating():
            raise ValueError(UPDATING)
        if route == "select":
            p = str(body.get("path", ""))
            if not (Path(p) / "config.json").is_file():
                raise ValueError("That folder has no config.json.")
            remember(p)
        elif route == "asked":
            self.ask = None
        elif route == "dirty":
            self.settings_dirty = body.get("dirty") is True
        elif route == "forget":
            s = load_settings()
            gone = str(body.get("path", ""))
            s["recent"] = [p for p in s["recent"] if not (gone and same_path(p, gone))]
            if s["project"] and gone and same_path(s["project"], gone):
                s["project"] = s["recent"][0] if s["recent"] else ""
            save_settings(s)
        elif route == "guide":
            # Opened in the system's default browser, not in the app window's Edge.
            open_in_browser(GUIDE_URL, "arjunkai/wormscore")
        elif route == "theme":
            s = load_settings()
            s["theme"] = "light" if body.get("theme") == "light" else "dark"
            save_settings(s)
        elif route == "show":
            if not DESKTOP:
                return None
            DESKTOP.open("home", self.home_url, HOME_TITLE, (1200, 820))
        elif route == "settings":
            s = load_settings()
            if isinstance(body.get("update_check"), bool):
                s["update_check"] = body["update_check"]
            save_settings(s)
        elif route == "update":
            return self.update_action(body)
        elif route == "open-project":
            d = self.pick("Choose a project folder (one with a config.json)")
            if not d:
                return {"ok": False}
            if not (Path(d) / "config.json").is_file():
                raise ValueError(f"{d} has no config.json. Use New project to make one.")
            remember(d)
        elif route == "new-project":
            d = self.pick("Choose an empty folder for the new project")
            if not d:
                return {"ok": False}
            from .config import template
            cfg = Path(d) / "config.json"
            if not cfg.exists():
                cfg.write_text(json.dumps(template(Path(d).name), indent=2), encoding="utf-8")
            remember(d)
            return {"ok": True, "settings": True}     # the page opens Project settings for the image folders
        elif route == "demo":
            d = self.pick("Choose an empty folder for the demo project")
            if not d:
                return {"ok": False}
            remember(d)
            if body.get("real") is True:
                from .realdemo import make_real_demo
                fn = lambda: make_real_demo(d, log=self.job.say)
            else:
                from .demo import make_demo
                fn = lambda: make_demo(d, log=self.job.say)
            if not self.job.start("Create demo", d, fn):
                raise ValueError("Another step is still running.")
        elif route == "project-settings":
            from . import editconfig
            action, p = body.get("action"), self.need_project()
            if action == "load":
                return {"ok": True, **editconfig.current(p)}
            if action == "preview":
                return editconfig.preview(p, body, others=load_settings()["recent"])
            if action == "preset":
                from .scoreform import preset_model
                return {"ok": True, "model": preset_model(body.get("preset"))}
            if action == "save":
                if self.job.running:
                    raise ValueError("A step is still running. Save when it is done.")
                r = editconfig.save(p, body)
                if (r.get("changed") or r.get("after_lock")) and self.scoring and self.scoring[0] == str(p):
                    # 1.30.1: also before the first score. The window read the settings once, when it opened: criteria
                    # edited after a look at the form were not asked, and the old analysis plan was recorded.
                    if r.get("form_changed") or r.get("after_lock"):
                        self.scoring_follows()   # the open scoring window still shows the old form
                    else:                     # nothing it shows: the window stays, and what is typed in it
                        from . import config
                        self.scoring[1].project.cfg = config.load(p)
                return r
            if action == "export-criteria":
                from .criteriafile import write_export
                if not str(body.get("name") or "").strip():
                    raise ValueError("Give the criteria a name first.")
                d = self.pick("Choose a folder for the criteria file")
                if not d:
                    return {"ok": False}
                path = write_export(p, d, body.get("form"), body.get("name"), body.get("version") or "",
                                    body.get("citation") or "")
                return {"ok": True, "path": str(path)}
            if action == "import-criteria":
                from .criteriafile import load
                return {"ok": True, **load(p, body.get("text"))}
            if action == "criteria-image":
                from .scoreform import save_image
                return {"ok": True, "path": save_image(p, body.get("data"), str(body.get("name") or "")[:100])}
            if action == "browse":
                d = self.pick("Choose the folder with the images")
                return {"ok": bool(d), "path": d or ""}
            raise ValueError("unknown settings action")
        elif route == "check-reading":
            # what wormscore reads from one file, to compare with the microscope software; writes nothing
            from .checkreading import text_for
            d = self.pick("Choose one microscope file", file=True)
            if not d:
                return {"ok": False}
            p = self.current()
            return {"ok": True, "text": text_for(Path(d), project=p if p and (Path(p) / "config.json").is_file() else None)}
        elif route == "second-scorer":
            return self.second_scorer(body)
        elif route == "practice":
            return self.practice(body)
        elif route == "interim":
            return self.interim()
        elif route == "bleed":
            return self.bleed(body)
        elif route == "flat-field":
            return self.flat_field(body)
        elif route == "autofluor":
            from . import autofluor as AF
            p = self.need_project()
            if not self.job.start("Gut autofluorescence check", p, lambda: AF.check(p, log=self.job.say)):
                raise ValueError("Another step is still running.")
        elif route == "run":
            return self.run_step(body)
        elif route == "score":
            return self.start_scoring()
        elif route == "browse":
            return self.start_scoring("browse")
        elif route == "open-image":
            return self.open_image(body)
        elif route == "open":
            p = self.need_project()
            target = {"folder": p, "config": p / "config.json", "results": p / "outputs" / "unblinded"}.get(body.get("what"))
            if body.get("what") == "package":
                from .scorers import package_folder
                target = package_folder(p, body.get("id"))
            if target is None or not target.exists():
                raise ValueError("Nothing to open yet.")
            self.opener(target)
        else:
            return None
        return {"ok": True}


def make_handler(app):
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_json(self, obj, status=200):
            body = json.dumps(obj).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def send_file(self, path, ctype):
            self.send_bytes(path.read_bytes(), ctype)

        def send_bytes(self, data, ctype):
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def local_request(self):
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            return host in LOCAL_HOSTS

        def failed(self, exc):
            """An unexpected error is reported to the page (and the app log) instead of dropping
            the connection, which the page would read as "wormscore is not running"."""
            log_event(f"error: {type(exc).__name__}: {exc}")
            why = f"{exc.strerror}: {exc.filename}" if isinstance(exc, OSError) and exc.strerror and exc.filename                 else str(exc) or type(exc).__name__
            self.send_json({"ok": False, "error": f"That did not work. {why}"}, 500)

        def do_GET(self):
            try:
                self.get()
            except (ConnectionError, BrokenPipeError):
                pass
            except (Exception, SystemExit) as exc:
                self.failed(exc)

        def do_POST(self):
            try:
                self.post()
            except (ConnectionError, BrokenPipeError):
                pass
            except (Exception, SystemExit) as exc:
                self.failed(exc)

        def get(self):
            if not self.local_request():
                return self.send_error(403)
            app.last_seen = time.time()
            url = urlparse(self.path)
            parts = [p for p in url.path.split("/") if p]
            if not parts:
                # the version goes in before the page is sent, so it is never an empty pill
                # and the saved theme, so a light-mode user never sees a dark flash first
                theme = "light" if load_settings().get("theme") == "light" else "dark"
                page = (STATIC / "home.html").read_text(encoding="utf-8").replace(
                    '<span class="ver" id="ver"></span>', f'<span class="ver" id="ver">{__version__}</span>', 1
                ).replace('<html lang="en" data-theme="dark">', f'<html lang="en" data-theme="{theme}">', 1)
                return self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8")
            if parts[0] == "static" and len(parts) == 2 and parts[1] in HOME_FILES:
                return self.send_file(STATIC / parts[1], HOME_FILES[parts[1]])
            if parts == ["favicon.ico"]:
                return self.send_file(STATIC / "icon.svg", "image/svg+xml")
            if parts[0] == "criteria" and len(parts) == 2:
                from .scoreform import image_file
                p = app.current()
                f = image_file(p, "criteria/" + parts[1]) if p else None
                if f is not None and f.is_file():
                    return self.send_file(f, "image/png" if f.suffix == ".png" else "image/jpeg")
            if parts == ["api", "state"]:
                since = parse_qs(url.query).get("since", ["0"])[0]
                return self.send_json(app.state(int(since) if since.isdigit() else 0))
            self.send_error(404)

        def post(self):
            # Same rules as the scoring server: a local Host, a JSON body, and a local origin.
            origin = self.headers.get("Origin")
            if not self.local_request() or self.headers.get("Content-Type", "").split(";")[0] != "application/json" \
                    or (origin and origin.split("://")[-1].rsplit(":", 1)[0] not in LOCAL_HOSTS):
                return self.send_error(403)
            # a criteria file of up to 60 MiB arrives as JSON text, which escaping can make longer
            if not read_body_first(self, limit=160 * 1024 * 1024):
                return
            app.last_seen = time.time()
            parts = [p for p in self.path.split("/") if p]
            if len(parts) != 2 or parts[0] != "api":
                return self.send_error(404)
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except json.JSONDecodeError:
                return self.send_error(400)
            try:
                result = app.post(parts[1], body if isinstance(body, dict) else {})
            except (ValueError, SystemExit) as exc:
                # review of 1.26.31: a settings check stops with SystemExit, which is not an Exception; the request
                # thread then ended without an answer and the page saw a dropped connection
                return self.send_json({"ok": False, "error": str(exc)}, 400)
            if result is None:
                return self.send_error(404)
            self.send_json(result)

    return Handler


def should_close(app, now=None):
    """Close the app when its windows are gone. Never while a step or an update runs."""
    now = time.time() if now is None else now
    if app.job.running or app.updating():
        return False
    if WINDOWS["tracking"] and WINDOWS["last"]:
        return now - WINDOWS["last"] > WINDOW_GONE_S and app.quiet_for() > WINDOW_GONE_S
    return app.quiet_for() > IDLE_EXIT_S


def any_app_window():
    return bool(find_app_windows(HOME_TITLE) or find_app_windows(SCORE_TITLE))


def watchdog_step(app, tick, now, window_open=any_app_window):
    """One check of the watchdog (every 5 s). True when the app should close now."""
    if now - tick > 20:
        # The computer slept (lid closed): nothing ran meanwhile, so neither the pages'
        # check-ins nor the window watch say anything about whether a window is open.
        log_event(f"woke after about {now - tick:.0f} s asleep")
        WINDOWS["last"] = app.last_seen = now
    if not should_close(app, now):
        return False
    # Look once more, right now, before closing (Windows): a window that is there keeps the
    # app running whatever the timers say.
    if window_open():
        WINDOWS["last"] = now
        return False
    log_event(close_reason(app, now))
    return True


def close_reason(app, now=None):
    now = time.time() if now is None else now
    seen = f"last window seen {now - WINDOWS['last']:.0f} s ago" if WINDOWS["last"] else "no window seen"
    return f"closing: {seen}, page quiet {app.quiet_for():.0f} s"


LAUNCH_SCHEME = "wormscore"
FROM_LINK = "--from-link"    # marks a start from the link; every other argument is then ignored


def link_launch(argv):
    """True when the app was started from a wormscore:// link. A web page chooses that link,
    so nothing from such a start may reach the command line (no prepare, unblind, ...)."""
    return any(a == FROM_LINK or a.lower().startswith(LAUNCH_SCHEME + ":") for a in argv)

# Gives Start menu and desktop shortcuts to this wormscore.exe the app's taskbar ID, so a pin
# made from them groups with the app windows (which carry the same ID) instead of showing a
# second button. Arguments: exe path, app ID. Prints one line per shortcut it changed.
SHORTCUT_FIX = r"""param([string]$Exe, [string]$Id)
Add-Type @'
using System; using System.Runtime.InteropServices;
[StructLayout(LayoutKind.Sequential, Pack = 4)] public struct PK { public Guid fmtid; public uint pid; }
[StructLayout(LayoutKind.Explicit)] public struct PV { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr p; [FieldOffset(16)] public IntPtr pad; }
[ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IPS { void GetCount(out uint c); void GetAt(uint i, out PK k); void GetValue(ref PK k, out PV v); void SetValue(ref PK k, ref PV v); void Commit(); }
[ComImport, Guid("0000010b-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IPF { void GetClassID(out Guid g); [PreserveSig] int IsDirty(); void Load([MarshalAs(UnmanagedType.LPWStr)] string f, uint m); void Save([MarshalAs(UnmanagedType.LPWStr)] string f, bool r); void SaveCompleted(string f); void GetCurFile(out IntPtr f); }
public static class WsLink {
  static PK Key() { PK k = new PK(); k.fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"); k.pid = 5; return k; }
  static object Open(string path, uint mode) { object o = Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("00021401-0000-0000-C000-000000000046"))); ((IPF)o).Load(path, mode); return o; }
  public static string Get(string path) { PK k = Key(); PV v; ((IPS)Open(path, 0)).GetValue(ref k, out v); return v.vt == 31 ? Marshal.PtrToStringUni(v.p) : ""; }
  public static void Set(string path, string id) { object o = Open(path, 2); PK k = Key(); PV v = new PV(); v.vt = 31; v.p = Marshal.StringToCoTaskMemUni(id); ((IPS)o).SetValue(ref k, ref v); ((IPS)o).Commit(); ((IPF)o).Save(path, true); }
}
'@
$sh = New-Object -ComObject WScript.Shell
$dirs = @([Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('Desktop'))
foreach ($d in $dirs) {
  if (-not $d -or -not (Test-Path -LiteralPath $d)) { continue }
  Get-ChildItem -LiteralPath $d -Filter *.lnk -Recurse -Depth 2 -ErrorAction SilentlyContinue | ForEach-Object {
    try {
      if ($sh.CreateShortcut($_.FullName).TargetPath -ieq $Exe -and [WsLink]::Get($_.FullName) -ne $Id) {
        [WsLink]::Set($_.FullName, $Id); "set $($_.FullName)" }
    } catch { "skipped $($_.FullName): $($_.Exception.Message)" }
  }
}
"""


def fix_shortcuts():
    """Once per version of the downloaded Windows app: see SHORTCUT_FIX. Runs hidden, in the
    background, and only touches shortcuts that point at this wormscore.exe."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    marker = U.data_dir() / f"shortcuts-{__version__}.done"
    if marker.exists():
        return

    def run():
        try:
            script = U.data_dir() / "shortcut-fix.ps1"
            script.parent.mkdir(parents=True, exist_ok=True)     # not there yet on a first start
            script.write_text(SHORTCUT_FIX, encoding="utf-8")
            r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                                "-Exe", sys.executable, "-Id", APP_ID], capture_output=True, text=True,
                               timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for line in r.stdout.splitlines():
                log_event(f"shortcut: {line}")
            if r.returncode == 0:
                marker.write_text("", encoding="utf-8")
        except (OSError, subprocess.SubprocessError) as exc:
            log_event(f"shortcut fix failed: {exc}")
    threading.Thread(target=run, daemon=True).start()


def register_launch_link():
    """Windows, downloaded app: let a wormscore://start link (the Start wormscore button on a
    window that lost its connection) start this copy of the app. Written for this user only."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return False
    import winreg
    command = f'"{sys.executable}" {FROM_LINK} "%1"'
    key = rf"Software\Classes\{LAUNCH_SCHEME}"
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key + r"\shell\open\command") as k:
            if winreg.QueryValueEx(k, "")[0] == command:
                return True
    except OSError:
        pass
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:wormscore")
            winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key + r"\shell\open\command") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, command)
        return True
    except OSError:
        return False


def make_home_server(app, port=0):
    return LocalServer(("127.0.0.1", port), make_handler(app))


def running_home(port):
    """The version of a wormscore home screen already answering on this port, or None."""
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state", timeout=3) as r:
            return json.loads(r.read().decode("utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        return None


def wait_for_running_home(port, wait_s=20):
    """review of 1.26.31: a second start while the first copy was still starting (port bound, not yet
    answering) started a second copy on another port. While the port takes connections, wait for it."""
    import socket
    end = time.time() + wait_s
    while True:
        version = running_home(port)
        if version or time.time() >= end:
            return version
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
        except OSError:
            return None         # nothing listens there now
        time.sleep(0.5)


def show_home_window(app, url, started):
    """Open the home window, or bring forward one that is already open. A window left open while
    wormscore was not running reconnects by itself (same address) within a few seconds."""
    _start_icon_keeper()       # watches the windows (and sets their icons) even when none is opened here
    windows = find_app_windows(HOME_TITLE)
    if windows:
        end = started + 8
        while time.time() < end and app.last_seen <= started:
            time.sleep(0.25)
        if app.last_seen > started:
            raise_window(windows[0])
            return
    open_window(url)


def ask_running_copy_to_show():
    """A second start: ask the running wormscore to bring its home window forward. Lets that
    copy take the foreground (only the program the user just started may give that right)."""
    import urllib.request
    if sys.platform == "win32":
        try:
            ctypes_windll = __import__("ctypes").windll
            ctypes_windll.user32.AllowSetForegroundWindow(-1)    # ASFW_ANY
        except (AttributeError, OSError):
            pass
    req = urllib.request.Request(f"http://127.0.0.1:{HOME_PORT}/api/show", data=b"{}", method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except OSError:
        return False


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if link_launch(argv):
        argv = []              # started from the link: just the app window
    if "--classic" in argv:
        from .launcher import main as classic
        return classic()
    from . import desktop
    desktop.set_app_id()       # before any window: every window then lands on the pinned button
    dpi_aware()
    started = time.time()
    app = HomeApp()
    try:
        srv = make_home_server(app, HOME_PORT)
    except OSError:
        if wait_for_running_home(HOME_PORT):
            # wormscore is already running: show its window instead of starting a second copy
            log_event("already running: showing its window")
            if ask_running_copy_to_show():
                return
            windows = find_app_windows(HOME_TITLE)
            if windows:
                raise_window(windows[0])
            else:
                open_window(f"http://127.0.0.1:{HOME_PORT}")
            return
        srv = make_home_server(app)
    app.start_updates()
    app.can_start = register_launch_link()
    fix_shortcuts()
    url = app.home_url = f"http://127.0.0.1:{srv.server_address[1]}"
    desktop.unblock_app_files(log_event)       # before .NET loads, or the own windows cannot start
    use_desktop = "--edge-window" not in argv and desktop.available()
    if use_desktop:
        # marks the page as shown in wormscore's own window; a leftover Edge window (from an
        # update from 0.8) loads it without the mark and says the app moved to its own window
        app.home_url = url + "/?window=own"
    log_event(f"started on port {srv.server_address[1]}"
              f" ({'own windows' if use_desktop else 'Edge or browser window'})")
    # numpy, scipy and Pillow load a few seconds after start, off the main thread: the window
    # opens without waiting for them, and the first region saved later does not wait either.
    preload = threading.Timer(3, first_save_imports)
    preload.daemon = True
    preload.start()
    if use_desktop:
        try:
            return run_desktop(app, srv, url, desktop)
        except Exception as exc:     # WebView2 failed to start: the Edge window still works
            log_event(f"own windows failed, using an Edge window: {type(exc).__name__}: {exc}")
            global DESKTOP
            DESKTOP = None
            # run_desktop closed its server on the way out; the Edge window needs a running one
            try:
                srv = make_home_server(app, HOME_PORT)
            except OSError:
                srv = make_home_server(app)
            url = app.home_url = f"http://127.0.0.1:{srv.server_address[1]}"
    run_edge_window(app, srv, url, started)


def run_desktop(app, srv, url, desktop):
    """wormscore's own windows: the app ends when its last window closes."""
    global DESKTOP
    DESKTOP = desktop.Desktop(app, log=log_event, sizes=lambda: load_settings()["windows"],
                              remember=remember_window)

    def exit_app():
        log_event("closing for an update or go back")
        DESKTOP.close_all()
    app.exit_app = exit_app
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    DESKTOP.open("home", app.home_url, HOME_TITLE, (1200, 820))
    try:
        DESKTOP.run(U.data_dir())
        log_event("last window closed")
    except BaseException as exc:
        log_event(f"stopped by an error: {type(exc).__name__}: {exc}")
        raise
    finally:
        app.stop_scoring()
        srv.shutdown()
        srv.server_close()


def run_edge_window(app, srv, url, started):
    """Edge app windows (or the default browser): the app watches for its windows to close."""
    def exit_app():
        log_event("closing for an update or go back")
        threading.Thread(target=srv.shutdown, daemon=True).start()
    app.exit_app = exit_app

    def watchdog():
        tick = time.time()
        while True:
            time.sleep(5)
            now = time.time()
            if watchdog_step(app, tick, now):
                srv.shutdown()
                return
            tick = now
    threading.Thread(target=watchdog, daemon=True).start()
    threading.Thread(target=show_home_window, args=(app, url, started), daemon=True).start()
    from . import macapp
    if macapp.available():
        return run_mac_app(app, srv, url, macapp)
    try:
        srv.serve_forever()
    except BaseException as exc:
        log_event(f"stopped by an error: {type(exc).__name__}: {exc}")
        raise
    finally:
        app.stop_scoring()
        srv.server_close()


def run_mac_app(app, srv, url, macapp):
    """Mac app: the server runs on a thread and Cocoa's event loop on the main thread, so macOS
    can reach the app. Opening it again shows the home page; Quit closes it cleanly."""
    ended = threading.Event()

    def serve():
        try:
            srv.serve_forever()
        except BaseException as exc:
            log_event(f"stopped by an error: {type(exc).__name__}: {exc}")
        ended.set()
        macapp.stop()            # closed by the watchdog, for an update, or by an error

    def reopen():
        log_event("opened again: showing the home page")
        threading.Thread(target=open_window, args=(url,), daemon=True).start()

    def quit_now():
        if not ended.is_set():
            log_event("closing: quit from the Dock or menu")
            srv.shutdown()
        app.stop_scoring()
        srv.server_close()

    threading.Thread(target=serve, daemon=True).start()
    macapp.run(reopen, lambda: macapp.quit_question(app), quit_now)


if __name__ == "__main__":
    main()
