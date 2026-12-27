"""Small file helpers (CSV tables and log.md) with no numpy, scipy or image readers.

The home screen reads a project's status with these, so the project list appears at once instead
of waiting a few seconds for the image libraries, which load in the background (server.heavy_imports).
pipeline, unblind and the others import them from here.
"""
import csv
import datetime as dt
import json
from contextlib import contextmanager
from pathlib import Path


def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def local_time(saved):
    """A score's saved time as the app writes it: "YYYY-MM-DD HH:MM:SS" on this computer's clock, like the times
    in log.md. Review of 1.26.31: a scores file edited or repaired outside the app can hold ISO times
    ("2026-10-31T13:23:15-04:00", "...T20:30:45Z"); compared as text with log.md's "2026-10-31 16:39", every
    such time on that day read as later (a "T" sorts after a space), and a time in UTC was hours off. Such
    times are turned into local time here; anything unreadable is returned as it was."""
    import re
    s = str(saved or "").strip()
    if "T" not in s and not s.endswith("Z") and not re.search(r"\d[+-]\d\d:?\d\d$", s):
        return s
    try:
        t = dt.datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)
    except ValueError:
        return s
    if t.tzinfo is not None:
        t = t.astimezone().replace(tzinfo=None)
    return t.strftime("%Y-%m-%d %H:%M:%S")


def write_csv(path, rows, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


# manifest.csv roles of image files Scan data could not read; here, not in readers.py, so the home screen can
# name them without loading the image libraries
DAMAGED = "damaged image (empty or cut off; not read)"
UNREADABLE = ("unreadable file", "unreadable image", DAMAGED)


def patiently(do, tries=20, wait=0.05):
    """do(), tried again for up to a second while Windows says the file is in use: a virus scanner, a sync
    program or a reader in another program holds a file only for a moment. The last error is raised."""
    import time
    for left in range(tries - 1, -1, -1):
        try:
            return do()
        except PermissionError:
            if not left:
                raise
            time.sleep(wait)


def text_of(path):
    """A small file's text, read patiently (see patiently)."""
    return patiently(lambda: Path(path).read_text(encoding="utf-8"))


def bytes_of(path):
    """A file's bytes, read patiently (see patiently)."""
    return patiently(lambda: Path(path).read_bytes())


def refuse_if_open(paths, then):
    """Stop before anything is written if another program holds one of the files (Excel locks a CSV it shows),
    so a step that writes several files never leaves some new and some old."""
    held = []
    for p in map(Path, paths):
        if p.is_file():
            try:
                with open(p, "r+b"):
                    pass
            except PermissionError:
                held.append(p.name)
    if held:
        it = "it" if len(held) == 1 else "them"
        raise SystemExit(f"Nothing was changed: {', '.join(held)} {'is' if len(held) == 1 else 'are'} open in another "
                         f"program (Excel?). Close {it}, then {then}.")


@contextmanager
def all_or_none(paths):
    """If the block fails, the files are put back as they were, so a step that changes several never leaves some new and some old."""
    was = {p: bytes_of(p) if p.is_file() else None for p in map(Path, paths)}
    try:
        yield
    except BaseException:
        for p, data in was.items():
            p.unlink(missing_ok=True) if data is None else p.write_bytes(data)
        raise


def write_texts(files):
    """Write these files, {path: its text}, each in one step. A table's line ends are in its text already."""
    for path, text in files.items():
        path.parent.mkdir(exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text, encoding="utf-8", newline="" if path.suffix == ".csv" else None)
        patiently(lambda: tmp.replace(path))


def read_csv(path):
    with patiently(lambda: open(path, encoding="utf-8")) as fh:
        return list(csv.DictReader(fh))


def read_scores(path):
    """The rows of a scores.csv with every answer as it was chosen (1.26.4). The scoring page writes text
    that starts with = + - or @ with a leading ' so a spreadsheet does not run it as a formula. Read back
    with it, a call named "-" or "+" matched no call of the criteria, so it never counted as a defect.
    Notes are typed freely and keep the mark."""
    rows = read_csv(path)
    for r in rows:
        for k, v in r.items():
            if k != "notes" and isinstance(v, str) and v[:1] == "'" and v[1:2] in ("=", "+", "-", "@"):
                r[k] = v[1:]
    return rows


APP_FOLDERS = ("key", "blind", "scoring", "outputs", "practice", "scorers", "config_backups",
               "blind_building", "blind_previous")       # the last two exist only while a build runs


def refuse_app_folder(project, destination, what):
    """Stop only if destination is the project folder itself or inside one of the folders wormscore writes
    (a package or practice set there could overwrite or be overwritten). Elsewhere in the project is fine."""
    project, dest = Path(project).resolve(), Path(destination).resolve()
    if dest == project or any(dest == project / f or (project / f) in dest.parents for f in APP_FOLDERS):
        raise SystemExit(f"Choose another folder for the {what}: this one is part of the project's own files "
                         f"({', '.join(APP_FOLDERS[:4])}, ...).")


def plural(n, word, many=None):
    """'1 image', '3 images' (for messages people read; 1.23.1)."""
    return f"{n} {word if n == 1 else many or word + 's'}"


def codes_said(codes):
    """'W0001 to W0004, W0007': every code, in few words; of a long list the first three, and how many more."""
    number, runs = lambda c: int("".join(x for x in c if x.isdigit()) or 0), []
    for c in sorted(codes):
        if runs and number(c) == number(runs[-1][-1]) + 1:
            runs[-1].append(c)
        else:
            runs.append([c])
    if len(runs) > 5:
        return f"{', '.join(sorted(codes)[:3])} and {len(codes) - 3} more"
    return ", ".join(f"{run[0]} to {run[-1]}" if len(run) > 2 else ", ".join(run) for run in runs)


def append_log(project, title, lines, cfg=None):
    with patiently(lambda: open(Path(project) / "log.md", "a", encoding="utf-8")) as fh:
        fh.write(f"\n## {now()} {title}\n")
        for line in lines:
            fh.write(f"- {line}\n")
        if cfg is not None:
            fh.write("- Parameters (merged config.json at the time of this run):\n\n```json\n")
            fh.write(json.dumps(cfg, indent=2))
            fh.write("\n```\n")


def recorded(project, first_score, prefix):
    """The settings last written to log.md under this prefix before the first score was saved
    (any time, if nothing is scored), or None if never recorded."""
    return recorded_then(project, first_score, prefix)[0]


def recorded_then(project, first_score, prefix, then=None):
    """(recorded(...), what log.md says after that record on the lines that begin with `then`)."""
    log_path = project / "log.md"
    rec, ts, locked, after, later = None, "", False, False, []
    for line in (log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []):
        if line.startswith("## "):
            ts = line[3:19]
            # review of 1.26.31: log times are to the minute, so a section written after the first score in the
            # same minute read as before it. The scoring page writes "first score: score form locked" just before
            # the first score: once a score is saved, no section after that one is before scoring.
            after = after or (locked and bool(first_score))
            locked = locked or line.rstrip().endswith(FIRST_SCORE_TITLE)
        elif line.startswith("- " + prefix) and not after and (not first_score or ts <= first_score[:16]):
            rec, later = line[2 + len(prefix):], []
        elif then and line.startswith("- " + then):
            later.append(line[2 + len(then):])
    return rec, later


DRAFTS = "scoring_drafts"         # the scoring page's copy of answers that were not saved (drafts.json)


def differs_from_saved(values, score):
    """Whether the copy of an image's unsaved answers (the form's values) says something else than its saved score.
    A copy that says the same can stay behind when an image is saved in the moment the copy is written."""
    import re
    flags, cells = score.get("flag_answers") or {}, re.compile(r"cells_seen$|(n\d+|a|left|right)_")

    def said(k, v):            # the form fills in "unknown" for a side nobody gave
        return "" if v == "unknown" and k.endswith("_side") else str(v or "")
    for k, v in values.items():
        if values.get("usable") == "no" and cells.match(k):       # not saved with an image that is not usable
            continue
        was = flags.get(k[len("flag_"):]) if k.startswith("flag_") else score.get(k)
        if said(k, v) != said(k, was):
            return True
    return False


def history_files(project):
    """{1: scoring/score_history.csv, 2: score_history_2.csv, ...}: every save of a score, oldest first."""
    import re
    found = {int(m[1] or 1): f for f in (Path(project) / "scoring").glob("score_history*.csv")
             if (m := re.fullmatch(r"score_history(?:_(\d+))?", f.stem))}
    return {n: found[n] for n in sorted(found)}


def score_history(project):
    return [r for f in history_files(project).values() for r in read_csv(f)]


def history_for(project, fields):
    """(the file the next save of a score goes to, whether it is to be begun, the file before it). A new one begins when the criteria ask
    for other answers than the last one has columns for: rows added to that one stood under other columns than their own."""
    files = history_files(project)
    last = max(files, default=0)
    if last:
        with open(files[last], newline="", encoding="utf-8-sig", errors="replace") as fh:
            columns = next(csv.reader(fh), None)
        if columns in (None, fields):
            return files[last], columns is None, None
    return Path(project) / "scoring" / f"score_history{f'_{last + 1}' if last else ''}.csv", True, files.get(last)


def _drafts_and_scores(project):
    def read(*name):
        try:
            got = json.loads(text_of(Path(project).joinpath(*name)))
        except (OSError, ValueError):
            return {}
        return got if isinstance(got, dict) else {}
    return {c: d["values"] for c, d in read(DRAFTS, "drafts.json").items() if isinstance(d, dict) and isinstance(d.get("values"), dict)}, \
        read("scoring", "scores.json")


def unsaved_changes(project):
    """The codes of images whose saved score is not their last answers: changed afterwards, and never saved. Results
    use the saved score."""
    drafts, scores = _drafts_and_scores(project)
    return sorted(c for c, values in drafts.items() if c in scores and differs_from_saved(values, scores[c]))


def never_saved(project):
    """The codes of images that were answered and never saved. Their answers are a draft, which no result reads: the image counted as
    one nobody had looked at, and only its line in the scorer's list said otherwise."""
    drafts, scores = _drafts_and_scores(project)
    return sorted(c for c in drafts if c not in scores)


FIRST_SCORE_TITLE = "first score: score form locked"
REVEALED_LOG = "Genotypes revealed at "
OUTLINED_LATE = "outlined_after_unblinding.json"      # in scoring/, only when there are any: {code: when}


def first_revealed(project):
    """When the genotypes were first revealed: to the second as that unblinding wrote it in log.md
    ("YYYY-MM-DD HH:MM:SS"), to the minute for one made before it did, "" when they never were. A log heading gives
    the minute only: a call changed within the minute after Unblind, with the genotypes on screen, counted as blind."""
    log_path = Path(project) / "log.md"
    found, ts = [], None
    for line in (text_of(log_path).splitlines() if log_path.is_file() else []):
        if line.startswith("## "):
            ts = line[3:19] if line[19:].strip() == "unblinded" else None
            found += [ts] if ts else []
        elif ts and line.startswith("- " + REVEALED_LOG) and line[2 + len(REVEALED_LOG):][:16] == ts:
            found[-1] = line[2 + len(REVEALED_LOG):][:19]
    return min(found) if found else ""


def saved_after(saved, revealed):
    """Whether something saved at this time was saved after the genotypes were revealed (first_revealed)."""
    return bool(revealed) and local_time(saved)[:len(revealed)] > revealed
