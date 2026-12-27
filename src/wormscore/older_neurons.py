"""What is said of calls and outlines from before a version up to 1.30.1 changed the list of neurons.

Such a version left a call at its place in the list and an outline under its name. There they stay: log.md cannot tell a name that was put
right from a neuron that was moved. So nothing is worked out here. The images are named until they are scored, or outlined, again.
"""
import datetime as dt
import json
from pathlib import Path

from .files import codes_said, local_time, plural, read_csv, text_of
from .neurons import KEPT_LOG, WHOSE, given, saved
from .scoreform import AFTER_LOG, FORM_LOG, NOTHING_SAVED_TITLES, UNTOLD

THEN = "called_for"            # in a saved score: {neuron: the name its call was given for}, once this version changed the list as well
AT = "saved"                   # in an outline: when it was saved here, only in a project whose list an earlier version changed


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


def _since(got, at):
    """The place in lists() of the list there was at this time; in the very minute of a change, of the one before it."""
    return max(i for i, (when, _) in enumerate(got) if not i or "" < when < local_time(at)[:16])


def given_for(s, got):
    """[(the neuron, the name its answers were given for)] of a saved score, by their places n1_, n2_, ... got: lists(). "A or B" where log.md
    does not tell which: the list was changed in that very minute, or by hand."""
    now, k, beyond, notes = got[-1][1], _since(got, s.get("saved")), s.get(WHOSE) or (), s.get(THEN) or {}
    could = [[*names, *beyond[len(names):]] for i, (when, names) in enumerate(got) if i == k or i > k and when <= local_time(s.get("saved"))[:16]]
    out = []
    for i in range(max([len(now), *given(s)])):
        there, unknown = [names[i] for names in could if i < len(names)], f"neuron {i + 1} of an earlier list"
        taken = {n.lower() for n in [*now, *(n for n, _ in out)]}
        out.append((now[i] if i < len(now) else there[0] if there and there[0].lower() not in taken else unknown,
                    " or ".join(dict.fromkeys(notes.get(n, n) for n in there)) or unknown))
    return out


def as_score(draft):
    """Answers that were not saved, as given_for takes them."""
    return {**(draft.get("values") or {}), "saved": draft.get("at"), THEN: draft.get(THEN)}


def said_of(xs):
    """'Calls given for A, B now count for B, A' of the neurons that have a call, "" when each stands under the name it was given for."""
    then, now = (", ".join(x) for x in [*zip(*((b, a) for a, b in xs))] or ((), ()))
    return f"Calls given for {then} now count for {now}" if then.lower() != now.lower() else ""


def draft_said(project, now, draft):
    xs = given_for(as_score(draft), lists(project, now))[:len(now)]
    return said_of([x for i, x in enumerate(xs, 1) if i in given(draft.get("values") or {})])


def stands_at(r, got):
    """The neurons that stand now where the name of this outline stood in each list since it was saved, None for a place that is gone."""
    now = got[-1][1]
    return {now[i] if (i := names.index(r["label"])) < len(now) else None for _, names in got[_since(got, r.get(AT)):] if r["label"] in names}


def left_behind(r, got):
    """Whether an earlier version gave the neuron of this outline another name, or put another neuron in its place."""
    return r["label"] not in got[-1][1] and bool(r.get(UNTOLD) or any(stands_at(r, got)))


def plain(rois):
    """Outlines as they were drawn, without what is noted in them here."""
    return [{k: v for k, v in r.items() if k not in (UNTOLD, AT)} for r in rois]


def outlined(project, now, before, rois):
    """Outlines as they are saved: with the time when an earlier version changed the list, else nothing tells them from the ones before. One that
    was there and is left as it was while another is drawn stays as it was kept; saved with nothing changed, all of them are looked at again."""
    at = {AT: f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}"} if len(lists(project, now)) > 1 else {}
    return [next((b for b, p in zip(before, plain(before)) if p == r), {**r, **at}) if plain(before) != rois else {**r, **at} for r in rois]


def noted(project, cfg):
    """({code: what is said of its calls}, {code: [names of its outlines that may be another neuron's]}, {names of outlines left_behind}): what was
    saved when the neurons were listed differently."""
    now, table = cfg["scoring"]["neurons"], Path(project) / "scoring" / "scores.csv"
    got, (scores, _, rois) = lists(project, now), saved(project)
    rows = {r["code"]: r for r in read_csv(table)} if table.is_file() else scores              # the results have the calls of the table
    calls = {c: said_of([x for i, x in enumerate(given_for(s, got)[:len(now)], 1) if i in given(rows.get(c, {}))]) for c, s in sorted(scores.items())}
    drawn = {c: [n for n in now for r in rs if r.get("label") == n and (r.get(UNTOLD) or stands_at(r, got) != {n})] for c, rs in sorted(rois.items())}
    return ({c: said for c, said in calls.items() if said}, {c: xs for c, xs in drawn.items() if xs},
            {r["label"] for rs in rois.values() for r in rs if r.get("label") not in (None, "background") and left_behind(r, got)})


def on_page(project, cfg, then, only=None):
    """The sentences for the home page. They come from log.md and what is saved, so none of it is a genotype. only: the images in the results,
    once there are any; a hidden repeat is none."""
    calls, drawn = ({c: xs for c, xs in got.items() if only is None or c in only} for got in noted(project, cfg)[:2])
    return sentences(calls, drawn, lambda cs: plural(len(cs), "image"), lambda cs: ": " + codes_said(cs), then)


def sentences(calls, drawn, images, codes=lambda cs: "", then=""):
    """The same words in summary.txt, on the pages and in the Methods draft. images, codes: how many they are, and which, in words."""
    out, alike = [], {}
    for c, said in calls.items():
        alike.setdefault(said, []).append(c)
    if calls:
        out.append(f"{images(calls)} {'were' if len(calls) != 1 else 'was'} scored when the neurons were listed differently"
                   + (", or may have been. " if any(" or " in said for said in alike) else ". ")
                   + " ".join(f"{said}{codes(cs)}." for said, cs in alike.items())
                   + f" If you only put a name right, they are right. If not, score {'these images' if len(calls) != 1 else 'this image'} again{then}.")
    if drawn:
        out.append(f"{images(drawn)} may have been outlined when the neurons were listed differently{codes(drawn)}. If you only moved, added or took "
                   f"out a neuron, the outlines of {', '.join(dict.fromkeys(n for ns in drawn.values() for n in ns))} are right. If you put names "
                   f"right, outline the cells again{then}.")
    return out
