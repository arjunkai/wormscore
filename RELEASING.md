# Releasing wormscore

Labs rely on the numbers of a release. This page is the whole list; it stays one page.

## When

New things go out together, one night after the last change. A repair of a wrong result goes out at once, and alone.

## Before a release that touches reading, measuring, counting, statistics, blinding or the Methods draft

1. **To the last step.** Every new or changed option once, from New project to the Methods draft, in the packaged app, by somebody who did not build it. An option is not done until it has been there.
2. **Old beside new.** The same finished projects through the version people have and through the new one. Every difference is explained.
3. **Change something after each step.** Rename, replace, add or remove what a step has used, then go on to Unblind and read the results.
4. **Blinding, tried by steps.** No genotype and no count by genotype anywhere before Unblind. Every change after the first Unblind is marked. Each code stays with its image.
5. **If measuring or statistics changed:** ten numbers compared by a person, in ImageJ and in Prism or R. They stand in the release.

## The note

Its first line says whether a finished number can change. If one can: which versions, which projects, how to see it, what to do. Known faults that are not mended yet stand there too, each with the way round it.

## Steps

1. The version, in `pyproject.toml`, `src/wormscore/__init__.py` and `CITATION.cff` (with the date), and the entry in `CHANGELOG.md`.
2. `python -m pytest -q` passes here. On GitHub, tests, win-app and mac-ui pass for that commit.
3. A release on GitHub as a **draft**, with the tag `vX.Y.Z`.
4. Attach `wormscore-windows.zip` from the win-app run of that commit. Run build-mac by hand for the tag, and wait until `wormscore-mac.zip` is attached: GitHub does not always have a Mac free.
5. Publish only when both are there. PyPI follows by itself.
6. Afterwards: released-update passes on both systems. Download the Windows app as a stranger would, and take the demo to Unblind.
7. If something turns out wrong, say so at the top of the release first. Then mend it.
