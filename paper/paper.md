---
title: 'wormscore: blind scoring and fluorescence measurement of neurons in confocal z-stacks'
tags:
  - Python
  - Caenorhabditis elegans
  - neuroscience
  - fluorescence microscopy
  - blinding
  - image analysis
authors:
  - name: Arjun Bansal
    # TODO(author): replace with your real ORCID iD before submitting.
    orcid: 0000-0000-0000-0000
    affiliation: 1
affiliations:
  # TODO(author): replace with your institution (and department if wanted); add a ROR ID if it has one.
  - name: TODO, Institution, Country
    index: 1
date: 25 November 2026
bibliography: paper.bib
---

# Summary

Many studies of the worm *Caenorhabditis elegans* compare mutant and normal animals by looking at a
fluorescent protein in individual, named nerve cells and deciding, animal by animal, whether each cell is
bright, dim or missing, whether its axon reaches its target, or how much of its dendrite is left. A
person who knows which animal is which can be swayed by that knowledge. wormscore is a desktop
application for making these judgements blind and keeping a record of how they were made. It reads the
microscope's own files, gives every image a random code, and keeps the key that links codes to strains in
a folder the scoring page never reads. The scorer answers questions fixed before scoring starts, on
images shown at the same brightness, and can outline cells to have them measured. Afterwards, wormscore
joins the answers to the strains and writes tables, the share of animals affected in each strain, the
tests planned in advance and a draft Methods paragraph.

wormscore is written in Python (3.12 or newer) and distributed under the MIT license as Windows and macOS
apps and a PyPI package. Nothing is uploaded: the scoring page is served from the user's own computer.

# Statement of need

Worm cell-fate papers score each identified neuron in every animal; papers from the Hobert lab, for
example, call each neuron on, dim or off and compare genotypes with Fisher's exact test [@Yemini2021;
@Reilly2022]. Such calls are open to observer bias. In a text-mining study of life-science papers, about
14% reported blind data recording, and in 83 matched pairs of evolutionary-biology experiments the
non-blind ones reported effects about 27% larger [@Holman2015]. The ARRIVE 2.0 guidelines ask who knew
group allocation at each stage [@PercieduSert2020], and microscopy guidance asks for criteria fixed in
advance, blind analysis, the same adjustments for every image compared, recorded acquisition settings and
no saturated pixels [@Jost2019; @Schmied2024; @Waters2009].

In practice these requirements are often met by hand: renaming files, keeping a key in a spreadsheet, and
setting display ranges in a general-purpose viewer. Each step can leak the genotype or lose track of
which settings a number came from. wormscore is for biologists who score identified neurons in confocal
or widefield z-stacks (stacks of images through the animal) and want blinding, fixed display, measurement
and record keeping in one place, without writing code. It is not tied to one neuron, marker or organism.

# State of the field

General tools such as Fiji [@Schindelin2012] and napari [@napari] can view and measure these images, but
have no blinding built in; a napari plugin, napari-allencell-annotator, can shuffle images and hide their
names [@AllenCellAnnotator]. Fiji's Blind Analysis Tools plugin [@BlindAnalysisTools] and SIAL
[@Tyrpak2020] copy files under coded names with a key, then record one decision or score per image; SIAL
can also save Fiji's measurements of drawn regions. Blinder [@Cothren2018] shows images in random order,
records one score per image and can re-show a share of them to test a scorer's consistency. Tyche
[@Schippers2024] lets several observers score images blind in a web browser. QuPath [@Bankhead2017] can
mask image names in a project, and the mask can be turned off at any time [@QuPathProjects]. NeuroPAL ID
[@Yemini2021] identifies many neurons in NeuroPAL animals and records each neuron's reporter level
[@NeuroPALInstructions], but describes no blinding. Segmentation tools such as Cellpose [@Stringer2021],
ilastik [@Berg2019] and CellProfiler [@Stirling2021] outline many cells automatically, and ilastik can
sort them into trained classes, but they do not name each cell as an identified neuron.

None of these records several calls per identified neuron per animal under blinding, fixes the display
range per microscope across both genotypes, and links every number to its file, series and acquisition
settings. Extending one of them would not remove these limits: the per-image blinding tools are built
around one decision per image, and a plugin that blinds a general viewer from the outside leaves the
original files, their headers and the name mask one step away from the scorer. wormscore is therefore a
separate application whose scoring page is only ever given coded images. The comparison, with a source
for each claim about other tools, is in the repository's `docs/COMPARISON.md`.

wormscore also does less: it reads fewer formats than Bio-Formats [@Linkert2010], does not segment cells
at scale, and has no regression or mixed models.

# Software design

A project is a plain folder: `config.json` holds the settings, every step appends the parameters it used
and the software version to `log.md`, results are CSV files, and the `key/` folder holds the random seed
and the code-to-file key.

**Reading files.** Leica, Zeiss, Olympus, Nikon, OME-TIFF and ImageJ files are read with dedicated
readers [@liffile; @czifile; @oiffile; @oirfile; @tifffile; @nd2] rather than a converted form, because a
reporter's brightness depends on detector gain, laser power and averaging, and conversions can lose or
misreport them (a plain TIFF drops the z-step, and Bio-Formats misreads the first detector's gain in some
CZI files, [ome/bioformats#4029](https://github.com/ome/bioformats/issues/4029)). Images from one
microscope with the same settings form a settings group, and brightness is compared only within a group.
If the reporter channel cannot be identified from the metadata, the image is set aside rather than
guessed.

**Blinding.** The scoring page is served by Python's standard-library HTTP server, listening only on the
local machine. It never reads `key/` and never sends file names, genotypes or brightness numbers; tests
check this. It does send each image's size, pixel size, z-step and display range, which can tell
microscopes and sessions apart, so genotypes imaged on different microscopes are less well blinded. The
scoring questions and the analysis plan are written to `log.md` before scoring and locked at the first
saved score, and unblinding refuses to run a planned test whose plan was changed afterwards.

**Scoring criteria.** Each neuron gets a call and a side, plus yes/no, choice, scale or count questions.
Templates follow published *C. elegans* scoring of fate reporters [@Reilly2022], axon guidance
[@Schmitz2007; @Xu2015], neurodegeneration [@Bijwadia2021], dendrite length [@Heiman2009; @Low2019] and
cell position [@Chng2003]; the value taken per animal and the statistical tests are wormscore's own, and
each template names its source.

**Display and measurement.** Each microscope gets fixed linear display ranges computed once over all
included images of both genotypes, with no per-image autoscale. Drawn and suggested cells are measured
with NumPy [@Harris2020] and SciPy [@Virtanen2020]; the numbers are never shown while scoring.

**Statistics.** Neurons within an animal are not independent replicates, so each animal gives one value
[@Lazic2018]. Unblinding computes the share of affected animals and two-sided Fisher's exact tests within
each microscope, with a Bonferroni correction. Scales and counts are compared with the Mann-Whitney
statistic, with p-values from rearranging the pooled midranks rather than a normal approximation. An
optional test of genetic interaction compares a double mutant with the share expected from the single
mutants under a model chosen before scoring, adapted from @Mani2008. Hidden repeat images measure one
scorer's consistency and a second scorer can score a coded package on another computer, both reported as
percent agreement and Cohen's kappa [@Cohen1960], weighted for ordered calls [@Cohen1968].

# Research impact statement

<!-- TODO(author): JOSS needs evidence of use. Cite the preprint or paper of the BAG study once it is
posted (bioRxiv), or describe the project so the editors can verify it, and add any other group that uses
wormscore. -->

wormscore was built for, and used throughout, a blind-scoring study in *C. elegans* in Dr. Martin
Hudson's lab at Kennesaw State University, which asked whether *ngn-1* and *hlh-16* act redundantly to
specify the BAG sensory neuron. Version 0.14.0 coded, scored and analysed 210 images from a Leica SP8, a
Zeiss LSM 800 and a widefield microscope (A. Bansal, unpublished research paper dated 3 December 2026).
The results were recomputed with version 1.26.21, after a new scan of the files and a new build, and
again after an independent review of version 1.26.31; every count, share and p-value was unchanged.

Every number depends on how the image files are read, so the reading was checked independently: the
values shown by the "Check the reading" command were compared field by field with the vendors' own
software (LAS X, ZEN, NIS-Elements Viewer and OlyVIA) on real files; the reading of files from 33 public
datasets was compared with what their authors wrote about the acquisition; and a tool in the repository
compares wormscore's reading of each file with Bio-Formats' and prints every difference. The 1,313
automated tests run on GitHub for every push, including tests that read real Nikon, Olympus, Leica and
Zeiss files and drive the scoring page in two browser engines, and tests that pin the statistics to
worked examples printed in the cited papers. These checks are listed in `docs/METHODS.md`, and the
published sources in `docs/SOURCES.md`.

Two demonstration projects are built by one command each: simulated heads with their true genotypes, and
four real larval heads with marked BAG neurons from @Sun2021 [@SunData2021]. Each release is archived on
Zenodo with its own DOI under a concept DOI (10.5281/zenodo.23520610), and `log.md` records which version
ran each step, so a study can cite the exact version it used.

# AI usage disclosure

<!-- TODO(author): rewrite in your own words; keep the models and versions, where Claude was used, and the
last sentence only if it is true. Add or remove design decisions so that the list is only yours. -->

wormscore was developed with Claude Code (Anthropic) between October and November 2026, using Claude Opus
5.5 (claude-opus-5-5) and, on 17 and 18 November, Claude Fable 5.2 (claude-fable-5-2). I directed the
development; Claude wrote the code, tests and documentation to my specifications and drafted this paper,
which I rewrote. The requirements came from my blind-scoring study of the BAG neurons: the scoring page
never receives the key, file names or brightness numbers; display ranges are fixed per microscope so that
dim cells are judged alike in every genotype; each animal gives one value; and planned tests are fixed
before scoring. Where Claude proposed alternatives, I chose between them. A review of version 1.26.31,
carried out with Claude, re-checked the code and opened every cited source; I reviewed its findings and
fixes. I reviewed, edited and validated all AI-assisted outputs and made the core design decisions.

# Acknowledgements

<!-- TODO(author): state funding, or write that there was no specific funding. -->

I thank Dr. Martin Hudson (Kennesaw State University), who proposed the BAG project that wormscore was
built for and provided the strains and the lab's 2022 images.

# References
