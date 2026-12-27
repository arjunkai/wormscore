"""Which neuron is which when the list of neurons changes after scoring began.

A saved call belongs to a place in the list (n1_call), a saved outline to a neuron's name. So a neuron that is renamed, moved or
taken out needs one of the two changed with it, or the results put one cell's call beside another one's brightness. Here both
stay with the neuron:
- renamed: its outlines get the new name;
- moved, also because one before it was taken out: its calls get its new place;
- taken out: its calls and outlines are kept, and come back when a neuron gets that name again;
- added: it has none until the images are scored again.

Up to 1.30.1 nothing followed: calls stayed at their place, outlines at their name. What was saved with those versions belongs to
the neurons that log.md gives for the time each image was scored.
"""
import hashlib
import json
import re
from pathlib import Path

from .files import DRAFTS, FIRST_SCORE_TITLE, local_time, text_of
from .scoreform import AFTER_LOG, FORM_LOG

ANSWER = re.compile(r"n(\d+)_(.+)")          # a neuron's answer in a saved score: n1_call
WHOSE = "neurons"                            # in a saved score whose answers changed places: whose n1_, n2_, ... are
KEPT_LOG = "Each neuron keeps its saved calls and outlines."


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


def list_id(names, called):
    """A short name for the list of neurons that a scoring page has. called: {such a name: {neuron: what it is called now}}, of the
    pages that were open while the list changed (home.py). Once two neurons have each other's names, a list that reads the same has
    another one."""
    of = lambda *x: hashlib.sha256(json.dumps(x).encode()).hexdigest()[:12]
    mixed = [(a, b) for a, b in called.get(of(names), {}).items() if a != b]
    return of(names, mixed) if mixed else of(names)


def _lists(project, now):
    """[(when, neurons)]: the list at the first score and after each change of it since, from log.md, and as it is now."""
    out, when, f = [], "", Path(project) / "log.md"
    for line in text_of(f).splitlines() if f.is_file() else []:
        if line.startswith("## "):
            when, out = line[3:19], [] if line.rstrip().endswith(FIRST_SCORE_TITLE) else out
        elif line.startswith("- " + KEPT_LOG):
            out = out[-1:]                   # by then every call and outline stood where it belongs
        for said in ("- " + FORM_LOG, "- " + AFTER_LOG):
            if line.startswith(said):
                try:
                    names = json.loads(line[len(said):])["neurons"]
                except (ValueError, KeyError, TypeError):
                    continue
                if not out or out[-1][1] != names:
                    out.append((when, names))
    # a list changed by hand in config.json: nobody knows when, so what is saved is taken to be from before
    return out if out and out[-1][1] == now else out + [("9999", now)]


class _Past:
    """The lists of neurons since the first score, to give what was saved then the names the neurons have now."""

    def __init__(self, project, now, known=()):
        """known: neurons taken out before, whose answers are still in the saved scores."""
        self.lists, self.steps = _lists(project, now), []          # steps: what each neuron was called after each change
        known = dict.fromkeys([*self.lists[0][1], *known])
        for (_, old), (_, new) in zip(self.lists, self.lists[1:]):
            self.steps.append(dict(zip(known, called_now(known, old, new))))
            known = dict.fromkeys([*self.steps[-1].values(), *new])

    def since(self, names, k=0):
        """The neurons `names` of the list k by the names they have now."""
        for step in self.steps[k:]:
            names = [step.get(n, n) for n in names]
        return names

    def label(self, name):
        """The neuron that an outline with this name is of."""
        return self.since([name], max((i for i, (_, names) in enumerate(self.lists) if name in names), default=0))[0]

    def whose(self, answers, saved, code=""):
        """The neurons that n1_, n2_, ... of a score or a draft saved at this time are for. code: named when it cannot be told."""
        minute = local_time(saved)[:16]
        k = max((i for i, (when, _) in enumerate(self.lists) if when <= minute), default=0)
        if answers.get(WHOSE):
            return self.since(answers[WHOSE], k)
        places = max((int(m[1]) for k in answers if (m := ANSWER.fullmatch(k))), default=0)
        k = next((i for i in range(k, len(self.lists)) if len(self.lists[i][1]) >= places), k)
        now = self.since(self.lists[k][1], k)
        # log.md gives the minute of a change: a score saved within it can be from before or after
        if code and any(when == minute and self.since(self.lists[i][1], i) != now for i, (when, _) in enumerate(self.lists[1:])):
            raise ValueError(f"{code} was scored in the minute in which the neurons were changed before, so wormscore cannot tell which "
                             "neuron its calls are for. Open it in the scoring window, check its calls and save it. Then save this again.")
        return now + [f"neuron {i}" for i in range(len(now) + 1, places + 1)]


def placed(answers, names, new):
    """The answers n1_, n2_, ... of the neurons `names` at the places these have in the list `new`; those of a neuron that is not
    in it come after its last place, and WHOSE then says whose they all are."""
    order = [*new, *(n for n in names if n not in new)]
    out = {f"n{order.index(names[int(m[1]) - 1]) + 1}_{m[2]}" if (m := ANSWER.fullmatch(k)) else k: v
           for k, v in answers.items() if k != WHOSE}
    return answers if [*out] == [*answers] and len(order) == len(new) else {**out, WHOSE: order}


def still_asked(values, names, new):
    """The same for answers not saved yet: those of a neuron that is not in the list cannot be saved any more."""
    return {k: v for k, v in placed(values, names, new).items() if k != WHOSE and not ((m := ANSWER.fullmatch(k)) and int(m[1]) > len(new))}


def left_beside(project, now, saved, asked):
    """What the saved score of an image that is scored again has besides the answers the criteria ask for now (asked: their columns): those
    of a neuron or a question that is out. They stay with the score, else nothing would come back with that neuron or question."""
    names = _Past(project, now, saved.get(WHOSE) or ()).whose(saved, saved.get("saved"))
    out = {k: v for k, v in placed(saved, names, now).items() if k not in asked and (k == WHOSE or re.match(r"(n\d+|left|right|a)_", k))}
    beyond = any(int(m[1]) > len(now) for k in out if (m := ANSWER.fullmatch(k)))
    return out if beyond else {k: v for k, v in out.items() if k != WHOSE}


def follow(project, old, new, sent=None):
    """What changes in the saved work when the list `old` becomes `new` (sent: see called_now), so that each neuron keeps its calls
    and outlines: {"scores", "drafts": what scores.json and drafts.json hold then, "moved": whether calls change places, "outlines":
    {an outline's name: its new one}, "now": {name: its name now}, "said": the line for log.md, "" when nothing is saved yet}. Writes
    nothing."""
    from .server import scores_of
    read = lambda *name: json.loads(text_of(f)) if (f := Path(project).joinpath(*name)).is_file() else {}
    scores, rois = scores_of(project), read("scoring", "rois.json")
    try:
        drafts = read(DRAFTS, "drafts.json")
    except ValueError:
        drafts = {}                          # as the scoring page reads a file it cannot make out
    past = _Past(project, old, [n for s in scores.values() for n in s.get(WHOSE) or ()])
    calls = {c: past.whose(s, s.get("saved"), c) for c, s in scores.items() if any(map(ANSWER.fullmatch, s))}
    drawn = {x: past.label(x) for got in rois.values() for r in got if (x := r.get("label")) and x != "background"}
    has = list(dict.fromkeys([*(n for names in calls.values() for n in names), *drawn.values()]))
    names = list(dict.fromkeys([*old, *has]))
    now = dict(zip(names, called_now(names, old, new, sent)))
    given = [now[n].lower() for n in has]
    twice = next((n for n in has if given.count(now[n].lower()) > 1 and now[n] != n), None)
    if twice:
        raise ValueError(f'"{now[twice]}" is the name of a neuron that was taken out, and its calls and outlines are kept under it. Give '
                         f'"{twice}" another name. To have the other one back, use Add neuron and call it "{now[twice]}".')
    after = {c: placed(s, [now[n] for n in calls[c]], new) if c in calls else s for c, s in scores.items()}
    asked = lambda answers: [k for k in answers if k != WHOSE]
    moved = any(asked(after[c]) != asked(s) for c, s in scores.items())
    for c, d in drafts.items():
        values = d.get("values") or {}
        drafts[c] = {**d, "values": still_asked(values, [now.get(n, n) for n in past.whose(values, d.get("at"))], new)}
    gone, added = [n for n in old if now[n] not in new], [n for n in new if n not in now.values()]
    back = [n for n in new if n in now.values() and n not in [now[o] for o in old]]
    quoted = lambda xs: ", ".join(f'"{x}"' for x in xs)
    return {"scores": after, "drafts": drafts, "moved": moved, "outlines": {x: now[n] for x, n in drawn.items() if now[n] != x},
            "now": {n: now[n] for n in old},
            "said": " ".join([KEPT_LOG, *([f"Taken out: {quoted(gone)}. What was saved is kept, and comes back when a neuron gets that name."] if gone else []),
                              *([f"Back, with its calls and outlines: {quoted(back)}."] if back else []),
                              *([f"Added, without calls until the images are scored again: {quoted(added)}."] if added else []),
                              *(["The saved calls went to their neurons' places (n1_, n2_, ... in scores.csv); score_history.csv has "
                                 "every save as it was."] if moved else [])]) if scores or drafts or any(rois.values()) else ""}
