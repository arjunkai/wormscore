"""Nikon .nd2, Olympus .oib/.oif, one Olympus .oir sample, Leica .lif and Zeiss .czi samples, and ImageJ
hyperstack TIFF.

The ImageJ tests write their own small files. The vendor-file tests use public sample files from the OME
sample image collection (CC BY 4.0, downloaded once and checked by SHA-256, never stored in this
repository); they run when WORMSCORE_SAMPLE_TESTS=1 is set. The "samples" job in
.github/workflows/tests.yml sets it, so they run on GitHub for every push.
"""
import copy
import datetime as dt
import hashlib
import json
import os
import urllib.request
from pathlib import Path

import numpy as np
import pytest
import tifffile

from wormscore import config as C
from wormscore import readers as R
from wormscore.pipeline import inventory, prepare, read_csv

OME = "https://downloads.openmicroscopy.org/images"
SAMPLES = {
    # Zenodo record 17186598 (CC BY 4.0): a 17-plane stack, one fluorescence channel
    "zenodo17186598.nd2": (f"{OME}/ND2/zenodo-17186598/Experiment_0001.nd2",
                      "cdba1aa1625a9a93cd0ee00628400ef049a7034f90cd6a33161e502846e099aa"),
    # image.sc topic 71616 (CC BY 4.0): FluoView FV1000, DAPI and Alexa Fluor 594, 6 planes
    "cord.oib": (f"{OME}/Olympus-FluoView/imagesc-71616/20220824_4492_cord_dapi__iba568_60x.oib",
                 "580d36a9d0dcac1c77ccd6780ad988e94e10cf90d065b9da14fe0e1de83c01af"),
    # image.sc topic 105684, Zenodo record 14417737 (CC BY 4.0): FV4000, FITC and TRITC, 8 time points
    "sequence.oir": (f"{OME}/Olympus-OIR/imagesc-105684/1202-interval_10sec_sequence_frame.oir",
                     "3796258be91390c370388fcbccb77cd14f0ed90fc5b53c055aa577c843ce0b1c"),
    # Bio-Formats pull request 2729, (c) Michael Goelzer (CC BY 4.0): a Leica tile scan, 2 channels, 3 planes,
    # 2 time points, 4 tiles; 0.2 MB
    "PR2729.lif": (f"{OME}/Leica-LIF/michael/PR2729_frameOrderCombinedScanTypes.lif",
                   "17994bb1bdf93dd1a34a19ed53e5a3d7f672470a8057e2998e25d2474437a052"),
    # IDR idr0011 subset, (c) Ledesma-Fernandez et al. (CC BY 4.0): Zeiss, TagYFP, mRFP1.2 and DIC, 21 planes; 42 MB
    "idr0011.czi": (f"{OME}/Zeiss-CZI/idr0011/Plate1-Blue-A_TS-Stinger/Plate1-Blue-A-02-Scene-1-P2-E1-01.czi",
                    "494936fa5a8c2e53b73672980986e2c44f3779e9b709ebfd406ffda723336376"),
}


def sample(name):
    if os.environ.get("WORMSCORE_SAMPLE_TESTS") != "1":
        pytest.skip("set WORMSCORE_SAMPLE_TESTS=1 to test with the public sample files")
    cache = Path(os.environ.get("WORMSCORE_SAMPLE_DIR", Path.home() / ".cache" / "wormscore-test-samples"))
    cache.mkdir(parents=True, exist_ok=True)
    url, digest = SAMPLES[name]
    path = cache / name
    if not path.exists():
        urllib.request.urlretrieve(url, path)
    if digest:
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"{name} is not the expected sample file"
    return path


def cfg_with(**marker):
    cfg = copy.deepcopy(C.DEFAULTS)
    cfg["marker"].update(marker)
    return cfg


# ------------------------------------------------------------------ small pieces

def test_new_raw_formats_are_recognised():
    assert R.file_role(Path("a/scan.nd2")) == "raw image"
    assert R.file_role(Path("a/scan.oib")) == "raw image"
    assert R.file_role(Path("a/scan.oif")) == "raw image"
    # the planes of an .oif are read through the .oif file, never on their own
    assert R.file_role(Path("a/scan.oif.files/s_C001Z001.tif")) == R.OIF_PART
    # a plain TIFF stays unused unless its source turns ImageJ reading on
    assert R.file_role(Path("a/stack.tif")) == R.NOT_USED


def test_olympus_numbers_with_a_decimal_comma():
    assert R._olympus_number("0,207.0") == pytest.approx(0.207)
    assert R._olympus_number("1,35.0") == pytest.approx(1.35)
    assert R._olympus_number("39,4.0") == pytest.approx(39.4)
    assert R._olympus_number("60.0") == 60.0
    assert R._olympus_number(510) == 510.0


def test_emission_range_is_used_only_when_set():
    assert R.marker_from_named("Mono", None, None, False, cfg_with(), emission=525) == "OTHER"
    assert R.marker_from_named("Mono", None, None, False, cfg_with(emission_nm=[500, 550]), emission=525) == "MARKER"
    assert R.marker_from_named("Mono", None, None, False, cfg_with(emission_nm=[500, 550]), emission=610) == "OTHER"


def test_config_checks_imagej_and_emission_settings():
    base = copy.deepcopy(C.DEFAULTS)
    for bad in ({"channels": []}, {"channels": ["marker", "red"]}, {"channels": ["other", "brightfield"]},
                {"channels": ["marker", "marker"]}, ["marker"]):
        cfg = copy.deepcopy(base)
        cfg["sources"] = [{"name": "s", "path": ".", "imagej_tiff": bad}]
        with pytest.raises(SystemExit):
            C.check(cfg)
    cfg = copy.deepcopy(base)
    cfg["sources"] = [{"name": "s", "path": ".", "imagej_tiff": {"channels": ["marker", "brightfield"]}}]
    C.check(cfg)
    cfg["marker"]["emission_nm"] = [550, 500]
    with pytest.raises(SystemExit):
        C.check(cfg)


# ------------------------------------------------------------------ ImageJ hyperstack TIFF

def write_imagej(path, n_z=12, n_c=2, pixel_um=0.2, spacing=1.0):
    rng = np.random.default_rng(3)
    data = rng.integers(100, 4000, size=(n_z, n_c, 64, 80), dtype=np.uint16)
    tifffile.imwrite(path, data, imagej=True, resolution=(1 / pixel_um, 1 / pixel_um),
                     metadata={"axes": "ZCYX", "spacing": spacing, "unit": "micron"})
    return data


def imagej_project(tmp_path, imagej_tiff):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    data = write_imagej(data_dir / "worm_mutant_01.tif")
    write_imagej(data_dir / "MAX_worm_mutant_01.tif")         # a projection made later: never raw
    src = {"name": "stacks", "path": str(data_dir), "default_genotype": "mutant"}
    if imagej_tiff is not None:
        src["imagej_tiff"] = imagej_tiff
    project = tmp_path / "project"
    project.mkdir()
    (project / "config.json").write_text(json.dumps({"project_name": "t", "sources": [src]}), encoding="utf-8")
    return project, data


def test_imagej_tiff_is_not_used_unless_the_source_turns_it_on(tmp_path):
    project, _ = imagej_project(tmp_path, None)
    rows = inventory(project, log=lambda *a: None)
    assert rows == []
    roles = {r["relative_path"]: r["role"] for r in read_csv(project / "outputs" / "manifest.csv")}
    assert roles["worm_mutant_01.tif"] == R.NOT_USED
    assert roles["MAX_worm_mutant_01.tif"].startswith("derived")


def test_imagej_tiff_with_a_stated_channel_order(tmp_path):
    project, data = imagej_project(tmp_path, {"channels": ["marker", "brightfield"], "objective": "60x/1.4 oil"})
    rows = inventory(project, log=lambda *a: None)
    assert len(rows) == 1                                      # the MAX_ projection stays out
    r = rows[0]
    assert (r["format"], r["channel_roles"], r["marker_channel"], r["bf_channel"]) == ("ImageJ TIFF", "MARKER/BF", 0, 1)
    assert (r["n_z"], r["pixel_um"], r["z_step_um"], r["objective"]) == (12, 0.2, 1.0, "60x/1.4 oil")
    img = {**r, "_reader": ("ij", r["local_path"], 0, r["reader_axes"])}
    assert np.array_equal(R.read(img, 0), data[:, 0]) and np.array_equal(R.read(img, 1), data[:, 1])
    prepare(project, log=lambda *a: None)
    log = (project / "log.md").read_text(encoding="utf-8")
    assert '"imagej_tiff"' in log and '"brightfield"' in log  # the stated channel order is on record
    assert len(read_csv(project / "key" / "key.csv")) == 1


def test_imagej_tiff_with_the_wrong_channel_count_is_unresolved(tmp_path):
    project, _ = imagej_project(tmp_path, {"channels": ["marker"]})
    r = inventory(project, log=lambda *a: None)[0]
    assert r["channel_roles"] == "UNRESOLVED/UNRESOLVED" and "lists 1 channels, the file has 2" in r["flags"]


# ------------------------------------------------------------------ public sample files

def test_nikon_nd2_sample():
    img, = R.images_in(sample("zenodo17186598.nd2"), cfg_with(emission_nm=[490, 510]))
    assert (img["format"], img["n_z"], img["width"], img["height"], img["bits"]) == ("Nikon ND2", 17, 1750, 1664, 8)
    assert img["objective"] == "Plan Apo 60x Oil DIC H" and img["pixel_um"] == pytest.approx(0.0571, abs=1e-4)
    assert img["channel_roles"] == ["MARKER"] and "exposure 128 ms" in img["settings"]
    stack = R.read(img, 0)
    assert stack.shape == (17, 1664, 1750) and stack.dtype == np.uint8
    assert R.images_in(sample("zenodo17186598.nd2"), cfg_with())[0]["channel_roles"] == ["OTHER"]   # no match: never guessed


def test_olympus_oir_sample():
    """1.26.13. The pixels are the ones Bio-Formats 8.5.0 reads (compared once; the checksums hold that)."""
    img, = R.images_in(sample("sequence.oir"), cfg_with())
    assert (img["format"], img["system"], img["objective"]) == ("Olympus OIR", "Olympus FV4000", "10x/0.4 (UPLXAPO10X)")
    assert (img["n_z"], img["n_t"], img["width"], img["height"], img["pixel_um"], img["bits"]) == (1, 8, 512, 512, 2.4859, 16)
    assert img["channel_names"] == ["CH2 FITC", "CH3 TRITC"] and img["channel_roles"] == ["MARKER", "OTHER"]
    # the file's time carries its offset from UTC, and wormscore keeps it (1.26.24)
    assert img["settings"] == "488nm@0.1%" and img["acquired"] == "2024-12-02 10:04:24 (UTC+08:00)" and img["flags"] == []
    sums = [hashlib.sha256(R.read(img, c).tobytes()).hexdigest()[:16] for c in (0, 1)]       # first time point
    assert sums == ["e5f28fd881414dc0", "db98a804b6e3454b"]
    assert R.read(img, 0).shape == (1, 512, 512) and R.read(img, 0).dtype == np.uint16


def test_olympus_oib_and_oif_samples(tmp_path):
    import oiffile
    oib = sample("cord.oib")
    cfg = cfg_with(dye_names=["Alexa Fluor 594"])
    img, = R.images_in(oib, cfg)
    assert (img["system"], img["objective"]) == ("Olympus FLUOVIEW FV1000", "60x/1.35 (UPLSAPO 60X O NA:1.35)")
    assert (img["n_z"], img["pixel_um"], img["z_step_um"], img["bits"]) == (6, 0.207, 0.51, 12)
    assert img["channel_roles"] == ["OTHER", "MARKER"] and img["settings"].startswith("PMT 661 V")
    stack = R.read(img, 1)
    assert stack.shape == (6, 1024, 1024)
    # the same image saved as .oif (a file plus a folder of planes) reads the same
    oiffile.oib2oif(str(oib), location=str(tmp_path))
    oif = next(tmp_path.glob("*.oif"))
    img2, = R.images_in(oif, cfg)
    assert {k: v for k, v in img2.items() if k != "_reader"} == {k: v for k, v in img.items() if k != "_reader"}
    assert np.array_equal(R.read(img2, 1), stack)


def test_leica_lif_sample(monkeypatch):
    """Review of 1.26.31: a real Leica file. Sizes, pixel size and z-step agree with Bio-Formats 8.5.0's showinf;
    the planes are the ones bfconvert writes (compared once; the checksums hold that). Bio-Formats splits the
    tile scan into 4 series; wormscore reads the first tile and says so."""
    # the file holds the time in UTC; wormscore gives it in the time zone of the computer that scans
    monkeypatch.setattr(R, "LOCAL_ZONE", dt.timezone(dt.timedelta(hours=-5)))
    img, = R.images_in(sample("PR2729.lif"), cfg_with())
    assert (img["format"], img["system"], img["objective"]) == ("Leica LIF", "Leica SIMULATOR", "C PLAN  10.0x0.22 POL")
    assert (img["n_z"], img["n_t"], img["width"], img["height"], img["bits"]) == (3, 2, 64, 64, 8)
    assert (img["pixel_um"], img["z_step_um"], img["zoom"]) == (3.9683, 6.228, "4")
    assert (img["stage_x"], img["stage_y"]) == (180.0, 280.0)
    assert img["acquired"] == "2017-01-30 02:56:07 -05:00"
    assert img["channel_names"] == ["Green", "Red"] and img["channel_roles"] == ["OTHER", "OTHER"]
    assert img["flags"] == ["tile scan (4 tiles): only the first is read"]
    stacks = [R.read(img, c) for c in (0, 1)]
    assert stacks[0].shape == (3, 64, 64) and stacks[0].dtype == np.uint8
    assert [hashlib.sha256(s.tobytes()).hexdigest()[:16] for s in stacks] == ["36323b8d8d191067", "d522d955b0539c4b"]
    # the simulator records no laser, so neither channel is taken for the reporter, whatever its colour table
    assert R.images_in(sample("PR2729.lif"), cfg_with(leica_lut="Red"))[0]["channel_roles"] == ["OTHER", "OTHER"]


def test_zeiss_czi_sample(monkeypatch):
    """Review of 1.26.31: a real Zeiss file. Sizes, pixel size and z-step agree with Bio-Formats 8.5.0; the planes
    are the ones bfconvert writes (channels 0 and 2, plane 5 compared once). Bio-Formats reports 16 bits (the
    storage); the file's own BitCountRange is 12, which wormscore reads. The exposure is the reporter's own
    (TagYFP 40,000,000 ns in the Information block); Bio-Formats' 320 ms is a channel set up but switched off."""
    # the file holds the time in UTC; wormscore gives it in the time zone of the computer that scans
    monkeypatch.setattr(R, "LOCAL_ZONE", dt.timezone(dt.timedelta(hours=-5)))
    img, = R.images_in(sample("idr0011.czi"), cfg_with(dye_names=["TagYFP"]))
    assert (img["format"], img["system"], img["objective"]) == ("Zeiss CZI", "Zeiss", "63x/1.4 Oil")
    assert (img["n_z"], img["n_t"], img["width"], img["height"], img["bits"]) == (21, 1, 672, 512, 12)
    assert (img["pixel_um"], img["z_step_um"]) == (0.2048, 0.35)
    assert img["channel_names"] == ["TagYFP", "mRFP1.2", "TL DIC"] and img["channel_roles"] == ["MARKER", "OTHER", "BF"]
    assert img["settings"] == "light 40.00 %; exposure 40 ms" and img["flags"] == []
    assert img["acquired"] == "2013-12-10 11:38:44 -05:00"
    reporter, dic = R.read(img, 0), R.read(img, 2)
    assert reporter.shape == (21, 512, 672) and reporter.dtype == np.uint16
    assert (int(reporter.min()), int(reporter.max())) == (61, 1267)
    assert [hashlib.sha256(s.tobytes()).hexdigest()[:16] for s in (reporter, dic)] == ["4e71e2a67c4959d9", "d947f8f54f1d55e5"]
    # with the default GFP markers no channel is taken for the reporter: never guessed
    assert R.images_in(sample("idr0011.czi"), cfg_with())[0]["channel_roles"] == ["OTHER", "OTHER", "BF"]
