"""Review of 1.26.31, part 3: blinding, Build, hidden repeats, the second scorer, inclusion and the manifest.

The images are small OME-TIFF and Leica files written here, so every number a test expects can be worked out
by hand from the pixels it wrote. Where a build draws a random seed, the seed is fixed through secrets.randbits,
so the test gives the same result on every run."""
import hashlib
import http.client
import json
import random
import re
import shutil
import struct
import threading
from pathlib import Path

import numpy as np
import pytest
import tifffile

from wormscore import config as C
from wormscore import measure as M
from wormscore import pipeline, scorers
from wormscore.inclusion import include_reason
from wormscore.pipeline import inventory, pick_repeats, prepare, read_csv, spaced_order
from wormscore.server import make_server
from test_readers import HARDWARE, _series_xml, _utf16
from test_unreadable_files import image

quiet = lambda *a: None
STATIC = Path(pipeline.__file__).parent / "static"


# ------------------------------------------------------------------ helpers

def write_stack(path, gfp, model=None):
    """A two-channel OME-TIFF (GFP, brightfield), 16-bit, 0.2 um pixels, 1 um planes. model: the microscope
    named in <Microscope Model>, which the reader takes as the microscope."""
    gfp = np.asarray(gfp, dtype=np.uint16)
    nz, ny, nx = gfp.shape
    bf = np.random.default_rng(1).integers(1500, 2500, gfp.shape, dtype=np.uint16)
    data = np.stack([gfp, bf])
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(path, data, ome=True, photometric="minisblack",
                     metadata={"axes": "CZYX", "PhysicalSizeX": 0.2, "PhysicalSizeY": 0.2, "PhysicalSizeZ": 1.0,
                               "SignificantBits": 16, "Channel": {"Name": ["GFP", "Brightfield"]}})
    if model:
        with tifffile.TiffFile(path) as f:
            xml = f.ome_metadata
        xml = xml.replace("<Image ", f'<Instrument ID="Instrument:0"><Microscope ID="Microscope:0" Model="{model}"/>'
                                     "</Instrument><Image ", 1)
        tifffile.imwrite(path, data.reshape(-1, ny, nx), description=xml, metadata=None, photometric="minisblack")
    return path


def noise(seed, shape=(12, 32, 32)):
    return np.random.default_rng(seed).integers(100, 400, shape)


def new_project(root, files, genotypes, folder="data", **settings):
    """files: {path inside the source folder: GFP stack, or (GFP stack, microscope)}; genotypes: [(match, name)].
    Writes config.json and scans the files."""
    data = root / folder
    data.mkdir(parents=True)
    for rel, what in files.items():
        gfp, model = what if isinstance(what, tuple) else (what, None)
        write_stack(data / rel, gfp, model)
    cfg = {"project_name": "Review test", "inclusion": {"min_z_extent_um": 9.0},
           "sources": [{"name": "s", "path": str(data), "original_path": str(data),
                        "genotypes": [{"match": m, "genotype": g} for m, g in genotypes]}],
           "scoring": {"neurons": ["Neuron 1", "Neuron 2"]}, **settings}
    (root / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    inventory(root, log=quiet)
    return root


def add_files(project, files):
    data = Path(json.loads((project / "config.json").read_text())["sources"][0]["path"])
    for rel, gfp in files.items():
        write_stack(data / rel, gfp)
    inventory(project, log=quiet)


def key_of(project):
    return read_csv(project / "key" / "key.csv")


def codes_by_file(project):
    return {r["file"]: r["code"] for r in key_of(project) if not r.get("repeat_of")}


def num(code):
    return int(code[1:])


@pytest.fixture
def seeds(monkeypatch):
    """secrets.randbits returns these values in turn, so the seed of each build is known."""
    def use(*values):
        it = iter(values)
        monkeypatch.setattr(pipeline.secrets, "randbits", lambda k: next(it))
    return use


def get(port, path):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    conn.request("GET", path)
    res = conn.getresponse()
    data = res.read()
    conn.close()
    return res.status, data


def served(project):
    srv = make_server(project, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def stop(srv):
    srv.shutdown()
    srv.server_close()


# ------------------------------------------------------------------ 1. code order

def genotype_sorted(root):
    """Four alpha files, then four beta files: in file order every alpha image comes first."""
    files = {f"a_{i:02d}.ome.tif": noise(i) for i in range(4)} | {f"b_{i:02d}.ome.tif": noise(10 + i) for i in range(4)}
    return new_project(root, files, [("a_*", "alpha"), ("b_*", "beta")])


def test_codes_are_shuffled_and_the_seed_in_the_key_gives_the_same_order(tmp_path, seeds):
    p = genotype_sorted(tmp_path / "p")
    q = tmp_path / "q"
    shutil.copytree(p, q)              # the same scan; config.json points both at p's files
    seeds(1111, 1111, 2222)
    prepare(p, log=quiet)
    first = codes_by_file(p)
    assert (p / "key" / "seed.txt").read_text().strip() == "1111"
    prepare(q, log=quiet)
    assert codes_by_file(q) == first                   # the same seed: the same codes for the same files
    prepare(p, reassign=True, log=quiet)
    second = codes_by_file(p)
    assert (p / "key" / "seed.txt").read_text().strip() == "2222"
    assert second != first                             # another seed: another order
    in_file_order = [f"W{n:04d}" for n in range(1, 9)]
    for codes in (first, second):
        assert sorted(codes.values()) == in_file_order
        assert [codes[f] for f in sorted(codes)] != in_file_order       # not in file order
        assert sorted(c for f, c in codes.items() if f.startswith("a_")) != in_file_order[:4]   # alpha not W0001-W0004


def test_added_images_are_shuffled_with_a_new_seed(tmp_path, seeds):
    p = new_project(tmp_path / "p", {"alpha_00.ome.tif": noise(0), "beta_00.ome.tif": noise(1)},
                    [("*alpha*", "alpha"), ("*beta*", "beta")])
    seeds(1111, 3333, 3333, 4444)
    prepare(p, log=quiet)
    add_files(p, {f"later_alpha_{i}.ome.tif": noise(20 + i) for i in range(3)}
              | {f"later_beta_{i}.ome.tif": noise(30 + i) for i in range(3)})
    q, r = tmp_path / "q", tmp_path / "r"
    shutil.copytree(p, q)
    shutil.copytree(p, r)
    for project in (p, q, r):
        prepare(project, add=True, log=quiet)
    new = {f: c for f, c in codes_by_file(p).items() if f.startswith("later_")}
    in_file_order = [f"W{n:04d}" for n in range(3, 9)]         # after the two codes there were
    assert sorted(new.values()) == in_file_order
    assert [new[f] for f in sorted(new)] != in_file_order      # shuffled among themselves
    assert codes_by_file(q) == codes_by_file(p)               # the same new seed: the same codes
    assert codes_by_file(r) != codes_by_file(p)               # another seed: another order
    (added,) = (p / "key").glob("seed_added_*.txt")
    assert added.read_text().strip() == "3333"
    assert (p / "key" / "seed.txt").read_text().strip() == "1111"      # the first build's seed is kept


# ------------------------------------------------------------------ 2. what reaches the scorer

GENOTYPES = ("zorblax", "quindle")
FOLDER, SUB, STEM = "plorvex_source", "vintrel_day1", "qfilestem"
META_KEYS = {"code", "n_z", "width", "height", "pixel_um", "z_step_um", "display_um_per_px", "frame_px",
             "has_brightfield", "full_range", "enhanced_range", "saturation_value", "flags", "candidates",
             "same_field_as", "counted_by_default", "faint_range", "outline_rule", "spot_rule"}
CANDIDATE_KEYS = {"rank", "y", "x", "r", "best_z_at_stack_edge", "saturated"}


@pytest.fixture(scope="module")
def leaky(tmp_path_factory):
    """A built project whose genotype, folder and file names are words found nowhere else; the analysis
    settings name the genotypes too, so a page that was sent the settings would show them."""
    root = tmp_path_factory.mktemp("leak")
    files = {f"{SUB}/{g}_{STEM}_{i}.ome.tif": noise(10 * k + i) for k, g in enumerate(GENOTYPES) for i in range(3)}
    new_project(root, files, [(f"*{g}*", g) for g in GENOTYPES], folder=FOLDER,
                unblinding={"reference_genotype": "quindle", "comparisons": [["zorblax", "quindle"]],
                            "min_scored_worms": 2})
    prepare(root, log=quiet)
    return root


def secrets_of(project):
    words = [*GENOTYPES, FOLDER, SUB, STEM]
    words += [r["sha256"] for r in read_csv(project / "outputs" / "manifest.csv")]
    return words


def page_responses(project):
    """Everything the scoring page can ask the scoring server for, by route."""
    srv, port = served(project)
    out = {}
    try:
        for path in ("/", "/api/config", "/api/worms"):
            out[path] = get(port, path)
        for w in json.loads(out["/api/worms"][1])["worms"]:
            for tail in ("", "/rois-version", "/score-version"):
                path = f"/api/worm/{w['code']}{tail}"
                out[path] = get(port, path)
        for f in sorted(STATIC.iterdir()):
            if f.suffix in (".js", ".css", ".html") and f.name not in ("home.html", "home.js", "home.css"):
                out[f"/static/{f.name}"] = get(port, f"/static/{f.name}")
    finally:
        stop(srv)
    return out


def test_no_route_of_the_scoring_page_names_a_genotype_file_or_folder(leaky):
    responses = page_responses(leaky)
    assert {p for p, (status, _) in responses.items() if status != 200} == {"/static/index.html"}   # served at /
    assert len(json.loads(responses["/api/worms"][1])["worms"]) == 6
    assert sum(p.startswith("/api/worm/") for p in responses) == 18                    # 6 codes x 3 routes
    for path, (status, data) in responses.items():
        text = data.decode("utf-8", errors="replace")
        for word in secrets_of(leaky):
            assert word not in text, (word, path)
        if path.startswith("/api/"):
            for word in ("genotype", "original_path", "local_path", "relative_path", ".ome.tif"):
                assert word not in text, (word, path)
    for f in STATIC.glob("*.*"):                                     # the page's code as installed
        if f.suffix in (".js", ".html"):
            text = f.read_text(encoding="utf-8")
            assert not any(g in text for g in GENOTYPES), f.name


def test_meta_json_holds_only_the_fields_the_page_needs(leaky):
    metas = [json.loads(p.read_text()) for p in sorted((leaky / "blind").glob("*/meta.json"))]
    assert len(metas) == 6
    for meta in metas:
        assert set(meta) == META_KEYS
        assert all(set(c) == CANDIDATE_KEYS for c in meta["candidates"])
        assert all(set(f) == {"id", "text"} for f in meta["flags"])
        text = json.dumps(meta)
        assert not any(w in text for w in secrets_of(leaky))


def test_the_scoring_page_is_served_the_same_without_the_key_folder(leaky, tmp_path):
    """The scoring app never reads key/: with it moved away every route answers exactly as before."""
    q = tmp_path / "q"
    shutil.copytree(leaky, q)
    with_key = page_responses(q)
    (q / "key").rename(q / "key_moved_away")
    without = page_responses(q)
    strip = lambda r: {p: (s, re.sub(rb'"project_id": "[^"]*"', b"", d)) for p, (s, d) in r.items()}
    assert strip(without) == strip(with_key)


def test_the_build_log_never_puts_a_genotype_next_to_a_code(leaky):
    log = (leaky / "log.md").read_text(encoding="utf-8")
    codes = {r["code"] for r in key_of(leaky)}
    assert len(codes) == 6
    for line in log.splitlines():
        if any(c in line for c in codes):
            assert not any(g in line for g in GENOTYPES), line
            assert STEM not in line, line
    assert "Codes assigned by random shuffle; seed stored in key/seed.txt" in log


# ------------------------------------------------------------------ 3. display ranges made at Build

def pattern(base, seed):
    """33 x 33 = 1089 pixels holding base + 0 ... base + 1088 once each, in plane 0; the other planes are
    darker, so the projection is plane 0. Its median is base + 544 (the 545th of 1089 values) and its
    99.9th percentile base + 1086.912 (rank 0.999 x 1088 = 1086.912, between base + 1086 and base + 1087)."""
    top = base + np.random.default_rng(seed).permutation(1089).reshape(33, 33)
    return np.stack([top] + [top - 3 * z for z in range(1, 12)])


def test_enhanced_range_is_the_median_over_images_one_range_per_microscope(tmp_path):
    bases = {"Scope A": (100, 150, 900), "Scope B": (2000, 2010, 5000)}
    files, k = {}, 0
    for scope, bs in bases.items():
        for b in bs:
            files[f"{'ab'[k % 2]}_{k:02d}.ome.tif"] = (pattern(b, k), scope)
            k += 1
    p = new_project(tmp_path / "p", files, [("a_*", "alpha"), ("b_*", "beta")])
    prepare(p, log=quiet)
    ranges = {r["system"]: r for r in read_csv(p / "outputs" / "display_ranges.csv")}
    # Scope A: lows 644, 694, 1444 -> median 694 (the mean would be 927); highs 1186.912, 1236.912, 1986.912
    # -> median 1236.912 -> 1237. Scope B: lows 2544, 2554, 5544 -> 2554; highs 3086.912, 3096.912, 6086.912 -> 3097.
    # (One range over all six images would be 1994 to 2536.912.)
    assert {s: (r["standard_low"], r["standard_high"], r["enhanced_low"], r["enhanced_high"])
            for s, r in ranges.items()} == {"Scope A": ("0", "65535", "694", "1237"),
                                            "Scope B": ("0", "65535", "2554", "3097")}
    # the same with numpy, from the pixels written
    for scope, bs in bases.items():
        mips = [pattern(b, 0).max(0) for b in bs]
        assert int(ranges[scope]["enhanced_low"]) == round(float(np.median([np.median(m) for m in mips])))
        assert int(ranges[scope]["enhanced_high"]) == round(float(np.median([np.percentile(m, 99.9) for m in mips])))
    want = {"Scope A": [694, 1237], "Scope B": [2554, 3097]}
    (line,) = [x for x in (p / "log.md").read_text(encoding="utf-8").splitlines() if x.startswith("- Display ranges: ")]
    assert json.loads(line[len("- Display ranges: "):]) \
        == {s: {"full": [0, 65535], "enhanced": w, "faint": [w[0], int(ranges[s]["faint_high"])]} for s, w in want.items()}
    for r in key_of(p):
        meta = json.loads((p / "blind" / r["code"] / "meta.json").read_text())
        assert meta["enhanced_range"] == want[r["system"]] and meta["full_range"] == [0, 65535]

    # Add new images from a third microscope: it gets its own range, from its own images only;
    # lows 844, 854, 2544 -> 854; highs 1386.912, 1396.912, 3086.912 -> 1397
    data = Path(json.loads((p / "config.json").read_text())["sources"][0]["path"])
    for k, b in enumerate((300, 310, 2000)):
        write_stack(data / f"a_later_{k}.ome.tif", pattern(b, 50 + k), "Scope C")
    inventory(p, log=quiet)
    prepare(p, add=True, log=quiet)
    after = {r["system"]: (r["enhanced_low"], r["enhanced_high"]) for r in read_csv(p / "outputs" / "display_ranges.csv")}
    assert after == {"Scope A": ("694", "1237"), "Scope B": ("2554", "3097"), "Scope C": ("854", "1397")}


def test_blind_planes_hold_the_recorded_values(tmp_path):
    stacks = {"a_0.ome.tif": pattern(100, 1), "b_0.ome.tif": noise(5, (12, 20, 28)) * 37}   # values up to 14763
    p = new_project(tmp_path / "p", stacks, [("a_*", "alpha"), ("b_*", "beta")])
    prepare(p, log=quiet)
    from PIL import Image
    for r in key_of(p):
        src = np.asarray(stacks[r["file"]], dtype=np.uint16)
        d = p / "blind" / r["code"]
        planes = sorted((d / "planes").glob("z*.png"))
        assert len(planes) == src.shape[0] == 12
        for z, f in enumerate(planes):
            assert np.array_equal(M.unpack16(np.array(Image.open(f))), src[z]), (r["file"], z)
        assert np.array_equal(M.unpack16(np.array(Image.open(d / "mip.png"))), src.max(0))


# ------------------------------------------------------------------ 4. hidden repeats

def test_repeats_are_at_least_15_percent_of_the_list_from_their_originals():
    images = [{"code": str(i)} for i in range(40)]
    repeats = [{"code": f"r{i}", "_orig": images[i]} for i in range(4)]
    # 44 codes in all; 15% of 44 = 6.6, so at least 7 codes apart
    for s in range(200):
        order, gap = spaced_order(images, repeats, random.Random(s))
        assert len(order) == 44 and gap == 7
        pos = {id(x): i for i, x in enumerate(order)}
        assert min(abs(pos[id(r)] - pos[id(r["_orig"])]) for r in repeats) >= 7, s


def candidates():
    """alpha: 12 images, of which a8/a9 are one field imaged twice and a10 is not counted by default;
    beta: 4 single images."""
    imgs = [{"genotype": "alpha", "local_path": f"a{i:02d}", "location_in_file": "", "field_group": i,
             "counted_by_default": True} for i in range(12)]
    imgs[9]["field_group"] = 8
    imgs[9]["counted_by_default"] = False
    imgs[10]["counted_by_default"] = False
    imgs += [{"genotype": "beta", "local_path": f"b{i}", "location_in_file": "", "field_group": 100 + i,
              "counted_by_default": True} for i in range(4)]
    return imgs


def test_repeats_are_drawn_from_counted_single_images_in_each_genotypes_share():
    imgs = candidates()
    seen = set()
    for s in range(300):
        picked = pick_repeats(imgs, 0.25, random.Random(s))
        by = [x["genotype"] for x in picked]
        assert (by.count("alpha"), by.count("beta")) == (3, 1)      # 25% of 12 = 3; 25% of 4 = 1
        names = {x["local_path"] for x in picked}
        assert not names & {"a08", "a09", "a10"}, s                 # a field imaged twice, or not counted
        seen |= names
    eligible = {f"a{i:02d}" for i in (0, 1, 2, 3, 4, 5, 6, 7, 11)} | {f"b{i}" for i in range(4)}
    assert seen == eligible                                         # chosen at random among them
    # 10%: alpha 1.2 -> 1; beta 0.4 -> 0, raised to the one each genotype gets at least
    by = [x["genotype"] for x in pick_repeats(imgs, 0.1, random.Random(0))]
    assert (by.count("alpha"), by.count("beta")) == (1, 1)


@pytest.fixture(scope="module")
def unequal(tmp_path_factory):
    """12 alpha and 4 beta images, built with hidden repeats of 25% of each genotype."""
    root = tmp_path_factory.mktemp("unequal")
    files = {f"alpha_{i:02d}.ome.tif": noise(i) for i in range(12)} | \
            {f"beta_{i:02d}.ome.tif": noise(50 + i) for i in range(4)}
    new_project(root, files, [("alpha*", "alpha"), ("beta*", "beta")], reliability={"repeat_fraction": 0.25})
    prepare(root, log=quiet)
    return root


def test_unequal_genotypes_get_their_share_of_repeats_spaced_apart(unequal):
    key = key_of(unequal)
    reps = [r for r in key if r["repeat_of"]]
    assert len(key) == 20                                           # 16 images + 3 + 1 repeats
    assert sorted(r["genotype"] for r in reps) == ["alpha", "alpha", "alpha", "beta"]
    by_code = {r["code"]: r for r in key}
    for r in reps:
        assert abs(num(r["code"]) - num(r["repeat_of"])) >= 3       # 15% of 20 codes = 3
        assert by_code[r["repeat_of"]]["counted_by_default"] == "True"
    log = (unequal / "log.md").read_text(encoding="utf-8")
    assert ("- Included images: 16 {'OME-TIFF (instrument not named)': 16} (16 counted by default, 0 repeats of the "
            "same field). Excluded: 0 (outputs/excluded.csv).") in log
    assert ("- Hidden repeats for scorer consistency: 4 images shown a second time under new codes (repeat_fraction "
            "0.25 of each genotype, at least one; each at least 3 codes from its original).") in log


def test_adding_images_adds_no_repeats(unequal, tmp_path):
    p = tmp_path / "p"
    shutil.copytree(unequal, p)
    before = {r["code"]: r["repeat_of"] for r in key_of(p) if r["repeat_of"]}
    add_files(p, {"alpha_new_0.ome.tif": noise(90), "alpha_new_1.ome.tif": noise(91), "beta_new_0.ome.tif": noise(92)})
    prepare(p, add=True, log=quiet)
    key = key_of(p)
    assert len(key) == 23                                           # 20 codes + the 3 added images, nothing more
    assert {r["code"]: r["repeat_of"] for r in key if r["repeat_of"]} == before
    assert sorted(r["code"] for r in key if r["added_on"]) == ["W0021", "W0022", "W0023"]
    assert len([d for d in (p / "blind").iterdir()]) == 23


def test_repeats_that_cannot_be_spaced_are_placed_closer_and_the_log_gives_the_distance(tmp_path):
    p = new_project(tmp_path / "p", {"alpha_0.ome.tif": noise(1)}, [("alpha*", "alpha")],
                    reliability={"repeat_fraction": 0.5})
    said = []
    prepare(p, log=said.append)
    key = key_of(p)
    assert [r["repeat_of"] for r in key] in (["", "W0001"], ["W0002", ""])       # two codes: one apart
    log = (p / "log.md").read_text(encoding="utf-8")
    assert "each at least 1 codes from its original" in log
    assert "hidden repeats are at least 1 codes from their originals" in log
    assert any(s.startswith("Warning: hidden repeats are at least 1 codes") for s in map(str, said))


# ------------------------------------------------------------------ 5. second scorer

def package_record(project, pkg=None):
    """The owner's record of a package (of the only package, or of the package folder given)."""
    pid = pkg and json.loads((pkg / "config.json").read_text())["scorer_package"]["id"]
    recs = [json.loads((project / "scorers" / sid / scorers.PACKAGE_FILE).read_text())
            for sid in scorers.scorer_ids(project)]
    (rec,) = [r for r in recs if pid is None or r["id"] == pid]
    return rec


def test_a_package_takes_each_genotypes_share_and_the_repeats_of_what_it_picked(unequal, tmp_path):
    p = tmp_path / "p"
    shutil.copytree(unequal, p)
    key = key_of(p)
    geno = {r["code"]: r["genotype"] for r in key}
    reps = {r["code"]: r["repeat_of"] for r in key if r["repeat_of"]}
    for fraction, share in ((0.25, (3, 1)), (0.1, (1, 1)), (1.0, (12, 4))):
        # 25%: 3 of 12, 1 of 4; 10%: 1.2 -> 1, 0.4 -> 0 raised to 1; 100%: every image
        pkg = scorers.export_package(p, "Sam K", tmp_path / f"pkg{fraction}", fraction=fraction, log=quiet)
        rec = package_record(p, pkg)
        picked = [geno[c] for c in rec["originals"]]
        assert (picked.count("alpha"), picked.count("beta")) == share
        assert not set(rec["originals"]) & set(reps)
        assert rec["repeats"] == {r: o for r, o in reps.items() if o in rec["originals"]}
        order = json.loads((pkg / "config.json").read_text())["scorer_package"]["order"]
        assert sorted(order) == sorted(rec["originals"] + list(rec["repeats"]))
        assert sorted(x.name for x in (pkg / "blind").iterdir()) == sorted(order)
        pos = {c: i for i, c in enumerate(order)}
        for r, o in rec["repeats"].items():
            assert abs(pos[r] - pos[o]) >= max(2, round(0.15 * len(order)))
    assert len(order) == 20 and len(rec["repeats"]) == 4             # all 16 images: all 4 repeats, 3 apart


def test_the_second_scorers_order_keeps_repeats_15_percent_apart():
    codes = [f"W{i:04d}" for i in range(1, 41)]
    repeats = {f"W{40 + i:04d}": codes[i] for i in range(1, 5)}
    # 44 codes; 15% of 44 = 6.6, so at least 7 apart
    for s in range(200):
        order = scorers.own_order(codes, repeats, random.Random(s))
        assert sorted(order) == sorted(codes + list(repeats))
        pos = {c: i for i, c in enumerate(order)}
        assert min(abs(pos[r] - pos[o]) for r, o in repeats.items()) >= 7, s


def made_package(project, tmp_path):
    pkg = scorers.export_package(project, "Sam K", tmp_path / "pkg", fraction=0.5, log=quiet)
    from test_scorers import score_package
    score_package(pkg)
    return pkg


def test_import_refuses_when_the_projects_own_images_changed(fresh_project, tmp_path):
    pkg = made_package(fresh_project, tmp_path)
    code = package_record(fresh_project)["order"][0]
    f = fresh_project / "blind" / code / "mip.png"
    f.write_bytes(f.read_bytes() + b"\0")
    with pytest.raises(SystemExit, match=f"The project's own images of {code} changed"):
        scorers.import_scores(fresh_project, pkg, log=quiet)
    assert not (fresh_project / "scorers" / scorers.scorer_ids(fresh_project)[0] / "scoring").exists()


def test_import_refuses_a_package_with_a_code_removed(fresh_project, tmp_path):
    pkg = made_package(fresh_project, tmp_path)
    code = package_record(fresh_project)["order"][-1]
    shutil.rmtree(pkg / "blind" / code)
    with pytest.raises(SystemExit, match="codes added or removed"):
        scorers.import_scores(fresh_project, pkg, log=quiet)
    assert not (fresh_project / "scorers" / scorers.scorer_ids(fresh_project)[0] / "scoring").exists()


# ------------------------------------------------------------------ 6. inclusion

def test_more_time_points_than_allowed_leaves_an_image_out():
    one = C.merge(C.DEFAULTS, {})                                   # max_time_points 1
    assert include_reason(image(n_t=1), one) == ""
    assert include_reason(image(n_t=2), one) == "time series (2 time points)"
    three = C.merge(C.DEFAULTS, {"inclusion": {"max_time_points": 3}})
    assert include_reason(image(n_t=3), three) == ""
    assert include_reason(image(n_t=4), three) == "time series (4 time points)"


def test_z_extent_is_planes_minus_one_times_the_step():
    cfg = C.merge(C.DEFAULTS, {"inclusion": {"min_z_extent_um": 9.0}})
    assert include_reason(image(n_z=10, z_step_um=1.0), cfg) == ""        # (10 - 1) x 1.0 = 9.0: exactly the minimum
    assert include_reason(image(n_z=9, z_step_um=1.0), cfg) == "z-stack covers 8.0 um (9 planes; minimum 9.0 um)"
    assert include_reason(image(n_z=19, z_step_um=0.5), cfg) == ""        # 18 x 0.5 = 9.0
    assert include_reason(image(n_z=18, z_step_um=0.5), cfg) == "z-stack covers 8.5 um (18 planes; minimum 9.0 um)"


def test_an_objective_at_the_minimum_magnification_is_kept():
    cfg = C.merge(C.DEFAULTS, {"inclusion": {"min_objective_magnification": 40}})
    assert include_reason(image(objective="HC PL APO 40x/1.30 OIL"), cfg) == ""
    assert include_reason(image(objective="40.0x/1.3 Oil"), cfg) == ""
    assert include_reason(image(objective="39x/1.2"), cfg) == "objective is 39x/1.2 (minimum 40x)"


def write_lif(path, series):
    """A Leica .lif with one series per (name, GFP stack, brightfield stack, (stage x um, stage y um))."""
    xmls, blocks = [], []
    for k, (name, gfp, bf, (x, y)) in enumerate(series):
        block = f"MemBlock_{k + 1}"
        blocks.append((block, np.stack([gfp, bf], axis=1).astype("<u2").tobytes()))
        hw = HARDWARE.replace('StagePosX="0.001" StagePosY="0.002"', f'StagePosX="{x * 1e-6}" StagePosY="{y * 1e-6}"')
        xmls.append(_series_xml(name, block, gfp.shape, 0.25, 0.8, hw))
    xml = (f'<LMSDataContainerHeader Version="2"><Element Name="{path.stem}"><Data/>'
           f'<Memory Size="0" MemoryBlockID="MemBlock_0"/><Children>{"".join(xmls)}</Children>'
           f"</Element></LMSDataContainerHeader>")
    with open(path, "wb") as fh:
        fh.write(struct.pack("<IIBI", 0x70, 2 * len(xml) + 5, 0x2A, len(xml)) + _utf16(xml))
        for block, data in [("MemBlock_0", b"")] + blocks:
            fh.write(struct.pack("<IIBQBI", 0x70, 0, 0x2A, len(data), 0x2A, len(block)) + _utf16(block) + data)


def test_images_at_one_stage_position_in_one_file_are_one_animal(tmp_path):
    """ctrl_a.lif: S1 and S2 are 4.5 um apart in x and y (within the 5 um tolerance); S3 is 5.5 um from S1 in y.
    ctrl_b.lif: S1 at S1's position in the other file, which is another animal. S2 has more planes.
    With hidden repeats of half the images, only S3 and ctrl_b's S1 can be repeated."""
    rng = np.random.default_rng(0)
    st = lambda nz: (rng.integers(100, 400, (nz, 24, 24)), rng.integers(1000, 2000, (nz, 24, 24)))
    data = tmp_path / "p" / "data"
    data.mkdir(parents=True)
    write_lif(data / "ctrl_a.lif", [("S1", *st(13), (1000, 2000)), ("S2", *st(14), (1004.5, 1995.5)),
                                    ("S3", *st(13), (1000, 2005.5))])
    write_lif(data / "ctrl_b.lif", [("S1", *st(13), (1000, 2000))])
    p = data.parent
    (p / "config.json").write_text(json.dumps({
        "project_name": "Review test", "reliability": {"repeat_fraction": 0.5},
        "sources": [{"name": "s", "path": str(data), "original_path": str(data),
                     "genotypes": [{"match": "ctrl*", "genotype": "ctrl"}]}]}), encoding="utf-8")
    inventory(p, log=quiet)
    prepare(p, log=quiet)
    key = key_of(p)
    by = {(r["file"], r["location_in_file"].split("(")[1][:-1]): r for r in key if not r["repeat_of"]}
    a1, a2, a3, b1 = by["ctrl_a.lif", "S1"], by["ctrl_a.lif", "S2"], by["ctrl_a.lif", "S3"], by["ctrl_b.lif", "S1"]
    assert a1["same_field_group"] == a2["same_field_group"]
    assert len({a1["same_field_group"], a3["same_field_group"], b1["same_field_group"]}) == 3
    assert [x["counted_by_default"] for x in (a1, a2, a3, b1)] == ["False", "True", "True", "True"]
    meta = lambda r: json.loads((p / "blind" / r["code"] / "meta.json").read_text())
    note = lambda r: [f["text"] for f in meta(r)["flags"] if f["id"] == "repeat"]
    assert note(a1) == [f"Same stage position as {a2['code']}: probably the same animal imaged again. Count only one "
                        "image per animal. Default: do not count this one."]
    assert note(a2) == [f"Same stage position as {a1['code']}: probably the same animal imaged again. Count only one "
                        "image per animal. Default: count this one."]
    assert note(a3) == note(b1) == []
    assert meta(a1)["same_field_as"] == [a2["code"]] and meta(b1)["same_field_as"] == []
    assert ("- Included images: 4 {'Leica TCS TEST': 4} (3 counted by default, 1 repeats of the same field)."
            in (p / "log.md").read_text(encoding="utf-8"))
    # 50% of 4 = 2 repeats, from the two images that are counted and alone in their field
    assert sorted(r["repeat_of"] for r in key if r["repeat_of"]) == sorted([a3["code"], b1["code"]])


# ------------------------------------------------------------------ 7. manifest

def test_manifest_roles_duplicates_and_checksums(tmp_path):
    src = tmp_path / "src"
    write_stack(src / "final" / "sub" / "x.ome.tif", noise(3))
    for copy in ("raw/x.ome.tif", "zz/x.ome.tif"):
        (src / copy).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / "final" / "sub" / "x.ome.tif", src / copy)
    shutil.copyfile(src / "final" / "sub" / "x.ome.tif", src / "._x.ome.tif")     # a macOS resource file
    other = {".DS_Store": b"x", "Thumbs.db": b"y", "desktop.ini": b"z", "set.companion.ome": b"<OME/>",
             "notes.txt": b"notes", "y_MAX_.tif": b"t"}
    derived = ["MAX_y.ome.tif", "SUM_y.ome.tif", "AVG_y.tif", "MIN_y.tif", "STD_y.tif", "MED_y.tif",
               "C1-y.ome.tif", "C2-y.tif", "Projections of y.tif"]
    for name in derived:
        other[name] = b"not read"
    for name, data in other.items():
        (src / name).write_bytes(data)

    def scan(preference):
        p = tmp_path / f"p{len(list(tmp_path.glob('p*')))}"
        p.mkdir()
        (p / "config.json").write_text(json.dumps({"sources": [{"name": "s", "path": str(src)}],
                                                   "duplicate_preference": preference}), encoding="utf-8")
        inventory(p, log=quiet)
        return {r["relative_path"]: r for r in read_csv(p / "outputs" / "manifest.csv")}, \
            read_csv(p / "outputs" / "inventory.csv")

    paths = {k: str(Path(k)) for k in ("final/sub/x.ome.tif", "raw/x.ome.tif", "zz/x.ome.tif")}
    dup = "duplicate (byte-identical copy of another file)"
    for preference, kept in (([], "zz/x.ome.tif"), (["final", "raw"], "final/sub/x.ome.tif"),
                             (["nothing", "raw"], "raw/x.ome.tif")):
        # no preference: the shortest path; otherwise the path with the earliest listed text
        man, inv = scan(preference)
        for k, rel in paths.items():
            if k == kept:
                assert man[rel]["role"] == "raw image", (preference, k)
            else:
                assert (man[rel]["role"], man[rel]["note"]) == (dup, f"same file as {paths[kept]}"), (preference, k)
        assert [r["relative_path"] for r in inv] == [paths[kept]]
    for name in ("._x.ome.tif", ".DS_Store", "Thumbs.db", "desktop.ini"):
        assert man[name]["role"] == "system hidden file (not data)", name
    assert man["set.companion.ome"]["role"] == "metadata sidecar of an OME-TIFF"
    for name in derived:
        assert man[name]["role"] == "derived (made later from a raw image)", name
    assert man["y_MAX_.tif"]["role"] == "other image (no microscope metadata; not used)"
    assert man["notes.txt"]["role"] == "reference (not an image)"
    assert len(man) == 3 + 1 + len(other)
    for rel, r in man.items():
        assert r["sha256"] == hashlib.sha256((src / rel).read_bytes()).hexdigest(), rel
