# What wormscore does, step by step

Written so it can be adapted into a Methods section. Every setting named here is in the
project's `config.json`, and the values actually used are copied into `log.md` on every run.
Every source cited here is listed, with what it is cited for and how it was checked, in
[SOURCES.md](SOURCES.md).

1. [Inventory](#1-inventory): which files and images are found, and their acquisition settings
2. [Which channel is the marker](#2-which-channel-is-the-marker)
3. [Inclusion rules](#3-inclusion-rules)
4. [Blinding](#4-blinding): codes, the key, added images, Browse, hidden repeats, a second scorer
5. [Images shown](#5-images-shown): display ranges, 3D, and the optional corrections and checks
6. [Measurements](#6-measurements)
7. [Questions asked of the scorer](#7-questions-asked-of-the-scorer)
8. [Unblinding](#8-unblinding): the results tables, the tests and the locks
9. [Limits to state](#9-limits-to-state)
10. [Projects made with earlier versions](#projects-made-with-earlier-versions)

## 1. Inventory

### Files

Every file in every source folder is listed in `outputs/manifest.csv` with its SHA-256 checksum and a
role:

- raw image;
- duplicate: byte-identical to another file. The copy kept is set by `duplicate_preference`, otherwise the one that has a
  code, otherwise the shortest path;
- derived: projections, channel splits and exports recognized by Fiji-style names such as `MAX_`,
  `Projections of`, `C1-`;
- metadata sidecar;
- other image without microscope metadata;
- reference document;
- hidden system file, for example macOS `._` files.

### Images

Each raw image is listed in `outputs/inventory.csv`. One image is each series of a `.lif`, each scene
of a `.czi`, each series of an OME-TIFF, each stage position of a Nikon `.nd2`, each Olympus FluoView
`.oib` or `.oif`, each Olympus `.oir`, and each ImageJ hyperstack TIFF in a source that turns ImageJ
reading on.

The row gives the objective, planes, pixel size, z-step, bit depth, channels and the acquisition
settings that affect brightness (detector gain or voltage, laser power, averaging, exposure). Images
whose settings differ from the most common value on the same microscope are flagged. Images from one
microscope with the same settings form a **settings group** (A, B, ...); brightness is compared only
within a settings group.

### Acquisition settings

The settings are those of the reporter channel, read from that channel's own part of the metadata.

| Format | Settings read |
|---|---|
| Leica | Detector gain, each laser line in use with its intensity, and line averaging. The detector is named as the file names it: "HyD gain" for hybrid detectors, "PMT gain" for a PMT. The number is the one LAS X shows; on a TCS SP8 that is percent for a HyD and volts for a PMT. On a STELLARIS in photon counting, LAS X does not use the gain the file records (Leica, "STELLARIS 5 WLL - LAS X Basic", p. 23: in counting mode "the Gain function is deactivated"); that the file still holds a number is what wormscore found in real files. From 1.26.23 the scan speed, pinhole (Airy units), frame averaging and line and frame accumulation are read too, into their own column (scan_settings), not into the settings: an image whose values differ from most images with the same settings is flagged at Scan data, and its settings group stays as it was. Real files mix them (400 and 600 Hz in one SP8 file; pinholes of 2 and 4 AU in another; line accumulation 3, which adds the scans of a line together rather than averaging them, as facility guides describe it; no Leica document found says so for analog detection). From 1.26.25 a white light laser's output is recorded there too ("WLL 70%", LAS X: "WLL On, 70.00 %"), whenever the laser is on: the file does not say which laser gave a line. |
| Zeiss | Detector gain (or voltage), each laser line with the share of its power let through (1 - attenuation), lamp intensity and exposure for cameras, and averaging. |
| Nikon | Camera exposure, gain and multiplier, each laser line that is on with its power, and the fluorescence lamp. For the A1 and AX point-scanning confocals: the laser power and detector voltage (HV) of the detector channel with the reporter's excitation wavelength, and line averaging. From 1.26.24 the camera binning (4x4 combines 16 pixels into one; camera documentation describes binning as adding the pixels' signal, and no Nikon document was found that says so for NIS-Elements) and an A1, AX or C2's pinhole and scan speed are read into scan_settings, as NIS-Elements shows them under Capturing, with the same flag as Leica's. Check the reading labels the camera values with NIS-Elements' own names: "Visual Gain" is not the camera's Calibrated Gain, and an exposure of "Triggered" is the trigger mode. |
| OME-TIFF | Detector gain and voltage, each light source's wavelength and attenuation as the file states them, and exposure. A value the channel does not give itself is taken from the instrument's detector or light source that the channel names, as Bio-Formats writes converted files. |
| Olympus FluoView | Detector voltage, each laser with its transmissivity, and integration. |
| Olympus `.oir` (FV3000, FV4000, FVMPE-RS) | The reporter channel's detector voltage (HV), its gain and offset when they are not 1 and 0, its own laser line with the share let through, a neutral density filter in the laser path, and line or frame averaging. The FV4000's detectors have no voltage, so its settings are the laser and the averaging. From 1.26.24 the channel's pinhole (127 um in an FV3000 file, as OlyVIA shows it) is read into scan_settings. |

With brightness correction along z in an `.oir` file, voltage and laser power change with depth: the
settings give the range over the planes and the image is flagged.

### Bit depth

Bit depth is the number of bits the detector used, which sets the saturation level (a 12-bit camera
saved in a 16-bit file saturates at 4095). A 16-bit Zeiss or OME-TIFF file that does not record it is
flagged "bit depth not recorded" and its saturation level is taken as 65535; state the true level per
microscope under `saturation_value` in `config.json`.

### How the reading was checked

- **Automated tests.** The test suite (`tests/`, 1,578 tests in 1.30.0, which press every button and box of the pages; 1,529 in 1.29.0; 1,401 in 1.28.1; 1,314 after the review of 1.26.31; 786 in
  1.26.23) runs on GitHub for every push ([tests.yml](../.github/workflows/tests.yml)): on Windows,
  macOS and Linux with Python 3.12 and 3.13, and in a second job the scoring-page and home-page tests
  in Chromium and WebKit and the reading of real Nikon, Olympus, Leica and Zeiss files (public OME
  samples). Where a test cannot run it is listed as skipped, with the reason: four page checks that
  measure text with the Windows and Mac system fonts skip on Linux, and the two comparisons of built
  files with those 1.26.17 made run only with the image and numeric library versions that made them.
  Most numbers the tests check were worked out by hand or with another library, not taken from the
  app's own output.
- **The microscope software.** Check the reading was compared field by field with the vendor's software
  on real files, and every value matched:
  - LAS X Office, on a TCS SP8 file (1.26.18); then LAS X Office 1.4.11 on 21 images (1.26.23): 16 from
    two SP8 files (sequential scans and time series among them), a TCS SP5 file saved by LAS AF and a
    STELLARIS 5 file. Every value matched, except that wormscore did not read the SP5's objective and
    zoom (fixed in 1.26.23, below).
  - ZEN 3.15 (ZEN lite), on an LSM 880 file (1.26.19) and an idr0011 file (1.26.20).
  - NIS-Elements Viewer 6.10, on two Nikon files, a spinning disk with a Kinetix camera and a DS-Fi3
    z-stack (1.26.20).
  - OlyVIA 5.1, on an FV3000 bead file (figshare 11512431) and a FluoView 1.3 file (1.26.20); then on an
    FV3000 and an FV4000 file (1.26.24): every value matched, except that the FV4000's time zone was not
    shown (fixed in 1.26.24, below).
  - NIS-Elements Viewer, on five more Nikon files (1.26.24): an A1plus confocal, a swept-field camera
    file, a CSU-W1 spinning disk with _C. elegans_, and two old files saved by NIS-Elements 2.30. Every
    value matched, except that the old files' reporter wavelengths were not read (fixed in 1.26.24,
    below).

  The differences found were fixed: a UTC time shown without conversion (1.26.20), the SP5's objective
  and zoom (1.26.23), and the old Nikon files' wavelengths and the FV4000's time zone (1.26.24). Check the
  reading names where the vendor's software shows each value.
- **Bio-Formats.** [tools/bioformats_referee.py](../tools/README.md) compares wormscore's reading of
  each file with Bio-Formats' and prints every difference. On 12 of the dataset files below, 23 of
  their 28 images read the same. The other differences are things one reader lists and the other sets
  aside or flags, such as the wavelengths of a lambda scan or Leica colour tables against dye names.
- **The datasets' authors.** For files from 33 public datasets, wormscore's reading was compared with
  what the authors wrote about the acquisition: record text, paper Methods and figure legends (1.26.20).
  Where the file and the text disagreed, the file was checked and is followed. The datasets are:
  - Zenodo 4662053, 5602160, 7994589, 10666482, 12773657, 13752242, 15175309, 17235949, 18609221 and
    18851060.
  - figshare 8159180, 18130010 and 27638175.
  - BioImage Archive S-BIAD961, S-BIAD1480, S-BIAD1612, S-BIAD1687, S-BIAD1944 (two files), S-BIAD2252,
    S-BIAD2396, S-BIAD2548, S-BIAD3119, S-BIAD3345 and S-BIAD3899.
  - Nine datasets already among the sample files, idr0011 and figshare 11512431 among them.
- **Parity runs.** A project that has not run Scan data again reads its slide images and bleed-through
  control images as its own images were read: as 1.26.19 (`readers.as_before()`) for an inventory
  from before 1.26.20, as 1.26.20 (`readers.as_1_26_20()`) for one from 1.26.20. For 1.26.20 and
  1.26.21, the sample files were read with the released version and with the new one under that gate,
  and the two had to agree on every field:
  - 1.26.20: 289 files, no differences; an independent reviewer's run of 358 files in 5 marker
    settings, no differences.
  - 1.26.21: 360 files in 3 marker settings (GFP, YFP, mCherry) under `as_before()`, no
    differences. An independent reviewer's run of 423 files in 6 marker settings (GFP, YFP, mCherry,
    TagRFP, mNeptune2.5, BFP): released 1.26.20 against 1.26.21 under `as_1_26_20()`, and both
    under `as_before()`, no differences.

  With the new reading, every difference was in the cases the release meant to change. The images
  themselves are read the new way only by a new Scan data; the Build step then lists what changes
  for coded images, and images already scored keep their flat-field correction.

## 2. Which channel is the marker

The marker is the reporter channel that is scored and measured (`marker` in `config.json`). It is found
from metadata only. If not exactly one channel matches, the marker is UNRESOLVED and the image is
excluded.

### Leica

The active detectors of each sequential-scan step, in order, are the image channels. The marker is the
channel whose detector had:

- a configured excitation laser on (default 488 nm);
- an emission band starting in the configured range (default 490 to 530 nm);
- if set, the configured lookup-table color.

Brightfield is the transmitted-light detector. Current LAS X (SP8 3.5, Stellaris 4.4) writes for each
step only what differs from the image's master setting, so a step's detection band, averaging and
(where the step gives none) gain are taken from the master.

**Lifetime images.** A STELLARIS with TauContrast adds a channel of mean arrival times (channel type
MeanArrivalTime) to each photon-counting channel. These channels are set aside and never scored (from
1.26.20). LAS X FLIM keeps what it computed from a lifetime scan as series inside the scan's "FLIM
Compressed" folder. Zenodo 13752242's FLIM250523.lif has 29 kinds: Intensity, Fast Flim, Standard
Deviation, Phasor images, FlimDecayTime, FlimAmplitude, FretEfficiencyPercentage, ChiSquare and others.
From 1.26.21 they are flagged "lifetime result computed by LAS X (FLIM), not scored"; before, they were
flagged "0 detectors for 1 channels". Either way they were never scored. The channel types known to hold
measured light are PhotonCounting and PhotonIntegration, the only ones in the public files checked. No
file or document found lists the other types LAS X can write (for TauSense gating or separation, for
example), so an image with a channel of any other type is flagged with the type's name. Its channel
roles are kept: each of its channels has its own detector, while computed channels add channels beyond
the detectors, and such an image is set aside as above or left unresolved.

**Microscope model.** A file without a system type name (LAS AF, TCS SP5) was named "Leica". From
1.26.21 its model, which the file records as the scanner's SystemType ("TCS SP5"; Bio-Formats reads the
same field), is shown in Check the reading, Browse images and the Methods draft's table of images. The
microscope's name as the project uses it (flat-field sessions, settings groups, the results tables)
stays "Leica", so no session or group of an existing project moves. In Zenodo 13752242 one file
(Fig6c) is from a TCS SP5 with LAS AF and the SP5's argon, 561 and 633 nm lines, while the record's
text describes a TCS SP8X with LAS X; the file is followed.

**Objective and zoom of LAS AF files.** A file saved by LAS AF (TCS SP5) has no settings definition of
its own for each image, so before 1.26.23 its objective and zoom were not read ("not recorded in the
file"). LAS X Office 1.4.11 shows them from the turret's record (Objective "HCX PL APO CS 20.0x0.70 DRY
UV") and the scanner's (Zoom 2.4), and Bio-Formats reads the same records; wormscore now does too. The
definitions inside such a file's sequential block name a placeholder objective ("Dummy2") and zoom 1 and
are not used. In the sample files this changes 10 of 768 Leica images, all from a TCS SP5. A project
scanned before 1.26.23 reads its slide and control images as before until it scans again. After a new
Scan data the Build step says when a coded image's objective is now read, when its flat-field session
changes (choose the slide images again), and, for any reason, when a coded image no longer passes the
inclusion rules (an identity channel no longer found, say): a rebuild that keeps the codes would then stop.
The minimum objective magnification decides which images are coded: a coded image is not left out for it
later (an SP5 project scored at 20x is not stopped by its next build); the Build log says when such an
image is kept, and a rebuild with new codes applies the minimum to every image.

### Zeiss and OME-TIFF

The marker is the channel whose fluorophore, channel name or excitation wavelength matches the
configuration.

Brightfield is the channel recorded with transmitted light, or named BF, Brightfield, DIC, Trans,
T-PMT, T PMT, TL, or a transmitted detector named TD or TPMT, alone or with a number or track. "BF" and
"TL" must be the whole word: "BFP" and "TLR-4" are not brightfield, and neither is "td-Tomato".

If several channels match, for example a second fluorophore excited by the same 488 nm laser, and
exactly one of them names a configured dye (EGFP, GFP), that one is the marker.

If the file gives no objective name, the objective is written from its magnification, NA and
immersion.

The date is AcquisitionDateAndTime. A file without it has no date, even if it has a CreationDate.
Checked in 1.26.21 on 70 Zeiss files (11 public sample files and 59 files from one lab's LSM 800):

- 64 files have both dates, all saved by ZEN blue (2012, 2.3, 2.6, 3.1, 3.9). In each, CreationDate
  is within 0.5 s of AcquisitionDateAndTime. In the four whose planes were checked, the planes' own
  times start 0.2 to 2.3 s after it.
- 6 files have only CreationDate. Four are processing results (three named Airyscan Processing; in
  one, from ZEN 2.3, the planes have no real time): their CreationDate can be when the result was
  made, not when the image was taken. ZEN also shows a cropped copy's creation time as the time of
  the copy. The other two were saved by ZEN black, with no other absolute time in the file to check
  against and no time zone.

So CreationDate is not read. Such an image uses its microscope's only flat-field session, or the
average of its sessions (section 5).

### Nikon and Olympus FluoView

The same rules, using the channel name, dye name and excitation wavelength the file records.
Brightfield is the channel recorded as brightfield or transmitted light (Olympus detectors named TD).

- These files also record an emission wavelength, which counts only if `marker.emission_nm` gives a
  range (for example `[500, 550]` for GFP).
- The wavelengths are those of the channel's own record of the image (its filter's peak). In files saved
  by older NIS-Elements the [nd2](https://github.com/tlambert03/nd2) library loses that value; from
  1.26.24 wormscore reads it there itself (Exception_2.nd2's PSM_GFP channel: 488 nm excitation and 520 nm
  emission, as NIS-Elements Viewer shows it), so such a reporter is found. A filter cube's band (465 to
  495 nm, say) is a range, not a laser line, and is never read as one; nor is the cube named in the
  experiment's plan, which in one sample file is another than the image's own record. Of the 25 sample
  ND2 files wormscore reads, this finds the reporter in two (both old files with one 488 nm channel). A project
  scanned before 1.26.24 reads its slide and control images as before until it scans again.
- A Nikon model's name ("Nikon A1plus") is shown in Check the reading, Browse images and the Methods
  draft; the microscope's name as the project uses it stays as before ("Nikon Nikon A1plus"), so no
  settings group or flat-field session moves.
- Where NIS-Elements says Uncalibrated, Check the reading's Pixel size row, and the Methods draft's
  table, say "not calibrated in the file".
- Olympus numbers written with a decimal comma (`0,207`) are read as decimals.
- Colour (RGB) camera pictures are not used; `manifest.csv` says so in the file's note.

### Olympus `.oir`

Files of the FV3000, FV4000 and FVMPE-RS, read with [oirfile](https://github.com/cgohlke/oirfile). One
image per file. Each channel that was scanned has its dye name, its laser line and its detector in the
file.

- The marker is found by the same rules from the dye name (or the channel name if no dye was set), the
  wavelength of the channel's one laser line, and the dye's emission peak if `marker.emission_nm`
  gives a range.
- Brightfield is the channel whose detector is the transmitted-light detector (device `TD`), whatever
  its position.
- A multiphoton line (for example 940 nm) matches only if `marker.excitation_nm` lists it.
- The bit depth is the one the file states (10 or 12 in the FV3000 and FVMPE-RS files checked, 16 in
  the FV4000's).
- The date is the file's local time. The file does not record the stage position.
- A time the file writes with its own offset (an FV4000 in Asia: `2024-12-02T09:37:02.725+08:00`) is
  given on the microscope's clock with that offset from 1.26.24: `2024-12-02 09:37:02 (UTC+08:00)`. The day
  is the file's, as before. This holds for any format; in the sample files only `.oir` files write such a
  time (82 of 226 images). OlyVIA 5.1 shows Creation Time in the time zone of the computer it runs on
  (12/1/2024 8:37:02 PM in UTC-5), and Check the reading says so for such a file.

### ImageJ hyperstack TIFF

These files record pixel size and z-step but not which channel is which. They are used only if their
source in `config.json` has `imagej_tiff` with the channel order, for example
`{"channels": ["marker", "brightfield"]}`, and optionally the objective. That setting is copied into
`log.md` when the blind set is built. If the file has a different number of channels the image is
UNRESOLVED. Projections made later (names starting `MAX_`, `SUM_` and so on) are never used.

### What is flagged instead of guessed

Most of these are a flag in `outputs/inventory.csv`; files that cannot be read are listed in
`outputs/manifest.csv` with the reason.

**Any format**

- The reporter or identity channel is named in the file for a fluorophore of another colour (one
  excited by other laser lines, for example mCherry on the GFP channel). The channel keeps its role.
- A dimension wormscore does not use (the tiles of a tile scan, the wavelengths of a lambda scan,
  Airyscan phases): only its first entry is read, and Build warns how many such images are in the
  blind set.
- A Micro-Manager style OME-TIFF keeps its metadata in a `.companion.ome` file. Its pages are read as
  the planes, channels or time points that file gives them. Pages it does not place are flagged, and
  only the first is read.

**Nikon**

- A file with no pixel calibration reads as 1 um per pixel, which sets the display scale and the
  search for suggested cells. Build warns.
- `.nd2` files from before 2010 are listed as unreadable, with the way to convert them.

**OME-TIFF**

- A pixel size or z-step in another unit (nm, mm) is converted to micrometres. One in a unit that is
  not a length is not used, and the image is left out for having no pixel size.
- One file of a set that keeps each plane in its own file is flagged ("the metadata lists 5 planes,
  this file holds 1").
- Files written to the 2010 to 2015 schemas, and to `2016-DEV0` (a development build of Bio-Formats,
  whose names match 2016-06 for everything read here), are read like current ones.
- Files written to the 2008 schema describe their channels apart from the pixels. The channels are
  read where the file says which pixel channel each description belongs to. Where it does not, they
  are UNRESOLVED and flagged "the file does not say which channel is which"; the order of the
  descriptions is not taken as the order of the channels.

**Olympus `.oir`**

- A time series and a lambda scan are read at the first time point and the first wavelength. The
  lambda scan is flagged.
- A file that the list `matl.omp2info` next to it names as one area of several is flagged "one tile
  of a tile scan"; tiles are not joined.
- A scan stopped by hand ends inside a plane: that plane is left out and flagged, and so is a z-stack
  with fewer planes than were set.
- An image the Olympus software made from another (system name ending in "(Modified)", for example a
  projection) is flagged, and so is one whose size is not the scanned size, because its pixel size may
  not apply.
- A file with planes missing elsewhere is flagged incomplete and left out at Build.
- A file cut short, a line scan and an overview map without pixels are listed as unreadable with the
  reason. `.poir` archives are not read.

**Olympus `.oir`: a laser share recorded twice.** Some files record two values for a laser's share,
one in the image's settings and another in the first plane's record. The file records the share a
second time in both places (the value set in the software, before a neutral density filter).

- Where that second record agrees between the image and the plane, the image's share is used alone. It
  is then backed by three of the four records, it is the one Bio-Formats reports, and in series of
  one session the pixels follow it. This held in all 23 files checked.
- Evident's own viewer agrees: in the two files with a disagreeing plane record that were opened in
  OlyVIA 5.1 (an FV4000 file, imagesc 105684, and an FV3000 file, Zenodo 1490851), its Laser Intensity is
  the image's share in all four disagreeing values (for example 0.10% where the plane says 1.0%).
- Where a file has no second record or it does not agree, both shares are written in the settings and
  the image is flagged so it can be checked in the Olympus software.

### Other fluorescent proteins

`"marker": {"preset": "mCherry"}` replaces the GFP settings with those of another protein: GFP,
mNeonGreen, YFP, mCherry, TagRFP, mScarlet, mKate2 or BFP.

Each preset gives the laser lines that excite it, where a Leica detection band starts, an emission
range for files that record one (Nikon, Olympus), the dye and channel names microscopes write for it,
and its display color, from FPbase peaks. For example mCherry 587/610 nm: lasers 561, 587 or 594 nm,
band starting 575 to 625 nm, emission 595 to 645 nm. Any field given next to the preset overrides it.
Without a preset the GFP settings above are used, as before presets existed, so GFP projects build the
same blind set.

**A line near the preset's (from 1.26.21).** A widefield LED or a white light laser line can differ
from a preset's laser line (by 3 to 6 nm in idr0011: TagYFP at 508 nm, where YFP's lines are 514 and 515; mRFP at 590 nm,
where mCherry's are 561, 587 and 594). If no channel of an image matches the reporter's lines exactly
(a preset's, or the project's own), a channel whose excitation is within 10 nm of one of them is taken
as the reporter, but only if:

- its emission also fits: the recorded emission wavelength is in the reporter's emission range, or the
  Leica detection band starts in its range;
- it is the only channel that fits.

The image is then flagged ("... channel found by its emission and an excitation of 590 nm (3 nm from
the preset's 587 nm line)"), so the scan shows where this was used. The identity channel is matched
at its exact lines only: a coded image without one must not gain one after a new scan. GFP has no
emission range, so in Nikon and Olympus files it is matched at 488 nm only, as before; in Leica files
the detection band applies. Why 10 nm: within 10 nm
of any preset line, every preset protein is still excited at least 44% as well as at its peak (the lowest is TagRFP-T at 571 nm, 44.7%; before the review of 1.26.31 this read "at least 45%"). This was
measured on the FPbase excitation spectra of EGFP, mNeonGreen, EYFP, mCherry, TagRFP-T, mScarlet-I,
mKate2, CyOFP1 and mTagBFP2. mNeptune2.5's far-red lines (633 and 640 nm) are the exception; they
excite it at only 22% and 12% of its peak themselves. Images scanned before 1.26.21 are read as before
until Scan data runs again.

The reporter and identity channel can be chosen from these presets in Project settings, which writes
the same `preset` entries; a channel with its own settings is kept as it is. A change is written to
`log.md`. Once scoring has started, a change needs a reason, which is written with it. While a
second-scorer package exists the markers cannot change, since its images would no longer match the
project's.

### Identity channel

Optional. `"identity": {"preset": "mCherry"}` names a second marker that labels the cells
independently of the reporter being scored, such as a pan-neuronal or cell-identity marker. It is
found by the same rules, among the channels that are not the marker (the reporter is tested first, so
a channel is never both). If two channels match, the one naming a configured dye is used, otherwise it
is UNRESOLVED.

### Several identity channels

For multi-colour systems such as NeuroPAL (Yemini et al. 2021, Cell 184:272). `"identity"` may list up
to four channels. The first is the identity channel above (it may find the suggested cells); the
others are shown with it only.

`{"preset": "NeuroPAL"}` stands for TagRFP-T (pan-neuronal, shown white, the first), mNeptune2.5
(red), CyOFP1 (green) and mTagBFP2 (blue).

The other channels are found by the same rules among channels still unassigned after the reporter and
the identity channel, in the order listed. So CyOFP1, excited at 488 nm like GFP, takes the 488 nm
channel that does not name the reporter's dye. Each is saved for display only (`identity2/` to
`identity4/`), scaled per image like the identity channel, and is never measured. Projects with one
identity channel are built and shown as they were before several were possible.

## 3. Inclusion rules

Decided before scoring and applied without regard to genotype.

**An image is used if all of these hold:**

- its marker channel was identified;
- its objective is at least `min_objective_magnification` (when the metadata names one; a
  magnification written with a decimal, `63.0x`, is read whole). From 1.26.23 this is checked when
  images are coded: a coded image is not left out for it by a rebuild that keeps the codes;
- it has no more than `max_time_points`;
- its z-stack covers at least `min_z_extent_um` ((planes - 1) x step);
- its pixels could be read at Scan data;
- its file is complete. An OME-TIFF whose planes lie past the end of the file, or a set with a file
  missing, is incomplete: such planes would otherwise read as black;
- the file records a pixel size.

Each image left out is listed in `excluded.csv` with the reason. A file that cannot be opened at Scan
data (in use by another program) is listed as unreadable and the scan goes on.

**Other rules**

- **By name.** Images can be left out by file name with a per-source `exclude` rule
  (`{"match": pattern, "reason": text}`), for example a plate found to carry a different reporter. The
  reason is written to `excluded.csv`. Such rules should be set before scoring.
- **Identity channel.** In a project with an identity channel, an image without one is excluded too
  (`identity.required`, default true), so every scored image had its cells found the same way. With
  `required: false` it is kept, scored on the reporter alone, and marked in the key
  (`identity_channel_used`).
- **The same image in two files.** The same image saved inside two different files (identical pixels,
  found by a checksum of every pixel recorded at inventory) is coded only once; the other copy is
  listed in `excluded.csv`.
- **The same animal imaged again.** Images taken at the same stage position in the same file are
  treated as the same animal imaged again. Only one is counted: by default the one with more planes;
  the scorer can change this while still blind. If the scorer counts more than one, the summary warns
  and the Methods draft says how many animals counted more than once, instead of "Each animal was one
  image" (review of 1.26.31: the draft kept that sentence).
- **No signal is not a reason.** An image is never excluded for having no fluorescent signal: a
  missing cell is a result.

## 4. Blinding

### Codes and the key

Included images are shuffled with a random seed and numbered W0001, W0002, ... The seed and the
code-to-file key are written to `key/`, which the scoring app never reads. The scoring page receives
images, plane counts, pixel size, z step and quality questions, but no genotype, file name, path or
brightness number.

Re-running `prepare` keeps the same codes; new codes are refused once any score is saved.

A build also stops, before anything is changed, when:

- scores or a second-scorer package exist but `key.csv` is not in the key folder. Without the key it
  would assign new codes, and the saved scores would belong to other images;
- an image file it has to read cannot be found.

### A build that fails

A build makes its coded images in `blind_building/` and puts them in the place of `blind/` in one step
when all are made; the key and the tables are written after that.

- **It fails midway** (an image that cannot be read, a full disk): the blind set, the key, the scores
  and the drafts are left as they were, the Build log says so, and the build can be run again. The
  same holds for **Add new images**, which then adds nothing.
- **It is cut off by the computer shutting down:** it leaves `blind_building/`, which the next build
  removes.
- **It is cut off in the moment of the exchange:** it can leave the blind set as `blind_previous/`
  (the next build or the scoring page puts it back), or, for Add new images, codes in the key whose
  images are not yet in `blind/` (Add new images then says so; "Rebuild, keeping the current codes"
  makes them).

A new image never gets a code that has a saved score or outlines. There is no resume: a build that
failed is run again from the start. A rebuild therefore needs free space for a second copy of the
blind set while it runs.

### Counts by genotype

Between Build blind set and Unblind no page and no log gives a number of images by genotype, or a number that depends on a
rule: not the Scan data step, not the scan's log, and not Project settings, where the counts are worked out as a rule is typed.
When images are added, such a number changes by the added images alone and gives their genotype away. Up to 1.30.1 Project
settings still gave them.

### Drafts, cached pictures and other windows

- Unsaved answers are kept per code in `scoring_drafts/` (the same fields as a score, no genotype or
  file name) and deleted when the score is saved. Drafts are never read as scores and do not lock the
  codes. An image whose saved answers were changed and not saved again is marked in the scoring list and named before
  Unblind, in `summary.txt` and in `log.md`; the results use the saved answers. A draft that says what is saved is not kept.
- New codes set any drafts aside (`scoring_drafts/superseded_<time>.json`), so answers typed for an
  old code never open on the image that now has that code. So does a rebuild after which any code shows another image.
- Images are fetched at addresses that name the project and the build, so a picture cached from
  another project or an earlier build is never shown.
- Each scoring window sends its project's ID with every request, so a window left open from another
  project cannot save into the one being scored.
- It also sends a short name for the criteria, the channels and the build it was loaded with. Once one of them changes, nothing more is
  saved from it, and it loads the new ones. After a change of the criteria, answers and outlines that were not saved can be kept, and
  go with their neuron: the lists the neurons had are in `scoring_drafts/neurons_of_open_pages.json`, also for a wormscore that was started
  again. From a window with another list (changed by hand, or by another version), and from one of a version up to 1.30.1, nothing is
  taken. After a new build they cannot be kept, whether or not this image's picture changed: only a draft made before opens again.

New codes are given only while nothing is scored and no second scorer has a package: their scores are checked against the
codes and images of the package, so with new codes they could not be imported.

### Image files that changed after the build

At each scan, the checksum of the pixels of every coded image is compared with the one it was coded from. The scan before has it
as long as the file is the one of the build; once the file changed, `key/coded_pixels.csv` keeps it through every scan, until a
rebuild. `key/replaced_images.csv` lists the images that differ, and is there only while one does. A coded image whose place holds
other pixels, or whose pixels are now found under another name, is one of these. Add new images leaves out a file with the pixels
such an image was coded from (`excluded.csv` gives the reason): with a code of its own the same animal would count twice.
A file saved again with the same pixels, or a file that only got more images, is not. Where the coded pixels' checksum is not
known (the changed file was already scanned with a version up to 1.30.1), the file's own checksum decides for a file that holds one image, and nothing is said for a file that holds several.
The Build step, the scan's log and `log.md` give the number of such images and never which ones: to whoever renamed two
files, the codes would tell their genotypes. A rebuild, and Add new images for the files it adds, first read each file's checksum once
more and stop when one is not the file the last scan read: the pictures come from the files as they are, everything else from the scan.
The first build does not read them twice. It compares their size, their date and their number on the drive with what the scan saw
(`outputs/scanned_files.csv`). In a project that was copied every number is new, so a number only counts when it is another file's.
A rebuild that keeps the codes also stops when the scan found such images, because a score, an outline and an unsaved answer
belong to the picture they were made on: while the project is scored blind as soon as any image has one or a second scorer has a package,
whichever images it is (an answer that changed on saving an image would tell that it is one of these), and after Unblind when one of them
has. Unblinding uses the genotypes from the build, names the images in the summary and marks them in merged.csv
(`file_holds_another_image_now`).

A version up to 1.30.1 could build from files that had swapped names since the scan. A rebuild therefore compares each picture with the one
it replaces. When it is another image though the file is the one that was scanned and shows the same channel, the log gives the number of
such codes, `key/made_on_another_image.csv` keeps the scores given since the build before and the outlines, and unblinding names those
images until they are scored, and their outlines saved, again (merged.csv, `made_on_another_image`). Outlines have no time. They are measured
once more on the picture there is now: those that give the saved numbers were made on it and are not in the list. With a flat-field
correction, which changes pictures too, this is not compared. Scores given before the last build are not in that list: whether that
build changed a picture is not known.

### Images added later

Images imaged later can be added with `prepare --add-new-images` (or **Add new images** in the app's
build step once scoring has started).

- Only images not yet in the key are coded. Their codes continue after the highest existing code,
  shuffled among themselves with a new seed (kept in `key/`).
- Existing codes, blind images, settings-group letters and display ranges are not changed, so images
  already scored look exactly the same. A new microscope gets its own ranges. A later rebuild that
  keeps the codes keeps those ranges, the settings-group letters and `added_on` too.
- Adding refuses to run if any coded image would be dropped.
- Which codes were added, and when, is recorded only in the key (`added_on`), and the draft Methods
  text reports each added batch.
- While the project is scored blind, the app and `log.md` say how many images were added, and nothing about their folders, microscopes or
  imaging days, nor whether the genotype rules fit them: the added codes are the last ones, so any of these could tell a code's genotype.

Limit: the scorer can tell which images arrived later. If a later batch is all one genotype, blinding
is weaker for it, so mix genotypes in each batch where possible, or add all images before scoring
starts.

### Browse images

Optional, from the home screen or `wormscore browse`. A separate viewer, served by its own local
server, shows images with their file name, genotype and acquisition settings, and measures regions on
screen without saving them.

**Before the blind set is built** it reads each scanned image when it is opened, with the same code
that builds the blind set, and keeps the last three in memory only (nothing is written to disk). The
Standard range is the same as in scoring. Enhanced uses the build's formula (median to 99.9th
percentile of the projection) on that image alone, because the per-microscope range does not exist
yet.

Each image opened before the build is recorded once per session in `outputs/browsed_images.csv` (time,
session, genotype, file, location), with one `log.md` entry per session. The next build's log entry
and the Methods draft (a sentence and a "Before coding" row of the ARRIVE table) give the number of
images viewed.

**From Build blind set until Unblind** it refuses to start, and refuses every request: that is, while
the project has a key that is not the one its last unblinding saw (also again after a rebuild or added
images), and in a second scorer's package. Unblinding records the key's SHA-256 in
`outputs/unblinded/key_sha256.txt`; browsing opens only while `key.csv` has that checksum and `log.md`
records no Build or Add new images after the last unblinding. Before the review of 1.26.31 the lock
compared file modification times, which a copy or a touched file can change. Projects unblinded before
that keep the time comparison until they are unblinded again.

**After unblinding** it lists the coded images from the key with their saved scores, and the images
that were left out. From 1.27.0 a project scored with an early version, which keeps its scores in
`scoring/scores.csv` only, shows them too, and a coded image whose `blind/` folder was deleted is read from
its original file as images not in the blind set are.

The scoring server is unchanged and still never receives genotypes or file names. Projects that are
never browsed produce the same files as before.

**All metadata (1.27.0).** From an image's details, a page lists every metadata field the reader gets from
the original file, read when the page is opened (only metadata, never a pixel plane; nothing is written). It
uses the same reading as Scan data (`readers.images_in`) for wormscore's summary, and the vendor locations of
Check the reading (`checkreading.VENDOR`) for where each value is shown. The fields, by format, are taken from
the same objects the reader uses:

| Format | Fields listed |
|---|---|
| Leica `.lif` | the image's element of the file's XML: its description, channels, dimensions and the attachments with the confocal settings (a series nested in it is left out, as the reader does). Leica records that keep a name in one attribute and its value in another (`Identifier`/`Description` with `Variant`) are listed by that name |
| Zeiss `.czi` | the file's metadata XML (one for every scene) |
| OME-TIFF | the OME-XML of the file or of its companion file, with only this image's `Image` element (found as the reader finds it); `OriginalMetadata` annotations by their own key and value; then the first plane's TIFF tags |
| Nikon `.nd2` | the nd2 library's text info, attributes, metadata and experiment, and the first frame's metadata for this stage position |
| Olympus `.oib`/`.oif` | every section of the main settings file |
| Olympus `.oir` | the file's XML blocks (file info, image, annotations, colour tables and others), and the properties of the first frame |
| ImageJ TIFF | the ImageJ metadata and the first plane's TIFF tags |

A value longer than 4,000 characters (a base64 thumbnail, a colour table) is cut and says so; a file with
more than 50,000 fields lists the first 50,000. The page and its text file (served with its file name) are
sent only by the Browse server, after the same lock check as every other Browse request.

**Imaging settings report (1.27.0).** A page (and CSV) made from the project's records, not by reading the
files again: `outputs/inventory.csv` (what Scan data read from each file), the key and
`key/settings_groups.csv` (codes, genotypes, groups) and, after unblinding, `outputs/unblinded/merged.csv`
(counted: usable, counted for its animal and not left out by a later exclusion rule, as Unblind counts) and
`outputs/auto_measurements.csv` (the brightest spot's saturated pixels). Before the build, images that pass
the inclusion rules are grouped by microscope and settings text as Build groups them, numbered S1, S2 in the
order Build would give letters. For each group, a value is shared when every image has it; otherwise its range
is given (numbers) or its values listed, and for numbers also by genotype. The reporter's settings are split
into their parts as Check the reading names them (`checkreading.reporter_parts`), scan settings by kind (scan
speed, pinhole, accumulation). Zoom is shown with two decimals, rounded half up, as `readers.leica_images`
rounds it since 1.26.25 (an older scan's 1.40658585923625 reads 1.41). A value an older scan did not record is
"not recorded at Scan data (scanned with wormscore X)", the version taken from inventory.csv's `scanned_with`
or, before 1.26.20, from the last Scan data entry in `log.md`; one the files do not hold is "not recorded in
the files". Hidden repeats are not listed (the page says how many). It is refused, like Browse, from Build
blind set until Unblind and in a second scorer's package, and the scoring server has no route to it.

### Open image

Optional, from the home screen or `wormscore open FILE` (1.28.0, `single.py`). The Browse viewer for one
microscope file without a project. The file is read with `readers.images_in` and the default (GFP) settings,
as Scan data reads it; each image in the file is one item, read when opened with the same code as Browse
images before a build (no flat-field correction, Enhanced from that image alone), and nothing is written.

The channel shown is the one the user picks when the file has more than one fluorescence channel (the GFP
reporter, if found, is offered first); otherwise the only fluorescence channel. Its label and colour come from
the preset whose names match the channel's name (mCherry, YFP...); a channel matching none is drawn white
under its own name. Suggested cells use the default measurement settings.

**Blinding.** On opening and on every request, the file is checked against the projects on the home
screen's list: a project counts when the file lies inside one of its image folders (the folder read, or the
original it was copied from). While any such project is scored blind (Browse would be refused), the file is
refused too. Otherwise each image viewed is recorded once per session in that project's
`outputs/browsed_images.csv`, with the genotype from its scan (or from its genotype rules, for a file not yet
scanned) and a session ending "(Open image)", and one `log.md` entry; after unblinding, images in the blind set
are not recorded, as in Browse. The Build log and the Methods draft then name Open image, and say "file names
visible" when every view was made with it (Browse images also shows genotypes). A project not on the list
(eight most recent) is not checked.

### Hidden repeats

Optional (`reliability.repeat_fraction`, off by default). When coding, this share of each genotype's
images (at least one per genotype) is chosen at random and coded a second time, mixed in with the
rest. Re-scoring a subset of images lets a scorer check their own consistency (suggested by Bijwadia,
Morton and Meyer 2021, JoVE 62894).

- Each repeat is placed at least 15% of the set away from its original in code order (the order of
  the scoring list), counted in whole codes: 15% of the number of codes, rounded to the nearest whole
  number and at least 2 (so 6 codes in a set of 42, 14.3%). The 15% is the app's own choice. If a small
  set cannot fit them that far apart, Build places them as far apart as they fit and warns with the
  distance reached, which `log.md` records.
- Only images that are counted by default and have no other image of the same field are chosen, so a
  repeat shows no "same stage position" note or different default. Its blind files are byte-identical
  copies of the original's apart from the code in `meta.json`.
- Which codes are repeats is recorded only in the key (`repeat_of`); the log gives only their number. Until 1.32.1 the lines shown
  while the blind set was built named each code except the repeats.
- Display ranges are computed from originals only.
- Re-running `prepare` keeps the same repeats; adding images adds none. The draft then says that their share is of the set
  as it was first built, and gives the number of images included now.
- Repeats are never counted in any result, and are counted apart from images wherever wormscore says how many images something
  is true of (scores saved after Unblind, for example). At unblinding, `reliability.csv` compares each scored
  repeat with its original (see section 8).

Limit: someone who opens `blind/` and compares files can find the repeats, as they can find any other
information there, and `outputs/auto_measurements.csv` has no row for a repeat; score only through the app.

### Second scorer

Optional, made from the app or with `export-scorer`. The project owner makes a package for another
person after the blind set is built.

**What is picked.** A share of each genotype's included images (chosen by the owner from 1 to 100%, at
least one per genotype) is picked at random with a seed that is not stored, together with the hidden
repeats of the picked images. They are put in a new random order, with each repeat kept apart from its
original (the same 15% rule). In a package too small for that, a repeat is placed wherever it fits,
without a warning.

**What the package holds.** It is an ordinary project folder with only those `blind/` folders and a
`config.json` holding the scoring criteria, the marker and display settings and the region measurement
settings. It has no `key/`, `outputs/`, `log.md`, `scoring/`, image sources, analysis plan, file
names or checksums (repeats are byte copies of their originals, so a checksum list would show which
codes are repeats). Its scoring list follows the package's own order. Scanning, building and
unblinding are refused inside a package.

**What the owner keeps.** The owner's project keeps the selection, the order and a SHA-256 checksum of
every file of every packaged code in `scorers/<id>/package.json`, and `log.md` records the scorer's
name, the share and the number of images.

**Import.** When the package comes back, import refuses it unless:

- the package ID was made in this project;
- the scoring criteria (their answer fields and allowed answers) are unchanged on both sides: the
  project's, and the package's own `config.json` as it is now (before the review of 1.26.31 only the
  fingerprint stored in the package was compared, so criteria edited in the package passed);
- the packaged images and the project's own images match the checksums (files that a computer's file browser leaves in a folder,
  such as `.DS_Store` and `Thumbs.db`, are passed over);
- no codes were added or removed;
- every column and answer of `scores.csv` comes from the form;
- nothing in the package is a link.

Scores saved on the scoring page are checked the same way (review of 1.26.31; they were stored as sent):
every answer must be one the scoring criteria allow (a side may also be "unknown", which is saved while neither side is pressed),
or the save is refused with a message and nothing is written. The answer to a per-neuron question that
the neuron's call skips is cleared on saving, as the page clears it, and a draft restored on the page
hides and clears such questions again. At unblinding, such an answer left in older scores is not
counted: the neuron is "not assessed" for scale and count outcomes, and "(not answered)" in
`question_answers.csv`.

Findings of the 1.26.31 test audit, reproduced and fixed:

- A second scorer's `scoring/` folder that is a Windows junction (not a symbolic link to Python) is
  refused like a link.
- When a rebuild that keeps the codes builds coded images from other channels than before (a newer
  reading names another channel the reporter), the Build log and the Build step give their number only;
  the codes are written to `key/channels_changed.csv`. The log named the codes, and `log.md` is open to
  the scorer: a reading changes for one file format, so those codes are one microscope's images, which
  can stand for a genotype.
- A save to the scoring server must name its project (`X-Wormscore-Project`), as every request of a
  loaded scoring page does; a save without it is refused (it used to be accepted).
- Browse images draws NeuroPAL's extra identity channels in their colours (it drew them white: its
  settings did not include them).
- `duplicate_preference` picks the same copy at Scan data and at Build: the copy whose path contains the
  earliest listed text, then the one that has a code, then the shortest path (Scan data took any listed text).
- With flat-field correction, a corrected value above 65535 (what a coded image can hold) is clipped as
  before, and is now also counted as saturated.
- A settings error during an interim look (or any home-page request) is reported instead of dropping
  the connection.

Five smaller points fixed in the review of 1.26.31:

- **Records and the first score.** `log.md` times are to the minute, so a setting saved after the first
  score in the same minute read as recorded before scoring. The scoring page writes "first score: score
  form locked" just before the first score; once scores exist, no record after that section counts as
  set before scoring. Projects scored before that section existed are read by the minute, as before.
- **"10X".** An objective written with a capital X (as Leica writes it) was never below the minimum
  magnification. It now is, for images coded from now on; coded images keep their codes, and the Methods
  draft counts them as before (kept below the minimum).
- **Regions outlined before the dim cutoff** have no noise measurement. They were reported as "robust SD
  0"; the summary and the Methods draft now say they were outlined before the cutoff was set.
- **"After N images had been scored"** in the Methods draft counted hidden repeats as images; it now counts
  the images and names the repeats apart. The share of repeats it gives is the one the build used (from
  `log.md`), not the current setting.
- **summary_by_genotype.csv** counts every usable counted animal, also those with a neuron uncalled that
  penetrance leaves out; it now has an `animals_with_a_neuron_uncalled` column (only when there are any)
  and the summary says so.

Only the scoring files are copied, to `scorers/<id>/scoring/`; the owner's `scoring/` is never
written. The Methods draft gives both the package's size and how many of its images the second scorer
scored (it gave the package's size as the number scored before the review of 1.26.31).

Limits: the owner knows the results if the package is made after unblinding (the images are still
picked at random, and the Methods text says when the second scorer scored); and the second scorer is
trusted to score alone and not to compare raw files.

## 5. Images shown

### Display ranges

For each image the marker channel is saved plane by plane and as a maximum-intensity projection (each
pixel takes its brightest value across planes), with exact recorded values. Display is linear with three
fixed ranges per microscope, the same for every image from that microscope:

- **Standard:** 0 to the detector maximum (for example 255 for 8-bit, 65535 for 16-bit).
- **Enhanced:** from the median, over images, of each image's median projection value (typical
  background) to the median, over images, of each image's 99.9th percentile (typical bright spot).
  Computed once over all included images of both genotypes from that microscope, so it depends on
  which images are in the set; images added later to an existing key keep their microscope's range.
- **Extra bright** (called Faint up to 1.31.0; the files still say `faint`): the same with the 99th percentile as the top. A small bright cell sets the 99.9th percentile, so
  Enhanced can be nearly as wide as Standard (on the four real worms of the demo it ended at 57,617 of 65,535), and a
  dendrite then stays black. "Too wide an intensity range results in 'faded' images that lack details" (Schmied et
  al. 2024). Bright cells all look equally bright in Extra bright, so it is for finding a dim cell, not for judging its brightness. The
  99th percentile is wormscore's own choice. The view shown when a score was saved is recorded with it. While scoring, the next
  image opens on Enhanced again, so that no image is judged on Extra bright by oversight. An image whose answers were given on
  Extra bright opens on Extra bright, so that a note added later does not record them as given on Enhanced.

A blind set built before 1.29.0 has the first two ranges only, also after it is built again with its codes or
images are added, so every image of a project was scored with the same choices.

Images are drawn at a common physical scale (`display_um_per_px`) so microscope zoom does not change
apparent cell size, in a frame `frame_px` screen pixels wide (940 x 0.20 um = 188 um by default) that
fills the window at 1x. **Limit:** an image wider than the frame (or taller than the frame's height in
the window) makes the canvas larger, and the page shrinks it to fit the window, so that image is shown
smaller than the others: a 1024-pixel field at 0.6 um per pixel (614 um) appears about a third of the
common scale. The Methods draft counts the coded images wider than the frame and says so (review of
1.26.31; height depends on the window, so it is not counted). Raise `frame_px` before Build if the
fields are wider.

Brightfield (middle plane, contrast-stretched per image) can be overlaid; it is never measured.

### 3D view

The 3D view turns the stack about the vertical axis and tilts it about the horizontal axis (each -60
to +60 degrees in 5-degree steps; 0 and 0 is the maximum projection).

- Each screen pixel is the brightest value along the turned line of sight, with z stretched by z step
  / pixel size and up to 6 planes blended in between neighbouring planes. This is close to Fiji's 3D
  Project with brightest point, interpolation on and interior depth-cueing set to 0 (Fiji's default is
  50%, which dims deeper points); Fiji z-scales the whole stack instead of blending planes. Before the
  review of 1.26.31 this read "the same as Fiji's 3D Project".
- It uses the same fixed display ranges and has no depth cueing, which would change apparent
  brightness.
- It is drawn in the browser from the planes already shown, and is for viewing only: nothing is
  measured or saved from it, and regions are drawn on the projection or a plane.
- Images over 1.5 million pixels are turned at half size (each pixel the brightest of 2 x 2) to stay
  quick.

In the projection and in 3D, the line under the image shows the plane that holds the brightest
point under the cursor (only where the image is lit), and a double-click there opens that plane. It
shows a plane number, never a brightness value.

### Identity channel

Saved plane by plane and as a projection for display only, as 8-bit images, each image scaled on its
own from the median of its projection (background) to its 99.9th percentile
(`display.identity_contrast_percentiles`).

It is scaled per image on purpose. It is only for finding the cell, and if its brightness differed
between genotypes a fixed range could hint at the genotype. The scoring page receives no identity
brightness numbers.

The scorer can show the reporter, the identity channel or both (keys 1, 2 and 3), each in its own
color, added together: the reporter in its preset's color (green for GFP) and the identity channel in
magenta (or green when the reporter is magenta), so a cell with both looks white. The 3D view turns
and tilts the identity channel with the reporter, each channel keeping its own brightest point along
the line of sight.

### Bleed-through check

Optional, for projects with an identity channel. Light from one marker recorded in the other channel
cannot be told apart from real signal in two-marker images, so it is measured on single-label controls
imaged at the project's settings (Bolte and Cordelieres 2006, J Microsc 224:213, p. 218). Jost and Waters (2019,
J Cell Biol 218:1452) estimate the bleed-through as the slope of a regression on a single-labelled control
imaged with the same settings; that the slope here goes through the origin is the app's own choice.

For each control image, over every plane:

1. The background of each channel is its median.
2. Pixels with signal are those in the labelled channel above background plus half the range to its
   99.9th percentile. Pixels at either channel's highest value in that image are left out: saturated
   pixels when the image has any, otherwise its brightest few (the image's own maximum is used, not the
   detector's saturation value).
3. The bleed-through is the least-squares slope, through the origin, of the other channel above its
   background against the labelled channel above its background, as a percentage.

The project's value is the median over control images (`outputs/bleed_through_identity-only.csv`,
`..._reporter-only.csv`). Identity-only controls give the share of identity light added to the
measured reporter; reporter-only controls give the share of reporter light in the identity channel.
Values are reported, never subtracted.

**What is checked, and the limits** (review of 1.26.31):

- **Settings.** Each control image's microscope and settings text (as Scan data reads them) are compared
  with those of the project's scanned images (`outputs/inventory.csv`), which is what makes a settings
  group. The CSV says `same`, `different` or `not recorded` for each image. The Methods draft says the
  controls were taken at the same settings only when every one matches; otherwise it gives the number
  that do not, or says the files do not record their settings, in brackets. Before, it always said
  "taken at the same settings", unchecked. A result measured before this check asks the author to say.
- **Low signal.** At low signal the slope is biased: the median background of few discrete counts and
  the noise in the labelled channel both pull it. In simulated photon-count images with a true 2%,
  signals peaking at 5, 20, 100 and 1,000 counts read 9.0%, 5.4%, 2.7% and 1.9%
  (`tools/review_simulations.py bleed`). The median signal of the labelled channel above background is
  recorded per image; when the median over images is below 100 grey levels (the app's own limit), the
  Methods draft says so in brackets.

**With several identity channels** (NeuroPAL), identity-only controls are also fitted jointly. All the
identity channels label the same cells, so a slope against one alone also picks up the others' light.

- Over pixels with signal in any identity channel (saturated pixels in any channel left out), the
  reporter channel above its background is fitted to every identity channel above its background
  together, by multiple least squares through the origin. Each coefficient is that channel's
  bleed-through.
- The channels can only be told apart where their patterns differ (NeuroPAL's color code differs
  between neurons). An image whose largest uncentred variance inflation factor is above 10 is left out
  of the joint fit and counted. The factor is computed from X'X scaled to a unit diagonal, as suited
  to a fit through the origin (Belsley 1991, Conditioning Diagnostics, pp. 28-29). A largest VIF above
  10 is a common sign of collinearity for the usual centred VIF (Kutner et al. 2005, Applied Linear
  Statistical Models, p. 409); Belsley (p. 28) calls such cut-offs ad hoc. Using 10 for the uncentred VIF
  is the app's own choice.
- The project's values are the medians over the remaining images (columns `joint_<channel>_pct` and
  `joint_max_vif` in the same file). The single slope above is still reported.

### Gut autofluorescence check

Optional, after unblinding. _C. elegans_ gut granules fluoresce across the spectrum, brightest with a
DAPI-type filter set (Coburn et al. 2013, PLoS Biol 11:e1001613), and also in green, where they overlap GFP
(Pincus et al. 2016, Aging (Albany NY) 8:889). Before the review of 1.26.31 Pincus et al. was cited for "brightest in blue" too; that is
Coburn et al.'s finding.

It applies to images that recorded a channel the project does not use as the reporter, an identity
channel or brightfield (a channel named DAPI, Hoechst, blue, BFP, CFP, 405 or UV is preferred). It is
meant for a channel with no label, but wormscore cannot know that a channel carries none (a BFP or CFP
channel may be labelled), so the Methods draft asks the author to confirm it; before the review of
1.26.31 it said the channel "carries no label". Each counted image's saved outlines (or, without
outlines, its first suggested cell) are measured in that channel:

- without filtering, so the noise is not shrunk;
- in the plane where the region's unfiltered reporter mean is highest and the planes either side (to
  allow for a depth shift between colours, which is not measured). The measurements in section 6 pick
  their sharpest plane from the median-filtered mean, so the two can differ by a plane; the Methods
  draft says so;
- as signal to noise = (mean in the region - median of the background ring) / robust SD of the ring
  (1.4826 x median absolute deviation), the ring as in section 6;
- keeping the highest of the three planes.

A region at 3 or more is flagged "possibly gut autofluorescence". Flags are reported
(`outputs/unblinded/autofluorescence.csv`, `log.md`, the Methods draft, by genotype; and in Browse
images, per code), never used to change a call or leave an image out.

The check runs only after unblinding, because autofluorescence differs between strains and ages, so a
flag per image could hint at a genotype while scoring.

It keeps a checksum of what each image was checked from: its genotype, its outlines and its first suggested cell as the build
measured it. When one of them, or which images are in the results, changed since, the summary, the Methods draft and the home page
give none of its numbers and ask for it to be run again, and Browse images says so for the codes concerned. It is not run again by
itself, because it reads the original image files. Of a check made by 1.30.1 or before, only a region that is gone, an image no
longer in the results and another genotype can be told.

### Flat-field correction

Optional, set before scoring. The light can be uneven across the field, and lamp or laser power can
change from day to day. With the correction on, Build blind set corrects the
reporter channel of every image before anything is shown, suggested or measured, using images of a
uniform fluorescent reference slide taken at the project's settings in each imaging session.

An imaging session is one microscope, settings, objective and zoom, and one acquisition day from the
metadata. From 1.26.25 a Leica zoom is read to two decimals, as LAS X shows an SP8's (one decimal for a file
saved by LAS AF): the file's many decimals differ
between images taken at one zoom (a TCS SP5 recorded "3" as 2.99875 and 2.99879 in one session), which put
each in a session of its own. A project scanned before reads its slide images as then until it scans again,
and the Build step says when a coded image's session changes. Nikon and Olympus dates, written in the computer's locale, are read in the common forms, US
month/day first; a date that can only be day first (a day above 12) and is written with AM or PM, or
with no time, is read day first when Scan data was run with 1.26.18 or later (the day is then in `inventory.csv`, column
`acquired_day`). Slide images are read by the same rule as the project's images. Leica files have a
date from 1.26.18: the series' start time, which LAS X shows as Start Time, in the time zone of the
computer that ran Scan data. Leica slide images are read with their date only once the project's
images have theirs (a Scan data with 1.26.18 or later). Zeiss, the FV3000 software 2.x and some
OME-TIFF write the time in UTC (ending in Z); from 1.26.20 it is given in the time zone of the computer
that ran Scan data, as OlyVIA shows it, so an evening session keeps its day. A time written with its
own offset (older FluoView, most `.oir` files) is the lab's clock and is given as written, from 1.26.24
with that offset shown in brackets, `2024-12-02 09:37:02 (UTC+08:00)`; the day is the same. Slide images are read this way
only once the project's images are (a Scan data with 1.26.20 or later); an image already scored keeps
the session it was scored with. For a Zeiss laser scanning microscope the zoom is the scan zoom, from
1.26.20 (before, every image read as zoom 1); slide images are read with it once the project's images
are, and an image already scored keeps its session.

    corrected = (raw - dark) / flat x factor + mean(dark)

- **flat:** the session's slide images, each averaged over its planes, then averaged together, less
  the dark image, smoothed with a Gaussian (sigma 2% of the shorter side, at least 2 pixels) and divided
  by its mean.
- **factor** (only with "between sessions"): the median slide brightness over that microscope's
  sessions with the same settings, divided by this session's.
- **dark** (optional): images taken with the light off at the same settings, median over images.
  Without them the camera offset is taken as 0, and the Methods draft says so. Dark images are matched
  to a session by microscope and settings; a session with none at its settings (or of another size) is
  corrected with an offset of 0. The Methods draft says for how many sessions dark images were
  subtracted; before the review of 1.26.31 it said they "were subtracted" whenever a dark folder was
  given.

**Slide images that cannot be used** are left out with the reason: more than 0.1% of pixels at the
detector maximum (counted over every plane of the image), another size than the session's other slide images, or a flat below 20% of its mean
anywhere (the slide did not fill the field).

**Nothing that can be worked around stops the build.** Each fallback is a warning in the Build log and
`log.md`, the `flat_field` column of `key.csv` and the Methods draft. The pattern of light across the
field changes little unless the microscope is realigned (UCSF Center for Advanced Light Microscopy, "How
to acquire flat-field correction images", https://calm.ucsf.edu/node/206: "these images are pretty stable
if you don't realign your microscope"). The same note asks for separate flat-fields for each objective and
channel, so the fallbacks below to another objective or any session of the microscope are the app's own
choice, as is adding mean(dark) back after the division (it keeps values near the raw scale). An image
without slide images from its own session uses slide images of the same size from the same microscope:

- from sessions at the same settings if there are any; otherwise from sessions with the image's
  objective and zoom; otherwise from any session of that microscope;
- among those, the nearest day's if the image has a date; for an image without a date, the average of
  those sessions (or the one session, if there is only one).

Its light across the field is then corrected, its brightness between sessions is not. The Methods draft
says which slide images stood in (the nearest day's, the one other session's, or an average of several
sessions, and whether at other settings); before the review of 1.26.31 it said "the nearest session" for
all of them. An image with no usable slide images at all is used as recorded. Images with no acquisition date (ImageJ TIFF, Zeiss
files without AcquisitionDateAndTime, and Leica LIF scanned before 1.26.18 or without time stamps) use the
microscope's only session directly.

**What is recorded.** Pixels at the detector maximum are found on the raw stack and stored per image
(`saturated.png`), so `saturated_px_mip` still counts them. Raw files are never changed. Each
session's light range and factor are in `outputs/flat_field/sessions.csv`, `log.md` (at each setting
and each Build, with checksums of the slide images and the measured correction) and the Methods draft.
`key.csv` gets `imaging_session`, `flat_field` and `session_factor`.

**Slide images added later.** Slide images for later sessions can be added at any time, also after
scoring began. Sessions in use are not changed, and a new session's factor brings it to the level its
microscope's sessions were brought to, so every coded image keeps the planes it was scored on.
Starting again or turning the correction off would change images already scored, so those wait for
nothing to be scored (and no second-scorer package to exist). Projects without the correction are built
as they were before it existed.

**A rebuild after scoring began** (or once a second-scorer package exists) that keeps the codes
corrects each coded image as it was corrected when it got its code: with the slide images the
project had then. Each build records the session of each code in `key/flat_field_sessions.json`, and
`key.csv` records the correction in words (`imaging_session`, `flat_field`, `session_factor`). Slide images added
since are used only for images added after them (**Add new images**), so an image scored with the
nearest day's slide images stays so, and `log.md` says how many images were kept this way. Before
scoring, the same rebuild uses every session.

If a coded image cannot be corrected as recorded (the setting was removed from `config.json` by hand,
`key.csv` has no record, or a new scan reads the image's settings or day differently), the build uses
the setting as it now is and writes a warning with the number of images to the Build log and
`log.md`; it is not stopped.

## 6. Measurements

Each plane is also kept median-filtered (3 x 3 pixels by default), so a single hot pixel or a one-pixel scan streak cannot become a
peak. Only the peak and the choice of the sharpest plane use the filtered planes; every mean, background and sum is of the unfiltered
image. Until 1.32.1 the Methods draft said that each plane was median-filtered and did not say that the values were not: on a real cell
of 5 um^2 the mean of the filtered plane is 8% lower. The Methods draft gives the filter size and ring that the last
Build wrote to `log.md`; if `config.json` says otherwise at Unblind, it adds a note, since outlines saved
after the change were measured with the new values (before the review of 1.26.31 it gave config.json's
values). For each region:

| Measure | Definition |
|---|---|
| peak_filtered | brightest filtered pixel in the region across all planes |
| mean_mip | mean raw value in the region in the projection |
| best_z | plane where the region's filtered mean is highest (sharpest plane) |
| mean_best_plane | mean raw value in the region in that plane |
| background | median of a ring starting 2 um outside the region, 4 um wide, excluding other regions (projection and sharpest plane) |
| *_minus_bg | the value minus its background |
| integrated_best_minus_bg | sum over the region of (pixel - background) in the sharpest plane |
| stack_sum_minus_bg | sum over every plane and every region pixel of (pixel - that plane's own ring background): a background-subtracted sum projection. Unlike the maximum projection it keeps the light from all planes. It grows with the number of planes covering the cell and with the z-step, so compare it only between stacks of the same shape; the unblinded summary warns when a settings group mixes shapes |
| saturated_px_mip | pixels at the detector maximum (peak is then an underestimate); from 1.27.0 counted per settings group and genotype in the unblinded summary (section 8) |
| best_z_at_stack_edge | sharpest plane is the first or last (cell may be cut off) |
| background_sd_best_plane | only when `unblinding.dim_cutoff_sd` is set: background noise, the robust SD (1.4826 x median absolute deviation) of the ring pixels in the sharpest plane |

**Numbers chosen by the app.** These are wormscore's own choices, not taken from a published method: the
3 x 3 median filter; the background ring, 2 um out and 4 um wide; the robust SD as 1.4826 x the median
absolute deviation (the factor that makes it equal the SD for normally distributed noise); the suggestion
rules and their numbers; the Enhanced and Extra bright display ranges (median over images of each image's median to
median of its 99.9th or 99th percentile); the autofluorescence cutoff of 3 robust SDs (this is not the Rose criterion,
which is 5); the 15% spacing of hidden repeats; the 20-point warning on uneven shares left out; and the
flat-field limits (0.1% saturated pixels, a flat below 20% of its mean, smoothing with sigma 2% of the
shorter side). The dim cutoff is set by the user.

### Regions and suggestions

**Which pixels a drawn region holds.** Those whose centre is inside the line, as in ImageJ (`OvalRoi.contains`:
"Tests whether the center of the specified pixel is inside the boundary"). Averaged over positions, a circle's area is
then within 1% of the one drawn. Before 1.29.0 the pixels under the line counted too: 31% too much area at a radius
of 3 pixels, 10% at 8, 3% at 25, with the circle half a pixel too far right and down. A blind set keeps the rule it was built with (`outline_rule` in each `meta.json`;
absent: the earlier one) until it gets new codes, so one project never mixes them, and a second scorer's package
follows its project. An accepted suggestion has its own pixels and is not affected.

Regions come from the scorer (drawn circle or outline, or an accepted suggestion). A suggestion is a bright spot, not a
recognised cell: on images without a cell in view a spot can be background, and touching cells can get one spot. There
is no safe brightness below which to hide them. In tests an empty spot had 1 to 3% of the brightest one's prominence on
real worms but about 15% on simulated ones, where a dim real cell had about 23%. Suggestions are
found automatically:

1. The filtered projection is smoothed with a Gaussian (1.5 um).
2. Local maxima are taken brightest first. Each is the brightest point of the 6 um square around it
   (rounded to an odd number of pixels), so a maximum within half that width of a brighter one along
   both x and y is dropped.
3. Each is grown to every connected pixel at or above half of its height above the local background
   (median of a ring 6 to 10 um away), within 8 um (full width at half maximum).
4. Regions of at least 4 um^2 are kept.
5. From 1.29.1, a maximum that fails step 3 or 4 is tried once more on the projection smoothed with a Gaussian of
   0.5 um, and kept if its region there is also at least 4 um^2 and holds a disc of 0.9 um radius (a scan line or a
   dendrite does not). Peak, background and prominence are still read from the unsmoothed projection.

Why step 5: in an image counted in single photons a dim cell is a cloud of specks. Half of its brightest speck cut it
into pieces under 4 um^2, so the cell was passed over and smooth background was suggested instead. On 83 images of
one lab (Leica SP8, HyD, 8-bit), 125 cell bodies were marked by eye (by Claude, an AI model, not by a worm
biologist), with spots from several methods mixed and unlabelled. The four suggestions held 106 of them before and
113 after; every marked cell of an image was suggested in 64 of 79 images before and 70 after. One image lost a cell
it had, as there are only four places. The 0.5 and 0.9 um were chosen on those same images; 0.4 to 0.75 and 0.8 to
1.0 gave almost the same. On made-up grainy worms with cells at least 6 um apart, both cells were suggested in 5 to
57% before and 86 to 91% after, by brightness. Two cells closer than that still often get one suggestion.

**Pixel size.** From 1.29.1 the size the file gives is used as it is (`pixel_um_exact` in `inventory.csv`). It was
rounded to 4 decimals before, which put areas up to 0.04% off on those images.

A blind set built before 1.29.1 keeps its suggestions and its rounded pixel size, also after it is built again with its
codes or images are added, until it gets new codes (`spot_rule` in each `meta.json`; absent: the earlier way).

Suggestions are measured too (`outputs/auto_measurements.csv`); they only point at places to look.

With flat-field correction on (section 5), every measurement is made on the corrected reporter.

### Click a cell

From 1.30.0 the tool **Click a cell** finds the edge of the cell clicked (`measure.cell_at`). It reads what is shown: the
median-filtered projection, or the plane, of the reporter or the identity channel (with both shown, the one suggestions are
found on). The scorer gets an outline and no number.

1. From the click it climbs, on the picture smoothed with a Gaussian of 1 um, to the top the pixel belongs to, at most 2 um away.
2. The region is every connected pixel at or above half the height of that top over the local background (median of a ring
   6 to 10 um away), on the picture smoothed with a Gaussian of 0.5 um.
3. If the region has more than one top, it is divided between them. Tops are found by curvature: the smaller of the two
   downward curvatures at each pixel, read at 0.7 of the half width of the brightest cell in the region (0.75 to 2.5 um).
   It is high on a cell, and about zero along a process and between two cells. Two parts are joined again when their border
   is at least 85% as long as the narrower part is wide, the brightness between them dips by less than 10%, and the lower
   one is at least half as high as the other.
4. Processes thinner than half the cell body are left out, and nothing is further than 8 um from the top.
5. No outline is given when the top stands out by less than 5 robust SDs of the ring, or the region is under 2 um^2 or holds
   no disc of 0.6 um radius.

The steps and their numbers are wormscore's own choices. That touching cells are told apart by curvature follows Toyoshima et
al. (2016, PLoS Comput Biol 12:e1004970, doi:10.1371/journal.pcbi.1004970), on neurons in the head of *C. elegans*: a dark
nucleus beside a bright one "no longer formed a peak", and the smaller principal curvature "is negative around the border of
two Gaussian distributions". Their method is another one: it works in 3D and fits a mixture of Gaussians, and is not used here.

**How it was checked**

- *Made-up worms* with photon noise, dendrites, and round, stretched and saturated cells of known shape, not used while
  choosing the numbers (200 worms of two cells for each of the first two rows, 40 to 120 for the others):

| | Outlined | Area, of the true one: median (10 to 90%) | Mean brightness, of the true one | Takes in the other cell |
|---|---|---|---|---|
| Apart, 0.25 um pixels | 100% | 0.99 (0.86 to 1.24) | 1.01 (0.95 to 1.05) | 0% |
| Touching, 0.25 um pixels | 99.2% | 1.02 (0.87 to 1.34) | 1.01 (0.94 to 1.06) | 3.5% |
| Apart, 0.1 um pixels | 100% | 0.97 (0.87 to 1.16) | 1.02 (0.97 to 1.05) | 0% |
| Touching, 0.5 um pixels | 99.6% | 1.06 (0.90 to 1.45) | 0.99 (0.93 to 1.05) | 4.2% |
| Apart, 16 bit | 100% | 0.99 (0.87 to 1.20) | 1.01 (0.96 to 1.05) | 0% |

- *A lab's own images* (83, Leica SP8, HyD, 8-bit): 124 of 125 cell bodies marked by eye got an outline (the marks are those
  of "Regions and suggestions"; the one refused lies between two cells), and none of 332 places in the darker part of the
  image. Of 332 places anywhere else, 7 did: a click on the gut or the pharynx can give an outline. There is no true outline
  to compare with there; they were looked at one by one. Clicks 0.6 um away in four directions all gave the same outline for
  108 of the 124. The rest are mostly two lobes joined at a waist, where the click decides which one is meant.
- *The saved numbers* of 24 cells clicked in the page were worked out again from the raw `.lif` bytes by separate code: 384
  numbers, no difference.

Look at the outline before saving it. If it holds two cells, or half of one, draw it with Circle or Outline. A clicked outline
follows the pixels' edges and holds exactly the pixels found, in any blind set. It is saved with `source` "click", the place
clicked, and the view and channel shown (`rois.json`), and the Methods draft says how many regions were made each way. Regions
made in different ways are not the same size, so outline the cells you compare in one way.

### Saving outlines

Saving outlines replaces the image's saved outlines and their measurements. If two scoring windows of
one project save outlines for the same image at nearly the same time, the click that reached the app
later is the one kept, whichever is measured first; the other window says its outlines were not saved.
If they save one after the other, the later save is kept too, and both windows say so. The same holds
for scores.

### With an identity channel

With an identity channel (`identity.spots_from`, default `identity`), suggestions are found the same
way on the identity channel's median-filtered projection, and the reporter is measured in those
regions (column `spots_found_on`). Cells are then located without using the reporter being scored, so
a dim or missing reporter cell is still found and measured, as recommended by Jost & Waters (2019, J Cell Biol 218:1452, doi:10.1083/jcb.201812109):
select regions on "a fluorescence channel or transmitted light image from which content of the
experimental image cannot be deduced". The sharpest plane is still the plane where the reporter is
brightest in the region. `spots_from: "reporter"` finds them on the reporter, as without an identity
channel.

## 7. Questions asked of the scorer

### What is asked

The scoring criteria (the score form; set on the Project settings page or in `config.json`) ask, for
each image:

- whether it is usable, and if not, why;
- the count question;
- for each neuron its call, optionally its side, and any extra questions;
- any questions asked once per animal (`scoring.animal_questions`, saved as `a_<id>`, shown under
  "This animal");
- any questions asked for each side (`scoring.side_questions`, saved as `left_<id>` and
  `right_<id>`). In `question_outcomes` each side is assessed like a neuron (not mixed with other
  questions); in `rank_outcomes` the two sides are rolled up into one value per animal.

Extra questions are of four types:

- yes/no;
- a choice;
- an ordered scale: levels listed best first, worst last (`"type": "scale"`);
- a count: whole numbers going up by one, the last optionally "N+" for N or more (`"type": "count"`).

A scale or count may have a "can't tell" answer (`cant_tell`), which is never a level. A required
question must be answered before the score can be saved. A question for each neuron can be skipped
(hidden, saved empty) when the neuron's call is one the question's outcome leaves out, such as "not
seen".

Answers are stored as their text. In `scores.csv`, text that starts with `=`, `+`, `-` or `@` is
written with a leading `'` so a spreadsheet does not run it as a formula; unblinding reads such
answers back without it.

### When the criteria are recorded

The criteria are recorded in `log.md` ("Score form set before scoring"):

- when they are saved in the app, or checked and kept as they are from the home screen's Set scoring
  criteria step;
- when the blind set is built;
- when the first score is saved.

From the first score, or once a second-scorer package exists, the app does not let them change.

The record covers what decides the stored answers and their analysis: neurons, calls, defect calls,
sides, count answers, each question's id, answers, whether it is required and when it is skipped, the
question outcomes and the primary outcome; and each question's type and "can't tell" answer, the
questions asked once per animal and the rank outcomes. These last four were added in 1.4.0 and appear
only when used, so forms recorded by 1.3.0 still match.

Wording (question text, rules shown to the scorer, unusable reasons) is not part of the record and may
still be corrected.

### Confirmations

The app asks for confirmation when:

- an image shares a stage position with another (repeat);
- the brightest suggested spot is sharpest in the first or last plane;
- a suggested cell is saturated;
- a horizontal scan-line artifact is present.

Answers are saved with the score. Every save is also appended to `scoring/score_history.csv`; once the criteria ask for other answers
than that file has columns for, to `score_history_2.csv` and so on, so that every row fits its columns. `log.md` names each file.

## 8. Unblinding

### When it is allowed

Only after the scorer confirms scoring is finished and at least `min_scored_worms` images are scored.
An override is possible and is recorded in `log.md`; none is needed once every coded image is scored.

### Warnings

The summary also warns in these cases; tests still run:

- An image was scored or changed after the project was first unblinded. Those scores were not blind;
  `merged.csv` marks each one (`score_saved_after_unblinding`). "After" is told to the second: each unblinding writes the time
  the genotypes were revealed in `log.md`. For a project first unblinded up to 1.30.1 only the minute is known, and a score
  saved within that minute is not marked. Whether a rule was added before or after goes by the order of `log.md`.
- An image had cells outlined, or outlines changed or removed, after the project was first unblinded. Which cell was
  outlined and where its edge was put can then follow the genotype, so its brightness is not a blind measurement. The scoring
  page writes such images to `scoring/outlined_after_unblinding.json` (the file is there only when there are any), and
  `merged.csv` and `per_neuron.csv` mark them (`outlined_after_unblinding`). Saving the same outlines again is not a change.
  Outlines changed after Unblind with a version up to 1.30.1 left no trace and are not marked.
- Coded images have another genotype under the rules now in `config.json` than in the key (rules
  changed after Scan data).
- A genotype named in the analysis settings has no counted image.
- The file of a coded image holds another image now than when it was coded (section 4).

This one stops the tests and takes the percentages out:

- A counted image has a saved answer that the scoring criteria no longer have, because a call or an answer was renamed or
  removed after the image was scored. Nothing says what that answer would be today, so it is read neither as affected nor
  as not affected. The rule is wormscore's own. A group with such an animal gets no share, interval or median, also not one of its other
  animals: leaving the animals out by what was seen in them would change the share. Its row in the results tables gets
  `animals_with_an_answer_not_in_the_criteria` and `answers_not_in_the_criteria`. Up to 1.30.1 such an answer was read as
  "not one of the defects", so a share came out too low. An agreement (hidden repeats, a second scorer) leaves a pair with such an
  answer out of the figures that need it, and the summary and the Methods draft say how many pairs that is.

The markers named in the Methods draft (the reporter, the identity channel, and where the suggested cells came from) are the ones
Build wrote to `log.md`, because those are what the scorer saw. When `config.json` names others, the summary warns. A rebuild that
gives a coded image another reporter channel leaves its calls and its outlines' numbers as they were, made on the channel before it.
Unblinding marks those images in merged.csv (`calls_given_on`, `outlines_measured_on`), and the summary and the Methods draft name
them, until they are scored again, or their outlines saved, or a rebuild gives them that channel back. They stay in every table and
test. A version up to 1.30.1 kept no note at a rebuild. The next one that changes the reporter goes by the times and the reporters of
the builds in `log.md`, for outlines by whether they give the saved numbers on the new channel; where more than one channel is left, both
are named. The rebuild lists them in `key/made_on_another_reporter.csv` (also
those that have their channel back, as `back`, for the next rebuild), not in `scoring/`: a newer reading changes the images of one
microscope only, and which of the scored codes are among them can stand for a genotype. For the same reason a rebuild while the project is scored
blind says only that what was scored or outlined stays on the reporter it was made on, whatever that was and however many they are.

A saved call belongs to a place in the list of neurons (`n1_call`), a saved outline to a neuron's name. When the list changes after
scoring began, both stay with the neuron. The outlines of a renamed neuron get the new name. The calls of a neuron that moves, also
because one before it is taken out, go to its new place in `scores.json` and `scores.csv`; `score_history.csv` keeps every save as it
was. The criteria page knows which neuron is which: a name typed over another one is a new name, while a neuron that is taken out and
one that is added are two neurons. The calls and outlines of a neuron that was taken out are kept (in `scores.json` after the places
of the list, with `neurons` saying whose they are) and come back when a neuron gets its name, also on an image that was scored again
meanwhile. So do the answers to a question that was taken out, when it is added again with the same words and asked in the same way. An
added neuron has no calls, so an animal is in no share until its image is scored again. `log.md` says each of these. Outlines whose name
is no neuron of the criteria are not in the results; the summary, merged.csv (`outlines_of_no_neuron`) and the Methods draft name them.

Up to 1.30.1 calls stayed at their places and outlines under their names when the list changed. What such a version saved is read as it
stands, so a project gives the numbers it gave there. `log.md` has the list for the time each image was scored. Where the call at a place was
given for another name than the one that stands there now, the summary, the project's page and the Methods draft name the image, with both
names, and so does the question before Unblind. `log.md` cannot tell a name that was put right (the call is right) from a neuron that was
moved, taken out or replaced (it is another one's), so that is left to the reader. For an image scored in the very minute of a change, or
after a change by hand in config.json, both names it can have been given for are named. An outline has no time: it is named when its name
stood at another place in any list since scoring began. merged.csv marks these images (`neurons_changed_since`) until they are scored,
or their outlines saved, again: what is saved in such a project from now on keeps the list there is (`neurons`). When a later version changes the list, a call goes with the neuron it stands at and an outline with the one
whose name it has; `scores.json` then keeps the name the call was given for (`called_for`), and `rois.json` marks the outline
(`neurons_changed`). One rule goes first: under exactly the list an image was scored with (the same names in the same order), its calls are
as that version saved them, and it is not named, whatever the list was in between. Under any other list it is named, also after a change here,
and also where every call stands under the name it was given for: that name can be another cell's by now. The images scored under the last list the
earlier version had are certain: from there every change is followed exactly, as where only this version changed the list, and none of them is named. So its answers and their list are kept with the score
(`as_saved`) until it is scored again, and every change starts from them; an outline has its first name again under a list it can be from. Answers that were not saved stand at their places too, and the scoring
page says so when it brings them back.

### merged.csv and the summary

`outputs/unblinded/merged.csv` holds, for every image, the key (original path, local copy, location in
file, checksum, genotype, microscope, settings group), the score, and the measurements. The summary
counts calls per microscope and genotype, lists drawn-region brightness by call within each
settings group only, and counts the answers to every other question (question_answers.csv, below).

From 1.27.0 it also counts, by settings group and genotype among the usable, counted images (never hidden
repeats), how many brightest spots (the first suggested spot, `auto_measurements.csv` candidate 1) and how
many outlined regions (`n<i>_roi_saturated_px_mip` in merged.csv) have any pixel of their projection at the
detector maximum (`saturated_px_mip` > 0; the maximum is `saturation_value` or 2^bits - 1, as everywhere).
A clipped spot measures dimmer than it is, so where the brighter genotype's spots are clipped, brightness
differences in that group are underestimated: the order of the genotypes holds, the size of the difference
does not. A group where any spot or region reached the maximum gets a warning, and the Methods draft a
sentence with the counts. The imaging settings report (section 4, Browse images) shows the same count.

Also from 1.27.0, among the same counted images, each shown only when it applies:
- **Imaging day.** For each settings group with two or more genotypes, the days each genotype was imaged
  (`acquired_day` in inventory.csv, the day Scan data read). When every genotype has recorded days and no day is
  shared by any two genotypes, the summary warns and the Methods draft says that day-to-day differences (laser
  power, mounting) were not controlled for brightness in that group. A genotype with an image of unknown day
  makes the summary say the date was not recorded at Scan data, with the version that scanned.
- **Stack edge.** The number of brightest spots (candidate 1) sharpest in the first or last plane
  (`best_z_at_stack_edge`), by genotype, when any is: the stack may cut the cell off, which can look like a
  missing or dim cell.
- **Stack shape.** One warning listing every settings group whose counted stacks differ in planes x z-step,
  given only when an outlined region's `stack_sum_minus_bg` (a sum over planes, in per_neuron.csv) is reported.
  Before 1.27.0 it was one line per group, also when no region was outlined.

### The results tables

Results tables use counted, usable images only, with the animal as the unit (one image per animal).

#### per_neuron.csv

One row per animal and neuron (genotype, microscope, settings group, imaging date, call, affected
yes/no, region measurements), ready for plots that show every neuron grouped by animal, such as SuperPlots (Lord et al. 2020, J Cell Biol 219:e202001064).

The imaging date is a label; nothing is grouped or tested by it. It is written as YYYY-MM-DD. Nikon
files give the date as the acquiring computer shows it: a date with only one reading (17/7/2009,
7/17/2009) is converted, and one with two (11/3/2009) is given as written and marked "day or month
first: not known", not guessed.

#### penetrance.csv

Per microscope and genotype: the number of animals with 0, 1, 2, ... affected neurons (a neuron is
affected when its call is one of `defect_calls`), the share with at least one (penetrance), and the
share affected for each neuron. Animals with a neuron left uncalled are counted separately and left
out of the percentages. The penetrance has its 95% Wilson score interval (`ci95_low_pct`,
`ci95_high_pct`; Wilson 1927, J Am Stat Assoc 22:209), and so has each group's share in
`question_outcomes.csv`. Before 1.29.0 the interval was given only with a second definition or with
pooling over microscopes.

The tables keep one decimal. The summary, the project's page and the draft give whole percentages, with
one decimal under 10% and over 90% (Cole 2015, Arch Dis Child 100:608, Table 1), each worked out from
the counts.

#### fisher_tests.csv

Two-sided Fisher's exact test on animals with versus without an affected neuron, comparing each
genotype with `reference_genotype` (or every pair of genotypes if none is set).

- **Within one microscope.** Tests are run only between genotypes imaged on the same microscope,
  because calls made on different microscopes are not interchangeable.
- **Correction.** p-values are Bonferroni-corrected for the number of tests made for one definition
  of a defect and one outcome (the `n_tests` column), not across every row of a file that holds
  several definitions or outcomes. Other tests (for example per neuron) can be run from
  `per_neuron.csv`; correct them too.
- **The reference genotype is part of the plan.** It is recorded in `log.md` with the analysis plan
  (at each save in Project settings, at Build and at the first score). If it differs at unblinding
  from the one recorded before scoring, no planned test runs. Projects that scored before 1.15.0
  have no such record.

#### question_answers.csv

Every question asked besides the calls, with how often each answer was given, per microscope and
genotype (since 1.26.31): the count asked for each image, each neuron's side, each neuron's extra
questions, each side's questions, the ones asked once per animal, and the confidence given for each
image. Counts only: nothing here is tested. A question becomes a tested outcome only when the analysis
plan names it (below), so the tests stay the ones planned before scoring.

- One row per microscope, genotype, question, `asked` (`image`, `neuron`, `side` or `animal`),
  `asked_for` (`image`, the neuron's name, `left` or `right`, or `animal`) and answer, with the number of
  images and of counted images in the group. The built-in questions have ids that start with `_`
  (`_count`, `_side`, `_confidence`), which the form builder never gives a question of its own. Nor does
  it give a question for each neuron the id `call` or `side`, which are the columns of the neuron's own
  call and side in scores.csv (`n1_call`, `n1_side`); the settings check refuses either id in
  `neuron_questions` (review of 1.26.31: a question labelled "Side" shared the side's column).
- Answers are listed in the form's order, then any answer the form does not list (numbers by value),
  then `(not answered)`: the question was skipped by the form (for example for a neuron called missing)
  or left empty.
- The summary lists the same counts and says which questions a planned outcome also tests. The draft
  Methods names each question with its answers and says which were also tested.

#### question_outcomes.csv and question_outcome_tests.csv

Only if `unblinding.question_outcomes` is set. The same penetrance and Fisher's exact tables, built
from the per-neuron questions instead of the calls. For each outcome the config names the questions,
the answers that count as a defect (for example `no`) and the answers that count as unclear (for
example `can't tell`).

- A neuron is defective if any listed question has a defect answer.
- A neuron whose call is in `not_visible_calls` (default `missing`) is not assessed, because its
  processes cannot be judged.
- An unclear answer leaves out that neuron (`"unclear": "exclude_neuron"`, the default) or the whole
  animal (`"exclude_animal"`), except that under either rule an animal with another neuron defective is
  counted defective: no answer for the unclear neuron could change that. (The same holds for sides, and
  for an animal outcome of several questions when another answer is a defect.) Before the review of
  1.26.31 this page and the Methods draft said `exclude_animal` always left the animal out.
- An animal is defective if any assessed neuron is defective. Animals with no assessed neuron are
  left out and counted in their own columns, as are animals with a question left unanswered.
- **Limit: the share depends on how many neurons were assessed.** An animal with one neuron assessed
  has one chance to be defective, one with two has two. With 30% of neurons defective, 51% of animals
  are defective when both neurons are seen (1 - 0.7^2) and 39.0% of the assessed animals when each
  neuron is unseen 40% of the time ((0.36 x 0.51 + 0.48 x 0.30) / 0.84). When some animal had a neuron
  (or side) not assessed, `question_outcomes.csv` has an `animals_with_neuron_not_assessed` column, the
  summary warns when that share differs by more than 20 points between groups, and the Methods draft
  gives the numbers and the limitation (review of 1.26.31; the rule is unchanged).
- `per_neuron.csv` gets one column per outcome with each neuron's state.
- An outcome may instead combine questions asked once per animal (not mixed with neuron questions):
  the animal is defective if any answer is a defect.

#### rank_outcomes.csv and rank_outcome_tests.csv

Only if `unblinding.rank_outcomes` is set. Ordered scale and count questions, each tested on its own.

**One value per animal.** Each entry names the outcome, the question, and for a question asked for
each neuron how the neurons give one value per animal (the animal is the unit; neurons are subsamples,
[Lazic et al. 2018](https://doi.org/10.1371/journal.pbio.2005282)):

- scale: `worst` (default; the highest level of any neuron) or `mean` (mean level of the assessed
  neurons, which treats levels as equally spaced);
- count: `sum` (default; the total over the neurons) or `mean_per_neuron`.

Levels are scored 0, 1, 2 ... in order; counts by their number, with "N+" counted as N (a lower bound,
said in the summary).

**Who is left out.**

- `worst` and `sum` need every neuron assessed, because the worst of four neurons is never lower
  than the worst of three of them. Otherwise the animal is left out, except that an animal whose assessed
  neuron already has the worst level counts under `worst`.
- **Limit of that exception.** An animal with a neuron not assessed is kept only when it is at the worst
  level; the same animal at a lower level is left out. A genotype with more neurons not assessed is then
  pushed toward the worst level. With the same levels in both genotypes (50%, 30% and 20% of neurons at
  the three levels of a scale) and 40% of one genotype's neurons not assessed, the two-sided Mann-Whitney
  test gave p < 0.05 in 10% of 400 simulated runs with 30 animals per group and 19% with 60 (review of
  1.26.31; the rule is kept so that results already reported do not change). `rank_outcomes.csv` then has
  a `kept_at_worst_with_neuron_unassessed` column (only when some animal was kept so), the summary warns
  with the number per group, and the Methods draft states the limitation. Compare the shares left out
  between groups, or use `mean`, which has no such exception.
- "Can't tell" is never a level: that neuron is unclear (under `mean`, `"unclear": "exclude_animal"`
  leaves out the animal instead).
- Neurons skipped by their call are "not assessed", kept apart from unclear.
- An unanswered question leaves the animal out as incomplete.

**The descriptive table.** `rank_outcomes.csv` gives, per microscope and genotype, the animals with a
value, the animals left out by reason, the median and quartiles (linear interpolation between order
statistics, R's type 7, which gives the same values as Excel's QUARTILE.INC), the % at each level (scales whose value is a level) or the mean (counts), and the level
key. The summary warns when the share left out differs by more than 20 points between groups.

**The test.** Genotypes are compared within each microscope, for the same pairs as Fisher's test, with
the Mann-Whitney (Wilcoxon rank-sum) statistic on the animal values.

- The p-value comes from permuting the pooled midranks, so ties are handled correctly: exact (every
  rearrangement) when there are at most 100,000 rearrangements, otherwise 100,000 random ones with
  seed 1404 (recorded in the table). A genotype with one animal is tested the same way, against all
  n + 1 rearrangements (from 1.26.32; SciPy 1.18 refuses a group of one, which stopped Unblind).
- scipy's default for tied data is a normal approximation. On 12 controls all scored 0 against 12
  mutants (0, 0, 0, 0, 0, 0, 1, 2, 3, 3, 4, 6) it gives p = 0.0070, against 0.0137 exactly (37,128 of
  2,704,156 rearrangements); the app, using 100,000 random rearrangements here, gives 0.0135
  (`tests/test_ranks.py`). GraphPad Prism also computes the exact p-value with ties, when the smaller
  group has 100 or fewer values.
- If every animal has the same value, p = 1.
- Bonferroni over the planned pairs of each outcome, separately for the Mann-Whitney tests and for the
  cutoff's Fisher's exact tests (each kind has its own `n_tests`). The cutoff test is a second test of
  the same outcome and is not corrected together with the Mann-Whitney test; the Methods draft says so.
  (Before the review of 1.26.31 this line read "Bonferroni within each outcome".)
- A rank test does not assume normality, so normality is not tested (ARRIVE 2.0 item 7b asks how the
  assumptions of each test were checked).

**Effect size.** `prob_a_worse` = U / (n_a n_b), the chance that a random genotype_a animal scores
worse than a random genotype_b animal, ties counted half (the A measure of Vargha and Delaney 2000, J Educ
Behav Stat 25:101, eqs. 2 and 12), and Cliff's delta = 2A - 1 (Cliff 1993, Psychol Bull 114:494, eq. 1: delta =
Pr(x > y) - Pr(x < y); Vargha and Delaney eq. 10). The test is sensitive to that probability, not to medians, which
are often equal on short scales: its null hypothesis is that both genotypes' values have the same distribution, and
it detects a difference in A (Vargha and Delaney pp. 108-109). It is not a test of A = 0.5 alone: when the spread
differs between genotypes, most of all with unequal group sizes, its error rate for A = 0.5 can be well off 5%
(their Tables 3 and 4, standard deviations 1:3: 3.0% to 13.3% at a 5% level for the rank t test, which they call
"essentially the same as the Mann-Whitney-Wilcoxon test", p. 130). (Review of
1.26.31; this line said "the test is about that probability".)
For a count the same number is named `prob_a_higher`, the chance of a higher count: fewer can be the
defect (cells lost), so the summary and the Methods draft say "has the higher count", not "scores worse".
A one-sided `greater` for a count means the first genotype has higher counts. Before the review of
1.26.31 a count was reported as "scores worse", so mutants with fewer cells than controls read as
"scores worse in 0% of animal pairs".

**Cutoff.** An optional `cutoff` (a level after the first for a scale, a number of 1 or more for a
count), set before scoring, also gives the share of animals at or past it, tested with Fisher's exact
test (rows marked with the cutoff in `definition`).

`per_neuron.csv` gets each neuron's answer and the animal's value. Rank outcomes cannot be used by
`interaction` or `allow_cross_microscope`.

Left out on purpose: Brunner-Munzel (scipy gives t and normal approximations, not a permuted version, and
how accurate they are with 5 animals per group was not measured here), t-tests on counts, and regression or mixed models.

#### interaction_test.csv

Only if `unblinding.interaction` is set. A test of genetic interaction between two single mutants (P1,
P2 = share of affected animals) and their double.

**The model.** The expected share in the double comes from one model, chosen before scoring (Mani et
al. 2008, PNAS 105:3461, applied to the share of unaffected animals):

| Model | Expected share in the double |
|---|---|
| `product` (default) | 1 - (1 - P1)(1 - P2), the share expected if the two genes act independently |
| `additive` | P1 + P2 (at most 1; the cap is the app's own, since Mani's additive model can predict a negative fitness) |
| `min` | the larger of P1 and P2 |

**The wild type.** Mani et al. define the models for fitness relative to the wild type. wormscore applies
them to the share of unaffected animals (1 - P) and takes the wild type as never affected: there is no
wild-type term. If the wild type has affected animals (penetrance P0 above 0), the product value
relative to the wild type would be 1 - (1 - P1)(1 - P2) / (1 - P0), which the test does not use. When
the reference genotype is not one of the three tested and has affected animals on a microscope, the
summary warns and the Methods draft says so in brackets; the draft always states the assumption (review
of 1.26.31).

A double more affected than expected is a synergistic interaction; such interactions can point to pathways
that compensate for each other (Mani et al. 2008). This is a statistical statement, not proof of mechanism,
and it does not by itself show that the genes act redundantly. The model is part of the analysis plan that `prepare`
records and unblinding checks (below), so nobody can try all three models after seeing results.
`outcome` chooses the calls (default) or a `question_outcomes` name.

**The binomial test** (the default in `config.json`; a test set up in the app starts with the
likelihood-ratio test below). The observed count in the double is compared with the expected
share by a two-sided one-sample binomial test (`scipy.stats.binomtest`), only within a microscope
where all three genotypes were scored (Bonferroni if more than one). The expected value treats P1 and
P2 as exact and ignores their sampling error, so the test is anti-conservative when the single mutant
groups are small: in the 300 simulated runs of `tests/test_audit_options.py` (seed 1; 30 animals per
genotype, single-mutant shares 0.2 and 0.3, product model, no interaction), it was significant at 0.05
in 50 (17%).

**The likelihood-ratio test** (`interaction.test: "likelihood_ratio"`, recommended for new projects;
part of the analysis plan) instead fits the three genotypes together. Under the model the double's
share is the model's function of P1 and P2, fitted with them by maximum likelihood, and the likelihood
ratio G is compared with chi-square on 1 degree of freedom (for a one-sided alternative, the signed
square root of G with the normal distribution). It allows for the singles' sampling error and was
significant in 20 of the same 300 runs (7%). The table then has `likelihood_ratio_g` and
`p_likelihood_ratio_*`. It is a large-sample approximation and is also anti-conservative when few animals
are affected: with both single mutants 5% affected, 20 animals per genotype and the product model true,
it gave p < 0.05 in 9% of 2,000 simulated runs (5.7% at 20% affected and 30 animals;
`tools/review_simulations.py interaction`). The Methods draft says so.

**What the draft reports.** Both tests run on each microscope that has all three genotypes and are
Bonferroni-corrected over those microscopes; the draft gives that number of tests and, when a direction
was stated in advance, the result on every microscope. Before the review of 1.26.31 it gave neither the
correction nor any microscope's result but the first.

### Optional analysis settings

All in `unblinding`, all off by default.

**`secondary_defect_calls`:** a second definition of "affected" (for example dim or missing, when the
primary `defect_calls` is missing only). It is reported per microscope with 95% Wilson score intervals,
as the primary definition is (recommended for small samples by Brown, Cai and DasGupta 2001,
Stat Sci 16:101), and
is never pooled over microscopes. It is tested (Fisher's exact, within one microscope) only if
`test_secondary` is true. Use this when one call (such as dim) depends on brightness, which is not
comparable between microscopes, while another (present or missing) is.

**`allow_cross_microscope`:** the measures (`calls` or a `question_outcomes` name) whose tests may
compare genotypes imaged on different microscopes. For those measures each genotype's animals are
pooled over microscopes, every table lists the microscopes and the number of animals from each, and
every test whose genotypes come from different microscopes carries the warning "microscopes differ
between genotypes". Pooling hides differences in sensitivity between instruments (for example a faint
cell is more likely to be called missing on a less sensitive system); state this as a limitation.

**`comparisons`:** the planned `[genotype_a, genotype_b]` pairs. Only these are tested, so the
Bonferroni correction counts only the planned tests.

**`alternative`:** `two-sided` (default), `greater` or `less`, for every test: Fisher's exact (calls,
question outcomes and rank cutoffs), Mann-Whitney, and the binomial and likelihood-ratio interaction
tests. A one-sided test needs `comparisons` (the direction is genotype_a compared with genotype_b; for
the interaction tests, the double compared with the expected value). The Methods draft names each
one-sided test as one-sided and says which way it tested ("whether the first genotype of each pair is
more often affected"); before the review of 1.26.31 it wrote "greater Fisher's exact test" and named
the rank, cutoff and interaction tests without a direction. `interaction.expected_direction`
(`higher` or `lower`) states the hypothesis; the interaction table then says whether the result
supports it (significant after correction and in that direction).

**Source `note`:** a label such as "collected by others" on a source in `sources`. Tables list the
sources of each group with an asterisk and the summary explains it.

**`dim_cutoff_sd` (k):** a measured line, set before scoring, for checking calls afterwards. Part of
the analysis plan.

- A measured neuron (drawn region or accepted suggestion) is below the cutoff when its
  background-subtracted mean in the sharpest plane is less than k times `background_sd_best_plane`.
- `dim_check.csv` lists, per settings group and call, how many measured neurons fall below the cutoff
  and the range of signal / noise. Compare only within a settings group.
- A "normal" or "dim" call below the cutoff is a cell that could not be told from background by this
  measure; review it, but calls are never changed by numbers.
- Neurons called missing have no region and are not in this table.
- It is a contrast-to-noise visibility check (is the cell distinguishable from its own surroundings),
  not a comparison with control brightness.
- It needs drawn regions: outline every visible neuron if you set it.
- Regions whose ring has no measurable noise (robust SD 0: more than half the ring's pixels have the
  same value, as can happen in 8-bit or low-count images) cannot be checked; the summary counts them.

**`primary_outcome`** (`calls`, a `question_outcomes` name or a `rank_outcomes` name; part of the
analysis plan): adds an `outcome_role` column (primary or secondary) to every test file, a line in the
summary and a Methods sentence. Bonferroni correction is still within each file. Here "primary" means
the outcome named in the plan as the main one. ARRIVE 2.0 item 6b defines the primary outcome as the one
used to determine the sample size; wormscore does not set sample sizes, so say how yours was chosen.

### Scorer consistency

When the project has hidden repeats. `reliability.csv` gives, over the pairs where both the repeat and
its original were scored, percent agreement and Cohen's kappa (Cohen 1960, Educ Psychol Meas 20:37: (po - pc) /
(1 - pc)) for:

- usable or not;
- animal affected (primary, and secondary if set; the summary and the draft leave "primary" out when a question is named as the
  primary outcome);
- each neuron's call (linear-weighted kappa over the ordered calls);
- cells seen (linear-weighted);
- each `question_outcomes` measure;
- each scale rank outcome whose animal value is a level (linear-weighted).

Neurons are matched by the recorded side when both images name each neuron's side, otherwise by
number.

**Reading kappa.**

- Kappa is undefined when every answer is the same.
- Kappa from few pairs is imprecise; the Methods draft gives no interval for it unless
  `extra_statistics` is on (below). McHugh 2012 calls kappa below 0.60 inadequate agreement
  ([McHugh 2012](https://doi.org/10.11613/BM.2012.031)).
- The same scorer seeing an image twice measures consistency, not agreement between people.
- When most animals get the same answer (for example few affected animals), kappa can be low even with
  high agreement ([Feinstein & Cicchetti 1990](https://doi.org/10.1016/0895-4356(90)90158-L)); report
  percent agreement with it.

**Optional, in `reliability`:** `extra_statistics: true` adds a 95% bootstrap interval for kappa
(pairs resampled 2,000 times, fixed seed), PABAK, computed as (k x po - 1) / (k - 1) for k possible answers
(2 po - 1 for two, as defined by Byrt, Bishop and Carlin 1993, J Clin Epidemiol 46:423, p. 425, for a 2 x 2
table; for more than two answers, taking chance agreement as 1/k is the app's own extension), and Gwet's AC1 (both from exact agreement; AC1 as
defined by Gwet 2008, Br J Math Stat Psychol 61:29, eq. 38). For the
neuron calls, which come several to an image, the pairs are neurons, so that interval treats the neurons
of an image as independent and is too narrow when they are scored alike. The neuron-call row therefore
also has `kappa_ci95_low_by_image` and `kappa_ci95_high_by_image`, which resample images (each with all
its neurons); report those. The neuron-resampled columns are kept as they were so that results already
reported do not change (review of 1.26.31). An interval is left blank when kappa is undefined (every
answer the same) in more than 10% of the 2,000 resamples, as with a rare answer: with 19 "no" pairs and
one "yes" pair, a resample misses the "yes" pair 36% of the time. The 10% limit is the app's own
choice; the Methods draft says so.
`call_weights` sets the kappa weights for neuron calls: `linear` (default, for ordered calls such as
normal, dim, missing), `quadratic`, or `none` (for calls that are not ordered). Weighted kappa lets
disagreements of different gravity count differently (Cohen 1968, Psychol Bull 70:213); which weights
to use is the app's own choice, and linear is its default. Cohen (p. 215) says the weights "must be set prior to the
collection of the data": Build and the first score record `call_weights` in log.md, and if it differs at Unblind the
summary warns and the Methods draft asks why (review of 1.26.31). It is not part of the analysis plan, so the tests
still run.

### Agreement between scorers

Only when a second scorer's scores were imported.

- `between_scorers.csv` compares the primary scorer's and each second scorer's answers on the original
  images both scored (repeats are left out, so no image counts twice), with the same measures and
  statistics as for hidden repeats (percent agreement, Cohen's kappa, weighted for ordered calls, and
  the optional extra statistics).
- `scorer_disagreements.csv` lists each code and answer where the two differ, with no genotype: usable,
  cells seen, and from 1.26.27 every answer of the form, named as the form names it (e.g. "AWC call";
  earlier versions listed only the calls, as "neuron 1 call"). Neurons are set beside each other by their side when both people
  gave it for every neuron, else by number, as in `between_scorers.csv`; up to 1.30.1 this list went by number only.
- Every results table uses the primary scorer's answers only; the second scorer's answers are never
  merged in or used to settle disagreements.
- The Methods draft says how many images the second scorer scored, the share, when, and that they
  scored blind, without the key, in a different order and without seeing the first scorer's answers
  (and, if they scored after the primary analysis was unblinded, says so). The share is of the set as it was when the package
  was made; once images were added, the draft says that and gives the number included now.

### The analysis plan lock

When any of `secondary_defect_calls`, `allow_cross_microscope`, `comparisons`, a one-sided
`alternative`, `dim_cutoff_sd`, `primary_outcome`, `question_outcomes`, `rank_outcomes` or `interaction`
is set, `prepare` writes the whole analysis plan (both definitions of affected, comparisons, direction,
cross-microscope measures, interaction model, dim cutoff) to `log.md`. Unblinding compares the current
settings with the last plan recorded before the first score was saved.

| At unblinding | What happens |
|---|---|
| The settings match the plan | Tests run. |
| The settings differ | No test is run and every test file says why. Descriptive tables are still written. The Methods draft says no test was run and describes none (before the review of 1.26.31 it still described the planned tests, "with Bonferroni correction for 0 tests"); a planned interaction test is named as planned but not run, and a dim cutoff is no longer called "recorded before scoring". |
| A plan was recorded before scoring and has since been deleted from `config.json` (every one of those settings back at its default) | The same: the plan differs, so no test is run. Before the review of 1.26.31 a deleted plan was read as no plan, and two-sided tests ran on every pair unmarked. |
| No plan was recorded before scoring | Tests run but are marked `set_before_scoring = NO`. |
| The plan was changed in the app after scoring began, with a reason, and `config.json` still holds that plan | Tests run on it and are marked `set_before_scoring = no: changed after scoring began`. The summary and the Methods draft call them exploratory and give the reason. Giving the reason follows the advice on reporting deviations from a pre-registered plan (Willroth & Atherton 2024, "Best Laid Plans: A Guide to Reporting Preregistration Deviations", Adv Methods Pract Psychol Sci 7(1), doi:10.1177/25152459231213802); calling the tests exploratory is wormscore's rule. |
| `config.json` was edited by hand after that | No test is run. |

The app changes the plan after scoring began only once a reason is typed; the reason and the new plan
are written to `log.md`.
Clearing the whole plan in the app is such a change: the tests then run on the defaults (two-sided, every
pair) and are marked as above. A plan cleared before scoring is recorded in `log.md` as `{}`, so it is
read as no plan; a project that never had a plan records no plan line, as before.

### The scoring criteria lock

Unblinding compares the current form with the last one recorded before the first score (section 7). If
it differs, no test is run, every test file says the scoring criteria changed, and the Methods draft
says only descriptive results are reported.

The app can change a locked form only after the scorer types a reason. The change, the reason and
whether it went beyond wording are written to `log.md`, the summary and the Methods draft list each
change with its reason (as recommended for reporting deviations from a pre-registered plan; Willroth &
Atherton 2024, Adv Methods Pract Psychol Sci 7(1), doi:10.1177/25152459231213802), and the rule above
still decides whether tests run.

Projects built before 1.3.0 have no form line. For them the full settings that Build wrote to `log.md`
before the first score are used. If those differ or are missing, tests run but are marked
`form_recorded_before_scoring = NO` and the summary warns.

### Image folders changed after scoring began

With a reason typed in the app:

- a moved or renamed folder is followed by `key.csv` and `inventory.csv` (backups in `key/backups/`);
- a changed genotype rule is applied to the coded images, each change listed in
  `key/changes_after_scoring.csv` with the reason and whether the genotypes had already been revealed
  (not in `log.md`, which never names a code's genotype). Unblinding uses the new genotypes and reports
  the change: a summary warning, a `genotype_changed_after_scoring` column in merged.csv ("control ->
  wild type (date)") and a sentence in the Methods draft with the number of images, the date, the reason
  and whether it was before or after the first unblinding. Before the review of 1.26.31 none of these
  were written. Changes recorded by earlier versions take their reason from that change's `log.md`
  section and their timing from the dates. While the project is scored blind, `log.md` does not say how many images changed;
- a genotype of which only the name changes keeps its place in the analysis plan. That is so when every coded image of it gets
  the new name and no other image has or had that name, in one save or, for a genotype in several folders, in several saves since
  scoring began. The reference genotype, the planned pairs and the interaction test then
  use the new name, `log.md` records both names ("Genotype names changed, and the analysis plan follows them"), and Unblind
  compares the plan with the one recorded before scoring under the new names, so its tests are still the planned ones. Any other
  change of a rule leaves the plan as it is. Up to 1.30.1 a new name stopped the planned tests;
- a new exclusion rule leaves matching coded images out at unblinding, and the summary and the Methods
  draft give the number and the reason. From 1.26.27 this holds however the rule was added (in the app
  or in config.json by hand), and the images stay coded: a rebuild that keeps the codes, or Add new
  images, keeps them in the blind set with a warning instead of stopping.
- when such a rule was added is read from `log.md`, which records the exclusion rules at the first score,
  at each folder change made in the app and at each unblinding (review of 1.26.31). The Methods draft says
  whether the rule was added before scoring began, after it, or after the genotypes were first revealed
  (then "so not blind to genotype"), and puts a bracket for the author where `log.md` does not record it
  (a rule written by hand in a project scored before this record existed). When any rule was added after
  scoring began or at a time not recorded, the draft says the inclusion rules were set "before the images
  were coded" instead of "before scoring", and every test row gets a `late_exclusion` column naming the
  number of images and the latest timing. Before, the draft read as if every rule had been set before
  scoring, even for a rule added after unblinding.

Folders with coded images cannot be removed.

### Results files no longer written

Each unblinding rewrites `outputs/unblinded/`. A results file an earlier unblinding wrote and this one does
not (for example `interaction_test.csv` after the interaction test was removed from the plan) is removed,
and the summary and `log.md` name it. Before the review of 1.26.31 such files stayed and looked current.
Only unblinding's own tables are removed; files written by other steps there (the autofluorescence check)
are kept.

### methods_text.md

A draft Methods paragraph built from the project files: inclusion counts, the date codes were assigned
(date of `key/seed.txt`), the scoring dates (`scoring/score_history.csv` and the files after it), the unblinding date (the
first one `log.md` records; unblinding again adds the date the results were computed again, where before
the review of 1.26.31 it replaced the first date with that day), the
questions asked besides the calls with their answers and whether each was tested (1.26.31),
measurement parameters and the tests run (only those that ran: a test that was not run, or could not be
made with the counted animals, is not described as made), plus a table of who knew the genotype at each stage (ARRIVE
2.0 item 5). From 1.26.24, in a project scanned by 1.26.24 or later, a table gives each settings group's
imaging parameters as the files record them (microscope, objective, zoom, laser or light and its power,
detector and gain, exposure, averaging, scan settings, pixel size, z-step), as journals' reporting
checklists ask; "not recorded" means the file does not hold the value, or wormscore does not read it for
that format (scan settings are read for Leica, Nikon and Olympus `.oir` files). From 1.27.0 the Measurement
paragraph says, for each settings group where a brightest spot or outlined region reached the detector maximum,
how many did per genotype and that brightness differences there are underestimated. Names and whether imaging was blind come from the `blinding` section of `config.json`
(`coded_by`, `scored_by`, `imager_knew_genotype`); anything not set is left in [brackets] to fill in.
From 1.28.1 genotype names have their genetic parts in Markdown italics (`_unc-86(e1416)_`, `_flp-17::GFP_`)
and the rank tests' p-value is written `_p_-value`, as the _C. elegans_ nomenclature and journal style set them
(`nomenclature.py`; the app shows the same parts in italics, `wsGeno` in `static/terms.js`). Gene names,
alleles, transgenes, rearrangements, reporter fusions as a whole and species names are italic; stages,
protein names (FLP-17), strain names (N2) and other words are not. Genotype names are typed freely, so a
word that only looks like a gene name (lowercase letters, a hyphen, a number) is set in italics too.
When the scoring criteria say how to tell the neurons apart (`scoring.neuron_order`), the draft quotes it. When they do
not and the names differ only by a number (Neuron 1, Neuron 2), it says that the numbers are the order the scorer
chose: a percentage for "Neuron 1" is then not one cell's. The rule is wording, like a definition, so changing it does
not stop the planned tests. That it should go by position and not by brightness is wormscore's own advice: with a rule
such as "the brighter one", Neuron 1 would be the brighter cell by definition.
The draft also says how many of the included images the results rest on when some do not count (scored as not
usable, with the reasons; not scored; set not to count; left out by a later rule), and its table gets a column for
them. The side of a neuron is described only when at least one was given, the measurement of outlined cells
only when at least one was outlined on an image the results rest on, and the brightness range is named from the view recorded with each score
(both ranges, with the number of scores saved in each, when both were used). The view is the one shown when the
score was saved: a scorer may have looked at the other one before.
Check every sentence before use.

### made_from.json

SHA-256 checksums of what the results were made from: the saved scores, the outlines' measurements, each code's
genotype, the scoring, analysis, measurement and exclusion settings where they differ from wormscore's defaults, and
second scorers' scores; the time a score was saved is left out. They are taken before the scores are read. The home page
compares them to say when the results are older than a change. A bleed-through measurement, if there is one, has a checksum too:
no result is made from it, but the Methods draft gives it, so the home page says when it was measured after the draft was written.
When the genotypes' checksum differs only by images added since (`added_on` in the key), it says that the set of images changed.
File times are not used, so copying or moving a project changes nothing.

## 9. Limits to state

- **Brightness** depends on detector gain, laser power and the microscope. Numbers are comparable only
  within a settings group (same microscope and settings). HyD and PMT gain are not simple multipliers
  (a PMT's gain rises as a high power of its voltage: Hamamatsu, Photomultiplier Tubes handbook, 4th ed.,
  section 4.2.2; a HyD's gain is a percentage setting, not a voltage), and the grey values "do not indicate
  absolute brightness values" (Leica Science Lab, "From Light to Mind: sensors and measuring techniques in
  confocal microscopy"), so no correction between settings is attempted.
- **Calls** are human judgements made on fixed display ranges; the software records but does not make
  them.
- **Filter size and background ring** are not taken from a published protocol; they are settings and
  are logged.
- **One version per project.** `log.md` records the wormscore version at every step. Updating between
  Build blind set and Unblind would put two versions in the Methods; the app warns before such an
  update and defaults to Not now. If it happens, the Methods draft names every version `log.md`
  records from the build of the current blind set to unblinding (Scan data, Build and Add new images
  each record one), and says which one computed the results.
- **Identity channel.** No correction is made for bleed-through between channels or for the
  depth shift between colors (chromatic aberration), which is not measured. Acquire channels sequentially, image
  single-label controls, and remember that gut autofluorescence shows in red too, so a suggestion on
  the identity channel can still land on gut granules.
- **Files you open.** XML metadata is parsed with Python's standard library, whose Expat parser does not
  fetch external entities or open network connections. Python's documentation warns that Expat older than
  2.7.2 can be overwhelmed by entity-expansion attacks ("billion laughs"); only open files you trust.
- **What the scoring page receives can tell microscopes and sessions apart.** With each coded image the
  page gets its size in pixels, number of planes, pixel size, z-step, its microscope's display range
  (one per microscope, so images from one microscope share it), the detector's saturation value and the
  image's flags. None of these names a genotype, but a scorer can tell images from different microscopes,
  objectives, zooms or stack settings apart. If genotypes were imaged on separate microscopes, or in
  separate sessions with different settings, a scorer could group images by genotype from these alone,
  which weakens blinding: image the genotypes in the same sessions, mixed, and state it if they were not.

## Projects made with earlier versions

Updating alone never changes a project's results. What an older version read or wrote differently
matters when you interpret a project it built, or when you run Scan data again. The
[changelog](../CHANGELOG.md) has the full list, with a "Who is affected" note wherever a change can alter
what an existing project shows.

**Readings changed by the review of 1.26.31 (from 1.26.32)**

These apply to a project when it runs Scan data with 1.26.32 or later; until then it reads as it was
scanned, and slide and control images are read at the level its own images were.

- In an OME-TIFF set (a Micro-Manager companion file, or a Bio-Formats export split over several files),
  each file is matched to the OME image that names its planes. Before, the images were matched by
  position, so a file of the second position (or a set with an earlier file missing) was read with the
  first image's channels, pixel size, date and plane count.
- A Nikon `.nd2` date that reads both ways (06/03/2009) is read day first when only that reading agrees,
  within a day, with the absolute time the file stores for its first frame; otherwise it is read as before.
- A Leica line scan (one line over time, or an xz scan) is listed with the flag "a line scan, not an image"
  and never coded; a file of only line scans is refused, as `.oir` line scans have been since 1.26.28.
- An OME-TIFF whose metadata lists more channels than its pixels hold along the channel axis (FLIM files
  with ModuloAlongC) is left UNRESOLVED with a flag; before, a channel past the first could read another
  channel's pixels or fail.
- An OME-TIFF in the 2008-09 schema or older gets its acquisition date from `Image/CreationDate`.
- An ImageJ TIFF whose calibration is not in micrometres gets no z-step (it was read as micrometres in any
  unit); the pixel size was already refused.

The Build step says what a rebuild would change for coded images (channels, pixel size, z-step, planes,
images that no longer pass the inclusion rules, imaging days).

**Settings and bit depth**

- **Before 1.26.7,** gain and laser power were not read for Zeiss, Nikon and OME-TIFF, and Zeiss
  camera files were read as 16-bit. A project built earlier keeps its settings groups and saturation
  level until it runs Scan data again. If the new scan would change them for images that already have
  a code, the Build step says what would change, and the rebuild that applies it records the same in
  `log.md` (for example "4 coded images move from settings group A to B"). Scores never change. From
  the review of 1.26.31 it also says when coded images keep their group but their recorded settings,
  microscope name, z-step or objective are read differently (all of which the Methods draft reports);
  before, only group moves, pixel size, planes, saturation and a newly read objective were said.
- **Before 1.26.11,** laser power and detector voltage were not read for Nikon A1 and AX confocals.
- **Before 1.26.12,** an OME-TIFF value given on the instrument's detector or light source, not on the
  channel, was not read.
- **Before 1.26.13,** the settings text said "HyD gain" for every Leica detector, and the objective of
  an OME-TIFF written by Bio-Formats read "40.0x/1.2000000000000002 Water" where it now reads
  "40x/1.2 Water". After a new scan the key and the Methods draft carry the new wording. Wording alone
  moves no image: such settings keep their group and letter (also for images added later), nothing is
  warned, and flat-field slide images measured before still match their images.
- **1.26.14 to 1.26.16** wrote both values of an Olympus `.oir` laser share that the file records
  twice, and flagged the image, which also put it in another settings group than images taken at the
  same settings. Since 1.26.17 the image's share is used alone where the file's second record agrees.

**Which files and channels were read**

- **Before 1.26.5,** a magnification written with a decimal (`63.0x`) was read as 0x and the image
  left out. An OME-TIFF cut short, or a set with a file missing, was coded with black planes. An image that could not be read, or a
  file with no pixel size, stopped the whole build, and a file open in another program stopped Scan
  data.
- **Before 1.26.8,** OME-TIFF pixel sizes in nm or mm were read as micrometres (wrong by a factor of
  1,000, which affects the z-extent rule, the display scale and region sizes); OME-TIFF files in the
  2010 to 2015 schemas, and sets whose metadata is in another file, were not read; a Leica sequential
  scan from current LAS X gave no reporter channel; "TLR-4", and "BFP" in projects that do not use BFP,
  were read as brightfield ("BFP" in projects that use it was fixed in 1.26.0), and "TD" and "TPMT"
  were not; and tile scans, other extra dimensions and uncalibrated Nikon pixel sizes were not flagged.
- **Before 1.26.13,** OME-TIFF files in the 2008 schema were read with no channels, and
  `manifest.csv` gave no reason for a Nikon colour picture.
- **Before 1.26.14,** Olympus `.oir` files were not read.

**Results**

- **Before 1.26.4,** a call named `+` or `-` matched no call at unblinding and was never counted as a
  defect; an override was needed to unblind below `min_scored_worms` even with every image scored; and
  the three warnings under "Warnings" in section 8 were not given.
- **Before 1.26.13,** the `imaging_date` column of `per_neuron.csv` held the first 10 characters of
  the date as the file wrote it.

**Builds**

- **Before 1.26.3,** a build did not stop for a missing `key.csv` or a missing image file. A rebuild
  that kept the codes after Add new images worked the display ranges out again over all images, so
  images already scored could look different, and it did not keep the settings-group letters or
  `added_on`.
- **Before 1.26.15,** a rebuild deleted `blind/` first, so a failure left only part of the coded
  images until the next rebuild, and a failed Add new images left folders that stopped every later
  one.
- **Flat-field correction, before 1.26.15:** a rebuild after scoring began corrected every image again
  with all sessions and recorded no warning. In a project where slide images were added after scoring
  began and the blind set was then rebuilt, images scored before the rebuild were scored on the
  earlier correction, while the measurements use the later one. Before 1.26.16, `key.csv` alone recorded
  the correction, in words that can fit two sessions; keys built then still warn when they do.
- **Joint bleed-through fit, 1.26.0 and 1.26.1:** collinearity was checked with the centred variance
  inflation factor, which missed channels that share an offset.
- **Before 1.26.18,** a Nikon or Olympus date written day first with AM or PM (17/7/2009 4:01:38 PM) gave no
  flat-field day, so such images used the average of the microscope's sessions; projects scanned
  before keep that reading until they run Scan data again.
- **Before 1.26.18,** OME-TIFF files in the `2016-DEV0` schema were not read, and a Micro-Manager style OME-TIFF whose planes are described only in its
  `.companion.ome` file was read as its first plane, flagged "illuminations".

**When a feature arrived.** A project scored before a feature arrived has no record of it, except
for the checks that run on finished projects (bleed-through, gut autofluorescence).

| Version | Feature |
|---|---|
| 1.0.0 | marker presets, the identity channel |
| 1.3.0 | the recorded score form |
| 1.4.0 | scales, counts, rank outcomes, questions once per animal |
| 1.5.0 | criteria recorded from the home screen |
| 1.6.0 | changing locked criteria with a reason |
| 1.14.0 | questions for each side |
| 1.15.0 | the reference genotype in the plan |
| 1.18.0, 1.19.0 | tilt in 3D; the identity channel in 3D |
| 1.20.0 | bleed-through check |
| 1.21.0, 1.21.1 | flat-field correction; fallbacks instead of stops |
| 1.21.2 | changing the plan or the image folders with a reason; repeats placed closer in small sets |
| 1.22.0, 1.25.0 | gut autofluorescence check; its flags in Browse |
| 1.23.0 | several identity channels |
| 1.24.0 | markers in Project settings |
| 1.26.0 | joint bleed-through fit |
