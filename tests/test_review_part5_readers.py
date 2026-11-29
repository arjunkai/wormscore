"""Part 5 of the 1.26.31 review: readers.py, checked against Bio-Formats and the files' own metadata.

Each xfail test below fails for the bug named in its reason. Tests that need a real sample file skip
unless the file is on this computer.
"""
import copy
from pathlib import Path

import numpy as np
import pytest
import tifffile

from wormscore import config as C
from wormscore import readers as R


def default_cfg():
    return C.apply_identity(C.merge(copy.deepcopy(C.DEFAULTS), {}), None)


# ------------------------------------------------------------------ OME-TIFF: a set with a file missing

def _set_xml(names):
    """OME-XML of a two-file set as Bio-Formats writes it (bfconvert out_s%s.ome.tif): Image:0 in
    pos_s0.ome.tif, Image:1 in pos_s1.ome.tif, each with two channels and one plane; every file holds the
    whole XML. names: the channel names of Image:0 and of Image:1."""
    uuids = {"pos_s0.ome.tif": "urn:uuid:0d4a82ef-8993-4892-be6c-a7bd63e3332d",
             "pos_s1.ome.tif": "urn:uuid:f86bf91f-aef7-4b6b-9dec-e863314030c0"}
    images = []
    for k, (fname, chans) in enumerate(zip(uuids, names)):
        channels = "".join(f'<Channel ID="Channel:{k}:{c}" Name="{n}" SamplesPerPixel="1"/>' for c, n in enumerate(chans))
        tiffdata = "".join(f'<TiffData FirstC="{c}" FirstT="0" FirstZ="0" IFD="{c}" PlaneCount="1">'
                           f'<UUID FileName="{fname}">{uuids[fname]}</UUID></TiffData>' for c in range(len(chans)))
        images.append(f'<Image ID="Image:{k}" Name="position {k}"><Pixels DimensionOrder="XYZCT" ID="Pixels:{k}" '
                      f'SizeC="{len(chans)}" SizeT="1" SizeX="16" SizeY="12" SizeZ="1" Type="uint16" '
                      f'PhysicalSizeX="0.2" PhysicalSizeY="0.2">{channels}{tiffdata}</Pixels></Image>')
    return ('<?xml version="1.0" encoding="UTF-8"?><OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06" '
            f'UUID="{uuids["pos_s1.ome.tif"]}">' + "".join(images) + "</OME>")


# review of 1.26.31: a series was matched to the OME Image of its position, so a set file whose earlier file is missing got that Image's channels
def test_ome_set_with_a_missing_file_keeps_each_image_its_own_channels(tmp_path):
    """Bio-Formats writes a multi-position OME-TIFF as one file per position, each with the whole OME-XML.
    Here only the second file (Image:1, channels mCherry and DAPI) was copied. tifffile skips Image:0, whose
    file is missing, so its series 0 is Image:1; ome_images took the metadata of images[0] (GFP and DIC), so
    the mCherry channel became the GFP reporter. The file's own XML says which Image this file holds."""
    path = tmp_path / "pos_s1.ome.tif"
    planes = np.stack([np.full((12, 16), 10, np.uint16), np.full((12, 16), 20, np.uint16)])
    tifffile.imwrite(path, planes, description=_set_xml([["GFP", "DIC"], ["mCherry", "DAPI"]]), metadata=None)
    with tifffile.TiffFile(path) as f:
        assert [s.name for s in f.series] == ["position 1"]       # tifffile: this file holds Image:1 only
    imgs = R.images_in(path, default_cfg())
    assert len(imgs) == 1
    assert imgs[0]["channel_names"] == ["mCherry", "DAPI"]
    assert "MARKER" not in imgs[0]["channel_roles"]


def _companion_set(folder):
    """A Micro-Manager style set: set.companion.ome holds the metadata of two positions, each in its own
    TIFF (set_t0_p0, set_t0_p1) whose description is only a BinaryOnly pointer. Position 1 has another
    channel (mCherry), another pixel size and another time."""
    ns = "http://www.openmicroscopy.org/Schemas/OME/2016-06"
    files = {"set_t0_p0.ome.tiff": ("urn:uuid:11111111-1111-1111-1111-111111111111", "GFP", "2022-04-12T23:06:05"),
             "set_t0_p1.ome.tiff": ("urn:uuid:22222222-2222-2222-2222-222222222222", "mCherry", "2022-04-12T23:31:31")}
    images = []
    for k, (fn, (uuid, ch, when)) in enumerate(files.items()):
        images.append(f'<Image ID="Image:{k}" Name="pos{k}"><AcquisitionDate>{when}</AcquisitionDate>'
                      f'<Pixels DimensionOrder="XYZCT" ID="Pixels:{k}" SizeC="1" SizeT="1" SizeX="16" SizeY="12" '
                      f'SizeZ="3" Type="uint16" PhysicalSizeX="{0.1 * (k + 1):g}">'
                      f'<Channel ID="Channel:{k}:0" Name="{ch}" SamplesPerPixel="1"/>'
                      f'<TiffData FirstC="0" FirstT="0" FirstZ="0" IFD="0" PlaneCount="3">'
                      f'<UUID FileName="{fn}">{uuid}</UUID></TiffData></Pixels></Image>')
    (folder / "set.companion.ome").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><OME xmlns="{ns}" UUID="urn:uuid:33333333-3333-3333-3333-333333333333">'
        + "".join(images) + "</OME>", encoding="utf-8")
    for fn, (uuid, _, _) in files.items():
        desc = (f'<?xml version="1.0" encoding="UTF-8"?><OME xmlns="{ns}" UUID="{uuid}"><BinaryOnly '
                f'MetadataFile="set.companion.ome" UUID="urn:uuid:33333333-3333-3333-3333-333333333333"/></OME>')
        tifffile.imwrite(folder / fn, np.full((3, 12, 16), 7, np.uint16), description=desc, metadata=None,
                         photometric="minisblack")


# review of 1.26.31: every TIFF of a companion set was read with the companion's first Image (channel, pixel size, date, planes)
def test_each_file_of_a_companion_set_is_read_with_its_own_image(tmp_path):
    """The companion file names, for each Image, the TIFF that holds its planes (TiffData UUID FileName).
    ome_images used images[0] for every TIFF of the set, so position 1 was read with position 0's channel
    (GFP, the reporter), pixel size and time, and its z-stack as one plane."""
    _companion_set(tmp_path)
    first = R.images_in(tmp_path / "set_t0_p0.ome.tiff", default_cfg())[0]
    assert (first["channel_names"], first["pixel_um"], first["n_z"]) == (["GFP"], 0.1, 3)
    second = R.images_in(tmp_path / "set_t0_p1.ome.tiff", default_cfg())[0]
    assert second["channel_names"] == ["mCherry"]
    assert second["channel_roles"] != ["MARKER"]
    assert second["pixel_um"] == 0.2
    assert second["acquired"].startswith("2022-04-12 23:31:31")
    assert second["n_z"] == 3


# ------------------------------------------------------------------ Leica: a line scan

# review of 1.26.31: a Leica line scan was listed as an image 1 pixel high with a reporter
def test_a_leica_line_scan_is_not_an_image_to_score(tmp_path, monkeypatch):
    """A LAS X line scan (xt) has dimensions 1 (x) and 4 (time), no y. leica_images listed it as an image
    8 x 1 pixels, 200 time points, with its GFP channel as the reporter and no flag, so it could be coded
    and shown to the scorer; read() gives a (1, 8) array, not (z, y, x). The Olympus reader refuses line
    scans since 1.26.28 ("a line scan, not an image")."""
    import test_readers as T
    plain = T._series_xml

    def line_scan(name, block, shape, pixel_um, z_um, hardware=None):
        nz, ny, nx = shape
        xml = plain(name, block, shape, pixel_um, z_um, hardware).replace('DimID="2" Unit="m"', 'DimID="4" Unit="s"')
        return xml.replace(f'<DimensionDescription DimID="3" Unit="m" BitInc="0" Origin="0" NumberOfElements="{nz}" '
                           f'Length="{z_um * (nz - 1) * 1e-6}" BytesInc="{2 * nx * ny * 2}"/>', "")

    monkeypatch.setattr(T, "_series_xml", line_scan)
    rng = np.random.default_rng(0)
    path = tmp_path / "xt.lif"
    T.write_lif(path, [("Line", (rng.integers(0, 4096, (1, 200, 8)), rng.integers(0, 4096, (1, 200, 8))))])
    try:
        imgs = R.images_in(path, default_cfg())
    except ValueError:
        return                                                  # refused, as the Olympus reader does
    assert imgs and imgs[0]["height"] == 1                      # the file is the line scan meant
    assert "MARKER" not in imgs[0]["channel_roles"] or imgs[0]["flags"]


# ------------------------------------------------------------------ ImageJ: z spacing in another unit

# review of 1.26.31: the ImageJ z spacing was taken as micrometres in any unit
def test_imagej_z_spacing_is_not_taken_as_micrometres_in_another_unit(tmp_path):
    """ImageJ keeps the z spacing in the image's own unit (here nm). imagej_images reads the pixel size only
    when the unit is micrometres, and flags it otherwise, but took the spacing as micrometres whatever the
    unit: 500 nm became a z-step of 500 um."""
    path = tmp_path / "stack.tif"
    tifffile.imwrite(path, np.zeros((4, 2, 8, 8), np.uint16), imagej=True, resolution=(0.005, 0.005),
                     metadata={"axes": "ZCYX", "unit": "nm", "spacing": 500.0})
    im = R.imagej_images(path, default_cfg(), {"channels": ["marker", "brightfield"]})[0]
    assert im["pixel_um"] == 0.0                                # not micrometres: not read, and flagged
    assert im["z_step_um"] in (0.0, 0.5)                        # 500 nm, or not read either


# ------------------------------------------------------------------ Nikon: a day-first date

HEADER_TEST1 = Path(r"C:\Users\arjun\code\projects\wormscore-audit\microscope-samples\ND2\jonas\header_test1.nd2")


@pytest.mark.skipif(not HEADER_TEST1.is_file(), reason="local sample file (OME collection ND2/jonas/header_test1.nd2)")
# review of 1.26.31: a Nikon date written day first that reads both ways was read month first, though the frames' Julian day says which
def test_a_day_first_nikon_date_gets_the_day_the_file_records():
    """Local sample only (not in tests/test_formats.py's downloads; it is ND2/jonas/header_test1.nd2 of the
    OME sample collection). NIS-Elements wrote the date as that computer showed it, "06/03/2009 10:56:46
    AM". The same file records each frame's absolute time as a Julian day (2454897.1644 for the first
    frame: 6 March 2009, 15:56:46 UTC, the same minutes and seconds five hours on), so the day is 6 March.
    nikon_images keeps only the text, and the day Scan data writes (flatfield.scanned_day, inventory column
    acquired_day) reads it month first: 2009-06-03. The day picks the flat-field session ("nearest day")."""
    import datetime as dt
    from wormscore import flatfield
    nd2 = pytest.importorskip("nd2")
    with nd2.ND2File(str(HEADER_TEST1)) as f:
        jd = f.frame_metadata(0).channels[0].time.absoluteJulianDayNumber
    utc = dt.datetime(1970, 1, 1) + dt.timedelta(days=jd - 2440587.5)
    assert utc.strftime("%Y-%m-%d %M:%S") == "2009-03-06 56:46"     # the file's own second record
    img = R.images_in(HEADER_TEST1, default_cfg())[0]
    assert " ".join(img["acquired"].split()) == "06/03/2009 10:56:46 AM" or img["acquired"].startswith("2009-03-06")
    assert flatfield.scanned_day(img["acquired"]) == "2009-03-06"


# ------------------------------------------------------------------ OME-TIFF: FLIM bins along C

FLIM_ALONG_C = Path(r"C:\Users\arjun\code\projects\wormscore-audit\microscope-samples\OME-TIFF\2016-06\modulo"
                    r"\FLIM-ModuloAlongC.ome.tiff")


@pytest.mark.skipif(not FLIM_ALONG_C.is_file(), reason="local sample file (OME collection OME-TIFF/2016-06/modulo)")
# review of 1.26.31: a role was given to each OME Channel, though read() picks along tifffile's C axis (2 of 16 with ModuloAlongC)
def test_every_listed_channel_of_a_modulo_file_can_be_read():
    """Local sample only (the OME sample collection's OME-TIFF/2016-06/modulo/FLIM-ModuloAlongC.ome.tiff, not
    in tests/test_formats.py's downloads). Its 16 OME channels are 2 channels times 8 lifetime bins
    (ModuloAlongC); Bio-Formats lists 16. tifffile splits them into C=2 and H=8, and read() picks along that
    C, but ome_images gave a role to each of the 16 Channel elements: channel k > 0 of the list is not
    channel k of the pixels (read(img, 1) is Bio-Formats' channel 8), and read(img, 15) fails."""
    img = R.images_in(FLIM_ALONG_C, default_cfg())[0]
    for k in range(len(img["channel_roles"])):
        assert R.read(img, k).shape[-2:] == (img["height"], img["width"])


# ------------------------------------------------------------------ OME-TIFF: the 2008-09 schema's date

OME_2008 = Path(r"C:\Users\arjun\code\projects\wormscore-audit\microscope-samples\OME-TIFF\2008-09\single-image.ome.tiff")


@pytest.mark.skipif(not OME_2008.is_file(), reason="local sample file (OME collection OME-TIFF/2008-09)")
# review of 1.26.31: the 2008-09 schema's acquisition date (Image/CreationDate) was not read
def test_an_ome_2008_09_file_keeps_its_acquisition_date():
    """Local sample only (OME sample collection OME-TIFF/2008-09/single-image.ome.tiff). The 2008-09 schema
    names the acquisition time Image/CreationDate ("The creation date of the Image - when the Image was
    acquired", ome.xsd 2008-09); 2010 renamed it AcquiredDate, 2013 AcquisitionDate. _ome_root reads the
    older schemas since 1.26.8, but ome_images looks only for the two later names, so the image has no date;
    Bio-Formats gives 2010-02-23T12:51:30."""
    img = R.images_in(OME_2008, default_cfg())[0]
    assert img["acquired"].startswith("2010-02-23")


# ------------------------------------------------------------------ review of 1.26.31: around the fixes

def _line_scan_named(T, monkeypatch, line_name):
    """test_readers' LIF writer with the series called line_name turned into an xt line scan (as above)."""
    plain = T._series_xml

    def series(name, block, shape, pixel_um, z_um, hardware=None):
        xml = plain(name, block, shape, pixel_um, z_um, hardware)
        if name != line_name:
            return xml
        nz, ny, nx = shape
        xml = xml.replace('DimID="2" Unit="m"', 'DimID="4" Unit="s"')
        return xml.replace(f'<DimensionDescription DimID="3" Unit="m" BitInc="0" Origin="0" NumberOfElements="{nz}" '
                           f'Length="{z_um * (nz - 1) * 1e-6}" BytesInc="{2 * nx * ny * 2}"/>', "")

    monkeypatch.setattr(T, "_series_xml", series)


def test_a_leica_line_scan_among_images_is_listed_with_its_reason_and_no_reporter(tmp_path, monkeypatch):
    """A file with images and a line scan: the line scan stays listed (each series keeps its number, part of the
    key's identity), with the reason and no channel roles, so it can never be coded; the images are read as
    before. A project scanned by 1.26.31 or earlier reads it as then (its slide and control images)."""
    import test_readers as T
    _line_scan_named(T, monkeypatch, "Line")
    rng = np.random.default_rng(1)
    stack = lambda: (rng.integers(0, 4096, (5, 16, 16)), rng.integers(0, 4096, (5, 16, 16)))
    path = tmp_path / "mixed.lif"
    T.write_lif(path, [("Stack", stack()), ("Line", (rng.integers(0, 4096, (1, 200, 8)),
                                                     rng.integers(0, 4096, (1, 200, 8)))), ("Stack2", stack())])
    imgs = R.images_in(path, default_cfg())
    assert [im["location_in_file"] for im in imgs] == ["series 0 (Stack)", "series 1 (Line)", "series 2 (Stack2)"]
    assert (imgs[1]["height"], imgs[1]["n_t"]) == (1, 200)
    assert imgs[1]["channel_roles"] == ["UNRESOLVED", "UNRESOLVED"] and imgs[1]["flags"] == [R.LINE_SCAN]
    assert imgs[0]["channel_roles"][0] == imgs[2]["channel_roles"][0] == "MARKER"
    with R.reading_as("1.26.31"):
        old = R.images_in(path, default_cfg())
    assert old[1]["channel_roles"][0] == "MARKER" and old[0] == imgs[0]


def test_each_version_before_the_fixes_reads_as_then(tmp_path):
    """A project scanned by 1.26.28 to 1.26.31 reads its slide and control images as then (flatfield.reading), so
    a slide image keeps the day, channels and settings its images were scanned with; a newer version reads with
    the fixes, as does a version before 1.26.28 at its own, older level."""
    import contextlib
    _companion_set(tmp_path)
    for version in ("1.26.28", "1.26.31"):
        with R.reading_as(version):
            assert R._before_1_26_32() and not R._before_1_26_28(), version
            was = R.images_in(tmp_path / "set_t0_p1.ome.tiff", default_cfg())[0]
        assert was["channel_names"] == ["GFP"], version          # the companion's first Image, as 1.26.31 read it
    with R.reading_as("1.26.27"):
        assert R._before_1_26_32()
    for version in ("1.26.32", "1.27.0"):
        assert isinstance(R.reading_as(version), contextlib.nullcontext), version
    path = tmp_path / "stack.tif"
    tifffile.imwrite(path, np.zeros((4, 2, 8, 8), np.uint16), imagej=True, resolution=(0.005, 0.005),
                     metadata={"axes": "ZCYX", "unit": "nm", "spacing": 500.0})
    with R.as_1_26_31():
        assert R.imagej_images(path, default_cfg(), {"channels": ["marker", "brightfield"]})[0]["z_step_um"] == 500.0
    tifffile.imwrite(path, np.zeros((4, 2, 8, 8), np.uint16), imagej=True, resolution=(5, 5),
                     metadata={"axes": "ZCYX", "unit": "um", "spacing": 0.5})
    im = R.imagej_images(path, default_cfg(), {"channels": ["marker", "brightfield"]})[0]
    assert (im["pixel_um"], im["z_step_um"]) == (0.2, 0.5)          # micrometres: read as before


class _Frames:
    """Stands in for an nd2.ND2File: frame 0 records its time as an absolute Julian day (UTC)."""

    def __init__(self, jd):
        self.jd = jd

    def frame_metadata(self, k):
        if self.jd is None:
            raise OverflowError("date value out of range")      # as nd2 does for some older files
        from types import SimpleNamespace as N
        return N(channels=[N(time=N(absoluteJulianDayNumber=self.jd))])


@pytest.mark.parametrize("text, jd, expected", [
    # Julian day 2454896.5 is 6 March 2009, 0:00 UTC (2451544.5, 1 January 2000, plus 3352 days)
    ("06/03/2009 10:56:46 AM", 2454897.1644, "2009-03-06 10:56:46"),       # day first: 6 March
    ("06/03/2009 1:05:00 PM", 2454897.75, "2009-03-06 13:05:00"),          # PM in 24 hours
    ("06/03/2009 12:05:00 AM", 2454896.7, "2009-03-06 00:05:00"),          # 12 AM is midnight
    ("06/03/2009", 2454897.1644, "2009-03-06"),
    ("06/03/2009 10:56:46 AM", 2454896.4, "2009-03-06 10:56:46"),          # a day before, in UTC: still that day
    ("03/06/2009 10:56:46 AM", 2454897.1644, "03/06/2009 10:56:46 AM"),    # month first agrees: kept as written
    ("06/03/2009 10:56:46 AM", 2455000.5, "06/03/2009 10:56:46 AM"),       # neither (a later copy): kept
    ("06/03/2009 10:56:46 AM", None, "06/03/2009 10:56:46 AM"),            # no Julian day: kept
    ("13/07/2023 4:31:35 pm", 2460139.2, "13/07/2023 4:31:35 pm"),         # one reading only: kept
    ("06/06/2017 11:15:06", 2457910.9, "06/06/2017 11:15:06"),             # same both ways: kept
    ("2026-06-22 12:47:01", 2461213.9, "2026-06-22 12:47:01"),             # not this form: kept
])
def test_a_nikon_date_that_reads_both_ways_takes_the_day_of_the_frames_clock(text, jd, expected):
    assert R._nikon_day_first(text, _Frames(jd)) == expected
