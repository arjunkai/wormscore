# wormscore user guide

Everything the app does, step by step. The [README](../README.md) is the short version.
[METHODS.md](METHODS.md) says how each number is computed and what to write in a paper.

**Contents**

- [Before you start](#before-you-start): check the reading of one file, copy your data, make a project
- [The five steps](#the-five-steps): Scan data, Set scoring criteria, Build blind set, Score, Unblind
- [Browse images](#browse-images)
- [Open image](#open-image)
- [Scoring criteria](#scoring-criteria)
- [Markers and identity channels](#markers-and-identity-channels)
- [Results](#results)
- [Analysis settings](#analysis-settings)
- Optional features: [hidden repeats](#hidden-repeats), [a second scorer](#a-second-scorer),
  [a practice set](#a-practice-set), [flat-field correction](#flat-field-correction),
  [bleed-through check](#bleed-through-check), [gut autofluorescence check](#gut-autofluorescence-check)
- [Project folder](#project-folder)
- [Updates](#updates)
- [The demo](#the-demo)
- [File formats](#file-formats)
- [Other ways to run wormscore](#other-ways-to-run-wormscore)
- [If something goes wrong](#if-something-goes-wrong)

The home screen shows the five steps in order, with progress and time left. Each step also has a
command, given here in `code`, for the command line or a script. A small **?** next to a term (blind
set, ROI, settings group, primary outcome and others) gives a one-sentence definition: click it or
press Enter; Escape closes it.

## Before you start

**Check the reading of one file first** (two minutes, once per microscope). Click **Check the
reading** under Scan data (shown until the blind set is built) and choose one microscope file
(`wormscore check-reading <file>`; `--series N` for another image of the file, `--project <folder>` to
use a project's markers instead of a GFP reporter; in the app the open project's markers are used).
It lists, for one image, what Scan data would record: objective, pixel size, z-step, planes, bit depth,
each channel with its role, and the reporter's detector, laser and averaging settings. Each value comes
with where Leica LAS X, Zeiss ZEN, Nikon NIS-Elements or the Olympus FluoView software shows it. Open
the same image there and compare. It reads only the file's metadata and changes nothing. If a value
differs, [open an issue](https://github.com/arjunkai/wormscore/issues/new) with the text (the Copy
button copies it).

**Copy your data to a local folder** (recommended).
`wormscore copy D:\from\drive C:\data\my_copy` copies every file, checks each one by SHA-256 and makes
the copies read-only.

**Make a project.** **New project** opens **Project settings**
(`wormscore init C:\projects\my_project`, then edit `config.json`).

- Choose each folder of images. Images do not need converting: wormscore reads the microscope files
  as they are.
- Write the genotype rules: a pattern such as `*ctrl*` and the genotype it means. Beside them the page counts what
  the rules make of the images, so a typo shows before you build anything: at first by the files' names, and after Scan data
  image by image (one file can hold several). A rule that matches no image, or
  images that match no rule, are also named under Scan data and before the blind set is built. While you score blind wormscore says
  nothing about it, because that could tell the genotype of an image you added; after Unblind it does again. `*` stands for any
  text. A transgene's name can be typed as it is, with its square brackets; `[12]` or `[a-c]` stands for one of those.
- Leave images out by pattern if you need to.
- Choose the markers and the main analysis settings. The remaining settings are in `config.json`; see
  [`examples/config_example.json`](https://github.com/arjunkai/wormscore/blob/main/examples/config_example.json).

## The five steps

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/arjunkai/wormscore/main/docs/img/home-dark.png">
  <img src="https://raw.githubusercontent.com/arjunkai/wormscore/main/docs/img/home.png" alt="The home page: a project with its five steps, from Scan data to Unblind" width="820">
</picture>

### 1. Scan data

`wormscore inventory my_project`

Lists every file in `outputs/manifest.csv` (raw image, duplicate, derived projection, reference,
hidden system file) and every image in `outputs/inventory.csv`, with its metadata and which channel is
which. Check the flags column.

A file that cannot be read (damaged, cut short, or open in the microscope software) is listed with
the reason and left out. It never stops the scan or the build.

### 2. Set scoring criteria

**Set criteria** opens the criteria: what the scorer answers for each image (see
[Scoring criteria](#scoring-criteria)). Pressing Save records them in `log.md`, even if you keep the
defaults. They lock at the first score.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/arjunkai/wormscore/main/docs/img/guide-criteria-dark.png">
  <img src="https://raw.githubusercontent.com/arjunkai/wormscore/main/docs/img/guide-criteria.png" alt="The criteria editor: the neurons in each image and the call for each, with a preview of the scoring form on the right" width="820">
</picture>

On the command line this step is optional: the criteria in `config.json` (the defaults unless you
changed them) are recorded when you build the blind set.

### 3. Build blind set

`wormscore prepare my_project`

Applies the inclusion rules, gives every image a random code, finds and measures suggested cells, and
writes the sealed key. The first build asks before it starts, and offers to set the criteria first if
you have not saved them. Excluded images and the reasons are in `outputs/excluded.csv`.

**Leaving images out by name.** For example a plate with the wrong reporter: add
`"exclude": [{"match": "*pattern*", "reason": "why"}]` to that source.

**Images taken after scoring started.** Scan data again, then click **Add or rebuild** on the
Build step and choose **Add new images** (`wormscore prepare my_project --add-new-images`). Existing codes stay the same and new images get
codes after the last one.

**After scoring has started,** the folders and rules that built the blind set are locked. You can
still add a folder for new images. **Change anyway** unlocks them with a reason, which is written
to `log.md`:

- A moved or renamed folder is followed by the coded images.
- A corrected genotype rule is applied to the coded images. Each change is listed in
  `key/changes_after_scoring.csv`. Unblinding uses the new genotypes, and the summary, merged.csv and
  the Methods draft say how many images changed, when, why, and whether it was after you first
  unblinded. If you only give a genotype another name, the analysis plan follows it and the planned tests still run.
- A new exclusion rule leaves matching images out at unblinding. The summary and the Methods draft
  say so, and say whether the rule was added after scoring began or after you first unblinded; the tests
  are then marked (`late_exclusion`). The images keep their codes, so rebuilds and Add new images go on working.

### 4. Score

`wormscore app my_project`

For each coded image:

1. If there is a note at the top, read it and tick it, or answer what it asks.
2. Give each neuron its call and answer the other questions.
3. Click **Save score**.
4. Optional: outline each cell body and click **Save outlines**. The quickest way is **Click a cell**: click once on a cell and
   its edge is found, wherever on the cell you click. Look at the outline; if it is not the cell you mean, click again or draw
   it with **Circle** or **Outline**. Use one way for all cells you compare. You can also accept a suggestion. A suggested spot can be
   empty background, and two touching cells can share one, so check it against the image first.

<img src="https://raw.githubusercontent.com/arjunkai/wormscore/main/docs/img/scoring.png" alt="The scoring page: a coded image of a worm head with the questions for each cell on the right" width="820">

**From image to image.** The line at the top names the image that is open and how many are scored. The arrows beside it go to
the image before and after; the line itself opens all images, a box for each: full once it is scored, half full once it was begun, with
a ring if it was changed and not saved or has something new to confirm. **Next image** goes to the next one that is not
scored; once all are, the button is the way back to the project, where Unblind is.

**Looking.** In Planes the wheel goes from plane to plane. At 2x and 3x the image is larger than the window: drag it to move it.
The scale stays in view.

**Keyboard.** Every question is a row of buttons. Tab to a question and press the number of the answer
(1 for the first; in a count, the number you counted); the focus moves to the next question. The numbers show on the question that has the
focus. **Ctrl+Enter** saves and opens the next unscored image, on both tabs. **N** (or **Next image**) moves on
without saving; if every question is answered it asks whether to save first. In a project with an identity channel, 1, 2 and 3 switch the channel, so answer with
the mouse or the arrow keys.

**Unsaved answers are kept.** They are stored as a draft (`scoring_drafts/`, never counted as scores), and the
page asks before leaving an image whose answers could not be stored.
After a crash or a restart, open the image again and click Save. If the criteria change while the scoring window is open, it loads the
new ones and asks whether to keep what you had not saved.

**Interim totals**, beside the number of images scored, shows your answers so far, pooled over all images: images
scored and not usable (and why), the calls, the share of images with a defect call (hidden repeats are images too), confidence, time
per image and time left. It also compares the first and second half of the images you scored. Codes
are in random order, so a large difference suggests the criteria are being applied differently over
time. Nothing is shown by genotype or about hidden repeats, not even counts, since a count that
changes after a save would reveal that image's genotype. Each look is recorded in `log.md`, and the
Methods draft says how many were taken.

### 5. Unblind

`wormscore unblind my_project --i-have-finished-scoring`

Only when scoring is finished. Reveals the genotypes and writes the results tables and a draft Methods
paragraph (see [Results](#results)). The confirmation says how many images are scored and that
unscored ones are left out. Afterwards the project's page shows how often each call was given, a Methods draft to copy, the
penetrance per genotype and the planned Fisher tests, with **Open results folder** for the full tables.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/arjunkai/wormscore/main/docs/img/guide-results-dark.png">
  <img src="https://raw.githubusercontent.com/arjunkai/wormscore/main/docs/img/guide-results.png" alt="The results on the project's page: the penetrance of each genotype with its interval, how often each call was given, and the Methods draft" width="820">
</picture>

A score saved or changed after the first unblinding is no longer blind. The summary, `merged.csv` and
the Methods draft mark it.

## Browse images

`wormscore browse my_project`

**Browse images**, at the top of the project next to Open folder and Project settings, opens the
scoring viewer with each image's file name and genotype. Use it after Scan data to check images and to
decide the scoring criteria. It has the same views as scoring (planes, 3D, channels, both display
ranges, suggested cells), and you can outline a cell to see its measurements on screen. Nothing is
scored or saved.

<img src="https://raw.githubusercontent.com/arjunkai/wormscore/main/docs/img/guide-browse.png" alt="Browse images: each code with its genotype, the image, and its file, microscope and saved score" width="820">

- **It is recorded.** Each image you open before the build is written to `log.md` and
  `outputs/browsed_images.csv`, and the Build log and the Methods draft say how many images were seen.
  ARRIVE 2.0 item 5 asks who knew the groups at each stage.
- **It is off while you score,** from Build blind set until Unblind, and in a second scorer's package.
  The button shows a lock and says why.
- **After unblinding** it opens again, to look up a code (for example W0010) with its genotype, file
  and saved score. The list shows what each neuron was called, and the search finds it: `missing`, or `not usable`.
- **An image in the wrong group.** **Change**, beside its genotype, opens Project settings with a rule for that one file. After scoring has
  begun it asks for a reason. Then click **Unblind again**; the results name the image. A file with several images moves as a whole.
- **Brightness before the build.** Enhanced and Extra bright are set from each image alone until the blind set exists,
  so compare brightness between images with Standard.
- **If the key folder is moved away during scoring** (for example to keep it sealed elsewhere),
  Browse stays off. Put the key back before you build again or unblind: once scores are saved, a build
  without the key is refused.

### All metadata

The last line of an image's details, **All fields in the file**, opens a page (in a new tab) with every
metadata field the reader gets from the original file, as Fiji's Show Info or LAS X's Properties list them.
wormscore's reading is at the top (microscope, objective, gain, laser, averaging, scan settings, pixel
size, z-step) with where the microscope software shows each value. Below it, every field under its
section: type in the box to search, **Copy** for a spreadsheet, **Download .txt** to keep the page or
attach it to an email, **Save as PDF** to print it. Nothing is written.

### Settings report

**Settings report**, at the top of Browse images, opens a page that shows which settings compared images
share. For each settings group: what all its images have in common, what differs (zoom 1.09 to 1.44, say,
also by genotype), how many brightest spots reached the detector maximum (after unblinding), and a table of
every image with its file, settings, pixel size, z-step, planes, objective and whether it is counted.
Choose one group under **Show**. **Save as PDF** prints it with page numbers and the table header on every
page; **Download CSV** gives the same table for a spreadsheet.

`wormscore report my_project --group J` saves the page and its CSV (by default as
`outputs/imaging_settings.html` and `.csv`); open the page and click Save as PDF.

- The report and All metadata open only when Browse does: before Build blind set and after Unblind.
- The report is made from the project's records. A value an older version did not record says so, for
  example "not recorded at Scan data (scanned with wormscore 0.14.0)"; Scan data with this version records
  it.

## Open image

`wormscore open my_image.czi`

**Open image**, in the menu on the left under Open project, shows one microscope file in the same
viewer without making a project: planes, 3D, the display ranges, suggested cells, measuring an outline,
and All fields in the file. Each image in the file (each series of a `.lif`, say) is a line on the left.
Nothing is saved.

- **Which channel.** A file with more than one fluorescence channel asks which one to show and measure.
  The GFP reporter, if wormscore finds one, is first. From the command line: `--channel 2`.
- **Brightness.** Enhanced and Extra bright are set from each image alone, so compare brightness between images with
  Standard.
- **Files in a project.** A file inside an image folder of a project on the list does not open while that
  project is scored blind (from Build blind set until Unblind), so it cannot get around the Browse lock.
  Otherwise each image you view is recorded in that project, as Browse images records it, and the Build
  log and the Methods draft name Open image. A project that is not on the list is not checked.

## Scoring criteria

**Set criteria** on step 2 (later **Edit criteria**, and **View criteria** once they are
locked) opens the criteria on their own page, with a live preview of the score panel. Project settings
has the project name and image folders. Older versions and `log.md` call the criteria the score form.

### Templates

**Start from a template** offers:

| Template | What the scorer answers |
|---|---|
| **Fate reporter** (what a new project starts with) | each neuron on / dim / off, with dim judged against wild type at the same settings |
| **Axon guidance** | yes/no questions about the axon, phrased around its target, and whether it crosses the ventral midline |
| **Neurodegeneration** | each dendrite scored 0 to 6 |
| **Dendrite length** | full length / short; add a partial level if you need one |
| **Counts and position** | marker-positive cells counted on the left and on the right side, and each neuron's cell body in place, anterior or posterior |
| **Blank** | nothing yet |

Each template follows published scoring and names its source in the list and in its rules. Projects
made before 1.10.0 keep normal / dim / missing.

### Neurons, calls and definitions

- **Neurons and calls:** name the neurons and the calls, and tick which calls count as a defect. Each call is one line: its name, what it
  looks like, the tick, and an X that removes it. A new call starts without the tick.
- **A count of cells** for each image is off in a new project, since no percentage uses it. Switch it on under **Per-image questions and general rules**.
- **Their order:** drag the six dots in front of a row, or click them for **Move up** and **Move down**. With the keyboard on the dots, the
  arrow keys move the row. Neurons, levels, questions and genotype rules have the same dots.
- **What each answer means:** each call, and each answer of a Choice or Scale question, can have a
  short definition and a **reference image** (PNG or JPEG), for example what "dim" looks like. The
  scoring page shows them in a **What each answer means** box above the neurons. Click a thumbnail to
  see it larger, beside the image being scored. A definition is also the answer's tooltip.
- **Reference images** are added with the picture sign at the end of the line. Click the small picture to see it large, to choose another one
  or to remove it. They should come from outside the blind set, such as a pilot or a published figure.
  They are copied into the project's `criteria/` folder and go into second-scorer packages. The
  definitions and each image's SHA-256 are written to `log.md` with the criteria, and the Methods
  draft says they were shown.
- **Rules:** the general rules list is for instructions that are not about one answer.

### Extra questions

Each extra question is asked **for each neuron**, **for each side** (left and right, for example the
cells counted on each side) or **once per animal**. For each you set:

- an **Outcome** name, which says what the question measures (for example "process defect");
  questions with the same outcome name are combined, and only questions with one are tested;

- whether it is required;
- an optional "can't tell" answer, which is never counted as an answer: that neuron, side or animal is
  left out;
- the calls for which it is skipped, for example "not seen" (only neurons have a call).

A question for each side is shown once, with a Left and a Right row of answers, and saved as
`left_<id>` and `right_<id>`. For a Yes / No or Choice outcome each side is assessed like a neuron.

There are four answer types:

| Type | Answers | How it is tested |
|---|---|---|
| **Yes / No**, **Choice** | tick the answers that count as a defect | Questions with the same outcome name are combined (the animal has that defect if any answer is a defect). Each outcome gets Fisher's exact tests at unblinding. |
| **Scale** | levels in order, best first and worst last (0 to 6, or full length / partial / short) | Mann-Whitney test, see below |
| **Count** | whole numbers from a lowest to a highest, the last optionally "that many or more" (0 to 5+) | Mann-Whitney test, see below |

Above 5 levels the builder warns, citing Gibson-Corley et al. 2013 (Vet Pathol 50:1007): a scale with
many levels is prone to reduced repeatability, and 4 to 5 levels has been suggested. It points to the
weighted kappa that unblinding reports when there are hidden repeats or a second scorer.

### How scales and counts are tested

A scale or count with an outcome name is tested on its own; without one it is only recorded. Each animal gets one value:

- **Scale, asked for each neuron:** the worst neuron (default) or the mean of the assessed neurons.
- **Count, asked for each neuron:** the total (default) or the mean per neuron.
- **Asked for each side:** the same over the two sides (the worse side, or the total over both).

Genotypes are compared with the **Mann-Whitney test** on those values, with a permutation p-value,
which is correct with the many ties short scales have. It is exact when there are up to 100,000
rearrangements, otherwise from 100,000 random ones with a fixed seed.

An optional **cutoff** (for example "4 or worse") also gives the share of animals at or past it, tested
with Fisher's exact test.

After Unblind, every question that was tested stands under the penetrance on the project's page, with its table and its tests.

### Other settings

- **Primary outcome:** name one. The results and the Methods draft then call every other test
  secondary.
- **Count for each image:** under **Per-image questions and general rules**, untick **Ask a count for
  each image** when cells are counted another way (the Counts and position template counts each side
  instead). The `cells_seen` column then stays empty.

### Sharing criteria between projects and labs

**Export criteria** saves the criteria, with their definitions and reference images, as one
`.wormscore-criteria.json` file with a name, an optional version and an optional citation.

**Import criteria** in another project reads the file. Nothing is saved until you click Save. It
says so if the file was changed after it was exported or has no checksum.

`log.md` records a SHA-256 checksum of the criteria in use, the same in every project for the same
criteria. For imported criteria the Methods draft names the source and says whether they were used as
published or adapted; for criteria made in the project it reads as it always did.

### The criteria lock at the first score

They also lock once a second-scorer package exists, so the questions cannot change while you score.
Every save is written to `log.md`.

If you must change them afterwards, **change them anyway** on the locked criteria asks for a
reason and writes the change and the reason to `log.md`. Unblinding lists each change with its reason
in the summary and the Methods draft. **change them anyway** is not offered once a second-scorer
package exists.

- **Fixing wording** (question text, rules, an answer's definition or reference image) keeps the
  planned tests.
- **Any other change,** in the app or by editing `config.json` by hand, means unblinding runs no
  planned test and says why. Descriptive tables are still written, and changing the criteria back
  runs the tests again.
- **A call or an answer that you rename or remove** no longer counts for the images scored with it, and
  their genotypes get no percentage until you score those images again or change the criteria back.
- **A neuron that you rename or move** keeps its calls and outlines. What was saved for a neuron that you take out is kept, and
  comes back when you add a neuron with its name. A neuron that you add has no calls until you score the images again.
  Up to 1.30.1 the calls did not follow: wormscore names the images scored before such a change, and what to do about them.
- **A question that you take out** keeps its answers in the same way: they come back when you add it again with the same words.

Leaving the criteria or Project settings with unsaved changes asks whether to save them.

## Markers and identity channels

Set under **Markers** in **Project settings**, or in `config.json`.

- **Not GFP?** Choose the reporter: mCherry, mNeonGreen, YFP, TagRFP, mScarlet, mKate2 or BFP
  (`"marker": {"preset": "mCherry"}`).
- **A second marker that labels the cell,** such as a pan-neuronal mCherry? Choose it as the identity
  channel (`"identity": {"preset": "mCherry"}`). The scoring page can then show the reporter, the
  identity marker or both (keys 1, 2, 3). Suggested cells are found on the identity marker and the
  reporter is measured there, so a dim or missing reporter cell is still found.
- **NeuroPAL?** Choose NeuroPAL as the identity channel (`"identity": {"preset": "NeuroPAL"}`). Its
  four colours (TagRFP-T white, mNeptune2.5 red, CyOFP1 green, mTagBFP2 blue) are shown together in 2D
  and 3D, each scaled per image and never measured. GFP and CyOFP1 are both green, so use keys 1 and 2
  to see each on its own.
- **Your own set:** list up to four identity channels,
  `"identity": [{"preset": "mCherry"}, {"preset": "BFP"}]`. The first one finds the cells.

Markers are found at Scan data, so after a change run Scan data again and rebuild. Once scoring has
started they are locked. **Change anyway** records the change and your reason in `log.md`; it is
not offered while a second-scorer package exists. See [METHODS.md](METHODS.md), sections 2 and 6.

## Results

Unblinding writes to `outputs/unblinded/`:

| File | Contents |
|---|---|
| `merged.csv` | scores, measurements and key, one row per image |
| `summary.txt` | the results in plain text: counts of calls, penetrance and the tests, brightness by call within each settings group, how many brightest spots and outlined regions reached the detector maximum (a group where any did measures brightness differences too small), whether a group's genotypes were imaged on different days, brightest spots at the stack's edge, and any warnings |
| `per_neuron.csv` | one row per animal and neuron, for plotting |
| `penetrance.csv` | animals with 0, 1, 2 ... affected neurons, and the share with at least one with its 95% interval |
| `fisher_tests.csv` | Fisher's exact tests within each microscope, Bonferroni-corrected |
| `methods_text.md` | a draft Methods paragraph on blinding, measurement and statistics |

The project's page says when scores, outlines, genotypes or settings changed after the results were made: click
**Unblind again** to make them again. Close the results files in Excel first; Unblind changes nothing while
one is open, and names it.

To test against a control, choose it under **Analysis** in Project settings (**Compare each genotype
with**; `unblinding.reference_genotype` in `config.json`).

For the Methods draft, fill in the `blinding` section of `config.json` (who coded, who scored) or edit
the [brackets] it leaves.

## Analysis settings

All optional and off unless set. The outcomes come from the scoring criteria; the rest is under
**Analysis** in Project settings, or the `unblinding` section of `config.json`.

- Question outcomes (`question_outcomes`, set by the builder from each question's outcome name): turns the per-neuron questions into the same
  penetrance and Fisher tables, for example "process defect" when a dendrite question is answered
  "no".
- Scale and count outcomes (`rank_outcomes`, set by the builder): writes `rank_outcomes.csv` (per
  genotype: animals, animals left out and why, median and quartiles, % at each level or the mean, the
  share at the cutoff) and `rank_outcome_tests.csv` (Mann-Whitney with the effect size: the chance a
  genotype_a animal scores worse than a genotype_b animal, and Cliff's delta). For a count the effect
  size is the chance of a higher count (`prob_a_higher`), since fewer can be the defect, as when cells
  are lost.
- **Genetic interaction** (`interaction`): tests a double mutant against the value two single mutants
  predict. The default model is independent effects (the product model); additive and same pathway
  are the others. A test set up in the app starts with the likelihood-ratio test, which allows for the
  single mutants' own sampling error. The binomial test (the default in `config.json`, kept for older
  projects) treats their rates as exact and so finds an interaction too often with small groups: in
  17% of simulated runs with 30 animals per genotype and no interaction, against 7% for the
  likelihood-ratio test (see Methods).
- **Only the pairs I list** (`comparisons`): tests only those pairs, with an optional **direction**
  (`alternative`; one-sided tests need listed pairs). Bonferroni counts only them.
- **Second definition of affected** (`secondary_defect_calls`): descriptive within one microscope
  unless **Test it too** is ticked.
- **Check of dim calls** (`dim_cutoff_sd`): a measured background cutoff for checking calls against
  numbers afterwards.
- **Compare across microscopes** (`allow_cross_microscope`): for chosen results, with warnings and the
  reason in the Methods draft.
- **Labelled sources** stay in `config.json`.

**These settings are the analysis plan.** They are recorded before scoring and locked once scoring
starts. **Change anyway** beside the lock asks for a reason. The tests then run on the new
settings and are marked as not set before scoring, and the summary and the Methods draft call them
exploratory and give the reason. Clearing settings counts as changing them: deleting the plan from
`config.json` by hand runs no planned test, the same as any other hand edit. See
[METHODS.md](METHODS.md#8-unblinding).

**Hidden repeats**, also under Analysis, are not part of the plan: they decide the codes, so they can
change only before scoring (see [Hidden repeats](#hidden-repeats)).

## Optional features

Each has its own line under the five steps on the project's page.

### Hidden repeats

Intra-rater reliability: how consistently one scorer scores the same image.

**Hidden repeats** under **Analysis** in Project settings (`"reliability": {"repeat_fraction": 0.1}`
in `config.json`)
shows that share of images a second time under new codes. Unblinding then reports how consistently you
scored them (`reliability.csv`).

The share decides the codes. Changing it once the blind set is built rebuilds the blind set with new
codes, which is possible only before scoring; after that it stays as it is.

### A second scorer

Inter-rater reliability: agreement between two people.

1. After building the blind set, click **Create package** beside **Second scorer** on the
   home page (`wormscore export-scorer my_project D:\for_sam --scorer "Sam K" --percent 30`). Choose a name and
   a share of each genotype's images: 1 to 100%, at least one image per genotype, picked at random.
2. Zip the package folder and send it. It holds those coded images in a new random order (plus their
   hidden repeats, if you turned repeats on), the scoring criteria and the display settings. It has no
   key, no file names, no analysis plan and no checksum list.
3. The second scorer opens the folder in wormscore, which then shows only **Score**, and sends the
   folder back when finished.
4. **Import scores** (`wormscore import-scorer my_project D:\from_sam`) checks that it is the
   package made from this project, with the same images and scoring criteria, and stores the answers
   in `scorers/`. A package from another project is refused. Importing the same package again
   replaces the answers imported before; when any differ, wormscore says how many, and `log.md`
   records each import.

At unblinding, `between_scorers.csv` gives percent agreement and kappa for each answer (weighted for
answers with more than two ordered choices; the `kappa_type` column says which),
`scorer_disagreements.csv` lists each image where the answers differ (codes only), and the Methods
draft gets a sentence about it. Your own scores are never changed, and all results tables use only
your answers.

### A practice set

Training against an answer key. Before scoring for real, a new scorer can practise on images someone
has already scored.

1. In a finished (unblinded) project, click **Create practice set** beside **Practice set**
   (`wormscore make-practice my_project D:\practice --n 20`). It copies that many coded images, taken
   in turn from each genotype, with your saved answers as the answer key. Only images you marked sure
   are used, unless you untick that or add `--any-confidence`. The set has no genotypes, file names
   or analysis plan; the key is in `practice_key.json`.
2. The new scorer opens the folder in wormscore and scores every image. The set then shows the
   agreement with the key for each answer (percent agreement and kappa, weighted as above) and lists each image
   where the answers differ, with both answers.
3. In their own project, before scoring, they click **Add a practice result**
   (`wormscore add-practice my_project D:\practice`). It checks the set, computes the agreement again
   from its files and writes it to `log.md` with the key's SHA-256 (the same value is in the log of
   the project the set was made from). The Methods draft says the scorer practised.

### Flat-field correction

Before scoring. Evens out the reporter's light across the field and between imaging sessions, so a
cell at the edge of the field is not judged dimmer than one in the middle.

1. In each imaging session, image a uniform fluorescent slide at the project's settings and, if you
   can, one or more dark images with the light off (their median is used).
2. Choose the folder beside **Flat-field correction** on the project's page.
3. Build. The correction is applied before anything is shown or measured. A blind set already built
   is rebuilt with the same codes.

It is recorded in `log.md` and the Methods draft.

- **A day without slide images** uses the nearest day's, with a warning. The build never stops for it.
- **Slide images for later days** can be added at any time with **Sessions > Add slide images**,
  also after scoring began. Images already coded do not change: once scoring has begun, added slide
  images are used only for images you add later, and a rebuild keeps every coded image as it was
  scored.

### Bleed-through check

For projects with an identity channel. Measures how much of one marker's light lands in the other
channel.

1. Image animals that carry one marker only, at the project's settings. The result is the median over
   the images, with the range.
2. Choose their folder beside **Bleed-through check** on the project's page.

wormscore reports the bleed-through as a percentage and records it in `log.md` and the Methods draft. Measured after Unblind, it
goes into the draft when you click Unblind again.

- **Identity-only controls** matter most: that light would add to the measured reporter.
- **Reporter-only controls** show whether bright cells look brighter in the identity channel, which
  would make them easier to find.
- **With several identity channels (NeuroPAL),** the identity-only controls also fit the reporter
  channel to all of them together, so each one's share is separate from the others' (for example
  CyOFP1, excited at 488 nm like GFP).

### Gut autofluorescence check

After unblinding, for images that also recorded a channel the project does not use, such as blue. It
should carry no label: the app cannot tell, so the Methods draft asks you to confirm it. Gut granules
glow in every channel; the reporter does not.

**Check outlines** measures each outline in the unlabelled channel and flags those that
are bright there too. The flags are listed by genotype in `outputs/unblinded/autofluorescence.csv`,
`log.md` and the Methods draft. **Browse images** then marks flagged codes and names their outlines.
Flags never change a call.

## Project folder

| Path | Contents | Open while scoring? |
|---|---|---|
| `config.json` | every parameter | yes |
| `log.md` | every run: parameters, software versions, counts | yes |
| `outputs/manifest.csv`, `inventory.csv`, `excluded.csv` | what was found and what was left out | yes |
| `outputs/scanned_files.csv` | size, date and number on the drive of each image file, for the check before the first build | yes |
| `outputs/browsed_images.csv` | images viewed with Browse images before the build (only if you browsed) | yes |
| `outputs/auto_measurements.csv` | numbers for suggested spots | avoid until done |
| `blind/` | images for scoring, named by code | used by the app |
| `scoring/` | your scores, regions and their measurements | scores yes; avoid `roi_measurements.csv` |
| `scorers/` | second scorers' packages (which images, checksums) and their returned scores | not needed |
| `key/` | code to file, genotype, settings | **no, not until scoring is finished** |

## Updates

**Updating does not change your results.** New analysis options (such as a new test or hidden repeat
images) only run if you set them, so an existing project scores, measures and reports exactly as
before. Screens and buttons may change. Projects, codes and scores are never touched.

**For a study, keep one version** from building the blind set to unblinding (the app reminds you), and
cite that version: update before you build a blind set or after you unblind.
Every version stays downloadable from the
[Releases page](https://github.com/arjunkai/wormscore/releases), so an analysis can be rerun on the
version it used. What changed in each version is in the [changelog](../CHANGELOG.md).

### The downloaded app (Windows and Mac)

The app checks for a new version when it starts. If there is one, a window shows what is new, with
**Update and restart**, **Not now** and **Skip this version**. Turn the check off in Preferences (at
the bottom of the menu). If the check fails, Preferences says so and has a link to the download page; `app.log` has the reason.

Update does four things:

1. downloads the zip for your computer;
2. checks it against the SHA-256 checksum GitHub lists for it;
3. runs the new copy once to confirm its version;
4. swaps it in after the app closes.

**Going back.** The previous version is kept: **Preferences > Go back to ** swaps it back. Between
Build and Unblind it warns as an update does (the Methods would cite two versions) and asks you to
confirm; `wormscore update --rollback` then needs `--anyway`.

**If the swap cannot be done** (for example a file in the app folder is open in another program),
nothing is changed. The app and the kept copy stay as they were, and you can try again.

**If a project is between Build blind set and Unblind,** the update window warns that updating would
put two wormscore versions in that project's Methods. **Not now** becomes the default, and **Update
anyway** works only after you tick "I understand the Methods would cite two versions". Update before
you build a blind set or after you unblind.

**On a Mac whose app is on another disk than your home folder** (an external disk, for example), the
kept copy is in a hidden folder next to the app (`.wormscore-previous`), so the swap never copies an
app between disks.

**Old versions.** Versions before 0.8.0 cannot update themselves, and on a Mac neither can versions
before 1.26.5: download the new app once.

### From the command line

`wormscore update` checks, `wormscore update --install` installs, `wormscore update --rollback` goes
back. A copy installed with pip is told to run `pip install -U wormscore` instead.

## The demo

In the app: **Try a demo**, then the steps in order (Scan data, Set scoring criteria, Build blind
set, Score, Unblind). From the command line:

```
wormscore demo my_demo
wormscore inventory my_demo
wormscore prepare my_demo
wormscore app my_demo
```

**Simulated worms.** `demo` writes 20 simulated worm heads, 10 per genotype (`--n` changes that):
controls with two normal cells, and mutants with cells that are normal, dim or missing at random.
`demo_truth.csv` holds the truth, to check your calls against later. `--identity` adds an mCherry
identity channel that marks every cell.

**Real worms.** `wormscore demo my_demo --real`, or **Real worm images** in the demo dialog,
downloads four larval heads with the _flp-17::GFP_ reporter, 231 MB, from
[Sun and Hobert 2021](https://doi.org/10.1038/s41586-021-04071-4)
([Zenodo 5602160](https://doi.org/10.5281/zenodo.5602160), CC BY 4.0).

- Each file is checked against its MD5 from the Zenodo record and cached in
  `%LOCALAPPDATA%\wormscore\demo_cache` (`~/.cache` elsewhere). The images are not part of this
  repository.
- _flp-17_ marks the BAG pair of sensory neurons, so every image shows the two cells the form asks
  about. Two L1 and two L2 larvae stand in for two genotypes. All are normal animals, and L2 heads are
  larger, so the group can be guessed from the size: this is for practice.
- The animals carry NeuroPAL, so the demo also shows its four colours (keys 1, 2, 3 switch between
  GFP, NeuroPAL and both).

## File formats

| Format | Notes |
|---|---|
| Leica `.lif` | |
| Zeiss `.czi` | |
| Nikon `.nd2` | with pip, needs the extra: `pip install "wormscore[nd2]"` |
| Olympus FluoView `.oib`, `.oif` | |
| Olympus `.oir` | FV3000, FV4000, FVMPE-RS |
| OME-TIFF | including Micro-Manager style files with a `.companion.ome` |
| ImageJ hyperstack TIFF | only where you turn it on, because ImageJ files do not record which channel is which |

Which channel is the marker and which is brightfield is read from metadata, never guessed.

## Other ways to run wormscore

- **The Windows app** draws its own window with WebView2, the web engine built into Windows 10 and
  11. The older launcher window is still available: `wormscore.exe --classic`.
- **With pip:** `pip install wormscore` installs a `wormscore` command and `wormscore-launcher`, which
  opens the same app window (in your default browser on macOS and Linux). The newest code from
  GitHub: `pip install git+https://github.com/arjunkai/wormscore.git`.
- **In a browser, score in a normal window.** Safari Private windows, Brave, and Firefox with
  fingerprinting protection change the image data a page reads back, which would show as speckle in
  the images. The scoring page checks for this when it opens and shows a warning above the image if
  the window does it.

**In the viewer** you can page through z-planes, turn and tilt the stack in 3D, see which plane the
brightest point under the cursor is in (a double-click opens it), and overlay brightfield.
Brightfield shows the animal's outline and the pharynx, which the fluorescence alone does not: in the
head, the nerve ring lies around the pharynx's isthmus, between its two bulbs, so it shows where a
process enters the ring.

## If something goes wrong

- **"Reconnecting to wormscore..."** The connection to wormscore was lost. The window reconnects by itself. If
  wormscore is not running, the window says so; in the Windows app it has a **Start wormscore**
  button.
- **The app closed while you were scoring.** Unsaved answers are kept as a draft. Open the image
  again and click Save.
- **`scores.json` is lost** but `scores.csv` is still there: the scores are read from `scores.csv`.
- **A file is listed as unreadable.** `outputs/manifest.csv` gives the reason. Close the microscope
  software if it has the file open, and run Scan data again.
- **Small screens.** **Save score** stays in view at the bottom of the panel, and Notes is one line
  until you type more.
- **Something else:** [open an issue](https://github.com/arjunkai/wormscore/issues/new) with what you
  did and what you saw. The project's `log.md` helps; it never names a code's genotype.
