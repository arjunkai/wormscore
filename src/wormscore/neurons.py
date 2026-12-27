"""Which neuron is which when the list of neurons changes after scoring began.

A saved call belongs to a place in the list (n1_call), a saved outline to a neuron's name. One rule holds for all that is saved: it
stands with its neuron under the list there is now. So when the list changes (follow), a neuron that is
- renamed: its outlines get the new name;
- moved, also because one before it was taken out: its calls get its new place;
- taken out: its calls and outlines are kept, and come back when a neuron gets that name again;
- added: it has none until the images are scored again.

Up to 1.30.1 nothing followed: a call stayed at its place, an outline under its name. That neuron has it from then on, and the results name
such an image until it is scored, or outlined, again (older_neurons.py).
"""
import hashlib
import json
import re
from pathlib import Path

from .files import DRAFTS, plural, text_of
from .scoreform import outline_texts

ANSWER = re.compile(r"n(\d+)_(.+)")          # a neuron's answer in a saved score: n1_call
WHOSE = "neurons"                            # in a saved score, where the list does not say it (a neuron was taken out): whose n1_, n2_, ... are
KEPT_LOG = "Each neuron keeps its saved calls and outlines."
PAGES = (DRAFTS, "neurons_of_open_pages.json")


def called_now(names, old, new, sent, kept):
    """What the neurons `names` are called once the list `old` has become `new`; one of `kept` that is not in `old` was taken out of
    it before. sent: the place in `old` of each neuron of `new`, None for an added one, as the criteria page knows it. Without
    it the same name is the same neuron, and a new name at the place of one that is gone is that one renamed. A neuron that is
    taken out keeps its name, and one added under that name is it again."""
    low = lambda xs: [x.lower() for x in xs]
    was, out = low(old), set(low(kept)) - set(low(old))
    if sent is None:
        sent = [was.index(n) if n in was else i if i < len(was) and was[i] not in low(new) and n not in out else None
                for i, n in enumerate(low(new))]
    now = {was[j]: n for n, j in zip(new, sent) if j is not None}
    back = {n.lower(): n for n, j in zip(new, sent) if j is None}
    return [now.get(n.lower()) or back.get(n.lower()) or n for n in names]


def given(answers):
    """The places (1, 2, ...) that have an answer in a score or a draft."""
    return {int(m[1]) for k, v in answers.items() if v and (m := ANSWER.fullmatch(k))}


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


def left_beside(project, saved, now, asked):
    """What a score is saved with besides the answers the criteria ask for now (now: their neurons, asked: their columns): of the score the image
    had, those of a neuron or a question that is out. They stay with it, else nothing would come back with that neuron or question."""
    from .older_neurons import THEN, given_for, lists
    left, got = {k: v for k, v in saved.items() if k not in asked and re.match(r"(n\d+|left|right|a)_", k)}, lists(project, now)
    out = given_for(saved, got)[len(now):] if max(given(left), default=0) > len(now) else []
    then = {n: x for n, x in out if n.lower() != x.lower()}
    return {**left, **({WHOSE: [*now, *(n for n, _ in out)]} if out or len(got) > 1 else {}), **({THEN: then} if then else {})}


# ------------------------------------------------------------------ when this version changes the list

def saved(project):
    from .server import scores_of
    read = lambda *name: json.loads(text_of(f)) if (f := Path(project).joinpath(*name)).is_file() else {}
    try:
        drafts = read(DRAFTS, "drafts.json")
    except ValueError:
        drafts = {}                          # as the scoring page reads a file it cannot make out
    return scores_of(project), drafts, read("scoring", "rois.json")


def follow(project, cfg, old, sent=None):
    """The list `old` becomes the one in cfg (sent: see called_now), and each neuron keeps its calls and outlines: {"files": {file: its new
    text}, "now": {neuron: its name now}, "outlined": on how many images outlines get another name, "said": the line for log.md, "" when
    nothing is saved yet}. Writes nothing."""
    from .older_neurons import AS_SAVED, THEN, UNTOLD, arranged, as_score, first_drawn, first_saved, given_for, left_behind, lists, stands_at
    new, (scores, drafts, rois) = cfg["scoring"]["neurons"], saved(project)
    got = lists(project, old)
    calls = {c: given_for(s, got) for c, s in scores.items()}
    outlines = {c: [r for r in rs if r.get("label") and r["label"] != "background"] for c, rs in rois.items()}
    first = {c: first_saved(s, got) for c, s in scores.items()}              # what an earlier version saved: each change starts from that
    drawn = {c: {r["label"]: first_drawn(r, got) for r in rs} for c, rs in outlines.items()}
    names = list(dict.fromkeys([*old, *(n for xs in calls.values() for n, _ in xs), *(n for a in first.values() if a for n in a["at"]),
                                *(n for xs in drawn.values() for x, a in xs.items() for n in (x, a["at"] if a else x))]))
    kept = {n for c, xs in calls.items() for i, (n, _) in enumerate(xs, 1) if i in given(scores[c])} \
        | {n for a in first.values() if a for i, n in enumerate(a["at"], 1) if i in given(a)} \
        | {r["label"] for rs in outlines.values() for r in rs if not left_behind(r, got) and r["label"] in (r.get(WHOSE) or [r["label"]])}
    now = dict(zip(names, called_now(names, old, new, sent, kept)))
    twice = next((n for n in names if now[n] != n and any(o != n and now[o].lower() == now[n].lower() and o in kept for o in names)), None)
    labels, notes = {}, {}
    for c, xs in drawn.items():
        to = {x: now[a["at"] if a else x] for x, a in xs.items()}
        back = {x: a["label"] for x, a in xs.items() if a and new in a["lists"]}                # under a list it can be from: as it was drawn
        to |= {x: y for x, y in back.items() if y not in [to[z] for z in to if z not in back]}
        twice = twice or next((x for x in to if to[x] != x and [*to.values()].count(to[x]) > 1), None)
        labels |= {c: changed} if (changed := {x: y for x, y in to.items() if x != y}) else {}
        for r in outlines[c]:
            x, a = r["label"], xs[r["label"]]
            if a:
                sure = to[x] == back.get(x) and len({names_.index(a["label"]) for names_ in a["lists"]}) == 1
                notes.setdefault(c, {})[x] = {UNTOLD: not sure and (x in back or a["maybe"]), AS_SAVED: {**a, "at": now[a["at"]], "list": new}}
            elif r.get(WHOSE):               # saved here: it can be another neuron's only if an earlier version changed the list since
                notes.setdefault(c, {})[x] = {UNTOLD: bool(r.get(UNTOLD) or stands_at(r, got) - {x}), WHOSE: None if x in r[WHOSE] else new}
    if twice:
        raise ValueError(f'"{now[twice]}" is the name of a neuron that was taken out, and its calls and outlines are kept under it. Give '
                         f'"{twice}" another name. To have the other one back, use Add neuron and call it "{now[twice]}".')

    def moved(s, a):
        """The score s under the new list; a: what an earlier version saved of it, if one did."""
        if a:
            return arranged(s, {**a, "at": [now.get(n, n) for n in a["at"]]}, new)
        xs = given_for(s, got)               # what a call was given for, where an earlier version left it at another neuron's place
        then = {now.get(n, n): x for i, (n, x) in enumerate(xs, 1) if i in given(s) and x.lower() not in (n.lower(), now.get(n, n).lower())}
        return {k: v for k, v in placed(s, [now.get(n, n) for n, _ in xs], new).items() if k != THEN} | ({THEN: then} if then else {})
    then, scores = scores, {c: moved(s, first[c]) for c, s in scores.items()}
    got = lists(project, old, True)
    for c, d in drafts.items():              # answers of a neuron that is not in the list cannot be saved any more
        s = moved(as_score(d), first_saved(as_score(d), got))
        drafts[c] = {**{k: v for k, v in d.items() if k not in (THEN, WHOSE, AS_SAVED)}, **{k: s[k] for k in (THEN, AS_SAVED) if k in s},
                     "values": still_asked({k: v for k, v in s.items() if k not in (THEN, WHOSE, AS_SAVED, "saved")}, new, new)}
    under = sum(a is not None and a["neurons"] == new for a in first.values())
    gone, added = [n for n in old if now[n] not in new], [n for n in new if n not in now.values()]
    back = [n for n in new if n in now.values() and n not in [now[o] for o in old]]
    quoted = lambda xs: ", ".join(f'"{x}"' for x in xs)
    now = {n: now[n] for n in old}
    return {"files": texts(project, cfg, scores, drafts, labels, notes) | _pages_after(project, now, new), "now": now,
            "outlined": len(labels),
            "said": " ".join([KEPT_LOG, *([f"Taken out: {quoted(gone)}. What was saved is kept, and comes back when a neuron gets that name."] if gone else []),
                              *([f"Back, with its calls and outlines: {quoted(back)}."] if back else []),
                              *([f"Added, without calls until the images are scored again: {quoted(added)}."] if added else []),
                              *([f"{plural(under, 'image')} scored under exactly this list by an earlier version {'are' if under != 1 else 'is'} as "
                                 f"{'they were' if under != 1 else 'it was'} saved."] if under else []),
                              *(["The saved calls went to their neurons' places (n1_, n2_, ... in scores.csv); score_history.csv has "
                                 "every save as it was."] if _moved(then, scores) else [])]) if scores or drafts or any(rois.values()) else ""}


def still_asked(values, names, new):
    """`placed` for answers not saved yet, of the neurons that are in the list."""
    return {k: v for k, v in placed(values, names, new).items() if k != WHOSE and not ((m := ANSWER.fullmatch(k)) and int(m[1]) > len(new))}


def _moved(then, now):
    """Whether calls changed places between these two states of the scores."""
    return any([k for k in s if ANSWER.fullmatch(k)] != [k for k in now[c] if ANSWER.fullmatch(k)] for c, s in then.items())


def texts(project, cfg, scores=None, drafts=None, labels=None, notes=None):
    """{file: its new text} for scores.json, scores.csv, drafts.json and the three outline files, those that change. scores.csv holds what the
    criteria in cfg ask for: an image saved while a neuron or a question was out took the answers for it from the table, for every
    image, and once it was back the results said 0/0 until another image was saved."""
    from .files import read_csv
    from .server import score_fields, score_table
    (then, drafts_then, _), table = saved(project), Path(project) / "scoring" / "scores.csv"
    scores = then if scores is None else scores
    out = outline_texts(project, labels or {}, notes or {}) if labels or notes else {}
    if scores != then:
        out[table.with_name("scores.json")] = json.dumps(scores, indent=1)
    if drafts and drafts != drafts_then:
        out[Path(project) / DRAFTS / "drafts.json"] = json.dumps(drafts, indent=1)
    rows = read_csv(table) if table.is_file() else []
    if rows and (_moved(then, scores) or any(s.get(k) for k in score_fields(cfg) if k not in rows[0] for s in scores.values())):
        out[table] = score_table(cfg, scores)
    return out


# ------------------------------------------------------------------ a scoring page that was open meanwhile

def list_id(names, called):
    """A short name for the list of neurons that a scoring page has. called: see pages. Once two neurons have each other's names, a list
    that reads the same has another one."""
    of = lambda *x: hashlib.sha256(json.dumps(x).encode()).hexdigest()[:12]
    mixed = [(a, b) for a, b in called.get(of(names), {}).items() if a != b]
    return of(names, mixed) if mixed else of(names)


def pages(project, now):
    """{list_id of a list the neurons had: {neuron: what it is called now}}. What was not saved in a page goes with its neuron by this, also
    when wormscore was started again since; from a page whose list is not in it nothing is taken (server.py). now: the list there is.
    When it was changed by hand or by an earlier version since, no page is known."""
    try:
        kept = json.loads(text_of(Path(project).joinpath(*PAGES)))
    except (OSError, ValueError):
        return {}
    return kept["pages"] if kept.get("neurons") == now else {}


def _pages_after(project, called, new):
    if not (Path(project) / "blind").is_dir():
        return {}                            # no page yet
    out = pages(project, [*called])
    last = list_id([*called], out)
    for names in out.values():
        names.update({a: called.get(b, b) for a, b in names.items()})
    return {Path(project).joinpath(*PAGES): json.dumps({"neurons": new, "pages": {**out, last: called}}, indent=1)}
