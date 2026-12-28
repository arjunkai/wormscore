"""Image folders and genotype rules, edited from the home page instead of by hand in config.json.

Only these fields of each source are edited here: name, path, original_path, genotypes,
default_genotype and exclude. Every other setting of a source (note, imagej_tiff) and every other
part of config.json is kept exactly as it was. The whole file is checked with config.check before
it is written, so the app can never save a config that the next step would refuse.

Once scoring has started, the folders and rules that built the blind set are locked: changing
them would change which images belong to which genotype after someone has looked at them. New
folders can still be added, for the Add new images step.
"""
import hashlib
import json
import os
import threading
import time
from pathlib import Path

from . import config as C

FIELDS = ("name", "path", "original_path", "genotypes", "default_genotype", "exclude")
MAX_TEXT = 500
# A project name is shown in window titles, the project list and package names, and is the
# default name of exported criteria (at most 80): a new or changed name is kept to 80 characters.
# A longer name already in config.json is kept as it is, so older projects still open and save.
MAX_NAME = 80


def scoring_started(project):
    d = Path(project) / "scoring"
    return d.is_dir() and any(d.iterdir())


def _raw(project):
    return json.loads((Path(project) / "config.json").read_text(encoding="utf-8"))


def current(project):
    """What the settings dialog shows: the project name and the editable part of each source."""
    from .scorers import package_info
    project = Path(project)
    if package_info(project):
        raise ValueError("This is a second scorer's package. Its settings come from the original project.")
    raw = _raw(project)
    sources = []
    for s in raw.get("sources", []):
        sources.append({k: s.get(k, [] if k in ("genotypes", "exclude") else "") for k in FIELDS}
                       | {"default_genotype": s.get("default_genotype", "UNKNOWN"), "original_path": C.original_path(s)})
    from . import scoreform
    from . import analysis
    from . import markers
    return {"project_name": raw.get("project_name", ""), "sources": sources, "versions": versions(raw),
            "locked": len(sources) if scoring_started(project) else 0, "form": scoreform.current(project),
            "analysis": analysis.current(project, scoreform._cfg_from_raw(raw)), "markers": markers.current(project, raw)}


def _text(v, what, required=True):
    if not isinstance(v, str):
        raise ValueError(f"{what} must be text.")
    v = v.strip()
    if required and not v:
        raise ValueError(f"{what} is empty.")
    if len(v) > MAX_TEXT or any(ord(c) < 32 for c in v):
        raise ValueError(f"{what} is too long or has a line break in it.")
    return v


def _rules(rows, a, b, where):
    if not isinstance(rows, list):
        raise ValueError(f"{where}: the rules must be a list.")
    out = []
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            raise ValueError(f"{where}: rule {i} is not filled in.")
        out.append({a: _text(r.get(a), f"{where}, rule {i}: the pattern"),
                    b: _text(r.get(b), f"{where}, rule {i}: the {'genotype' if b == 'genotype' else 'reason'}")})
    return out


def clean(body):
    """The dialog's answers, checked field by field. Returns (project_name, sources)."""
    name = _text(body.get("project_name"), "The project name")
    rows = body.get("sources")
    if not isinstance(rows, list):
        raise ValueError("No image folders were sent.")
    sources, seen = [], set()
    for i, s in enumerate(rows, 1):
        if not isinstance(s, dict):
            raise ValueError(f"Image folder {i} is not filled in.")
        label = _text(s.get("name"), f"Image folder {i}: the name")
        if label.lower() in seen:
            raise ValueError(f"Two image folders are called \"{label}\". Give each its own name.")
        seen.add(label.lower())
        where = f"Folder \"{label}\""
        sources.append({
            "name": label,
            "path": _text(s.get("path"), f"{where}: the folder"),
            "original_path": _text(s.get("original_path", ""), f"{where}: where the files first came from", False),
            "genotypes": _rules(s.get("genotypes", []), "match", "genotype", where),
            "default_genotype": _text(s.get("default_genotype") or "UNKNOWN", f"{where}: the default genotype"),
            "exclude": _rules(s.get("exclude", []), "match", "reason", where),
        })
    return name, sources


def merged(project, body):
    """The new raw config.json: edited fields replaced, everything else kept."""
    project = Path(project)
    info = current(project)              # refuses packages
    raw = _raw(project)
    if "sources" not in body and "project_name" not in body:
        return raw                       # the Scoring criteria page: only the criteria change
    name, sources = clean(body)
    if len(name) > MAX_NAME and name != raw.get("project_name"):
        raise ValueError(f"The project name is longer than {MAX_NAME} characters. Shorten it; "
                         "the full title of the study can go in the Methods.")
    old = raw.get("sources", [])
    locked = info["locked"]
    if locked:
        if len(sources) < locked:
            raise ValueError("Scoring has started, so a folder whose images have codes cannot be removed. "
                             "Exclude images with a rule instead.")
        if any(_editable(old[i]) != _editable(sources[i]) for i in range(locked)) and not folders_reason(body):
            raise ValueError("Scoring has started, so the folders and rules that built the blind set are locked. "
                             "Use Change anyway... to change them with a reason, which goes into log.md.")
    new_sources = []
    for i, s in enumerate(sources):
        frm = _origin(body, i, len(old))
        keep = dict(old[frm]) if frm is not None else {}
        for k in FIELDS:
            keep.pop(k, None)
        entry = {"name": s["name"], "path": s["path"]}
        if s["original_path"]:
            entry["original_path"] = s["original_path"]
        entry["genotypes"] = s["genotypes"]
        entry["default_genotype"] = s["default_genotype"]
        if s["exclude"]:
            entry["exclude"] = s["exclude"]
        new_sources.append(entry | keep)
    out = dict(raw)
    out["project_name"] = name
    out["sources"] = new_sources
    return out


def folders_reason(body):
    """The reason typed for changing image folders after scoring began (1.21.2), or ""."""
    r = body.get("folders_reason")
    return " ".join(r.split())[:MAX_REASON] if isinstance(r, str) else ""


def only_renamed(before, after):
    """{old name: new name} for each genotype of which only the name changed ({code: genotype} before and after): every coded image
    that had it gets the new name, and no other image has or had that name. An image moved to another genotype is no renaming."""
    out = {}
    for name in sorted(set(before.values())):
        codes = {c for c, g in before.items() if g == name}
        new = {after[c] for c in codes}
        if len(new) == 1 and not new & {"UNKNOWN", *before.values()} and codes == {c for c, g in after.items() if g in new}:
            out[name] = new.pop()
    return out


def renamed_genotypes(project, old_raw, raw):
    """only_renamed for the new rules: in this save, or since scoring began, when a genotype in two folders is renamed in one after the
    other."""
    from .files import read_csv, score_history
    key = Path(project) / "key" / "key.csv"
    folders = {o.get("name", ""): (Path(o.get("path", "")), n) for o, n in zip(old_raw.get("sources", []), raw.get("sources", []))}
    before, after = {}, {}
    for r in read_csv(key) if key.is_file() else []:
        before[r["code"]] = after[r["code"]] = r.get("genotype", "")
        base, rules = folders.get(r.get("source"), (None, None))
        try:
            rel = str(Path(r.get("local_path", "")).relative_to(base)).replace("\\", "/")
        except (ValueError, TypeError):
            continue
        after[r["code"]] = C.genotype_for(rules, rel)
    changed = Path(project) / "key" / "changes_after_scoring.csv"
    out, first = only_renamed(before, after), dict(before)
    for r in reversed(read_csv(changed) if changed.is_file() else []):
        if r.get("field") == "genotype" and r.get("code") in first:
            first[r["code"]] = r.get("before", "")
    if first != before:
        from .analysis import renamed_since
        from .scoreform import _cfg_from_raw
        known = renamed_since(project, _cfg_from_raw(old_raw), score_history(project))
        out = only_renamed({c: known.get(g, g) for c, g in first.items()}, after) | out        # by the names the plan has now
    return out


def folder_changes(project, old_raw, raw, reason):
    """After scoring began (1.21.2): apply changed folders and rules to the coded images and record them.
    - A moved or renamed folder: key.csv and inventory.csv follow (backups in key/backups/), so Browse,
      Add new images and the results still find the images.
    - Genotype rules: each coded image's genotype is worked out again; changes go to
      key/changes_after_scoring.csv (not to log.md, which never names a code's genotype).
    - Exclusion rules: applied at unblinding, which leaves matching images out and says so.
    Returns the log.md lines (none if nothing in a coded folder changed)."""
    import datetime as dt
    import shutil
    from .files import read_csv, write_csv
    project = Path(project)
    old_s, new_s = old_raw.get("sources", []), raw.get("sources", [])
    pairs = [(o, n) for o, n in zip(old_s, new_s) if _editable(o) != _editable(n)]
    if not pairs:
        return []
    key_path, inv_path = project / "key" / "key.csv", project / "outputs" / "inventory.csv"
    stamp = f"{dt.datetime.now():%Y%m%d-%H%M%S}"
    rows = read_csv(key_path) if key_path.is_file() else []
    inv = read_csv(inv_path) if inv_path.is_file() else []
    if rows:
        (project / "key" / "backups").mkdir(exist_ok=True)
        shutil.copy2(key_path, project / "key" / "backups" / f"key-{stamp}.csv")
    changes, lines = [], [f"Reason given: {reason}"]
    was = {r["code"]: r.get("genotype", "") for r in rows}
    # review of 1.26.31: the reason and whether genotypes had been revealed go with each change, so unblinding
    # can report them (they used to be in log.md only, and unblinding never read this file)
    from .unblind import first_unblinded
    after_unblinding = "yes" if first_unblinded(project) else "no"
    for o, n in pairs:
        name_o, name_n = o.get("name", ""), n.get("name", "")
        base_o, base_n = Path(o.get("path", "")), Path(n.get("path", ""))
        orig_o, orig_n = C.original_path(o), C.original_path(n)

        def rel(local):
            try:
                return str(Path(local).relative_to(base_o)).replace("\\", "/")
            except ValueError:
                return None
        moved = genos = 0
        for r in rows + inv:
            if r.get("source") != name_o:
                continue
            rp = rel(r.get("local_path", ""))
            if rp is None:
                continue
            is_key = "code" in r
            if base_n != base_o:
                r["local_path"] = str(base_n / rp)
                moved += is_key
            if orig_n != orig_o and orig_n:
                r["original_path"] = str(Path(orig_n) / rp)
            r["source"] = name_n
            g = C.genotype_for(n, rp)
            if g != r.get("genotype"):
                if is_key:
                    changes.append({"code": r["code"], "field": "genotype", "before": r.get("genotype", ""), "after": g,
                                    "changed": stamp, "reason": reason, "after_first_unblinding": after_unblinding})
                    genos += 1
                r["genotype"] = g
        what = []
        if name_n != name_o:
            what.append(f"renamed from {name_o!r}")
        if base_n != base_o:
            what.append(f"moved from {base_o} to {base_n} ({moved} coded images follow)")
        if orig_n != orig_o:
            what.append("original path changed")
        if genos or o.get("genotypes") != n.get("genotypes") or o.get("default_genotype") != n.get("default_genotype"):
            # no number while the project is scored blind: it tells genotypes, once images were added
            what.append("genotype rules changed: " + (f"{genos} coded image(s) now have another genotype" if after_unblinding == "yes"
                                                      else "the coded images follow") + " (key/changes_after_scoring.csv)")
        if o.get("exclude", []) != n.get("exclude", []):
            what.append("exclusion rules changed: unblinding leaves matching coded images out and lists them")
        lines.append(f"Image folder {name_n!r}: " + "; ".join(what or ["changed"]) + ".")
    named = only_renamed(was, {r["code"]: r.get("genotype", "") for r in rows}) if after_unblinding == "yes" else {}
    named.pop("UNKNOWN", None)
    if named:                # never while the project is scored blind: it tells that these images have one genotype
        lines.append("Only the name changed: " + ", ".join(f"{a} is now called {b}" for a, b in sorted(named.items())) + ".")
    if rows:
        write_csv(key_path, rows)
    if inv:
        write_csv(inv_path, inv)
    if changes:
        f = project / "key" / "changes_after_scoring.csv"
        write_csv(f, (read_csv(f) if f.is_file() else []) + changes)
    return lines


def _editable(s):
    return {"name": s.get("name", ""), "path": s.get("path", ""), "original_path": C.original_path(s),
            "genotypes": [{"match": r.get("match"), "genotype": r.get("genotype")} for r in s.get("genotypes", [])],
            "default_genotype": s.get("default_genotype", "UNKNOWN"),
            "exclude": [{"match": r.get("match"), "reason": r.get("reason")} for r in s.get("exclude", [])]}


def _origin(body, i, n_old):
    """The position in config.json that row i of the dialog was loaded from, or None for a new
    folder. A row keeps that folder's other settings (note, imagej_tiff)."""
    rows = body.get("sources") or []
    frm = rows[i].get("from") if i < len(rows) and isinstance(rows[i], dict) else None
    return frm if isinstance(frm, int) and not isinstance(frm, bool) and 0 <= frm < n_old else None


MAX_REASON = 500
SAVING = threading.Lock()      # the check for another window's save and the save itself belong together


def versions(raw):
    """A short name for what each of the two settings pages edits: the criteria, and everything else. A page
    sends back the one it loaded, so a save can tell that another window saved in between. flat_field is
    measured, not typed on a page, so it is in neither."""
    name = lambda part: hashlib.sha256(json.dumps(part, sort_keys=True).encode()).hexdigest()[:12]
    return {"form": name(raw.get("scoring")),
            "settings": name({k: v for k, v in raw.items() if k not in ("scoring", "flat_field")})}


FOLDERS_TITLE = "image folders changed after scoring began"
# 1.26.4: the time folders or rules last changed before scoring began. Genotypes are worked out at Scan
# data and written to the key at Build, so the home page asks for both until they have run again.
CHANGED_FILE = ("outputs", "folders_changed.json")


def note_folders_changed(project, old_raw, raw):
    """Remember that the folders or rules changed (only once something is scanned, and before scoring:
    afterwards the key follows the change at once, see folder_changes)."""
    project = Path(project)
    old = [_editable(s) for s in old_raw.get("sources", [])]
    new = [_editable(s) for s in raw.get("sources", [])]
    if old == new or scoring_started(project) or not (project / "outputs" / "inventory.csv").is_file():
        return
    f = project.joinpath(*CHANGED_FILE)
    f.write_text(json.dumps({"changed": True}) + "\n", encoding="utf-8")


def stale(project):
    """{"scan": bool, "build": bool} if folders or rules changed after the last Scan data or Build, else None."""
    import os
    project = Path(project)
    f = project.joinpath(*CHANGED_FILE)
    if not f.is_file():
        return None
    t = os.path.getmtime(f)
    inv, key = project / "outputs" / "inventory.csv", project / "key" / "key.csv"
    scan = not inv.is_file() or os.path.getmtime(inv) < t
    build = key.is_file() and os.path.getmtime(key) < t
    return {"scan": scan, "build": build} if scan or build else None


def unlock_reason(body):
    """The reason typed when a locked form is changed anyway, or "" if none was given."""
    r = body.get("unlock_reason")
    return " ".join(r.split())[:MAX_REASON] if isinstance(r, str) else ""


def form_change(project, old_raw, raw, form, reason=""):
    """raw with the score form from the builder applied, or raw unchanged if the form was not
    changed. Refused if the builder cannot show this form, and once the form is locked unless a
    reason is given for changing it anyway (never while a second-scorer package exists: its
    scores must come back with the form it was made with)."""
    from . import scoreform as S
    if form is None:
        return raw, False
    old_cfg = S._cfg_from_raw(old_raw)
    form = S.same_words(project, old_cfg, form)
    new = S.clean(form)
    try:
        same = new == S.clean(S.to_model_cfg(old_cfg))
    except ValueError:
        same = False
    why = S.locked(project)
    if same and not (why and swapped(form)):
        return raw, False
    if why and (not reason or S.packages_exist(project)):
        raise ValueError(f"{why} The criteria were not changed; only the other settings can be saved.")
    if S.unsupported(old_cfg):
        raise ValueError("These criteria use settings the builder cannot show. Change them in config.json.")
    # review of 1.26.31: the ids saved answers use are reserved here too, not only through the page's model, so a
    # form saved another way (an imported criteria file) never gives a new question a removed question's id
    sent = form.get("reserved_ids") if isinstance(form, dict) and isinstance(form.get("reserved_ids"), list) else []
    form = {**form, "reserved_ids": sorted(set(S.answer_ids(project)) | {x for x in sent if isinstance(x, str)})}
    return S.apply(raw, form), True


def swapped(form):
    """Whether neurons changed names with each other on the page and stand in the same order as before, so the list reads the same."""
    got = form.get("neurons_from")
    return isinstance(got, list) and None not in got and got != sorted(got)


def neurons_from(body, before, after):
    """Where each neuron on the criteria page stood when the page was opened, None for an added one: a name typed over another one
    is a new name for that neuron, and the same names in another order are neurons that were moved. None when the page did not
    say it, or was opened before another window saved other criteria."""
    got = body["form"].get("neurons_from")
    if body.get("replace") is True or not isinstance(got, list) or len(got) != after or not all(
            x is None or type(x) is int and 0 <= x < before and got.count(x) == 1 for x in got):
        return None
    return got


def save(project, body):
    """Saves unless another window saved the same page's settings since this one loaded them ("version"): then
    nothing is written and the page asks. "replace": the user chose to save over them."""
    with SAVING:
        loaded, page = body.get("version"), "form" if "sources" not in body else "settings"
        if isinstance(loaded, str) and body.get("replace") is not True and loaded != versions(_raw(project))[page]:
            return {"ok": False, "conflict": True}
        return _save(project, body)


def _save(project, body):
    from . import scoreform as S
    from .files import all_or_none, append_log, plural, refuse_if_open, write_texts
    project = Path(project)
    old_raw = _raw(project)
    raw = merged(project, body)
    was_locked = bool(S.locked(project))
    reason = unlock_reason(body) if was_locked else ""
    raw, form_changed = form_change(project, old_raw, raw, body.get("form"), reason)
    from . import analysis
    raw, analysis_changed = analysis.change(project, old_raw, raw, body.get("analysis"))
    from . import markers
    raw, marker_lines = markers.change(project, old_raw, raw, body.get("markers"))
    new_names = {}
    if was_locked and folders_reason(body):
        raw, new_names = analysis.follow_names(raw, renamed_genotypes(project, old_raw, raw))
    try:
        cfg = S._cfg_from_raw(raw)
        C.check(cfg)
    except SystemExit as exc:
        raise ValueError(f"config.json would not be valid: {exc}")
    # Opened from the Score form step and saved unchanged: the scorer checked the form and kept
    # it, so it is recorded too and the step counts as done.
    checked = (not form_changed and body.get("form_checked") is True and body.get("form") is not None
               and not S.locked(project) and not S.form_recorded(project, cfg))
    work, files = {}, {}
    try:
        if form_changed:                 # also before the first score: an image can have answers that are not saved yet
            from . import neurons
            was = S._cfg_from_raw(old_raw)["scoring"]["neurons"]
            if was != cfg["scoring"]["neurons"] or swapped(body["form"]):
                work = neurons.follow(project, cfg, was, neurons_from(body, len(was), len(cfg["scoring"]["neurons"])))
            files = work["files"] if work else neurons.texts(project, cfg)
        if files:
            refuse_if_open([*files, project / "log.md"], "save again")
        with all_or_none(files):
            write_texts(files)
            if raw != old_raw:
                write(project, raw)
    except SystemExit as exc:
        raise ValueError(str(exc))
    renamed = {a: b for a, b in work["now"].items() if a != b} if work.get("said") else {}
    if raw != old_raw:
        note_folders_changed(project, old_raw, raw)
    left = S.saved_answers_left(project, cfg) if form_changed and was_locked else []
    if form_changed and was_locked:
        same = S.form_record(cfg) == S.form_record(S._cfg_from_raw(old_raw))
        from .files import score_history
        back = not same and S.form_status(project, cfg, score_history(project)) == "yes"
        append_log(project, S.CHANGE_TITLE,
                   [f"Reason given: {reason}",
                    "Only wording changed (question text, rules or definitions), so the planned tests still run." if same else
                    "The answers, neurons, required or skipped questions, or what counts as a defect changed, and are again those "
                    "recorded before the first score, so the planned tests run." if back else
                    "The answers, neurons, required or skipped questions, or what counts as a defect changed. "
                    "Unblinding writes only descriptive tables and runs no planned test while the criteria differ "
                    "from the one recorded before the first score; changing it back runs them again.",
                    *([f"Images were scored with answers these criteria do not have: {', '.join(left)}. The saved answers "
                       "are kept. Unblinding gives the genotypes of such images no percentage until the images are scored "
                       "again or the criteria are changed back."] if left else []),
                    *(["Neurons renamed: " + ", ".join(f'"{a}" is now "{b}"' for a, b in renamed.items()) + ". The saved calls"
                       + (f" and the outlines of {plural(work['outlined'], 'image')}" if work["outlined"] else "") + " go with the new names."]
                      if renamed else []),
                    S.AFTER_LOG + S.record_text(cfg), *([work["said"]] if work else [])] + S.criteria_log_lines(cfg, project))
    elif form_changed:
        append_log(project, S.SAVED_TITLE,
                   ["Saved before the first score; the last form recorded before the first score is the one "
                    "unblinding checks."] + S.form_log_lines(cfg, project) + ([work["said"]] if work.get("said") else []))
    elif checked:
        append_log(project, S.CHECKED_TITLE,
                   ["Checked before the first score and kept as it was."] + S.form_log_lines(cfg, project))
    followed = False           # the coded images follow a changed folder or rule at once: nothing to scan
    if was_locked and folders_reason(body):
        from .browse import browse_state, stamp_key
        open_now = browse_state(project)[0] == "after"
        lines = folder_changes(project, old_raw, raw, folders_reason(body))
        followed = bool(lines)
        if lines and open_now:
            stamp_key(project)
        if lines:
            append_log(project, FOLDERS_TITLE, lines
                       + ([analysis.RENAMED_LOG + json.dumps(new_names, sort_keys=True)] if new_names else [])
                       + [C.EXCLUDE_LOG + C.exclude_record(cfg)])
    if marker_lines:
        markers.record_change(project, marker_lines,
                              markers.unlock_reason(body["markers"]) if scoring_started(project) else "")
    if analysis_changed and S.locked(project):
        from .pipeline import interaction_log_lines
        append_log(project, analysis.CHANGE_TITLE,
                   analysis.change_log_lines(cfg, analysis.unlock_reason(body.get("analysis")))
                   # not interaction_log_lines: its "set before scoring" lines must keep the plan from before scoring
                   + [f"Changed: {', '.join(sorted(analysis_changed))}. Unblinding runs the tests on this plan and marks "
                      "them as not set before scoring (exploratory); the summary and the Methods draft say so."])
    elif analysis_changed:
        from .pipeline import interaction_log_lines
        append_log(project, "analysis settings saved in Project settings",
                   ["Saved before the first score; the last settings recorded before the first score are the "
                    "ones unblinding checks.", f"Hidden repeats: {round(100 * C.repeat_fraction(cfg))}% of each "
                    "genotype's images (used when the blind set is built)."] + interaction_log_lines(cfg, project))
    return {"ok": True, "changed": raw != old_raw, "form_changed": form_changed or checked,
            "folders_missing": [s["path"] for s in raw.get("sources", []) if s.get("path") and not Path(s["path"]).is_dir()],
            "after_lock": bool(form_changed and was_locked), "answers_left": left,
            "neurons_renamed": [list(x) for x in renamed.items()],
            "genotypes_renamed": [list(x) for x in sorted(new_names.items())],
            "analysis_changed": sorted(analysis_changed),
            "markers_changed": bool(marker_lines), "folders_followed": followed}


def write(project, raw):
    """Back up config.json to config_backups/, then replace it in one step, so a crash while
    writing cannot leave half a file."""
    import datetime as dt
    import shutil
    path = Path(project) / "config.json"
    backups = path.parent / "config_backups"
    backups.mkdir(exist_ok=True)
    shutil.copy2(path, backups / f"config-{dt.datetime.now():%Y%m%d-%H%M%S-%f}.json")
    tmp = path.with_name("config.json.tmp")
    tmp.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


_listed = {}        # folder: (when, names, all of them?), so that typing a rule does not read the folder again


def names_in(folder, seconds=1.5, most=20_000):
    """The microscope files in a folder that has not been scanned yet, by their names only: no file is opened. A large
    folder on a slow drive is read for a moment, and then it says that there are more."""
    from .single import FORMATS
    folder = str(folder)
    now = time.monotonic()
    if folder in _listed and now - _listed[folder][0] < 20:
        return _listed[folder][1:]
    ends, names, whole = tuple(f.lstrip("*") for f in FORMATS), [], True
    for d, dirs, files in os.walk(folder):
        dirs.sort()
        names += [os.path.relpath(os.path.join(d, f), folder) for f in sorted(files) if f.lower().endswith(ends)]
        if time.monotonic() - now > seconds or len(names) > most:
            whole = False
            break
    _listed.clear()
    _listed[folder] = (now, names, whole)
    return names, whole


def blind_elsewhere(project, folder, others):
    """The name of another project that scores the images of this folder blind now, or "". Its names would tell what it hides:
    typed into a new project, folder and rules counted each genotype before anything was saved. Open image refuses such a file."""
    from .browse import browse_state
    from .single import _norm
    inside = lambda a, b: a == b or a.startswith(b.rstrip("\\/") + os.sep)
    here, mine = _norm(folder), _norm(project)
    for other in others:
        try:
            if _norm(other) == mine or browse_state(other)[0] != "locked":
                continue
            cfg = C.load(other)
        except (Exception, SystemExit):
            continue
        roots = {_norm(r) for s in cfg.get("sources") or [] for r in (s.get("path"), s.get("original_path")) if r}
        if any(inside(here, r) or inside(r, here) for r in roots):
            return cfg.get("project_name") or Path(other).name
    return ""


def preview(project, body, others=()):
    """How the rules sort the images already scanned: per folder, images per genotype and images
    left out. Works on the unsaved answers, so mistakes show before saving.
    While the project is scored blind nothing here depends on a file or a rule: after two images were added, the counts went
    from 6 and 4 to 6 and 6, and told the genotype of the two new codes before they were scored. With a folder for each
    genotype the number of images in a folder told it too, and so did a yes or no to a rule typed here and not saved."""
    from .browse import browse_state
    from .files import read_csv
    project = Path(project)
    name, sources = clean(body)
    inv = project / "outputs" / "inventory.csv"
    rows = read_csv(inv) if inv.is_file() else None
    blind = browse_state(project)[0] == "locked"
    old = _raw(project).get("sources", [])
    out = []
    for i, s in enumerate(sources):
        frm = _origin(body, i, len(old))
        old_name = old[frm].get("name") if frm is not None else None
        item = {"name": s["name"], "folder_found": Path(s["path"]).is_dir(), "images": None, "genotypes": {}, "left_out": 0,
                "warnings": []}
        if rows is not None and old_name is not None and blind:
            item["blind"] = True
        elif rows is not None and old_name is not None:
            mine = [r for r in rows if r.get("source") == old_name]
            item["images"] = len(mine)
            for r in mine:
                rel = r.get("relative_path", "")
                if any(C.matches(x["match"], rel) for x in s["exclude"]):
                    item["left_out"] += 1
                    continue
                g = C.genotype_for(s, rel)
                item["genotypes"][g] = item["genotypes"].get(g, 0) + 1
            from .rulecheck import check
            item["warnings"] = check([s], [{**r, "source": s["name"]} for r in mine])["warnings"]
        elif not blind and item["folder_found"] and (other := blind_elsewhere(project, s["path"], others)):
            item["blind_in"] = other
        elif not blind and item["folder_found"]:
            # not scanned: what the rules make of the files' names. While the project is scored blind nothing is said
            names, whole = names_in(s["path"])
            item.update(files=len(names), more=not whole)
            for rel in names:
                if any(C.matches(x["match"], rel) for x in s["exclude"]):
                    item["left_out"] += 1
                else:
                    g = C.genotype_for(s, rel)
                    item["genotypes"][g] = item["genotypes"].get(g, 0) + 1
        out.append(item)
    return {"ok": True, "scanned": rows is not None, "sources": out}
