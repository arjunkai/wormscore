# Sources

Every published source wormscore relies on, what it is cited for, and how you can check it. Where a choice
is wormscore's own rather than the source's, this page says so. [METHODS.md](METHODS.md) has the full
context for each entry.

How to read the columns:

- **Cited for**: the claim or computation the source supports.
- **Where**: the page, section or equation that says it.
- **Checked**: how the source was checked in the review of 1.26.31 (carried out with Claude, an AI model). *Full text* means the
  whole source was read; *cited page* means the page or section named was read; *not yet checked*
  means the claim has not been compared with the source.
- **Test**: the test that pins the app's computation to a value the source prints or that follows
  from it, if there is one. Tests are in `tests/`.

## Statistics

| Source | Cited for | Where | Checked | Test |
|---|---|---|---|---|
| Mani et al. 2008, PNAS 105:3461, [doi:10.1073/pnas.0712255105](https://doi.org/10.1073/pnas.0712255105) | The product, additive and min models of genetic interaction, and that a synergistic interaction can point to pathways that compensate for each other | Models defined for fitness relative to the wild type | Full text | `test_review_1_26_31.py`, `test_analysis_plan.py` |
| Wilson 1927, J Am Stat Assoc 22:209, [doi:10.1080/01621459.1927.10502953](https://doi.org/10.1080/01621459.1927.10502953) | The score interval used for every share of affected animals | The interval formula | Full text | `test_review_1_26_31.py`, `test_shares.py` |
| Brown, Cai & DasGupta 2001, Stat Sci 16:101, [doi:10.1214/ss/1009213286](https://doi.org/10.1214/ss/1009213286) | Recommending the Wilson interval for small samples | Their recommendations | Full text | |
| Cole 2015, Arch Dis Child 100:608, [doi:10.1136/archdischild-2014-307149](https://doi.org/10.1136/archdischild-2014-307149) | Percentages as whole numbers, with one decimal under 10% or over 90%, and the interval by the same rule; rounding only when reporting | Table 1 (Percentage, CI) | Full text | `test_shares.py` |
| Vargha & Delaney 2000, J Educ Behav Stat 25:101, [doi:10.3102/10769986025002101](https://doi.org/10.3102/10769986025002101) | The effect size A, ties counted half; that the Mann-Whitney test's null is equal distributions and that it detects a difference in A; its error rate for A = 0.5 drifts when the spread differs | Eqs. 2, 10 and 12; pp. 108-109; Tables 3 and 4 | Full text | `test_review_sources.py` (their p. 106 example) |
| Cliff 1993, Psychol Bull 114:494, [doi:10.1037/0033-2909.114.3.494](https://doi.org/10.1037/0033-2909.114.3.494) | Cliff's delta = Pr(x > y) - Pr(x < y) | Eq. 1 | Cited page | `test_review_sources.py` |
| GraphPad Prism guide, Mann-Whitney test | That Prism also computes the exact p-value with ties, for up to 100 values in the smaller group | The Mann-Whitney page | Cited page | `test_ranks.py` (the exact p-value) |
| Microsoft, QUARTILE.INC | The quartiles (linear interpolation, R's type 7) match Excel's | The function's page | Cited page | `test_review_part3_counting.py` |
| Lazic et al. 2018, PLoS Biol 16:e2005282, [doi:10.1371/journal.pbio.2005282](https://doi.org/10.1371/journal.pbio.2005282) | The animal, not the neuron, is the unit of analysis | Throughout | Full text | |
| Lord et al. 2020, J Cell Biol 219:e202001064, [doi:10.1083/jcb.202001064](https://doi.org/10.1083/jcb.202001064) | Per-neuron tables suit SuperPlots | Throughout | Full text | |

wormscore's own choices here: the permutation p-value for ties (instead of scipy's normal approximation),
applying Mani's models to the share of unaffected animals with no wild-type term, and capping the additive
model at 1.

## Agreement between scores

| Source | Cited for | Where | Checked | Test |
|---|---|---|---|---|
| Cohen 1960, Educ Psychol Meas 20:37, [doi:10.1177/001316446002000104](https://doi.org/10.1177/001316446002000104) | Kappa = (po - pc) / (1 - pc); its limits; that it equals phi for two answers with equal marginals | Eq. 1, pp. 41 and 43 | Full text | `test_review_sources.py` (Tables 1 and 2) |
| Cohen 1968, Psychol Bull 70:213, [doi:10.1037/h0026256](https://doi.org/10.1037/h0026256) | Weighted kappa: disagreements of different gravity count differently; weights are set before the data are collected | Eq. 8; p. 215; p. 218 (squared weights give r) | Full text | `test_review_sources.py`, `test_reliability.py` (weights recorded before scoring) |
| Byrt, Bishop & Carlin 1993, J Clin Epidemiol 46:423, [doi:10.1016/0895-4356(93)90018-V](https://doi.org/10.1016/0895-4356(93)90018-V) | PABAK = 2 po - 1 for two answers; kappa depends on prevalence and bias | p. 425; Appendix B | Full text | `test_review_sources.py` (Table 10) |
| Gwet 2008, Br J Math Stat Psychol 61:29, [doi:10.1348/000711006X126600](https://doi.org/10.1348/000711006X126600) | AC1 | Eq. 38 | Full text | `test_review_part3_measures.py` |
| Feinstein & Cicchetti 1990, J Clin Epidemiol 43:543, [doi:10.1016/0895-4356(90)90158-L](https://doi.org/10.1016/0895-4356(90)90158-L) | Kappa can be low despite high agreement when one answer is common | The two paradoxes | Full text | |
| McHugh 2012, Biochem Med 22:276, [doi:10.11613/BM.2012.031](https://doi.org/10.11613/BM.2012.031) | Kappa below 0.60 as inadequate agreement ("any kappa below 0.60 indicates inadequate agreement among the raters"); this is McHugh's own scale, stricter than Cohen's labels | Section "Cohen's kappa", Table 3 | Full text | |

wormscore's own choices here: linear weights as the default, PABAK for more than two answers taken as
(k po - 1) / (k - 1), resampling images for the neuron-call interval, and leaving an interval blank when
kappa is undefined in more than 10% of resamples.

## Imaging and measurement

| Source | Cited for | Where | Checked | Test |
|---|---|---|---|---|
| Jost & Waters 2019, J Cell Biol 218:1452, [doi:10.1083/jcb.201812109](https://doi.org/10.1083/jcb.201812109) | Bleed-through as the slope of a regression on single-labelled controls imaged with the same settings; finding and measuring a reporter cell that is dim or missing | Throughout | Full text | |
| Bolte & Cordelières 2006, J Microsc 224:213, [doi:10.1111/j.1365-2818.2006.01706.x](https://doi.org/10.1111/j.1365-2818.2006.01706.x) | Measuring bleed-through on single-label controls imaged as the double-labelled samples are ("it is always important to have single labelled controls for each fluorochrome used"; the bleed-through factor is found "under the same imaging conditions used for the multilabelled samples") | pp. 217-218 | Full text | |
| Belsley 1991, *Conditioning Diagnostics* | The uncentred variance inflation factor from X'X scaled to a unit diagonal; that cut-offs are ad hoc | pp. 28-29 | Cited page | `test_bleed.py` |
| Kutner et al. 2005, *Applied Linear Statistical Models* | A largest VIF above 10 as a common sign of collinearity (for the centred VIF) | p. 409 | Cited page | |
| Coburn et al. 2013, PLoS Biol 11:e1001613, [doi:10.1371/journal.pbio.1001613](https://doi.org/10.1371/journal.pbio.1001613) | Gut granules fluoresce brightest with a DAPI-type filter set | Throughout | Full text | `test_autofluor.py` |
| Pincus et al. 2016, Aging 8:889, [doi:10.18632/aging.100936](https://doi.org/10.18632/aging.100936) | Gut autofluorescence also in green, where it overlaps GFP | Throughout | Full text | `test_autofluor.py` |
| UCSF Center for Advanced Light Microscopy, "How to acquire flat-field correction images", https://calm.ucsf.edu/node/206 | Flat-field images stay stable unless the microscope is realigned; one per objective and channel | The page | Cited page | `test_review_part3_flatfield.py` |
| Hamamatsu, *Photomultiplier Tubes* handbook, 4th ed. | A PMT's gain rises as a high power of its voltage, so brightness is not corrected between settings | Section 4.2.2 | Cited page | |
| Leica Science Lab, "From Light to Mind: sensors and measuring techniques in confocal microscopy" | Grey values "do not indicate absolute brightness values" | The page | Cited page | |
| Schmied et al. 2024, Nat Methods 21:170, [doi:10.1038/s41592-023-01987-9](https://doi.org/10.1038/s41592-023-01987-9) | Images that are compared get the same display adjustments; a range too wide gives "faded" images that lack details, one too narrow removes data (why there is an Extra bright range) | The image checklist; "Image Colors and Channels" | Full text (author manuscript) | `test_production_pass_3.py` |
| Johnson 2012, Mol Biol Cell 23:754, [doi:10.1091/mbc.E11-09-0824](https://doi.org/10.1091/mbc.E11-09-0824) | The same transformation for all comparable images, so differences in brightness are not artificial | "Nonlinear transformations"; Table 1 | Full text | |
| ImageJ 1.54g source code, `OvalRoi.java` and `PolygonFiller.java`, https://sources.debian.org/src/imagej/1.54g-1/ij/gui/OvalRoi.java | A pixel belongs to a selection when its centre is inside; pixel (0,0) covers (0,0) to (1,1) | `contains`, `getMask`; the class comment of `PolygonFiller` | Cited page | `test_production_pass_3.py` |
| Waters 2009, J Cell Biol 185:1135, [doi:10.1083/jcb.200903097](https://doi.org/10.1083/jcb.200903097) | Saturated images "cannot be used for quantitation"; imaging at the same exposure, gain and binning | Throughout | Full text | |
| Toyoshima et al. 2016, PLoS Comput Biol 12:e1004970, [doi:10.1371/journal.pcbi.1004970](https://doi.org/10.1371/journal.pcbi.1004970) | That a dark nucleus beside a bright one in the worm's head forms no peak of brightness, and that the smaller curvature tells the border between two cells (the idea behind how Click a cell divides touching cells; their own method is not used) | Results, "Overlooking of nuclei by blob detection" and "Using areas of negative curvature" | Cited page | `test_click_a_cell.py` |
| Yemini et al. 2021, Cell 184:272, [doi:10.1016/j.cell.2020.12.012](https://doi.org/10.1016/j.cell.2020.12.012) | NeuroPAL as a multi-colour identity channel | Throughout | Full text | |

wormscore's own choices here: the regression through the origin for bleed-through, 10 as the cut-off
for the uncentred VIF, falling back to another objective or session for flat-fields, adding mean(dark)
back after the division, not correcting brightness between settings groups, the 99th percentile as the top of
Extra bright, showing every suggested spot, every step and number of Click a cell, and telling neurons apart by position and not by
brightness.

## Study design and reporting

| Source | Cited for | Where | Checked | Test |
|---|---|---|---|---|
| ARRIVE 2.0, Percie du Sert et al. 2020, PLoS Biol 18:e3000411, [doi:10.1371/journal.pbio.3000411](https://doi.org/10.1371/journal.pbio.3000411) | Saying how each test's assumptions were checked; the primary outcome; the blinding table | Items 6b and 7b (Explanation and Elaboration) | Cited page | |
| Holman, Head, Lanfear & Jennions 2015, PLoS Biol 13:e1002190, [doi:10.1371/journal.pbio.1002190](https://doi.org/10.1371/journal.pbio.1002190) | Why blinding is needed: of 7,644 text-mined life-science papers, 14.8% were scored as blind (13.4% in a second sample of 12,710); in 83 matched pairs of evolutionary-biology studies, non-blind studies had effects about 27% larger | Results (text mining; matched pairs, Fig 1) | Cited page | |
| Willroth & Atherton 2024, Adv Methods Pract Psychol Sci 7(1), [doi:10.1177/25152459231213802](https://doi.org/10.1177/25152459231213802) | Listing each change to a pre-registered plan with its reason | Throughout | Full text | |
| Gibson-Corley, Olivier & Meyerholz 2013, Vet Pathol 50:1007, [doi:10.1177/0300985813485099](https://doi.org/10.1177/0300985813485099) | Scales with many levels are less repeatable; 4 to 5 levels suggested | Throughout | Full text | |
| Bijwadia, Morton & Meyer 2021, JoVE 62894, [doi:10.3791/62894](https://doi.org/10.3791/62894) | Re-scoring a subset of images to check consistency; the neurodegeneration scale | Throughout | Full text | |

wormscore's own choices here: calling tests changed after scoring exploratory, and the share of hidden
repeats.

## Scoring-form templates

Each template's categories follow published scoring in *C. elegans*, and the template shows its source.
Where a question or rule is not in the source, the template's rules say it is wormscore's.

| Source | Template, and what the source supports | Checked |
|---|---|---|
| Reilly et al. 2022, PLoS Genet, [doi:10.1371/journal.pgen.1010372](https://doi.org/10.1371/journal.pgen.1010372) | Fate reporter | Full text |
| Schmitz, Kinge & Hutter 2007, PNAS 104:834, [doi:10.1073/pnas.0510527104](https://doi.org/10.1073/pnas.0510527104); Xu et al. 2015, PLoS Genet 11:e1005185, [doi:10.1371/journal.pgen.1005185](https://doi.org/10.1371/journal.pgen.1005185) | Axon guidance. Schmitz et al. score commissures that fail to reach the dorsal cord or extend laterally, ventral cord midline crossing and abnormal branching (Results; Fig. 2; Table 2), counting an animal when more than one commissure fails (Table 3). Xu et al. score the HSN axon as failing to reach the ventral cord, or reaching it by an abnormal path (Materials and Methods, "Analysis of phenotypes"). Calling the animal affected when any neuron is, is wormscore's | Full text |
| Bijwadia, Morton & Meyer 2021, JoVE 62894, [doi:10.3791/62894](https://doi.org/10.3791/62894) | Neurodegeneration (the scale was developed in BY200; their analysis was per dendrite with a chi-squared test) | Full text |
| Heiman & Shaham 2009, Cell 137:344, [doi:10.1016/j.cell.2009.01.057](https://doi.org/10.1016/j.cell.2009.01.057); Low et al. 2019, Development 146:dev171124, [doi:10.1242/dev.171124](https://doi.org/10.1242/dev.171124) | Dendrite length. Both count amphids as full-length or short (Heiman & Shaham: "% of amphids with full-length dendrites"; a normal dendrite reaches "the tip of the nose"). Taking each animal's shortest dendrite is wormscore's | Full text (Heiman & Shaham: PubMed Central author manuscript) |
| Ch'ng et al. 2003, Genetics 164:1355, [doi:10.1093/genetics/164.4.1355](https://doi.org/10.1093/genetics/164.4.1355) | Counts and position | Full text |

wormscore's own choices here: "dim, judged against wild type at the same settings" in the Fate reporter
template, calling the animal affected when any neuron is in the Axon guidance template, each animal's
shortest dendrite in the Dendrite length template, and the cell count in the Counts and position template.

## Other references

The software paper ([paper/paper.md](../paper/paper.md), [paper.bib](../paper/paper.bib)) also cites the
libraries wormscore uses to read images and compute (Bio-Formats, tifffile, nd2, SciPy, NumPy and others)
and the tools it is compared with (Fiji, QuPath, Cellpose, ilastik, napari and others). Those describe
software, not methods the app relies on, so they are not listed here.
