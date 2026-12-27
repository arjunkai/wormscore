# Roadmap

What is planned for wormscore. Plans change. What shipped in each version is in
[CHANGELOG.md](CHANGELOG.md). Ideas and requests are welcome as
[GitHub issues](https://github.com/arjunkai/wormscore/issues).

Updating never changes a project's results: new analysis options only run if you set them, so a
project scores, measures and reports exactly as before. Screens and buttons may change.

## Planned

### Features

- **Open (non-blind) scoring, under consideration.** An optional project type for pilots or
  phenotypes that cannot be hidden, chosen when the project is created. Every output and the
  Methods draft would state that scoring was not blind to genotype. Blind scoring stays the default.
  A review of other tools and of image.sc (November 2026) found no request for it: every ordinary
  viewer already scores openly, and what people ask for is stronger blinding. It will be built if
  users ask for it.
- **Example images for figures.** After unblinding, save an example image of each genotype at the
  project's fixed display range with a scale bar, picked at random or from the middle of the results
  rather than by hand. A text file would give each one's code, file, checksum and display range for the
  figure legend. The QUAREP-LiMi image publishing checklists (Schmied et al. 2024,
  [doi:10.1038/s41592-023-01987-9](https://doi.org/10.1038/s41592-023-01987-9)) ask for a scale bar,
  the same adjustments for images that are compared, and a fair way of choosing them. Today the
  viewer cannot save an image, so figures are made again in Fiji.
- **Results by imaging day.** A table in the summary with each genotype's penetrance on each imaging
  day, so a reader can see whether separate days agree (MDAR asks how often an experiment was repeated).
  A test stratified by day (Cochran-Mantel-Haenszel) would be added if users ask.
- **Animal details in the Methods draft.** Bracketed blanks for each genotype's strain, alleles,
  developmental stage and growth temperature, and for how animals were picked for imaging (ARRIVE 2.0
  items 8a and 3).

- **A rebuild after a scored image's file was overwritten.** It always stops now; it could keep that image's picture as it is.

### If users ask

Found by a review in December 2026 of the reporting guidelines (ARRIVE 2.0, MDAR, QUAREP-LiMi) and of
other tools; none has been requested.

- **A sample size helper:** animals needed per genotype from the expected penetrances and the number
  of planned tests, recorded in log.md (ARRIVE 2.0 item 2b).
- **A penetrance chart** with intervals and n (most labs plot `penetrance.csv` in Prism).
- **Outlines exported for Fiji or QuPath.**
- **Three or more scorers,** with Krippendorff's alpha.
- **A key locked with a colleague's password,** so the key cannot be opened before Unblind, not only kept
  apart. A lost password would lose the key, so it would stay optional.

### Beyond the app

- **Signed Windows app.** So Windows no longer warns the first time it opens (SignPath's free signing
  for open-source projects, or Azure Trusted Signing).
- **A software paper in the Journal of Open Source Software.** A draft is in [paper/](paper/). JOSS
  asks for six months of public development, so it can be submitted from late April 2027, with the
  research use it describes cited.

## Version 1.0.0

1.0.0 is the version used from start to finish on a real blind-scoring project (0.14.0, then
unblinded) plus the identity channel and marker presets. The list above continues as 1.x releases;
new analysis options only run if a project sets them, so its results stay as in 1.0.0.
