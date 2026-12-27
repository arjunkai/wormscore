"""Everything that can happen to neurons once scoring began, in random orders, against a record kept beside it of which call and which outline
was given for which cell. The faults with neurons came from orders nobody had thought of: a page left open, wormscore started again,
a list that an earlier version had changed. RANDOM_SEEDS=0-200 runs more of them than the few here (27 found one)."""
import datetime as dt
import json
import os
import random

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
        self.calls, self.drawn, self.unsaved, self.page, self.did = {}, {}, {}, None, []       # {code: {cell: call}}, {code: {cell: its outline}}
        self.fresh = iter(f"N{i}" for i in range(99))
        criteria(app, lambda m: m.update(neurons=list(self.names)), [0, 1, None])
        self.codes = [r["code"] for r in read_csv(project / "key" / "key.csv")]

    def answers(self, code):
        calls = [self.rng.choice(CALLS) for _ in self.names]
        self.calls.setdefault(code, {}).update(zip(self.cells, calls))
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
        there = json.loads(older_neurons.read(self.project, "scoring", "rois.json") or "{}").get(code) or []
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
        self.did.append([n for n, _ in rows])
        gone = {n: c for i, (n, c) in enumerate(zip(self.names, self.cells)) if i not in [p for _, p in rows]}
        kept = {n for n, c in {**self.out, **gone}.items() if any(c in x for x in (*self.calls.values(), *self.drawn.values()))}
        save = lambda: criteria(self.app, lambda m: m.update(neurons=[n for n, _ in rows]), [i for _, i in rows])
        if any(i is not None and n != self.names[i] and n in kept for n, i in rows):
            with pytest.raises(ValueError, match="is the name of a neuron that was taken out"):
                save()
            return
        assert save()["ok"]
        before, self.cells, self.names = self.cells, [], [n for n, _ in rows]
        for n, i in rows:
            if i is None and n not in self.out:
                self.free += 1
            self.cells.append(before[i] if i is not None else self.out.pop(n) if n in self.out else self.free)
        self.out.update(gone)
        self.unsaved = {code: {c: x for c, x in calls.items() if c in self.cells} for code, calls in self.unsaved.items()}

    # ---- a version up to 1.30.1: a score is stored whole, and a changed list changes nothing that was saved
    def older(self, monkeypatch, steps, days):
        """days: when, from now."""
        clock = dt.datetime.now() + dt.timedelta(days=days)
        self.app.stop_scoring()
        with monkeypatch.context() as m:
            m.setattr(older_neurons, "settled", lambda *a: {})
            m.setattr(older_neurons, "settle", lambda *a: None)
            m.setattr(neurons, "left_beside", lambda *a: {})
            for what in ["score", *self.rng.choices(["score", "score", "outline", "list", "list"], k=steps)]:
                clock += dt.timedelta(minutes=5)
                code = self.rng.choice(self.codes)
                if what == "score":
                    self.calls.pop(code, None)
                    self.unsaved.pop(code, None)
                    Project(self.project).save_score(code, self.answers(code))
                    saved_at(self.project, code, f"{clock:%Y-%m-%d %H:%M:%S}")
                elif what == "outline":
                    rois, new = self.outlines(code, self.cells)
                    Project(self.project).save_rois(code, rois)
                    self.drawn.setdefault(code, {}).update(new)
                else:
                    self.older_list(f"{clock:%Y-%m-%d %H:%M}")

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

    # ---- held against the record
    def right(self):
        cfg = C.load(self.project)
        assert cfg["scoring"]["neurons"] == self.names
        scores, rois = older_neurons.scores(self.project), json.loads(older_neurons.read(self.project, "scoring", "rois.json") or "{}")
        for code, calls in self.calls.items():
            assert [scores[code].get(f"n{i}_call", "") for i in range(1, len(self.names) + 1)] == [calls.get(c, "") for c in self.cells], (code, self.did)
        for code, drawn in self.drawn.items():
            at = {r["label"]: r["cx"] for r in rois[code]}
            assert [at.get(n) for n in self.names] == [drawn.get(c) for c in self.cells], (code, self.did)
        drafts = json.loads(older_neurons.read(self.project, "scoring_drafts", "drafts.json") or "{}")
        for code, calls in self.unsaved.items():
            got = (drafts.get(code) or {}).get("values") or {}
            assert not got or [got.get(f"n{i}_call", "") for i in range(1, len(self.names) + 1)] == [calls.get(c, "") for c in self.cells], (code, self.did)

    def results(self):
        """per_neuron.csv, after an Unblind: each neuron's call, and the brightness that was measured in its outline."""
        table = {(r["code"], r["region"]): r["mean_best_minus_bg"] for r in read_csv(self.project / "scoring" / "roi_measurements.csv")} \
            if older_neurons.settled(self.project) == {} and self.drawn else None
        for r in read_csv(unblind(self.project, finished=True, anyway=True, log=lambda *a: None) / "per_neuron.csv"):
            cell = self.cells[self.names.index(r["neuron"])]
            assert r["call"] == self.calls[r["code"]].get(cell, ""), (r["code"], r["neuron"], self.did)
            if table is not None:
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
                kept.older(monkeypatch, 4, 1)
                kept.right()
            do()
            kept.right()
        kept.results()
    finally:
        kept.app.stop_scoring()
