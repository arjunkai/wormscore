"""What is said of calls and outlines from before a version up to 1.30.1 changed the list of neurons.

Such a version left a call at its place in the list and an outline under its name. There they stay: log.md cannot tell a name that was put
right from a neuron that was moved. So nothing is worked out here. The images are named until they are scored, or outlined, again. One rule goes
first: under exactly the list an image was scored with, its calls are as they were saved, and it is not named; under any other list it is named,
also where every call stands under the name it was given for: that name can be another cell's by now. Only the images scored under the last list
that version had are certain for good, because every change here is followed exactly. So once this version changes the list, what the earlier one saved is kept (AS_SAVED), and every
change starts from that.
"""
import json
import re
from pathlib import Path

from .files import codes_said, local_time, plural, read_csv, text_of
from .neurons import ANSWER, KEPT_LOG, WHOSE, given, saved
from .scoreform import AFTER_LOG, FORM_LOG, NOTHING_SAVED_TITLES, UNTOLD

THEN = "called_for"            # in a saved score: {neuron: the name its call was given for}, once this version changed the list as well
SILENT = "of_no_neuron"        # in an outline: saved here again while no neuron had its name, so nothing is asked until one has
AS_SAVED = "as_saved"          # and its answers as an earlier version saved them, with the list they had ("neurons") and the neurons they stand at
#                                now ("at", in the list "list"); in an outline see first_drawn


def lists(project, now, unsaved=False):
    """[(minute, names)]: the lists of neurons in log.md, oldest first, to the one there is now, from where all that was saved stood with its
    neuron: nothing was saved yet (unsaved: but answers there can have been), or this version changed the list and noted the rest (neurons.follow)."""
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
            out = [(when, names)] if title in NOTHING_SAVED_TITLES and not unsaved else out if out and out[-1][1] == names else [*out, (when, names)]
    return out if out and out[-1][1] == now else [*out, ("", now)]                  # changed by hand: nobody knows when


def listed(project, now, unsaved=False):
    """What is kept with a score, an outline or unsaved answers in such a project: the list there is. So their time has to tell nothing."""
    return {WHOSE: now} if len(lists(project, now, unsaved)) > 1 else {}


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
    """AS_SAVED of a score, as it is under the list there is now. None for a score that goes with its neurons: one of this version, or given under
    the last list an earlier one had; and where the list it had is not certain."""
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
    if len(got) < 2 or s.get(WHOSE) or len(could := _under(s, got)) > 1 or could == [now]:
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
    """The scores, those that have their first list again since an earlier version put it back as they were saved: certain, as first_saved."""
    if any(AS_SAVED in s for s in scores.values()):
        from . import config as C
        now = C.load(project)["scoring"]["neurons"]
        got = lists(project, now)
        back = lambda s: {k: v for k, v in arranged(s, first_saved(s, got), now).items() if k != AS_SAVED} | {WHOSE: now}
        return {c: back(s) if len(got) > 1 and AS_SAVED in s and s[AS_SAVED]["neurons"] == now else s for c, s in scores.items()}
    return scores


def as_score(draft):
    """Answers that were not saved, as given_for takes them."""
    return {**(draft.get("values") or {}), "saved": draft.get("at"), **{k: draft[k] for k in (THEN, WHOSE, AS_SAVED) if k in draft}}


def said_of(s, got, has=None):
    """'Calls given for A, B now count for B, A' of a score, or of unsaved answers, from under another list than the one there is, "" of all others.
    has: the places that have an answer in the results."""
    now, here = got[-1][1], ", ".join
    xs = [x for i, x in enumerate(given_for(s, got)[:len(got[-1][1])], 1) if i in (given(s) if has is None else has)]
    if any(a.lower() != b.lower() for a, b in xs):
        return f"Calls given for {here(b for _, b in xs)} now count for {here(a for a, _ in xs)}"
    under = [s[AS_SAVED]["neurons"]] if AS_SAVED in s else [now] if s.get(WHOSE) else _under(s, got)
    return "" if now in under or not xs else f"Calls given under the list {' or '.join(map(here, under))} now count under the list {here(now)}"


def stands_at(r, got):
    """The neurons that stand now where the name of this outline stood in each list it can be from, None for a place that is gone."""
    now, could = got[-1][1], [r[WHOSE]] if r.get(WHOSE) else [names for _, names in got]
    return {now[i] if (i := names.index(r["label"])) < len(now) else None for names in could if r["label"] in names}


def left_behind(r, got):
    """Whether an earlier version gave the neuron of this outline another name, or put another neuron in its place, since it was saved."""
    return r["label"] not in got[-1][1] and bool(r.get(UNTOLD) or any(stands_at(r, got)))


def plain(rois):
    """Outlines as they were drawn, without what is noted in them here."""
    return [{k: v for k, v in r.items() if k not in (UNTOLD, WHOSE, AS_SAVED, SILENT)} for r in rois]


def outlined(project, now, before, rois):
    """An image's outlines as they are saved. Those of the neurons there are were looked at, whatever was changed. One that an earlier version left
    under a name no neuron has keeps what is known of it, for when one gets that name."""
    new, got = {WHOSE: now} if plain(before) != before else listed(project, now), lists(project, now)
    left = {b["label"]: {**b, SILENT: True} for b in before if b.get("label") not in (None, "background", *now) and left_behind(b, got)}
    return [left.get(r.get("label")) or {**r, **new} for r in rois]


def noted(project, cfg):
    """({code: what is said of its calls}, {code: [names of its outlines that may be another neuron's]}, {names of outlines left_behind}): what was
    saved when the neurons were listed differently."""
    now, table = cfg["scoring"]["neurons"], Path(project) / "scoring" / "scores.csv"
    got, (scores, _, rois) = lists(project, now), saved(project)
    rows = {r["code"]: r for r in read_csv(table)} if table.is_file() else scores              # the results have the calls of the table
    calls = {c: said_of(s, got, given(rows.get(c, {}))) for c, s in sorted(scores.items())}
    drawn = {c: [n for n in now for r in rs if r.get("label") == n and (r.get(UNTOLD) or stands_at(r, got) - {n})] for c, rs in sorted(rois.items())}
    return ({c: said for c, said in calls.items() if said}, {c: xs for c, xs in drawn.items() if xs},
            {r["label"] for rs in rois.values() for r in rs if r.get("label") not in (None, "background") and left_behind(r, got) and not r.get(SILENT)})


def on_page(project, cfg, then, only=None):
    """The sentences for the home page. They come from log.md and what is saved, so none of it is a genotype. only: the images in the results,
    once there are any; a hidden repeat is none."""
    calls, drawn = ({c: xs for c, xs in got.items() if only is None or c in only} for got in noted(project, cfg)[:2])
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
    if calls:
        # a last neuron that another took the place of was taken out too, and its calls count for the other: so that is said only where every name is the same
        kinds = [([x for x in alike.items() if x[0].startswith("Calls given under") is same], what)
                 for same, what in ((False, "put a name right"), (True, "added or took out the last neuron"))]
        out.append(f"{images(calls)} {'were' if len(calls) != 1 else 'was'} scored when the neurons were listed differently"
                   + (", or may have been. " if any(" or " in said for said in alike) else ". ")
                   + " ".join(" ".join(f"{said}{codes(cs)}." for said, cs in part) + f" If you only {what}, they are right." for part, what in kinds if part)
                   + f" If not, score {'these images' if len(calls) != 1 else 'this image'} again{then}.")
    if drawn:
        out.append(f"{images(drawn)} may have been outlined when the neurons were listed differently{codes(drawn)}. If you only moved, added or took "
                   f"out a neuron, the outlines of {', '.join(dict.fromkeys(n for ns in drawn.values() for n in ns))} are right. If you put names "
                   f"right, outline the cells again{then}.")
    return out
