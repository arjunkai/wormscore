# Contributing to wormscore

Thank you for helping. wormscore is maintained by one person, so issues and pull requests are answered
as time allows.

## Reporting a problem

[Open an issue](https://github.com/arjunkai/wormscore/issues/new) and say:

- what you did and what you saw, and what you expected instead;
- the wormscore version (shown on the home page, and in each step of your project's `log.md`);
- your operating system, and the microscope and file format if a file is read wrongly.

Your project's `log.md` helps and never names a code's genotype. Do not attach `key/key.csv`, unblinded
results or images you cannot share. If a file is read wrongly, the "Check the reading" command prints what
wormscore read; comparing that with your microscope's own software is the most useful report.

## Suggesting a change

Open an issue first for anything larger than a small fix, so we can agree on the approach. The
[Roadmap](ROADMAP.md) lists what is planned.

## Working on the code

```
pip install -e .[dev]
python -m pytest -q
```

Tests that read the real sample files are skipped unless `WORMSCORE_SAMPLE_TESTS=1` is set; GitHub runs
them on every push, together with the scoring-page tests in two browser engines.

When you change something:

- add a test that fails without the change;
- if you changed a page, `python tools/page_coverage.py --check` names the tests that cover it, and a new button or
  message needs a test that uses it ([docs/COVERAGE.md](docs/COVERAGE.md) lists them all);
- add an entry to [CHANGELOG.md](CHANGELOG.md) under "Unreleased". If the change can alter what an existing
  project shows after its next Scan data, Build or Unblind, say who is affected;
- if a statement in the docs or the Methods draft rests on a published source, cite the page or equation
  and add the source to [docs/SOURCES.md](docs/SOURCES.md); say when a choice is wormscore's own;
- keep wording on screen plain and short, and never let the scoring page receive a genotype, file name or
  brightness number.

## How the pages look

The colours and sizes stand at the top of `home.css` (every page but scoring) and `style.css` (scoring and Browse images), with the
same names and values; a test keeps them alike. `form.css` has what both draw: the questions and the font.

- Around an image there is only black and neutral grey, because a colour beside it changes how bright a cell seems. Nothing there moves, and
  nothing opens in front of it. The dots that name an outline's colour are the exception, and red on a button that loses work.
- Green says two things: done, and the one thing to do next. A page has one green button; beside an image it is white.
- One sign for one warning, where it belongs. The same thing is not marked again in a list, a tab or a heading.
- Each step has one button, all in one column. Lesser buttons are grey text. Only the row at the top of a project has symbols.
- What is not needed now waits behind one line: all images, the steps of a finished project, more tests.
- A list that people change has one line for each row, in columns with a word above each. Six dots at the left move a row: dragged, pressed for a
  menu, or with the arrow keys (`grip` in `home.js`). An X at the right removes it. A long text ends in "..." and opens over the rows below while
  it is written, so nothing moves.
- A box that is drawn again while somebody types is named by its place ("level 2"), not by the words in it: the page finds the cursor by that name.
- An answer can be taken back by pressing it again.
- *p* and gene names are in italics, and a percentage never stands without its interval.
- Look at a changed page at 1440 x 790 and at 420 wide, dark and light, and scoring with 1, 20 and 200 images.

How a version goes out is in [RELEASING.md](RELEASING.md).

By contributing you agree that your contribution is released under the project's [MIT license](LICENSE).
