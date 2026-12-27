# wormscore: notes for whoever works on this code

wormscore scores microscope images of worms without showing which genotype they are. Labs rely on its numbers. `CONTRIBUTING.md` says how to work on it, `RELEASING.md` how it goes out.

## Never
- A picture, name, colour, order or count that hints at a genotype or a file name before Unblind.
- A change in how the image that is being scored looks.
- A change in results, files or numbers of a finished project, unless the change is what the work is about. Then the changelog says who is affected.
- Image data, keys, scores, or names of unpublished projects in this repository. It is public.
- A merge, a push or a release without the maintainer's yes.

## Where faults come from
The two largest groups: a microscope's file read wrongly, and something changed after a later step had used it. Using the app to the last step found them; the automatic tests did not. So:
- After a change, list every later step that reads what you changed, and go on to Unblind and the Methods draft.
- A new tool or option gets a test that takes it to the last step, not only its own.
- Look for the same mistake elsewhere before you call it mended.

## Working on it
- Test: `python -m pytest -q <file>`. The whole run takes minutes: run it in parts.
- A page changed: `python tools/page_coverage.py --check` names the tests that cover it. That number says what to test again, not that it is right.
- Work on copies of projects. A copy of the app started for a test must not register the `wormscore://` link in Windows.
- Before you change how a page looks, read "How the pages look" in `CONTRIBUTING.md`: the maintainer chose this look, and a new one needs their yes.
- Words on screen are plain and short. Warn and record rather than block; block only for blinding, saved scores and lost work.
- `src/wormscore/` holds the app, `src/wormscore/static/` its pages, `docs/METHODS.md` what the numbers mean, `docs/SOURCES.md` where they come from.
