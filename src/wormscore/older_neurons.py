"""What is said of calls and outlines from before a version up to 1.30.1 changed the list of neurons.

Such a version left a call at its place in the list and an outline under its name. There they stay: log.md cannot tell a name that was put
right from a neuron that was moved. So nothing is worked out here. The images are named until they are scored, or outlined, again. One rule goes
first: under exactly the list an image was scored with, its calls are as they were saved, and it is not named; under any other list it is named,
whichever version changed the list, and how. So once this version changes the list, what the earlier one saved is kept (AS_SAVED), and every
change starts from that.
"""
import json
import re
from pathlib import Path

from .files import codes_said, local_time, plural, read_csv, text_of
from .neurons import ANSWER, KEPT_LOG, WHOSE, given, saved
from .scoreform import AFTER_LOG, FORM_LOG, NOTHING_SAVED_TITLES, UNTOLD

THEN = "called_for"            # in a saved score: {neuron: the name its call was given for}, once this version changed the list as well
AS_SAVED = "as_saved"          # and its answers as an earlier version saved them, with the list they had ("neurons") and the neurons they stand at
#                                now ("at", in the list "list"); in an outline see first_drawn
SAME = "Each call counts for the neuron it was given for"


def lists(project, now):
    """[(minute, names)]: the lists of neurons in log.md, oldest first, to the one there is now, from where all that was saved stood with its
    neuron: nothing was saved yet, or this version changed the list and noted the rest (neurons.follow)."""
    out, when, title, f = [], "", "", Path(project) / "log.md"
    for line in text_of(f).splitlines() if f.is_file() else []:
        if line.startswith("## "):
            when, title = line[3:19], line[20:].strip()
        elif line.startswith("- " + KEPT_LOG):
            out = out[-1:]
        elif line.startswith(("- " + FORM_LOG, "- " + AFTER_LOG)):
            try:
                names = json.loads(line.split(": ", 1)[1])["neurons"]
            except (ValueError, KeyError, TypeError):
                continue
            out = [(when, names)] if title in NOTHING_SAVED_TITLES else out if out and out[-1][1] == names else [*out, (when, names)]
    return out if out and out[-1][1] == now else [*out, ("", now)]                  # changed by hand: nobody knows when


def listed(project, now):
    """What is kept with a score, an outline or unsaved answers in such a project: the list there is. So their time has to tell nothing."""
    return {WHOSE: now} if len(lists(project, now)) > 1 else {}


def _under(s, got):
    """The lists a score can have been given under."""
    now, at = got[-1][1], local_time(s.get("saved"))[:16]
    if s.get(WHOSE) or (s.get(AS_SAVED) or {}).get("list") == now:
        return [s.get(WHOSE) or now]
    k = max(i for i, (when, _) in enumerate(got) if not i or "" < when < at)
    return [names for i, (when, names) in enumerate(got) if i == k or i > k and when <= at]


def given_for(s, got):
    """[(the neuron, the name its answers were given for)] of a saved score, by their places n1_, n2_, ... got: lists(). "A or B" where log.md
    does not tell which: the list was changed in that very minute, or by hand."""
    now, notes, could, out = got[-1][1], s.get(THEN) or {}, _under(s, got), []
    for i in range(max([len(now), *given(s)])):
        there, unknown = [names[i] for names in could if i < len(names)], f"neuron {i + 1} of an earlier list"
        taken = {n.lower() for n in [*now, *(n for n, _ in out)]}
        out.append((now[i] if i < len(now) else there[0] if there and there[0].lower() not in taken else unknown,
                    " or ".join(dict.fromkeys(notes.get(n, n) for n in there)) or unknown))
    return out


def first_saved(s, got):
    """AS_SAVED of a score, as it is under the list there is now. None for a score of this version, or where the list it had is not certain."""
    a, now = s.get(AS_SAVED), got[-1][1]
    if a and a["list"] == now:
        return a
    stands = [n for n, _ in given_for(s, got)]
    if a:                                    # an earlier version changed the list since: what stood at a place is that place's neuron's
        own = a["list"] == a["neurons"]
        then, was = [*a["list"], *(s.get(WHOSE) or ())[len(a["list"]):]], (a["neurons"] if own else a["at"])[:len(a["at"])]
        place = [i if own else then.index(n) if n in then else len(stands) for i, n in enumerate(was)]
        at = [stands[p] if p < len(stands) else n for p, n in zip(place, was)]
        return {**a, "at": at, "list": now}
    if len(got) < 2 or s.get(WHOSE) or len(could := _under(s, got)) > 1:
        return None
    return {"neurons": could[0], "at": stands[:max(given(s), default=0)], "list": now, **{k: v for k, v in s.items() if ANSWER.fullmatch(k)}}


def first_drawn(r, got):
    """The same for an outline: its first name ("label"), the lists it can be from ("lists"), and whether it may be another neuron's ("maybe")."""
    a, now, x, at = r.get(AS_SAVED), got[-1][1], r["label"], stands_at(r, got)
    if a and a["list"] == now:
        return a
    maybe = bool(r.get(UNTOLD)) or any(n != x for n in at) if x in now else any(at)
    if a:
        return {**a, "at": x, "list": now, "maybe": a["maybe"] or maybe}
    return {"label": x, "lists": [names for _, names in got if x in names], "at": x, "list": now, "maybe": maybe} if len(got) > 1 and not r.get(WHOSE) else None


def arranged(s, a, new):
    """The score under the list `new`: as an earlier version saved it (a: AS_SAVED) when that is the list it had, else each answer at the neuron
    it stands at."""
    of = {i: {m[2]: v for k, v in a.items() if (m := ANSWER.fullmatch(k)) and int(m[1]) == i} for i in range(1, len(a["at"]) + 1)}
    place = {n: i for i, n in enumerate(a["at"], 1) if i in given(a)}
    order = new if new == a["neurons"] else [*new, *(n for n in place if n not in new)]
    out, then = {k: v for k, v in s.items() if not ANSWER.fullmatch(k) and k not in (WHOSE, THEN)}, {}
    for j, n in enumerate(order, 1):
        i = j if new == a["neurons"] else place.get(n)
        if i in of:
            out |= {f"n{j}_{k}": v for k, v in of[i].items()}
            then |= {n: x} if (x := a["neurons"][i - 1] if i <= len(a["neurons"]) else n).lower() != n.lower() else {}
    return {**out, **({WHOSE: order} if len(order) > len(new) else {}), **({THEN: then} if then else {}), AS_SAVED: {**a, "list": new}}


def under_its_list(project, scores):
    """The scores, those that have their first list again since an earlier version put it back as they were saved."""
    if any(AS_SAVED in s for s in scores.values()):
        from . import config as C
        now = C.load(project)["scoring"]["neurons"]
        got = lists(project, now)
        return {c: arranged(s, first_saved(s, got), now) if AS_SAVED in s and s[AS_SAVED]["neurons"] == now != s[AS_SAVED]["list"] else s for c, s in scores.items()}
    return scores


def as_score(draft):
    """Answers that were not saved, as given_for takes them."""
    return {**(draft.get("values") or {}), "saved": draft.get("at"), **{k: draft[k] for k in (THEN, WHOSE, AS_SAVED) if k in draft}}


def said_of(xs):
    """'Calls given for A, B now count for B, A' of the neurons that have a call, "" when each stands under the name it was given for."""
    then, now = (", ".join(x) for x in [*zip(*((b, a) for a, b in xs))] or ((), ()))
    return f"Calls given for {then} now count for {now}" if then.lower() != now.lower() else ""


def draft_said(project, now, draft):
    xs = given_for(as_score(draft), lists(project, now))[:len(now)]
    return said_of([x for i, x in enumerate(xs, 1) if i in given(draft.get("values") or {})])


def stands_at(r, got):
    """The neurons that stand now where the name of this outline stood in each list it can be from, None for a place that is gone."""
    now, could = got[-1][1], [r[WHOSE]] if r.get(WHOSE) else [names for _, names in got]
    return {now[i] if (i := names.index(r["label"])) < len(now) else None for names in could if r["label"] in names}


def left_behind(r, got):
    """Whether an earlier version gave the neuron of this outline another name, or put another neuron in its place."""
    return r["label"] not in got[-1][1] and bool(r.get(UNTOLD) or any(stands_at(r, got)))


def plain(rois):
    """Outlines as they were drawn, without what is noted in them here."""
    return [{k: v for k, v in r.items() if k not in (UNTOLD, WHOSE, AS_SAVED)} for r in rois]


def outlined(project, now, before, rois):
    """Outlines as they are saved. One that was there and is left as it was while another is drawn stays as it was kept, and so does one of no neuron
    there is; saved with nothing changed, all others are looked at again."""
    new, same = listed(project, now), plain(before) == rois
    return [next((b for b, p in zip(before, plain(before)) if p == r and not (same and r.get("label") in now)), {**r, **new}) for r in rois]


def noted(project, cfg):
    """({code: what is said of its calls}, {code: [names of its outlines that may be another neuron's]}, {names of outlines left_behind}): what was
    saved when the neurons were listed differently."""
    now, table = cfg["scoring"]["neurons"], Path(project) / "scoring" / "scores.csv"
    got, (scores, _, rois) = lists(project, now), saved(project)
    rows = {r["code"]: r for r in read_csv(table)} if table.is_file() else scores              # the results have the calls of the table
    calls = {}
    for c, s in sorted(scores.items()):
        xs = [x for i, x in enumerate(given_for(s, got)[:len(now)], 1) if i in given(rows.get(c, {}))]
        other = s[AS_SAVED]["neurons"] != now if AS_SAVED in s else not s.get(WHOSE) and all(names != now for names in _under(s, got))
        calls[c] = said_of(xs) or (SAME if xs and other else "")
    drawn = {c: [n for n in now for r in rs if r.get("label") == n and (r.get(UNTOLD) or stands_at(r, got) != {n})] for c, rs in sorted(rois.items())}
    return ({c: said for c, said in calls.items() if said}, {c: xs for c, xs in drawn.items() if xs},
            {r["label"] for rs in rois.values() for r in rs if r.get("label") not in (None, "background") and left_behind(r, got)})


def on_page(project, cfg, then, only=None):
    """The sentences for the home page. They come from log.md and what is saved, so none of it is a genotype. only: the images in the results,
    once there are any; a hidden repeat is none."""
    calls, drawn = ({c: xs for c, xs in got.items() if (xs != SAME if only is None else c in only)} for got in noted(project, cfg)[:2])
    return on_page_said(sentences(calls, drawn, lambda cs: plural(len(cs), "image"), lambda cs: ": " + codes_said(cs), then), only is None)


def on_page_said(out, blind):
    """With where all codes are, said once: at the first list that was cut."""
    k = next((i for i, x in enumerate(out) if re.search(r" and \d+ more", x)), None)
    where = f" (all in summary.txt{' after Unblind' if blind else ''})"
    return [re.sub(r" and \d+ more", lambda m: m[0] + where, x, count=1) if i == k else x for i, x in enumerate(out)]


def sentences(calls, drawn, images, codes=lambda cs: "", then=""):
    """The same words in summary.txt, on the pages and in the Methods draft. images, codes: how many they are, and which, in words."""
    out, alike = [], {}
    for c, said in calls.items():
        alike.setdefault(said, []).append(c)
    same = alike.pop(SAME, [])
    calls = [c for c in calls if c not in same]
    if calls:
        out.append(f"{images(calls)} {'were' if len(calls) != 1 else 'was'} scored when the neurons were listed differently"
                   + (", or may have been. " if any(" or " in said for said in alike) else ". ")
                   + " ".join(f"{said}{codes(cs)}." for said, cs in alike.items())
                   + f" If you only put a name right, they are right. If not, score {'these images' if len(calls) != 1 else 'this image'} again{then}.")
    if drawn:
        out.append(f"{images(drawn)} may have been outlined when the neurons were listed differently{codes(drawn)}. If you only moved, added or took "
                   f"out a neuron, the outlines of {', '.join(dict.fromkeys(n for ns in drawn.values() for n in ns))} are right. If you put names "
                   f"right, outline the cells again{then}.")
    if same:                                 # nothing to do about these
        out.append(f"{images(same)} {'were' if len(same) != 1 else 'was'} scored when the neurons were listed differently{codes(same)}. {SAME}.")
    return out
