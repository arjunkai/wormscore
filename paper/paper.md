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

Many studies of the worm *Caenorhabditis elegans* compare named neurons in wild-type and mutant animals
by observing a fluorescent reporter and deciding, animal by animal, whether the reporter is bright, dim
or absent, whether the axon reaches its target, or how much of the dendrite is present. An observer who
knows the genotypes may be biased by that knowledge. wormscore scores these observations blind and
records how the scoring was done. It reads microscope files and gives each image a random code; the key that maps codes to genotypes is kept
in a folder the scoring interface never reads. The scorer answers questions fixed before scoring, on
images shown at a fixed brightness, and can outline neurons to have them measured. After scoring,
wormscore maps the scores to genotypes and writes results tables, the proportion of affected animals in
each genotype, the results of tests planned before scoring and a draft Methods paragraph.

wormscore is written in Python (3.12 or later) and distributed under the MIT license as Windows and macOS
applications and a PyPI package. Nothing is uploaded: everything runs on the user's own computer.

# Statement of need

Papers on neuron fate in worms score each named neuron in each animal; the Hobert lab, for example,
scores each neuron as on, dim or off and compares genotypes using Fisher's exact test [@Yemini2021;
@Reilly2022]. This scoring is susceptible to observer bias. In a text-mining study of
7,644 life-science papers, about 15% reported blind data recording, and in 83 matched pairs of
evolutionary biology experiments the non-blind ones showed effects about 27% larger [@Holman2015]. The
ARRIVE 2.0 guidelines ask authors to state who knew the group assignment at each stage
[@PercieduSert2020]. Guidance for fluorescence microscopy asks for criteria fixed in advance, blinding,
the same adjustments for every image compared, recorded acquisition settings and no saturated pixels
[@Jost2019; @Schmied2024; @Waters2009].

In practice this is often done by hand: renaming files, keeping the key in a spreadsheet and setting
display in a general image viewer. Each step can leak the genotype or lose track of which settings a
number came from. wormscore lets biologists score named neurons in widefield or confocal z-stacks (series
of images through an animal) with blinding, fixed display, measurement and record keeping in one
program, without writing code. It is not tied to one organism, neuron or reporter.

# State of the field

Fiji [@Schindelin2012] and napari [@napari] can view and measure these images but have no blinding built
in; a napari plugin, napari-allencell-annotator, can randomize images and hide their names
[@AllenCellAnnotator]. Fiji's Blind Analysis Tools [@BlindAnalysisTools] and SIAL [@Tyrpak2020] copy
images under random codes with a key and record one decision or score per image; SIAL can also save
Fiji's measurements of drawn regions. Blinder [@Cothren2018] presents images in random order, records one
score per image and can show a subset again to test scorer consistency. Tyche [@Schippers2024] lets
multiple users score images blind in a web browser. QuPath [@Bankhead2017] can mask image names in a
project, and the masking can be removed at any time [@QuPathProjects]. NeuroPAL ID [@Yemini2021]
identifies many named neurons in NeuroPAL animals and records each neuron's reporter level
[@NeuroPALInstructions] but describes no blinding. Segmentation tools such as CellProfiler
[@Stirling2021], ilastik [@Berg2019] and Cellpose [@Stringer2021] outline many cells automatically, and
ilastik can assign them to trained classes, but they do not name each cell as a particular neuron.

None of these tools combines several calls per named neuron per animal under blinding, display settings
fixed per microscope across all genotypes, and a link from every number to its file, series and
acquisition settings. Extending one would not overcome these limits: the per-image blinding tools are
built to record one decision per image, and blinding a general viewer from the outside leaves the original
files, their headers and the name mask one step away from the scorer. wormscore is therefore a standalone
application whose scoring interface is only ever given coded images. `docs/COMPARISON.md` compares
the tools, with a source for each statement.

wormscore also has limitations: it reads fewer formats than Bio-Formats [@Linkert2010], does not segment
cells at scale, and has no regression or mixed-model analysis.

# Software design

A project is a plain folder: settings are in `config.json`, each step appends the parameters used and the
wormscore version to `log.md`, output is stored as CSV files, and `key/` holds the random seed and the
code-to-file key.

**Image reading.** ImageJ, Leica, Zeiss, Olympus, Nikon and OME-TIFF files are read with dedicated readers
[@liffile; @czifile; @oiffile; @oirfile; @tifffile; @nd2] rather than a converted format, because a
reporter's intensity depends on laser power, detector gain and averaging, and conversion can lose or
misreport them: a plain TIFF loses the z-step, and Bio-Formats reports the wrong gain for the first
detector in some CZI files ([ome/bioformats#4029](https://github.com/ome/bioformats/issues/4029)). Images from one microscope with
the same settings form a settings group, and intensity is compared only within a group. If the reporter
channel cannot be identified from the metadata, the image is set aside rather than guessed.

**Blinding.** Images are served to the scorer by a Python standard-library HTTP server that listens only
on the local machine. The scoring interface never reads `key/` and never sends file names, genotypes or
intensity measurements; tests check this. It does send each image's size, pixel size, z-step and display
settings, which can distinguish microscopes and sessions, so blinding is weaker when genotypes are imaged
on different microscopes. Scoring questions and the analysis plan are written to `log.md` before scoring
and locked at the first saved score; unblinding will not run a planned test whose plan was changed
afterwards.

**Scoring criteria.** Each named neuron gets a call (by default normal, dim or missing) and optionally a
side, and the user can add yes/no, choice, count or scale questions. Templates follow published
*C. elegans* scoring of neuron fate [@Reilly2022], axon guidance [@Schmitz2007; @Xu2015],
neurodegeneration [@Bijwadia2021], dendrite length [@Heiman2009; @Low2019] and cell position [@Chng2003];
the value taken per animal and the statistical tests are wormscore's own, and each template names its
source.

**Display and measurement.** Each microscope gets fixed linear display settings, computed once over all
included images of every genotype; there is no per-image autoscale. Drawn and suggested neurons are
measured with NumPy [@Harris2020] and SciPy [@Virtanen2020]; no measurements are shown during scoring.

**Statistics.** Neurons within an animal are not independent replicates, so each animal gives one value
[@Lazic2018]. At unblinding, wormscore computes the proportion of affected animals and compares genotypes
with two-sided Fisher's exact tests within each microscope, with a Bonferroni correction. Scales and counts
are compared with the Mann-Whitney statistic, with p-values from rearranging the pooled midranks rather
than a normal approximation. An optional genetic interaction test compares a double mutant with the
proportion expected from the single mutants under a model chosen before scoring, adapted from @Mani2008.
Hidden repeat images measure one scorer's consistency, and a second scorer can score a coded package on
another computer; both are reported as percent agreement and Cohen's kappa [@Cohen1960], weighted for
ordered calls [@Cohen1968].

# Research impact statement

<!-- TODO(author): JOSS needs evidence of use. Cite the preprint or paper of the BAG study once it is
posted (bioRxiv), or describe the project so the editors can verify it, and add any other group that uses
wormscore. -->

wormscore was built for and used throughout a blind scoring study in *C. elegans* in the lab of Dr. Martin
Hudson at Kennesaw State University, which tested whether *ngn-1* and *hlh-16* act redundantly to specify
the BAG sensory neuron. Version 0.14.0 coded, scored and analyzed 210 images from a Leica SP8, a Zeiss LSM
800 and a widefield microscope (A. Bansal, unpublished research paper, 3 December 2026). The results were
recomputed with version 1.26.21 after a new file scan and rebuild, and again after a review of version
1.26.31; no count, proportion or p-value changed.

Every number depends on how images are read, so the reading was checked against independent sources:
values shown by the "Check the reading" command were compared with the vendors' own software (LAS X, ZEN,
NIS-Elements Viewer and OlyVIA) on real files; for 33 public datasets, wormscore's reading was compared
with what the authors published about the acquisition; and a tool in the repository compares wormscore's
reading of each file with Bio-Formats' and prints every difference. The 1,348 automated tests run on
GitHub for every push, including tests that read real Leica, Zeiss, Olympus and Nikon files, drive the
scoring interface in two browser engines, and pin the statistics to worked examples printed in the cited
papers. These checks are listed in `docs/METHODS.md`, and the sources in `docs/SOURCES.md`.

Two example projects are created with one command each: simulated heads with their true genotypes, and
four real larval heads with marked BAG neurons from @Sun2021 [@SunData2021]. Each release is archived on
Zenodo with its own DOI under a concept DOI (10.5281/zenodo.23520610), and `log.md` records the version
used at each step, so a study can cite the exact version.

# AI usage disclosure

Claude Code (Anthropic) was used to develop wormscore from October to November 2026, with Claude Opus 5.5
(claude-opus-5-5) as the main model and Claude Fable 5.2 (claude-fable-5-2) on 17 and 18 November. I
directed the development. Claude wrote the code, tests and documentation to my specifications and drafted
this paper, which I rewrote. The requirements came from my blind scoring study of the BAG neurons: the
scoring interface does not receive the key, file names or intensity measurements; display settings are
fixed per microscope so that dim cells are scored the same way in every genotype; one value is assigned
per animal; and the planned analysis is fixed before scoring. Where Claude proposed alternatives, I chose
between them. A review of version 1.26.31 was carried out by Claude; it rechecked the code and opened all
cited sources, and I reviewed its findings and the fixes. I reviewed, edited and verified all AI-assisted
output and made all core design decisions.

# Acknowledgements

<!-- TODO(author): state funding, or write that there was no specific funding. -->

I thank Dr. Martin Hudson (Kennesaw State University) for proposing the BAG project for which wormscore
was developed and for providing the strains and the lab's 2022 images.

# References
