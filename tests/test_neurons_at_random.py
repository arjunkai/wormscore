"""Everything that can happen to neurons once scoring began, in random orders, against a record kept beside it of which call and which outline
was given for which cell. The faults with neurons came from orders nobody had thought of: a page left open, wormscore started again,
a list that an earlier version had changed. What such a version saved is right where it left it, a call at its place in the list and an
outline under its name, and goes with that neuron from there. Each of its images is named under any other list than its own, however that
came about: by the arrows, by names typed over each other or new ones, here or there; but for those scored under the last list there was.
RANDOM_SEEDS=0-200 runs more of them than the few here (27 found one)."""
import datetime as dt
import json
import os
import random
import re

import pytest

from wormscore import config as C
from wormscore import neurons, older_neurons
from wormscore.files import read_csv
from wormscore.server import Project
from wormscore.unblind import unblind
from test_neurons_renamed import older_change, saved_at
from test_tab_left_open import Page, app, criteria, started  # noqa: F401

SEEDS = range(*map(int, os.environ["RANDOM_SEEDS"].split("-"))) if "RANDOM_SEEDS" in os.environ else (0, 1, 27)
CALLS = ("normal", "dim", "missing")


class Kept:
    """The project, and beside it what is true: self.names are called so now, and are the cells self.cells."""

    def __init__(self, project, app, seed):  # noqa: F811
        self.project, self.app, self.rng = project, app, random.Random(seed)
        self.names, self.cells, self.out, self.free = ["A", "B", "C"], [0, 1, 2], {}, 3      # out: {name: cell} of the ones taken out
        self.left = set()                                       # those of them that an earlier version took out
        self.calls, self.drawn, self.unsaved, self.page, self.did = {}, {}, {}, None, []       # {code: {cell: call}}, {code: {cell: its outline}}
        self.given_for = {}                                     # {code: {cell: the name its call was given for}}, where it is another one
        self.put_back, self.nobodys = False, {}                 # {code: {name: (call, the name it was given for)}}, of a call that is at no neuron
        self.first, self.there = {}, []                         # {code: (the list an earlier version scored it with, its calls)}, the lists there were there
        self.fresh = iter(f"N{i}" for i in range(99))
        criteria(app, lambda m: m.update(neurons=list(self.names)), [0, 1, None])
        self.codes = [r["code"] for r in read_csv(project / "key" / "key.csv")]

    def answers(self, code):
        calls = [self.rng.choice(CALLS) for _ in self.names]
        self.calls.setdefault(code, {}).update(zip(self.cells, calls))
        out = {c: n for n, c in self.out.items()}
        self.given_for[code] = {c: n for c, n in self.given_for.get(code, {}).items() if c not in self.cells and out.get(c) != n}
        self.first.pop(code, None)
        return self.given(calls)

    def given(self, calls):
        return {"usable": "yes", "count_this_image": "yes", "cells_seen": "2", "confidence": "sure", "flag_answers": {}, "notes": "",
                **{f"n{i}_call": x for i, x in enumerate(calls, 1)}}

    def circle(self, name):
        """An outline that is known again by its place, which no other one has."""
        self.x = getattr(self, "x", 40) + .5
        return {"type": "ellipse", "label": name, "cx": self.x, "cy": 60, "rx": 6, "ry": 6, "source": "drawn"}

    def outlines(self, code, cells):
        """What a page sends: the image's outlines, with new ones for these cells."""
        new = {n: self.circle(n) for n, c in zip(self.names, self.cells) if c in cells}
        there = older_neurons.plain(Project(self.project).load("rois.json", {}).get(code) or [])
        return [r for r in there if r["label"] not in new] + [*new.values()], {c: new[n]["cx"] for n, c in zip(self.names, self.cells) if c in cells}

    # ---- this version, through the app and its pages
    def score(self):
        page = Page(self.app)
        for code in self.rng.sample(self.codes, 2):
            assert page.ask(f"worm/{code}/score", self.answers(code))["ok"]
            self.unsaved.pop(code, None)

    def outline(self):
        code = self.rng.choice(self.codes)
        rois, new = self.outlines(code, self.rng.sample(self.cells, self.rng.randint(1, len(self.cells))))
        assert Page(self.app).ask(f"worm/{code}/rois", {"rois": rois})["ok"]
        self.drawn.setdefault(code, {}).update(new)

    def leave_open(self):
        """A page with answers and an outline that nobody saved."""
        page, code, calls = Page(self.app), self.rng.choice(self.codes), [self.rng.choice(CALLS) for _ in self.names]
        self.other = False                                      # an earlier version was not used since
        rois, new = self.outlines(code, self.rng.sample(self.cells, 1))
        self.page = page, code, self.given(calls), rois, new, dict(zip(self.cells, calls)), page.ask(f"worm/{code}")["rois_v"]

    def look_again(self):
        """That page connects again, has other criteria, and keeps what was not saved."""
        if not self.page:
            return
        (page, code, answers, rois, new, calls, loaded), self.page = self.page, None
        now = Page(self.app)
        if page.cfg["edition"] == now.cfg["edition"]:
            return
        body = {"neurons_id": page.cfg["neurons_id"]}
        if self.other and page.cfg["neurons_id"] not in (now.cfg["neurons_id"], *now.cfg["neurons_known"]):
            assert page.ask(f"worm/{code}/draft", {"values": {}, **body}, now.cfg["edition"]) == "changed"
            return
        answers = {k: v for k, v in answers.items() if isinstance(v, str)}
        assert page.ask(f"worm/{code}/draft", {"values": answers, **body}, now.cfg["edition"])["ok"]
        self.unsaved[code] = {c: x for c, x in calls.items() if c in self.cells}
        if page.ask(f"worm/{code}/rois", {"rois": rois, "loaded": loaded, **body}, now.cfg["edition"])["ok"]:
            self.drawn.setdefault(code, {}).update(new)

    def start_again(self):
        self.app.stop_scoring()
        self.app = started(self.project)

    def change(self):
        rows = [(n, i) for i, n in enumerate(self.names)]
        for what in self.rng.choices(["move", "rename", "swap names", "out", "add", "back"], k=self.rng.choice([1, 1, 2])):
            i = self.rng.randrange(len(rows))
            if what == "move":
                rows.insert(self.rng.randrange(len(rows)), rows.pop(i))
            elif what == "rename":
                rows[i] = next(self.fresh), rows[i][1]
            elif what == "swap names":
                j = self.rng.randrange(len(rows))
                rows[i], rows[j] = (rows[j][0], rows[i][1]), (rows[i][0], rows[j][1])
            elif what == "out" and len(rows) > 1 and rows[i][1] is not None:
                rows.pop(i)
            elif what == "add" and len(rows) < 6:
                rows.append((next(self.fresh), None))
            elif what == "back" and set(self.out) - {n for n, _ in rows} and len(rows) < 6:
                rows.append((self.rng.choice(sorted(set(self.out) - {n for n, _ in rows})), None))
        if self.there and self.rng.random() < .3:                 # exactly a list there was in an earlier version, by the arrows or typed over
            names, typed, self.put_back = self.rng.choice(self.there), self.rng.random() < .5, True
            rows = [(n, i if i < len(self.names) else None) if typed else (n, self.names.index(n) if n in self.names else None) for i, n in enumerate(names)]
        self.did.append([n for n, _ in rows])
        gone = {n: c for i, (n, c) in enumerate(zip(self.names, self.cells)) if i not in [p for _, p in rows]}
        has = lambda *of: {n for n, c in {**self.out, **gone}.items() if any(c in x for xs in of for x in xs.values())}
        nobodys = {n for xs in self.nobodys.values() for n in xs}
        taken = {n for n, i in rows if i is not None and n != self.names[i]} & (has(self.calls, self.drawn) | nobodys)
        try:
            assert criteria(self.app, lambda m: m.update(neurons=[n for n, _ in rows]), [i for _, i in rows])["ok"]
        except ValueError as exc:
            # or two outlines of an image would get one name
            to = {self.names[i]: n for n, i in rows if i is not None}
            labels = [[to.get(r["label"], r["label"]) for r in rs] for rs in Project(self.project).load("rois.json", {}).values()]
            assert (taken or any(len({*xs}) < len(xs) for xs in labels)) and "is the name of a neuron that was taken out" in str(exc), f"{exc} {rows} {self.story()}"
            return
        # only a name under which an earlier version left nothing but outlines can be another neuron's, and they are its outlines then
        assert not taken & (has(self.calls) | nobodys) and taken <= self.left, (taken, self.did)
        for n in taken:
            for x in self.drawn.values():
                if self.out[n] in x:
                    x[self.cells[next(i for m, i in rows if m == n)]] = x.pop(self.out[n])
        before, self.cells, self.names = self.cells, [], [n for n, _ in rows]
        for n, i in rows:
            if i is None and n not in self.out:
                self.free += 1
            self.cells.append(before[i] if i is not None else self.out.pop(n) if n in self.out else self.free)
            for code, xs in self.nobodys.items() if i is None else ():        # it comes back with the neuron it was given for
                if n in xs:
                    self.calls.setdefault(code, {})[self.cells[-1]], given = xs.pop(n)
                    self.given_for.setdefault(code, {}).update({self.cells[-1]: given} if given != n else {})
        self.out.update(gone)
        called = dict(zip(self.cells, self.names))
        self.given_for = {code: {c: n for c, n in xs.items() if called.get(c) != n or code in self.first} for code, xs in self.given_for.items()}
        self.unsaved = {code: {c: x for c, x in calls.items() if c in self.cells} for code, calls in self.unsaved.items()}

    def age(self, days):
        """All that was done here was done so many days before."""
        ago = lambda m: f"{dt.date.fromisoformat(m[0]) - dt.timedelta(days=days)}"
        for f in [self.project / "log.md", *(self.project / "scoring").iterdir(), *(self.project / "scoring_drafts").glob("drafts.json")]:
            f.write_bytes(re.sub(r"\d{4}-\d\d-\d\d(?= \d\d:\d\d)", ago, f.read_bytes().decode("utf-8")).encode("utf-8"))

    # ---- a version up to 1.30.1: a score is stored whole, and a changed list changes nothing that was saved
    def older(self, monkeypatch, steps, days):
        """days: when, from now."""
        clock = dt.datetime.now() + dt.timedelta(days=days)
        self.app.stop_scoring()
        own = {code for code, s in Project(self.project).load("scores.json", {}).items() if neurons.WHOSE in s}
        self.by_place()
        lists, scored = [list(self.names)], {code: (list(self.names), [x for _, _, x in xs][:len(self.names)]) for code, xs in self.places.items() if code not in own}
        with monkeypatch.context() as m:
            m.setattr(older_neurons, "lists", lambda *a: [("", [])])            # no list in an outline
            m.setattr(neurons, "left_beside", lambda *a: {})
            for what in ["score", *self.rng.choices(["score", "score", "outline", "list", "list"], k=steps)]:
                clock += dt.timedelta(minutes=5)
                code = self.rng.choice(self.codes)
                if what == "score":
                    calls = [self.rng.choice(CALLS) for _ in self.names]
                    self.places[code], _ = [(n, n, x) for n, x in zip(self.names, calls)], self.unsaved.pop(code, None)
                    self.first.pop(code, None)
                    scored[code] = list(self.names), calls
                    Project(self.project).save_score(code, self.given(calls))
                    saved_at(self.project, code, f"{clock:%Y-%m-%d %H:%M:%S}")
                elif what == "outline":
                    rois, new = self.outlines(code, self.cells)
                    Project(self.project).save_rois(code, rois)
                    self.under[code] = {r["label"]: r["cx"] for r in rois}
                else:
                    self.older_list(f"{clock:%Y-%m-%d %H:%M}")
                    lists.append(list(self.names))
        if any(names != lists[0] for names in lists):
            self.first = {code: x for code, x in {**scored, **self.first}.items() if x[0] != self.names}
            self.there = [*self.there, *lists]
        self.by_cell()

    def by_place(self):
        """The record as such a version sees it: self.places {code: [(neuron, the name it was given for, call)]}, self.under {code: {name: its outline}}."""
        scores, named = Project(self.project).load("scores.json", {}), {**dict(zip(self.cells, self.names)), **{c: n for n, c in self.out.items()}}
        cell = {**self.out, **dict(zip(self.names, self.cells))}                   # the name of one that is out can be another one's meanwhile
        # an answer that stood at no neuron's place, and whose own neuron has another one, is only in the file
        lost = lambda s, i, n: (n, s.get(older_neurons.THEN, {}).get(n, n), s.get(f"n{i}_call", ""))
        self.places = {code: [(n, self.given_for.get(code, {}).get(cell[n], n), self.calls[code].get(cell[n], "")) if n in cell else lost(scores[code], i, n)
                              for i, n in enumerate(scores[code].get(neurons.WHOSE) or self.names, 1)] for code in self.calls}
        for code, (names, calls) in self.first.items():
            if names == self.names:                                 # it stands as it was first saved
                self.places[code] = [(n, n, x) for n, x in zip(names, calls)]
        self.under = {code: {named[c]: x for c, x in xs.items()} for code, xs in self.drawn.items()}
        self.unsaved = {code: [xs.get(c, "") for c in self.cells] for code, xs in self.unsaved.items()}

    def by_cell(self):
        """And from here on: whatever stands at a neuron's place, or under its name, is that neuron's."""
        self.calls, self.given_for, self.left, self.nobodys = {}, {}, set(), {}
        for code, xs in self.places.items():
            for i, (n, given, call) in enumerate(xs):
                c = self.cells[i] if i < len(self.cells) else self.out.get(n) if n not in self.names else None
                if c is not None and call:
                    self.calls.setdefault(code, {})[c] = call
                    if given != (self.names[i] if i < len(self.names) else n) or code in self.first:
                        self.given_for.setdefault(code, {})[c] = given
                elif call and i >= len(self.names) and n not in self.names and " of an earlier list" not in n:
                    self.nobodys.setdefault(code, {})[n] = call, given
        cell = {**self.out, **dict(zip(self.names, self.cells))}
        self.drawn = {code: {cell[n]: x for n, x in xs.items() if n in cell} for code, xs in self.under.items()}
        self.left = {*self.out}
        self.unsaved = {code: dict(zip(self.cells, xs)) for code, xs in self.unsaved.items()}

    def older_list(self, when):
        i, what = self.rng.randrange(len(self.names)), self.rng.choice(["move", "rename", "out", "add"])
        if what == "move" and i:
            for xs in (self.names, self.cells):
                xs[i - 1], xs[i] = xs[i], xs[i - 1]
        elif what == "rename":
            self.names[i] = next(self.fresh)
        elif what == "out" and len(self.names) > 1:
            self.out[self.names.pop(i)] = self.cells.pop(i)
        elif what == "add" and len(self.names) < 6:
            self.free += 1
            self.names.append(next(self.fresh))
            self.cells.append(self.free)
        self.did.append(["older", *self.names])
        self.other = True
        older_change(self.project, list(self.names), when)

    def story(self):
        return json.dumps({"did": self.did, "names": self.names, "cells": self.cells, "out": self.out, "first": self.first, "of nobody": self.nobodys, "calls": self.calls})

    # ---- held against the record
    def right(self):
        cfg, p = C.load(self.project), Project(self.project)
        assert cfg["scoring"]["neurons"] == self.names
        scores, rois = p.load("scores.json", {}), p.load("rois.json", {})
        as_saved = {code: calls for code, (names, calls) in self.first.items() if names == self.names}
        there = read_csv(self.project / "scoring" / "scores.csv")[0]              # a neuron that an earlier version added has a column only from its next save on
        given = {code: [(n, n) for n in self.names] if code in as_saved else
                 [(n, self.given_for.get(code, {}).get(c, n)) for i, (n, c) in enumerate(zip(self.names, self.cells), 1) if calls.get(c) and f"n{i}_call" in there]
                 for code, calls in self.calls.items()}
        said = lambda code, xs: f"Calls given for {', '.join(b for _, b in xs)} now count for {', '.join(a for a, _ in xs)}" if any(a != b for a, b in xs) \
            else f"Calls given under the list {', '.join(self.first[code][0])} now count under the list {', '.join(self.names)}"
        named = {code: said(code, xs) for code, xs in sorted(given.items()) if any(a != b for a, b in xs) or xs and code in self.first and code not in as_saved}
        assert older_neurons.noted(self.project, cfg)[0] == named, self.story()
        for code, calls in as_saved.items():
            assert [scores[code].get(f"n{i}_call", "") for i in range(1, len(self.names) + 1)] == calls, (code, self.did)
        for code, calls in self.calls.items():
            if code in as_saved:
                continue
            assert [scores[code].get(f"n{i}_call", "") for i in range(1, len(self.names) + 1)] == [calls.get(c, "") for c in self.cells], f"{code} {self.story()}"
        for code, drawn in self.drawn.items() if not self.put_back else ():      # an outline has its first name again then: test_older_neurons.py
            at = {r["label"]: r["cx"] for r in rois[code]}
            assert [at.get(n) for n in self.names] == [drawn.get(c) for c in self.cells], (code, self.did)
        drafts = p.read_drafts()
        for code, calls in self.unsaved.items():
            got = (drafts.get(code) or {}).get("values") or {}
            assert not got or [got.get(f"n{i}_call", "") for i in range(1, len(self.names) + 1)] == [calls.get(c, "") for c in self.cells], (code, self.did)

    def results(self):
        """per_neuron.csv, after an Unblind: each neuron's call, and the brightness that was measured in its outline."""
        table = {(r["code"], r["region"]): r["mean_best_minus_bg"] for r in read_csv(self.project / "scoring" / "roi_measurements.csv")} if self.drawn else {}
        for r in read_csv(unblind(self.project, finished=True, anyway=True, log=lambda *a: None) / "per_neuron.csv"):
            i = self.names.index(r["neuron"])
            first, there = self.first.get(r["code"], ([], [])), f"n{i + 1}_call" in read_csv(self.project / "scoring" / "scores.csv")[0]
            call = first[1][i] if first[0] == self.names else self.calls[r["code"]].get(self.cells[i], "") if there else ""        # see right()
            assert r["call"] == call, f"{r['code']} {r['neuron']} {self.story()}"
            assert r["roi_mean_best_minus_bg"] == table.get((r["code"], r["neuron"]), ""), (r["code"], r["neuron"], self.did)


@pytest.mark.parametrize("begun", ["with this version", "with an earlier one"])
@pytest.mark.parametrize("seed", SEEDS)
def test_every_call_and_outline_stays_with_its_neuron(app, fresh_project, monkeypatch, seed, begun):  # noqa: F811
    kept = Kept(fresh_project, app, seed)
    if begun == "with an earlier one":
        kept.older(monkeypatch, 9, -2)
        kept.right()                                            # only read
        kept.results()
    else:
        kept.score()
    does = [kept.score] * 3 + [kept.outline] * 2 + [kept.change] * 4 + [kept.leave_open, kept.look_again, kept.look_again, kept.start_again]
    try:
        for i, do in enumerate(kept.rng.choices(does, k=16)):
            if i == 10 and begun == "with an earlier one":              # back to it for a while, over what this version saved
                kept.age(2)
                kept.older(monkeypatch, 4, -1)
                kept.right()
            do()
            kept.right()
        kept.results()
    finally:
        kept.app.stop_scoring()
