"""Which neuron is which when the list of neurons changes after scoring began.

A saved call belongs to a place in the list (n1_call), a saved outline to a neuron's name. One rule holds for all that is saved: it
stands with its neuron under the list there is now. So when the list changes (follow), a neuron that is
- renamed: its outlines get the new name;
- moved, also because one before it was taken out: its calls get its new place;
- taken out: its calls and outlines are kept, and come back when a neuron gets that name again;
- added: it has none until the images are scored again.

Up to 1.30.1 nothing followed: calls stayed at their place, outlines at their name. What such a version left is put in order once
(settle), before this one saves anything, and log.md says it (KEPT_LOG). Until then Unblind and the pages read it through the function
that does it (settled). Nowhere else is a time in log.md used to tell whose a call is.
"""
import hashlib
import json
import re
from pathlib import Path

from . import config as C
from .files import DRAFTS, FIRST_SCORE_TITLE, all_or_none, append_log, local_time, plural, refuse_if_open, text_of, write_texts
from .scoreform import AFTER_LOG, FORM_LOG, NOTHING_SAVED_TITLES, outline_texts, record_text

ANSWER = re.compile(r"n(\d+)_(.+)")          # a neuron's answer in a saved score: n1_call
WHOSE = "neurons"                            # in a saved score with answers of a neuron that was taken out: whose n1_, n2_, ... are
UNTOLD = "neurons_changed"                   # in a score, or an outline, from before an earlier version changed the neurons: what log.md cannot tell
KEPT_LOG = "Each neuron keeps its saved calls and outlines."
PAGES = (DRAFTS, "neurons_of_open_pages.json")
SETTLED_TITLE = "calls and outlines an earlier version saved go with their neurons"


def called_now(names, old, new, sent=None):
    """What the neurons `names` are called once the list `old` has become `new`; a name that is not in `old` was taken out of
    it before. sent: the place in `old` of each neuron of `new`, None for an added one, as the criteria page knows it. Without
    it the same name is the same neuron, and a new name at the place of one that is gone is that one renamed. A neuron that is
    taken out keeps its name, and one added under that name is it again."""
    low = lambda xs: [x.lower() for x in xs]
    was, out = low(old), set(low(names)) - set(low(old))
    if sent is None:
        sent = [was.index(n) if n in was else i if i < len(was) and was[i] not in low(new) and n not in out else None
                for i, n in enumerate(low(new))]
    now = {was[j]: n for n, j in zip(new, sent) if j is not None}
    back = {n.lower(): n for n, j in zip(new, sent) if j is None}
    return [now.get(n.lower()) or back.get(n.lower()) or n for n in names]


def given(answers):
    """The places (1, 2, ...) that have an answer in a score or a draft."""
    return {int(m[1]) for k, v in answers.items() if v and (m := ANSWER.fullmatch(k))}


def whose(answers, names):
    """The neurons that n1_, n2_, ... of a score or a draft given under the list `names` are for."""
    names = answers.get(WHOSE) or names
    return [*names, *(f"neuron {i}" for i in range(len(names) + 1, max(given(answers), default=0) + 1))]


def placed(answers, names, new):
    """The answers n1_, n2_, ... of the neurons `names` at the places these have in the list `new`; those of a neuron that is not
    in it come after its last place, and WHOSE then says whose they all are."""
    has = given(answers)
    order = [*new, *(n for i, n in enumerate(names, 1) if n not in new and i in has)]
    out = {}
    for k, v in answers.items():
        m = ANSWER.fullmatch(k)
        name = names[int(m[1]) - 1] if m and int(m[1]) <= len(names) else None
        if name in order:
            out[f"n{order.index(name) + 1}_{m[2]}"] = v
        elif not m and k != WHOSE:
            out[k] = v
    return {**out, WHOSE: order} if len(order) > len(new) else out


def left_beside(saved, asked):
    """What the saved score of an image that is scored again has besides the answers the criteria ask for now (asked: their columns): those
    of a neuron or a question that is out. They stay with the score, else nothing would come back with that neuron or question."""
    return {k: v for k, v in saved.items() if k not in asked and (k == WHOSE or re.match(r"(n\d+|left|right|a)_", k))}


# ------------------------------------------------------------------ when this version changes the list

def _saved(project):
    from .server import scores_of
    read = lambda *name: json.loads(text_of(f)) if (f := Path(project).joinpath(*name)).is_file() else {}
    try:
        drafts = read(DRAFTS, "drafts.json")
    except ValueError:
        drafts = {}                          # as the scoring page reads a file it cannot make out
    return scores_of(project), drafts, read("scoring", "rois.json")


def _labels(rois):
    return dict.fromkeys(x for got in rois.values() for r in got if (x := r.get("label")) and x != "background")


def follow(project, cfg, old, sent=None):
    """The list `old` becomes the one in cfg (sent: see called_now), and each neuron keeps its calls and outlines: {"files": {file: its new
    text}, "now": {neuron: its name now}, "outlined": on how many images outlines get another name, "said": the line for log.md, "" when
    nothing is saved yet}. Writes nothing."""
    new, (scores, drafts, rois) = cfg["scoring"]["neurons"], _saved(project)
    calls = {c: whose(s, old) for c, s in scores.items()}
    has = list(dict.fromkeys([*(n for c, names in calls.items() for i, n in enumerate(names, 1) if i in given(scores[c])), *_labels(rois)]))
    names = list(dict.fromkeys([*old, *has, *(n for got in calls.values() for n in got)]))
    now = dict(zip(names, called_now(names, old, new, sent)))
    after = [now[n].lower() for n in has]
    twice = next((n for n in has if after.count(now[n].lower()) > 1 and now[n] != n), None)
    if twice:
        raise ValueError(f'"{now[twice]}" is the name of a neuron that was taken out, and its calls and outlines are kept under it. Give '
                         f'"{twice}" another name. To have the other one back, use Add neuron and call it "{now[twice]}".')
    then, scores = scores, {c: placed(s, [now[n] for n in calls[c]], new) for c, s in scores.items()}
    moved = any([k for k in s if k != WHOSE] != [k for k in scores[c] if k != WHOSE] for c, s in then.items())
    for c, d in drafts.items():              # answers of a neuron that is not in the list cannot be saved any more
        drafts[c] = {**d, "values": still_asked(d.get("values") or {}, [now.get(n, n) for n in whose(d.get("values") or {}, old)], new)}
    labels = {c: {r["label"]: now[r["label"]] for r in got if now.get(r.get("label"), r.get("label")) != r.get("label")} for c, got in rois.items()}
    gone, added = [n for n in old if now[n] not in new], [n for n in new if n not in now.values()]
    back = [n for n in new if n in now.values() and n not in [now[o] for o in old]]
    quoted = lambda xs: ", ".join(f'"{x}"' for x in xs)
    now = {n: now[n] for n in old}
    return {"files": texts(project, cfg, scores, drafts, labels, moved=moved) | _pages_after(project, now), "now": now,
            "outlined": sum(map(bool, labels.values())),
            "said": " ".join([KEPT_LOG, *([f"Taken out: {quoted(gone)}. What was saved is kept, and comes back when a neuron gets that name."] if gone else []),
                              *([f"Back, with its calls and outlines: {quoted(back)}."] if back else []),
                              *([f"Added, without calls until the images are scored again: {quoted(added)}."] if added else []),
                              *(["The saved calls went to their neurons' places (n1_, n2_, ... in scores.csv); score_history.csv has "
                                 "every save as it was."] if moved else [])]) if scores or drafts or any(rois.values()) else ""}


def still_asked(values, names, new):
    """`placed` for answers not saved yet, of the neurons that are in the list."""
    return {k: v for k, v in placed(values, names, new).items() if k != WHOSE and not ((m := ANSWER.fullmatch(k)) and int(m[1]) > len(new))}


def texts(project, cfg, scores=None, drafts=None, labels=None, moved=False, untold=None):
    """{file: its new text} for scores.json, scores.csv, drafts.json and the three outline files, those that change. scores.csv holds what the
    criteria in cfg ask for: an image saved while a neuron or a question was out took the answers for it from the table, for every
    image, and once it was back the results said 0/0 until another image was saved. moved: calls changed places."""
    from .files import read_csv
    from .server import score_fields, score_table
    (then, drafts_then, _), table = _saved(project), Path(project) / "scoring" / "scores.csv"
    scores = then if scores is None else scores
    out = outline_texts(project, labels, untold or {}) if labels or untold else {}
    if scores != then:
        out[table.with_name("scores.json")] = json.dumps(scores, indent=1)
    if drafts and drafts != drafts_then:
        out[Path(project) / DRAFTS / "drafts.json"] = json.dumps(drafts, indent=1)
    rows = read_csv(table) if table.is_file() else []
    if rows and (moved or any(s.get(k) for k in score_fields(cfg) if k not in rows[0] for s in scores.values())):
        out[table] = score_table(cfg, scores)
    return out


# ------------------------------------------------------------------ a scoring page that was open meanwhile

def list_id(names, called):
    """A short name for the list of neurons that a scoring page has. called: see pages. Once two neurons have each other's names, a list
    that reads the same has another one."""
    of = lambda *x: hashlib.sha256(json.dumps(x).encode()).hexdigest()[:12]
    mixed = [(a, b) for a, b in called.get(of(names), {}).items() if a != b]
    return of(names, mixed) if mixed else of(names)


def pages(project):
    """{list_id of a list the neurons had: {neuron: what it is called now}}. What was not saved in a page goes with its neuron by this, also
    when wormscore was started again since; from a page whose list is not in it nothing is taken (server.py)."""
    try:
        return json.loads(text_of(Path(project).joinpath(*PAGES)))
    except (OSError, ValueError):
        return {}


def _pages_after(project, now):
    if not (Path(project) / "blind").is_dir():
        return {}                            # no page yet
    out = pages(project)
    last = list_id([*now], out)
    for names in out.values():
        names.update({a: now.get(b, b) for a, b in names.items()})
    return {Path(project).joinpath(*PAGES): json.dumps({**out, last: now}, indent=1)}


# ------------------------------------------------------------------ what a version up to 1.30.1 saved

def _second(project, minute, was):
    """When in this minute the app changed the list `was`: log.md gives the minute, the copy of config.json from just before it the second."""
    at = re.sub(r"[-:]", "", minute).replace(" ", "-")
    for f in sorted((Path(project) / "config_backups").glob(f"config-{at}*.json"), reverse=True):
        try:
            if (json.loads(text_of(f)).get("scoring") or {}).get("neurons", C.DEFAULTS["scoring"]["neurons"]) == was:
                return f"{minute}:{f.name[20:22]}"
        except (OSError, ValueError, AttributeError):
            continue
    return minute


def _lists(project, now):
    """([(when, neurons)], first, scored): the lists log.md has since all that is saved stood right (KEPT_LOG), oldest first, to the one there
    is now. first, scored: from which of them on something was saved, and scores."""
    out, first, scored, when, title, f = [], 0, 0, "", "", Path(project) / "log.md"
    for line in text_of(f).splitlines() if f.is_file() else []:
        if line.startswith("## "):
            when, title = line[3:19], line[20:].strip()
        elif line.startswith("- " + KEPT_LOG):
            out, first, scored = out[-1:], 0, 0
        elif line.startswith(("- " + FORM_LOG, "- " + AFTER_LOG)):
            try:
                names = json.loads(line.split(": ", 1)[1])["neurons"]
            except (ValueError, KeyError, TypeError):
                continue
            if not out or out[-1][1] != names:
                out.append((_second(project, when, out[-1][1]) if out else when, names))
            if title in NOTHING_SAVED_TITLES:
                first = scored = len(out) - 1
            elif title == FIRST_SCORE_TITLE:
                scored = len(out) - 1
    # a list changed by hand in config.json: nobody knows when, so what is saved is taken to be from before
    return (out if out and out[-1][1] == now else out + [("9999", now)]), first, scored


def _not_told(old, new, to):
    """{neuron of the list `old`: what log.md does not tell about it when `new` stands there after it}: whether a new name is another cell's,
    and whether neurons in another order were moved or had their names put right. to: what each is taken to be called."""
    low = [n.lower() for n in new]
    stay = [n for n in old if n.lower() in low]
    moved = [a for a, b in zip(stay, sorted(stay, key=lambda n: low.index(n.lower()))) if a != b]
    return {**{n: " and ".join(f'"{x}"' for x in moved) + " changed places" for n in moved},
            **{n: f'"{n}" became "{to[n]}"' for n in old if to[n].lower() != n.lower()}}


_known = {}


def settled(project, cfg=None):
    """{file: its text once each call and outline an earlier version saved stands with its neuron}, of the files that change, {} when there is
    nothing to do. Writes nothing: settle writes these, and until then Unblind and the pages read them (read, scores). cfg: the settings
    the scoring window was opened with, else those in config.json."""
    p, cfg = Path(project), cfg or C.load(project)
    names = ("log.md", "scoring/scores.json", "scoring/scores.csv", "scoring/rois.json", f"{DRAFTS}/drafts.json")
    stamp = [cfg["scoring"], *((s.st_size, s.st_mtime_ns) if (s := (p / n).stat() if (p / n).is_file() else None) else None for n in names)]
    if _known.get(str(p), (None,))[0] != stamp:
        _known[str(p)] = stamp, _settled(p, cfg)
    return _known[str(p)][1]


def _settled(p, cfg):
    now = cfg["scoring"]["neurons"]
    lists, first, scored = _lists(p, now)
    if len(lists) == 1 or cfg.get("scorer_package"):
        return {}
    scores, drafts, rois = _saved(p)
    steps, known = [], dict.fromkeys([*lists[0][1], *(n for s in scores.values() for n in s.get(WHOSE) or ())])
    for (_, old), (_, new) in zip(lists, lists[1:]):
        to = dict(zip(known, called_now(known, old, new)))
        steps.append((to, _not_told(old, new, to)))
        known = dict.fromkeys([*to.values(), *new])

    def since(name, k):
        """What the neuron with this name in the list k is called now, and what log.md does not tell about that."""
        said = []
        for to, untold in steps[k:]:
            said += [untold[name]] if name in untold else []
            name = to.get(name, name)
        return name, said

    def under(answers, at, start):
        """Which list a score or a draft of this time was given under. WHOSE is from before the first change by an earlier version."""
        return 0 if answers.get(WHOSE) else max((i for i, (when, _) in enumerate(lists) if i >= start and when <= local_time(at)), default=start)

    after = {}
    for c, s in scores.items():
        k, places = under(s, s.get("saved"), scored), max(given(s), default=0)
        if places and places != len(whose(s, lists[k][1])):      # the page asks every neuron: another list, changed by hand or within that minute
            k = next((i for i in [*range(k, len(lists)), *range(k - 1, scored - 1, -1)] if len(lists[i][1]) == places), k)
        then = [since(n, k) for n in whose(s, lists[k][1])]
        said = [x for i, (_, untold) in enumerate(then, 1) if i in given(s) for x in untold]
        if places and k > scored and lists[k][0] == local_time(s.get("saved"))[:16]:
            said.append(f"scored in the minute in which the neurons changed ({lists[k][0]})")
        after[c] = placed(s, [n for n, _ in then], now) | ({UNTOLD: "; ".join(dict.fromkeys(said))} if said else {})
    for c, d in drafts.items():
        values = d.get("values") or {}
        k = under(values, d.get("at"), 0)
        drafts[c] = {**d, "values": still_asked(values, [since(n, k)[0] for n in whose(values, lists[k][1])], now)}
    labels, untold = {}, {}
    for c, got in rois.items():              # outlines have no time: one is taken to be from the last list that had its name
        to = {x: [k for k in range(first, len(lists)) if x in lists[k][1]] or [0] for x in _labels({c: got})}
        to = {x: (since(x, ks[-1])[0], since(x, ks[0])[1]) for x, ks in to.items()}
        # drawn again under the new name: the first one keeps the old name, and is in no result
        labels[c] = {x: n for x, (n, _) in to.items() if n != x and to.get(n, (None,))[0] != n}
        untold[c] = {x: "; ".join(dict.fromkeys(said)) for x, (n, said) in to.items() if said and (n == x or x in labels[c])}
    return texts(p, cfg, after, drafts, {c: v for c, v in labels.items() if v}, moved=after != scores,
                 untold={c: v for c, v in untold.items() if v})


def read(project, *name, cfg=None):
    """The text of a file of the project as it is, or will be once it is settled; None when it is not there."""
    f = Path(project).joinpath(*name)
    return settled(project, cfg).get(f) or (text_of(f) if f.is_file() else None)


def scores(project, cfg=None):
    """The saved scores by code, as `read` gives them."""
    from .server import scores_of
    text = settled(project, cfg).get(Path(project) / "scoring" / "scores.json")
    return json.loads(text) if text else scores_of(project)


def not_told(project, cfg):
    """{code: what log.md does not tell about whose its calls and outlines are}, until the image is scored, and its cells outlined, again."""
    out, rois = {}, json.loads(read(project, "scoring", "rois.json", cfg=cfg) or "{}")
    for c, said in [*((c, s.get(UNTOLD)) for c, s in scores(project, cfg).items()),
                    *((c, r.get(UNTOLD)) for c, got in rois.items() for r in got if r.get("label") in cfg["scoring"]["neurons"])]:
        if said:
            out[c] = list(dict.fromkeys([*out.get(c, ()), *said.split("; ")]))
    return dict(sorted(out.items()))


def settle(project, cfg):
    """Called before this version saves a score, a draft or outlines, or changes the list: what an earlier one left is put in order, once.
    cfg: with the list there is now."""
    project = Path(project)
    files, log = settled(project, cfg), project / "log.md"
    if not files:
        return
    refuse_if_open([*files, log], "try again")
    lists, _, _ = _lists(project, cfg["scoring"]["neurons"])
    unsure = not_told(project, cfg)
    with all_or_none([*files, log]):
        write_texts(files)
        append_log(project, SETTLED_TITLE, [
            *([AFTER_LOG + record_text(cfg)] if lists[-1][0] == "9999" else []),        # changed by hand: the list was not in log.md yet
            f"{KEPT_LOG} When an earlier version changed the list of neurons, calls stayed at their places and outlines at their names. "
            "They now go by the lists above and the time each image was scored. score_history.csv has every save as it was.",
            *([f"Not certain for {plural(len(unsure), 'image')} ({'; '.join(dict.fromkeys(x for v in unsure.values() for x in v))}): "
               f"{', '.join(unsure)}. Unblinding says it until they are scored and outlined again."] if unsure else [])])
    project.joinpath(*PAGES).unlink(missing_ok=True)      # what it says is from before
    _known.pop(str(project), None)
