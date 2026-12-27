"""What versions up to 1.30.1 saved for neurons whose list changed after scoring began: calls stayed at their places, outlines at their names.

It is put in order once (settle): before this version saves a score, a draft or outlines, or changes the list, and log.md says it
(neurons.KEPT_LOG). From then on every call and outline stands with its neuron, as neurons.py keeps it. Until then Unblind and the
pages read it through the same function (settled). Nowhere else is a time in log.md used to tell whose a call is.
"""
import json
from pathlib import Path

from . import config as C
from .files import DRAFTS, all_or_none, append_log, local_time, plural, refuse_if_open, text_of, write_texts
from .neurons import KEPT_LOG, WHOSE, called_now, given, labels_of, placed, saved, still_asked, texts, whose
from .scoreform import AFTER_LOG, FORM_LOG, NOTHING_SAVED_TITLES, UNTOLD, record_text

SETTLED_TITLE = "calls and outlines an earlier version saved go with their neurons"


def _lists(project, now):
    """([(minute, neurons)], first, mixed): the lists log.md has since all that is saved stood right (KEPT_LOG), oldest first, to the one there is
    now. first: the one from which on something can have been saved; only answers that never were can be from before. mixed: whether
    this version saved something before an earlier one did."""
    out, first, mixed, when, title, f = [], 0, False, "", "", Path(project) / "log.md"
    for line in text_of(f).splitlines() if f.is_file() else []:
        if line.startswith("## "):
            when, title = line[3:19], line[20:].strip()
        elif line.startswith("- " + KEPT_LOG):
            out, first, mixed = out[-1:], 0, True
        elif line.startswith(("- " + FORM_LOG, "- " + AFTER_LOG)):
            try:
                names = json.loads(line.split(": ", 1)[1])["neurons"]
            except (ValueError, KeyError, TypeError):
                continue
            if not out or out[-1][1] != names:
                out.append((when, names))
            first = len(out) - 1 if title in NOTHING_SAVED_TITLES else first
    # a list changed by hand in config.json: nobody knows when, so what is saved is taken to be from before
    return (out if out and out[-1][1] == now else out + [("9999", now)]), first, mixed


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
    p = Path(project)
    if cfg is None and not (p / "config.json").is_file():
        return {}
    cfg = cfg or C.load(p)
    names = ("log.md", "scoring/scores.json", "scoring/scores.csv", "scoring/rois.json", f"{DRAFTS}/drafts.json")
    stamp = [cfg["scoring"], *((s.st_size, s.st_mtime_ns) if (s := (p / n).stat() if (p / n).is_file() else None) else None for n in names)]
    if _known.get(str(p), (None,))[0] != stamp:
        _known[str(p)] = stamp, _settled(p, cfg)
    return _known[str(p)][1]


def _settled(p, cfg):
    now = cfg["scoring"]["neurons"]
    lists, first, mixed = _lists(p, now)
    if len(lists) == 1 or cfg.get("scorer_package"):
        return {}
    scores, drafts, rois = saved(p)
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

    def under(at, start):
        """Which list a score or a draft of this time was given under."""
        return max((i for i, (when, _) in enumerate(lists) if i >= start and when <= local_time(at)), default=start)

    after = {}
    for c, s in scores.items():
        k, places = under(s.get("saved"), first), max(given(s), default=0)
        if s.get(WHOSE):                     # written by this version, before an earlier one changed the list
            k = 0
        # An earlier version's page asked every neuron: with another number of answers it had another list, one changed by hand or within that
        # minute. Only a score that this version put in order can have too few: none for a neuron that was added later.
        elif places > len(lists[k][1]) or 0 < places < len(lists[k][1]) and not mixed:
            k = next((i for i in [*range(k, len(lists)), *range(k - 1, first - 1, -1)] if len(lists[i][1]) == places), k)
        then = [since(n, k) for n in whose(s, lists[k][1])]
        said = [x for i, (_, untold) in enumerate(then, 1) if i in given(s) for x in untold]
        if places and k > first and lists[k][0] == local_time(s.get("saved"))[:16]:
            said.append(f"scored in the minute in which the neurons changed ({lists[k][0]})")
        after[c] = placed(s, [n for n, _ in then], now) | ({UNTOLD: "; ".join(dict.fromkeys(said))} if said else {})
    for c, d in drafts.items():
        values, k = d.get("values") or {}, under(d.get("at"), 0)
        drafts[c] = {**d, "values": still_asked(values, [since(n, k)[0] for n in whose(values, lists[k][1])], now)}
    labels, untold = {}, {}
    for c, got in rois.items():              # outlines have no time: one is taken to be from the last list that had its name
        to = {x: [k for k in range(first, len(lists)) if x in lists[k][1]] or [0] for x in labels_of({c: got})}
        to = {x: (since(x, ks[-1])[0], since(x, ks[0])[1]) for x, ks in to.items()}
        # drawn again under the new name: the first one keeps the old name, and is in no result
        labels[c] = {x: n for x, (n, _) in to.items() if n != x and to.get(n, (None,))[0] != n}
        untold[c] = {x: "; ".join(dict.fromkeys(said)) for x, (n, said) in to.items() if said and (n == x or x in labels[c])}
    return texts(p, cfg, after, drafts, {c: v for c, v in labels.items() if v}, {c: v for c, v in untold.items() if v})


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
    _known.pop(str(project), None)
