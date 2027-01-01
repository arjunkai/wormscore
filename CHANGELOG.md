# Changelog

What changed in each version of wormscore, newest first. Where a change can alter what an existing
project shows after its next Scan data, build or unblinding, the entry has a **Who is affected** note.
Updating alone never changes a project's results. What is planned is in [ROADMAP.md](ROADMAP.md); every
version can be downloaded from the [Releases page](https://github.com/arjunkai/wormscore/releases).

## 1.32.2

Updating changes no number, and neither does unblinding again. The Methods draft and `summary.txt` say some things differently the next time you
Unblind: see **Who is affected**.

What a full check found that took real and simulated worms from New project to the Methods draft, measured the outlined cells again from the raw
files with other code (every number was the same), and let two AI testers who knew nothing about the app use it.

- **The build no longer tells which codes are hidden repeats.** "Show log" named each code as it was made, except the repeats: the codes missing from
  that list were the images shown twice. It now counts the images without their codes.
- **The Methods draft describes the brightness measurement as it is done.** It said that each plane was median-filtered. Only the choice of the sharpest plane
  uses the filter; the values are of the unfiltered image, as [METHODS.md](docs/METHODS.md) says. Somebody who measured again as the draft had it got
  up to 8% less for a small cell.
- **"Marked as not blind" stays** beside a score saved after Unblind. "Every image is scored." took its place at once.
- **The draft names one primary outcome.** With a question as the primary outcome it also had "animal affected (primary)".
- **A question that was left empty** for some neurons is said to be: the draft had "For each neuron the scorer also answered" it.
- **When the update check fails, Preferences says so in a sentence** and links to the download page. It showed the computer's own message ("HTTP Error 429:
  Too Many Requests"), and after an answer in an unexpected form it went on saying "You have the latest version." A failed update has the same link.
- **Build blind set is no longer offered as the next step while the image folders or rules have changed since the last scan**, and its question says so. The set
  was built, and the page then asked for a scan and another build. Nor is Start scoring, before the criteria have been looked at.
- **The results page:** gene names and *p* in the Methods draft are in italics, and copied without `_` signs. Beside "Last step: Unblind" stood a line of
  `summary.txt`. "6 of 6 images were scored" says how many of them are hidden repeats. Score has no tick while images are left to score.
- **Interim totals count images,** not animals: a hidden repeat is an image more, and no animal more. A pace under a minute is in seconds.
- Counts of answers that are numbers read "2: 5" in `summary.txt` in the one place that still had "2 5".
- A question that may stay empty says "(optional)", as the side and the notes do. The star on the others is gone.
- With something unsaved, General rules and Keys stay inside the scoring window. The help beside Extra bright no longer lies on the buttons.
- The box beside the genotype rules is there when Project settings open. A message that something was saved no longer covers an error.
- **A message with a long folder path can be closed.** The path ran out of its box, and the X with it out of the window.
- A bracket or a semicolon stays on the line of its gene. Very long genotype names, and All fields in a narrow window, can be read.
- Check the reading names the project by its name, not by its folder.
- **Words:** "Show more" (Show all of it), "Update failed", "Check for updates on startup", "Continue without saving" and "Save and continue" (Go on ...), "Create
  package" and "Create practice set" (Make a ...), "Description" (What it looks like), "Images per genotype" (What the rules make of the images), "Files that match no
  rule", "Name in the results", "Rotate" (Turn), "Zoom out", "Methods draft", and "Extra bright is on" under a neuron (looks too bright).

**Who is affected:** if you outlined cells and copied the Methods draft of 1.32.1 or earlier, change the sentence about the median filter. If you used hidden repeats and
the scorer had opened Show log after Build, they could have known which images were repeats; the results are not affected, the scorer consistency may be.

## 1.32.1

Updating changes no number, and neither does unblinding again.

- **Check for updates works again on Windows computers where it said "certificate has expired".** GitHub changed its certificates in December
  2026, and Windows can still hold an old copy of one that has run out. The app took that copy; it now leaves out what has run out, and checks
  GitHub as strictly as before. The real-worm demo downloads its images the same way.

  **Who is affected:** on Windows, 1.32.0 and earlier can show this message, and cannot update themselves then. Download this version once from
  the [Releases page](https://github.com/arjunkai/wormscore/releases/latest); after that, updating works from the app.

## 1.32.0

Updating changes no number, and neither does unblinding again. The next time you Unblind, the Methods draft says "Extra bright"
where it said "Faint".

- **Save works while the last image is still being saved.** On a slow disk or a network drive, Save on the next image did nothing until the save
  before it was through, and Next image then left those answers without a word. Each image is now saved by itself, and a save that takes longer
  says so.
- **When a save fails after you went on,** its answers are kept: open the image again and click Save. They were lost before.
- An answer changed while its image is being saved is asked about before another image opens, and an image opened again during its own save shows
  its answers. The first was lost, the second opened empty.
- **The first Save of a project is as quick as the others.** It loaded the statistics code first, for 2 to 7 seconds; that is now done in the
  background when the window opens.
- Closing the window while a score is on its way to the file asks first.
- Two builds within the same second no longer stop the second one.
- **The small numbers on the answers** (1, 2, 3: the keys that give them) come only while you score with the keyboard, and stand clear of the
  word. They came with every click before.
- On a Mac, Add genotype rule puts the cursor in the new rule, and Tab stays in an open window: it went on to the page behind.
- **Questions that are tested show their result on the project's page,** under the penetrance: a question with "Test this question at unblinding"
  ticked had its table and its tests in the results folder only. A yes or no question shows its share, a scale or a count its median, each with
  its tests. Unblind again is not needed: the page reads the files that are there.
- **"Faint" is now called "Extra bright",** beside Standard and Enhanced. The picture is the same, and files keep the word `faint`.
- Gene names are in italics in the scoring rules, the questions and what each answer means, and in the line of the last step.

## 1.31.0

Updating changes no number, and neither does unblinding again. The wording of `summary.txt` and the Methods draft can change the next time you
Unblind: see "Said more clearly".

### A new look

The pages look different. Files, numbers and saved scores are the same, and so is how an image is drawn.

- **Scoring:** the image has the whole height of the window, with its controls in one line under it. One line above the answers names
  the image and says how many are scored. It opens a box for each image: full when scored, half full when begun. With 200 images it shows
  six rows and starts where you are. The scoring rules and the keys open from the same place. A reference picture opens in the list of what
  each answer means. Nothing opens in front of the image. In a window of the same size the image is about a tenth larger than before.
- **Answers are buttons,** in rows, with the question beside them. Pressing one again takes it back. The side of a neuron is asked the same
  way, and is saved as "unknown" while neither is pressed, as before. The line beside Save says how many answers are missing.
- **The project's page** is five rows, each with one button. What is optional stands below them. When a project is finished its steps are one
  line, and the page shows the results: the penetrance with its interval, how often each call was given, and the Methods draft to copy.
  These are the numbers of the files in `outputs/unblinded`.
- **When images were added after Unblind,** the page shows what is left to score, and the results again after the next Unblind: until then the
  project is scored blind.
- **Project settings** count how many images each genotype rule catches while you type, also before the first scan. While a project is
  scored blind they still give no number by genotype.
- **A note to read before saving** has one sign, in the note. The list of images no longer repeats it.
- **Next image** goes to the next image that is not scored. Once all are, the page says so and the button leads back to the project. The arrows beside
  the code still go one by one.
- **An image in the wrong group** can be moved from the image itself: Browse images has "Change" beside the genotype. The results name
  the images whose genotype was changed after scoring began.
- **Browse images** shows after Unblind what each neuron was called, and its search finds it.
- **In Planes the wheel goes from plane to plane,** and at 2x and 3x the image can be dragged and the scale stays in view. The names of outlined
  cells that touch no longer lie on each other.
- An image that is marked not usable is not asked for a confidence, and none is saved for it.
- **Calls, levels and genotype rules stand in columns, one line each,** with six dots to drag instead of arrows. Clicked, the dots offer Move up and
  Move down. A long description opens while it is written. A reference image stands small in its line; clicked, it opens in the middle of the window,
  where it can be exchanged or removed. A new call starts without the tick for a defect: "unsure" was counted as one unless somebody took it away.
- **The brightness of outlined cells stands with the results:** one dot for each cell, in the colour of its call, and the median. It was in `per_neuron.csv`,
  `summary.txt` and Browse images only. No test is made of it, because the cells of one animal are not independent.
- **A new project asks for no cell count, and cites nobody.** The count is in no percentage and cost a press for every image; the line "Categories after
  Reilly et al. 2022" stayed when other calls were used. The template Fate reporter still has
  that line; no template asks for the count any more. Projects made before are unchanged.
- **A new question is skipped for a neuron that is not there** (missing, off, not seen and the like). It was skipped for the last call, whatever that
  said. A new call goes to the end of the list.
- "Settings" at the bottom left is now "Preferences", and "Open results" is "Open results folder".
- Text is never smaller than 13 px.

### Said more clearly

- **A genotype that only got another name after scoring began** is said with both names, also when every pair of genotypes is compared. The draft
  said only that its images were given another genotype. `log.md` names it only when it was changed after Unblind.
- **Criteria that were changed and changed back:** the summary and the draft say that they are again those recorded before scoring.
- **Images found by a later scan that have no code yet** are said at Build blind set, without a number.
- **A call or an answer that was renamed or removed after images were scored with it** is named on the project's page and in the question before
  Unblind, not only when you save the criteria and in the results.
- **"Save this score first?" has a Stay button,** and for an image that was saved before it says that the results use the earlier answers until you
  save again.
- **The Methods draft** says that the scorer could look the definitions up, not that they were shown, and no longer says how brightness was compared when all
  outlined cells are of one genotype.
- Counts of answers that are numbers read "0: 1, 1: 1" instead of "0 1, 1 1", and the list of keys says 0 to 9 where 0 is an answer.
- **An open scoring window goes on when the criteria are changed.** It asks about what is not saved and loads the new ones. Until now it said that wormscore is not
  running until somebody pressed Continue scoring, and answers given in between were gone.
- **The list of images marks those to score again** when their call or answer was renamed or removed, and the image says so when it opens.
- **A double click chooses an answer.** The second click took it back. Pressing it again later still does.
- The Methods draft says when images were added after scoring had begun. `log.md` says when a change put the criteria back to those recorded before scoring. The locked
  criteria say so when they were changed. A scan while the project is scored blind no longer points to the tables that hold genotypes.

## 1.30.2

Updating alone changes no finished number. A few change when you Unblind again: **Who is affected**, at the end of this list, says which.

What two checks of whole projects, each carried through to Unblind, found after 1.30.1: results that could mislead without
a word, ways a project could tell a genotype too early, and work that was lost.

- **A call or an answer you rename or remove after scoring no longer counts as "not affected".** Animals scored with
  "missing" dropped out of the affected ones when "missing" became "off". Genotypes with such an animal now get no percentage
  and no test, and the Results card, `summary.txt`, `log.md` and the Methods draft name the answers. Changing the criteria back,
  or scoring those images again, brings the numbers back. The agreement of hidden repeats, and of a second scorer, left such pairs out
  without a word, "6 of 7 the same" of 8; `summary.txt` and the draft now say how many.
- **Image files that swapped names, were replaced or were renamed after the build are noticed**, at the next Scan data, by the
  checksum of each image's pixels, which is kept through every scan until a rebuild. A .lif that only got more images is not one of
  them. Two mislabelled files that were swapped kept their old genotypes, and a rebuild put each other's picture under the saved
  scores. The Build step now gives their number (never which ones), a rebuild stops once scoring has begun, and Unblind names them
  in `summary.txt`, on the Results card and in the Methods draft. Every build checks the files it reads as well: if one changed or
  swapped names since the last Scan data, nothing is made and Scan data comes first. The pictures were taken from it without a word, with
  another order of channels even those of another channel. The first build compares size, date and number on the drive, which Scan data
  now keeps in `outputs/scanned_files.csv`.
- **Outlines and unsaved answers belong to their picture, as a score does.** With nothing scored yet, the Build step advised a rebuild after
  two files had swapped names, and said that none was scored: the code then showed the other animal under the outlines. It stops now.
  When a rebuild does put another picture under a code, because the build before used files that had swapped names, Unblind names the images
  that were scored since that build, or outlined on the other picture, until they are scored, or their outlines saved, again
  (`made_on_another_image` in `merged.csv`).
- **The Build step no longer tells which image you just scored.** When a newer reading gave some images other channels, it said how many
  of them were already scored. That number went up on saving one of them, and such images are often those of one microscope.
- **Project settings give no number by genotype while a project is scored blind.** After two images were added, "control 6,
  mutant 4" became "control 6, mutant 6", so both new codes were known to be mutants before they were scored. The Scan step
  already hid these counts. `log.md` no longer counts the images of a genotype rule changed while you score blind.
- **Images added while a project is scored blind no longer give their genotype away in other ways either.** Their codes are the last ones,
  so whatever is told of them is told of a code. With a folder for each genotype, the number of images in each folder (Project settings, the
  scan's log) did it. A warning that a genotype rule matches nothing went away when the added image was the first of its genotype, whose name then
  stood in the list under Analysis. A rule that was typed and not saved, or an exclusion rule, answered whether an image of that name
  exists. While a project is scored blind these places now say the same whatever the images are. What the rules match is told before
  the build and again after Unblind. The log gives how many images were added, not their microscope or imaging day, nor whether one has a
  genotype that the analysis plan names; the key has them.
- **A number key gives the number you counted.** In a question whose answers are numbers (cells seen, a count, a scale) the key 2 gave the
  second answer, which is "1", and the next question had the keyboard before anybody looked. Such a question no longer shows key signs. In all
  others a key still gives the answer at that place. After a press beside the form (Faint, the list of keys) the number keys go on
  where they were; they did nothing until an answer was clicked.
- **"Add definition" works right after a level or an answer was named.** The page looked for its old name: nothing opened, and what was typed next
  was lost.
- **Two windows that open at the same moment get all their files.** Only five requests could wait, and Windows turned the others away, so now and then a page
  came without its logo or its script and had to be opened again.
- **An image that is answered and not saved is not left without a question.** Next image stands beside Save score: the next image opened, and in the
  results the animal was missing. It now asks "Save this score first?" when every answer is given. Images with answers that were never saved are
  counted at the Score step, named in the question before Unblind, and named in `summary.txt`.
- **The scoring page says when a score is no longer blind:** when an image without a score is opened after Unblind, as soon as an answer is changed, and
  after Save. A page that was open while the genotypes were revealed says so too. The Results card names the codes of such scores.
- **An answer that is put back to what was saved is no change.** "Unsaved changes" stayed, with Save beside it, and after Unblind that save marked a score
  given blind as not blind.
- **The Methods draft gives the number of brightness ranges the scorer could switch between.** It counted those that scores were saved with, so it said two
  where there were three (Standard, Enhanced and Faint).
- Smaller: the preview of the scoring criteria skips what a template skips. A project that is being made is not called a folder without config.json.
  "Keep editing" no longer moves the settings, and leaving them begins at the top of the project's page. "I have finished scoring" waits for the first score.
- **After a genotype rule is changed following Unblind,** Browse images stays open. It said "off while this project is scored blind", with the
  results on the page. The message after Save says Unblind again; it asked for a scan that nothing needed. A new project name asks for none either.
- **What was changed in the minute after Unblind is no longer called blind.** The log gave the minute only, so a call changed
  within it, with the genotypes on screen, was counted without a word, and an image left out by a rule in that minute read as
  left out before. `log.md` now gives the second, and within a minute the order of the log decides.
- **Outlines drawn, changed or removed after Unblind are marked as not blind**, as scores are: in `summary.txt`, on the Results
  card, in `merged.csv` and `per_neuron.csv` (`outlined_after_unblinding`), in `log.md` and in the Methods draft. Its table still
  said that measurements were joined to genotypes only at unblinding, and "saw coded images only" of images scored after it.
- **The Methods draft describes the markers the images were built with.** An identity channel chosen in Project settings, with
  no new build after it, was described as shown during scoring, and images without it as left out. Unblind now says when the
  settings name other markers than the build used.
- **What was made before the reporter was changed is named** when the blind set was built again. Images scored on the old channel
  stood in one table and one test with the ones scored on the new one, without a word, and the brightness of outlines stays the old
  channel's until they are saved again. `summary.txt`, `merged.csv` (`calls_given_on`, `outlines_measured_on`), `log.md` and the draft
  say so, and the Results card for the scores. No number changes. After a rebuild by an earlier version, `log.md` has the time and the reporter
  of each build, and only what was made on the other reporter is named. Where that cannot be told, it says so. While the project is scored
  blind, the rebuild gives no number and no channel: they could tell which of the scored images are from one microscope.
- **A rebuild with new codes is refused while a second scorer has a package.** It was offered as long as nothing was scored in
  the project itself, and the second scorer's work could then not be imported. The question now offers Add new images.
- **A neuron you rename or move after scoring keeps its calls and outlines.** Calls are saved by the neuron's place in the list and
  outlines by its name. A new name left every brightness empty, and the draft said "No cell was outlined". A neuron that was moved,
  or stood after one that was taken out, got another one's calls without a word. Now both go with the neuron, and `log.md` says it.
  What was saved for a neuron you take out is kept, and comes back when you add one with its name. A neuron you add has no calls until
  you score the images again; it got those of the one that was at its place before. Outlines named after no neuron of the criteria are
  counted in `summary.txt`, on the Results card, in `merged.csv` (`outlines_of_no_neuron`) and in the draft.
- **Images scored before an earlier version changed the neurons are named.** Up to 1.30.1 a call stayed at its place in the list, and an
  outline under its name. They stay there, so the numbers are the ones you had. But once a neuron was moved, taken out or replaced, calls
  counted for another neuron, and nothing said so. The question before Unblind, `summary.txt`, the Results card and the Methods draft now
  say which images were scored when the neurons were listed differently, for which neurons their calls were given and for which they count
  now, and what to do (`neurons_changed_since` in `merged.csv`). `log.md` cannot tell a name you put right from a neuron you moved, so
  wormscore does not decide it. An image that is scored, or outlined, again is not named any more. Neither is one whose list is back: under
  exactly the neurons it was scored with, in the same order, its calls are as they were saved. Under any other list it is named, also after a
  change here, unless it was scored under the last list of the earlier version: from there every change is followed.
- **A question you take out and put back with the same words is the same question.** It got a new name inside the project, so its answers
  stayed away, "0/0", and its planned test could not run again.
- **An image scored while a neuron or a question was out of the criteria** no longer takes the other images' answers for it out of
  `scores.csv`. Once it was back, the results said 0/0 until another image was saved. An image that was scored again meanwhile keeps
  its own answers for it too; they were gone without a word.
- **Rows of the score history fit their columns.** Once the criteria had changed, each save was added to `score_history.csv` under
  the columns of the old ones, so "sure" could stand under a call. Such saves now go to `score_history_2.csv`, which `log.md`
  names, and the file before stays as it is. Results only ever read the times in it.
- **Unblind finishes when a question is asked whatever the call.** With no call ticked under "Skip when" and the question tested at
  unblinding, it stopped with "IndexError: list index out of range" and gave no results.
- **Lists of differences between two people go by the neuron's side**, as the agreement beside them always did. If you called the
  left cell Neuron 1 and a second scorer the right one, `scorer_disagreements.csv` and the practice page listed calls that were
  the same as different. A difference now names the neuron, its side and the other person's number for it.
- **Two packages for the same person each give their own numbers** in the Methods draft. Each sentence had the numbers of both, so
  "given 4 of the included images" was followed by "usable 4/4" and "usable 6/6".
- **The Methods draft gives true shares after images were added.** "4 of the included images (100% of each genotype)" stood there
  with 12 images included. It now says "4 of the 12 included images", and that the share is of the set as it was when the package,
  or the hidden repeats, were made.
- **A hidden repeat is no longer counted as one more image.** "16 images were scored after the genotypes were revealed" was said of
  12 images and 4 repeats, on the Results card too. When a rule leaves out an image that was shown twice, the draft says so,
  where it gave 3 repeats in one sentence and 4 in another.
- **A genotype you only rename after scoring keeps its planned tests.** With "control" as the genotype to compare with, giving its
  rule the name "wild type" stopped the test, and choosing "wild type" made it exploratory. The analysis plan now follows a name
  that was only changed, also in one folder after the other, and `log.md`, `summary.txt` and the Methods draft say so. An image that
  moves to another genotype is no renaming: nothing changes there. The draft counts an image once: renamed twice for the same
  reason, 5 images were "10 images", also when they had their first genotype again.
- **The old copy of a replaced file gets no code of its own.** Kept in the folder under another name, Add new images coded the same
  picture again, and that animal counted twice. It is now left out, and `outputs/excluded.csv` says why.
- **A copy beside a coded file no longer stops a build.** When the copy had the shorter path, Scan data listed it in place of the
  coded file, and Add new images and a rebuild stopped with "no longer pass the inclusion rules or are missing". The file that has a
  code now comes first; `outputs/manifest.csv` or `excluded.csv` names the copy.
- **A gut autofluorescence check older than the outlines says so.** Remove the outlines it flagged, as it advises, and Unblind
  again: the draft still said "4 of 24 regions" and the card still warned. Now the card, `summary.txt` and the Methods draft give no
  number of a check made before outlines, genotypes or the images in the results changed, and ask you to run it again. Browse
  images marks such codes.
- **`summary.txt` gives the brightness of every neuron, under its name.** Only the first one's stood there, as "Neuron 1", whatever the criteria call
  it. `per_neuron.csv` had them all. In the Methods draft a written rule for telling the neurons apart ends with a full stop.
- **Bleed-through measured after Unblind is asked for.** It goes into the Methods draft, as the guide says, but only at the next
  Unblind, and nothing said so. The Results card does now.
- **The Results card says which definition of affected a line belongs to.** With a second definition (Analysis settings) every
  genotype stood there twice, and two p values, with nothing to tell them apart. An animal scored with a call that was renamed was
  counted once for each definition.
- **After images were added to an unblinded project** the Results card says that the set of images changed. It said that the
  genotypes had, which no image's had.
- **A cell clicked just before Next image is not lost.** While it said "Finding its edge..." Next image went on without a question,
  and the outline was gone. It now waits for the edge, then asks as for any outline that is not saved.
- **wormscore's own window asks before it closes on something unsaved.** On Windows the scoring window closed at once, and outlines
  that were drawn and not saved were gone; answers came back with the image. It now asks for both, as a browser tab does.
- **A scoring page left open takes over what you change on the home page.** A browser tab, as on a Mac, went on with what it had. It
  did not ask a new required question, gave an outline a neuron's old name, and after a build with new codes saved the answers for
  the picture on screen under another animal's code. It now loads the new criteria and images, and first asks whether to keep what
  is not saved: each answer and outline with its neuron, also when wormscore was started again since. After a new build, or when
  the neurons were changed outside this version, it says what is not saved, and cannot save it any more.
- **A package looked at in Finder or Explorer is still used.** One `.DS_Store`, which a Mac leaves in a folder somebody opens, gave
  "The images of W0003 in the package were changed, so its scores cannot be used". Such files are passed over, in practice sets
  too, and when an image was changed the message names the file.
- **An answer changed after an image was saved, and never saved again, is said.** It was left out of the results while the image
  kept its green tick and the top said every image was scored. The list now marks the image "unsaved", the Score step and
  the question before Unblind give their number and codes, and `summary.txt` and `log.md` name them. The results still use the
  saved answers. "Restored answers you had not saved" no longer stands on an image that was saved: a first Save soon after the
  last answer left a copy behind.
- **Who is affected,** and what to do:
  - *Unblind again* if a call or an answer was renamed or removed after images were scored with it: percentages were too low, and an
    agreement can have left out pairs. Also if Unblind stopped with "IndexError"; if a second scorer numbered the neurons the other way
    round (the list of differences); if the markers were changed after the build; and if one person had two packages, images were added to
    a set with a second scorer or hidden repeats, images were scored again after Unblind, or a genotype was renamed more than once:
    then only sentences change, no result does.
  - *An earlier version renamed, moved, replaced or took out a neuron after scoring or outlining began:* no number changes, but calls or
    brightness can stand under another neuron. Unblind again and read what `summary.txt` says. If you only put a name right, or only added
    or only took out the last neuron, the calls are right; if another cell took its place, they are not. If you only moved, added or took
    out a neuron, the outlines are. Score, or outline, the other
    images again, or put back the list they were scored with: the same names in the same order bring back what was saved.
  - *A scoring window was left open while an earlier version changed the neurons after the first score:* what was scored in that window
    afterwards counts for the new list, and nothing marks it. Score those images again.
  - *You scored with the number keys, in a project without an identity channel:* in every version since 1.11.0 a question whose answers are numbers can hold one less than you pressed (0 for 1, 1 for 2),
    also "cell bodies seen". Calls and yes/no answers are not affected. Look at a few images; if they are wrong, give those answers again and save.
  - *A tested question was taken out and put back:* take it out, save, add it with the same words, save, and score the images again that
    you scored since. If you ticked a call under "Skip when" to get past "IndexError", untick it: it counts as a change, and the planned
    tests do not run until then.
  - *An image was scored again while a neuron or a question was out:* its earlier answers for it are only in `score_history.csv`. Open the
    image, give them again and save.
  - *An image file was renamed, replaced or swapped with another after the build:* Scan data again, then read the Build step before you
    rebuild. In a file with several images that got more of them, and was scanned since by an earlier version, only the added ones can be
    checked.
  - *You built or rebuilt with an earlier version after files had swapped names, without Scan data in between,* also for the first time: codes
    show each other's pictures. Scan data and Unblind may not notice it; a rebuild compares the pictures. Give the files their old names, Scan
    data, rebuild keeping the codes, and score and outline again what was done since the first such build. Unblind names only what was scored
    since the last build before that rebuild. If there were more, compare the times (`merged.csv` has that of each score, `log.md` that of
    each build). *With Scan data in between* nothing marks them: score and outline the images again that were scored before that rebuild
    (`merged.csv` has the time of each score, `log.md` that of the rebuild). Genotypes go by the names the files had in that scan: if those
    were the wrong ones, change the genotype rules for these files (Project settings, with a reason).
  - *The reporter was changed after images were scored or outlined, and an earlier version rebuilt the set:* nothing marks those images either.
    Score and outline them again, or say so.
  - *You kept the old copy of a replaced file and used Add new images since:* that animal counts twice. Leave the copy out with an exclusion rule
    (Project settings, with a reason), and Unblind again. If Add new images stopped because of a copy, Scan data again, then add.
  - *A genotype was renamed after scoring and its planned test did not run:* give the rules their old name in every folder, save, then the
    new name again, and Unblind.
  - *Answers were changed after the last Save:* the images are marked now. Open them, then save or put the answers back.
  - *You scored in a browser tab that was open before you added a question:* those images have no answer to it. Open them, answer it and save. If
    the tab was open before a build with new codes, look again at the first image you saved in it: the answers can be for another picture.
  - *Outlines were changed after a gut autofluorescence check:* run it again. An earlier version kept no record of them, so only ones that were
    removed show.
  - *Say so in your Methods* if you looked at Project settings or the scan's log after adding images to a project that was being scored (their
    genotypes could be worked out from the counts), or, between two images, at the Build step while it said how many images with other channels were scored;
    if you changed a score within the minute of a first Unblind by an earlier version; and if you changed outlines after it.
  - Rows added to `score_history.csv` after the criteria changed stand in the order of the criteria of their time (`log.md` has them), not of its
    first line. `scores.csv` and the results are right.

Small repairs to the pages. They change no saved value and no result, nor how a range draws an image.

- **The project list keeps its order.** The project you clicked jumped to the top, so a double click could open another one. A
  project now also opens at its top.
- **One green button while scoring:** Save while something is unsaved, then Next image. The tab you are not on says "unsaved" when
  something on it is.
- **Faint says so beside the calls:** "Faint is on: don't judge how bright a cell is." It stood only behind the "?".
  The next image opens on Enhanced again; press Faint there too if you need it. An image you answered on Faint opens on
  Faint, so a note added later is not saved as judged on Enhanced.
- **The scoring form is 40 px shorter.** At 1440 x 830 all of it fits; Notes was half under the Save bar.
- **Notes is a line high on every image.** From the second image on it was an empty strip, 10 px high.
- **The picture has room at 200%.** On a 1440 x 900 screen it was as small as a stamp, above the answers. In a small, low window
  the answers now stay beside it. Windows of a usual size look as before.
- **"Reconnecting to wormscore..." goes when the connection is back,** at the next answer and within 2 seconds. It stayed for up to
  20, over the brightness buttons, also after a score had been saved.
- **Ctrl+Enter works on the Outline tab too,** as the line under the picture says: it saves what is not saved and opens the next
  unscored image. Pressed twice in a row it no longer stays on the image it saved.
- **Results** have a column each for affected animals, penetrance and its interval, with the same figures, and Open results
  stands once.
- **Every warning about a genotype rule can be read.** With six rules that match nothing the Scan step showed four, and not that
  there were more. It now says how many, and opens them. A rule that was put right is no longer called wrong under "Last step", and
  the question before Scan again gives the reason: the rules, the markers, or files that were added.
- **Home:** a finished step takes one line, a step's warnings have the card's whole width under its name and buttons, buttons of
  one kind look alike, and the optional cards are quieter than the steps.
- **Locked criteria** have one button, Close. Save said "Saved." with nothing to save. Unlocked and not changed, Cancel no longer says
  that you changed them; the same for folders, markers and analysis settings.
- **Browse images:** the images in the list stand further apart, and long file names break between their parts.
- A suggested spot you used is drawn once, under its neuron's name. No text is smaller than 13 px. The first screen says what
  wormscore does.

## 1.30.1

Four faults that could stop the results or make them wrong. Update before you unblind.

- **Unblind finishes when a cell was outlined with Click a cell.** In 1.30.0 it stopped with "KeyError: 'spot_ring_um'" in every
  such project, without a summary, a Methods draft or the Results card.
- **An Unblind that stops half way shows no genotype and leaves the earlier results whole.** Its files are now made in a folder of
  their own and put in place together, after the unblinding is written in `log.md`. Before, `merged.csv` could stand there with
  every genotype while the project still counted as blind, and new tables beside an old summary.
- **Criteria and analysis settings changed after a first look at the scoring window are used.** The window read them once, when it
  opened. If you opened Score only to look, then changed the criteria, it went on asking the old ones, and calls you had renamed
  counted as not affected.
- **A Leica .lif that got more images while wormscore was open is read again.** The new images were not found, and a rebuild made
  wrong pictures of the ones already coded.
- **Who is affected:** projects with a cell outlined by Click a cell: Unblind again. Projects whose criteria were changed while the
  scoring window was open, before the first score: compare the calls in `scoring/scores.csv` with your criteria. Projects built
  again after a .lif was replaced while wormscore was open: start wormscore, Scan data, and rebuild keeping the codes. Nobody
  else's results change.

## 1.30.0

- **Click a cell** is a new tool on the Outline step, and in Browse images and Open image. Click once on a cell and its edge is
  found, so no cell depends on being suggested. Where on the cell you click makes no difference on most cells. A dim cell
  touching a bright one gets an outline of its own. Where no cell stands out it says so and outlines nothing.
- It works on what is shown: the projection or a plane, the reporter or the identity channel. While you score, you see the
  outline and no number.
- How it finds the edge, and how it was checked on made-up worms with known cells and on 83 real images, is in
  [METHODS.md](docs/METHODS.md) under "Click a cell". Two cells pressed together are sometimes taken as one (3.5% in the
  made-up worms), so look at each outline before you save it.
- `roi_measurements.csv` and the results say `click` as the source of such a region, and the Methods draft says how many
  regions were made that way and how.
- **A project file held for a moment by another program** (a virus scanner, OneDrive) is waited for, up to a second. An image then
  failed to open, and Browse images could say that the project was being scored blind when it was not.
- **Open image** says when a file gives no pixel size. It said "division by zero".
- **Who is affected:** nobody who does not use the tool. Existing outlines, suggestions and numbers stay as they are. It also
  works in a blind set built with an earlier version.

## 1.29.1

What a lab's own images showed that made-up ones had not: two faults in how cells are suggested and measured.

- **Dim, grainy cells are suggested.** In images counted in single photons (such as Leica HyD), a dim cell is a cloud
  of specks. It was taken for pieces too small to be a cell and passed over, while smooth background was suggested.
  On 83 real images the suggestions now hold 113 of 125 cell bodies marked by eye; they held 106.
- **The pixel size is no longer rounded to 4 decimals before measuring.** Areas were up to 0.04% off. The scan keeps
  the file's own value beside the rounded one (`pixel_um_exact` in `inventory.csv`). All 6,657 numbers for the
  suggested cells of those images were worked out again from the raw files by separate code, and are the same.
- **Who is affected:** only blind sets built with new codes. One built before keeps its suggestions, pixel size and
  numbers, also when it is built again with its codes or images are added. A project scanned before this version
  needs Scan data again to have the exact pixel size. Scores are not changed. If you used the numbers of
  `auto_measurements.csv` for dim cells (the second spot, for example), know that a dim cell could be missing there.

## 1.29.0

What a check of the whole job, from New project to the Methods draft, found: genotype rules that match nothing or the
wrong images, a draft that said more than was done, and drawn regions measured a little too large. New: a third
brightness range for dim cells, a rule for which neuron is which, and an interval beside every penetrance.
No test or *p*-value is worked out differently. A project already built keeps how its drawn regions are measured.

- **A genotype rule that matches no image is said**, and so are images that match no rule: on the Scan data
  card, in the scan's log, before the blind set is built, and in Project settings. The scan also gives the number
  of images per genotype. Until now their images took the next rule's genotype, or `UNKNOWN`, without a word.
  While a project is scored blind the home page still names no genotype: it says only that a rule needs a look.
- **A transgene's square brackets in a rule match themselves**, so `*Ex[flp-17p::GFP]*` finds a folder with that
  name. They were read as a set of letters, which missed it and could take `Experiment 1/w1.tif` instead.
  `*worm[12]*`, `[0-9]` and `[a-c]` still work.
- **The Methods draft says how many included images the results rest on**, and why the others are not in them
  (scored as not usable, with the reasons; not scored; left out later), with a column in its table. `summary.txt`
  and the Results card say how many were not usable.
- **The Methods draft describes only what was done:** the side of each neuron when at least one was given, how
  cells were measured when at least one was outlined, and which brightness range (Standard or Enhanced) was shown
  when the scores were saved, or both with their counts.
- **Unblind changes nothing while one of its files is open in Excel**, and names the file. It used to stop half
  way, with some tables new and some old.
- **The Results card says when its numbers are old:** scores, outlines, genotypes, criteria or analysis settings
  changed after they were made (checksums in `outputs/unblinded/made_from.json`), also when a score was saved while
  Unblind ran. The same answers saved again, or a setting that only a newer wormscore has, change nothing. It also says when some scores
  were saved after the genotypes were revealed, as `summary.txt` does.
- **Who is affected:** a project with square brackets in a genotype or exclusion rule: the rule can now match images
  it did not, or no longer match images it took by a single letter. Before scoring began, that shows after the next Scan data and Build; after it, coded images keep the
  genotype in the key unless the rules are changed in Project settings, but an exclusion rule applies at the next
  Unblind, which lists the images. Every project unblinded again gets the new sentences in `methods_text.md`. A
  project unblinded before this version shows no "old" note until it is unblinded again.

- **Unsaved answers are no longer lost when another image is opened** while Windows holds the draft file for a
  moment (2 of 1,200 moves). Reading and replacing the file now take turns, and a busy file is tried again. If the
  answers still cannot be kept, the page says why and asks before it leaves the image.
- **Image files that cannot be read are named** on the Scan data card and in the scan's log: a cut-off or empty
  `.tif`, an empty `.lif`, a file in use. A cut-off `.tif` was listed in `manifest.csv` as an "other image" and
  named nowhere; its role is now "damaged image (empty or cut off; not read)".
- **A scan while a project is scored blind names no folder or file** in its log, since a strain's name is often in
  it. The log shown on the home page starts again when the blind set is built.
- **`original_path` no longer holds the settings template's hint** ("where the files first came from (for the
  record)") as if it were a folder. Without an answer it is the image folder.
- **The number keys go on answering after a "?" is clicked** on the scoring page, also on the next image.
- **One minimum before Unblind:** the question names the number the scoring page gives (every image, when there are
  fewer than 30), and calls it your plan's only if `config.json` sets it. `log.md` says the same.
- **`wormscore demo my_demo` works from any folder:** it saved its image folder as a relative path.
- **An image folder that is not there is named**, for example on a drive that is not plugged in, on the Scan data
  card and when Project settings are saved. The page said that no folder had been chosen.
- **Project settings in two windows:** the second Save asks before it replaces what the first one changed.
- **Show log lists only the steps of the project at hand**, not of the one opened before it.
- **Browse images says what it records:** before the build, `log.md` records each image you open, and the "?" about
  Enhanced says that it is set from each image alone. They said "Nothing is saved" and "the same for every image".
- **Who is affected:** a project made with the template and scanned before gets the image folder in `original_path`
  in `merged.csv` at the next Unblind, and in `key.csv` at the next Scan data and Build. A demo made from the command
  line with a relative name keeps its relative folder: choose the folder again in Project settings.

- **A drawn circle or outline is measured at the size it is drawn.** Pixels under the line were counted as inside, so
  a circle of radius 8 pixels had 10% too much area and one of radius 3 had 31%. A pixel now counts when its centre
  is inside, as in ImageJ. On two cells of about 12 pixels across, the mean above background had read 7 to 8% too low.
- **Faint, a third brightness range** beside Standard and Enhanced, for dim cells and thin processes. It is one range per
  microscope like the others, the view shown is recorded with each score, and the Methods draft names it. Key E goes
  through all three.
- **The scoring criteria can say how to tell Neuron 1 from Neuron 2** (Project settings, Scoring criteria). The scoring
  page shows it, and `log.md`, the Methods draft and an exported criteria file hold it. Without it, `summary.txt` and
  the draft say that the scorer chose the order. Calls and penetrance do not change.
- **The "?" about suggested spots says** that a spot can be empty background and that two touching cells can share one.
- **Who is affected:** only blind sets built with new codes from this version on get the new measuring rule and Faint. A
  project already built keeps the old rule and its two ranges, also when it is built again with its codes or images
  are added, so its outlines stay comparable with each other. Do not compare areas or brightness of drawn regions
  between a project built before and one built after; accepted suggestions are measured as before. Browse images and
  Open image measure by the new rule, except in a project that keeps the old one. The Methods draft says which rule was used.

- **Every button, box and message of the pages is now pressed by a test**, and each screen is looked at in dark and
  light ([docs/COVERAGE.md](docs/COVERAGE.md) lists them). It found five faults, now fixed:
  - Typing a number like 2.5 as the highest count of a tested question stopped the scoring criteria from drawing, so
    every button seemed dead; a very large number could hang the window.
  - Escape in Project settings with unsaved changes did nothing: the question it asks closed on the same key.
  - Enter in the second scorer's name made the package and opened the same window again on top.
  - A "?" text could stay on the page, over the buttons under it, when the page scrolled just as it opened.
  - "Ask a count for each image" closed the section it is in at each tick.

- **Every penetrance has its 95% interval** (Wilson 1927), as [SOURCES](docs/SOURCES.md) already said: in
  `summary.txt`, on the Results card, and in `penetrance.csv` and `question_outcomes.csv` (`ci95_low_pct`,
  `ci95_high_pct`). It was given only with a second definition or with pooling over microscopes. The Methods
  draft says so in one sentence.
- **Percentages are rounded as published tables are** (Cole 2015): 75%, not 75.0%, with one decimal under 10%
  and over 90%. The CSV tables keep one decimal.
- **After Unblind, the Score step no longer says that genotypes stay hidden**, nor is it offered as the next
  step. Scoring stays possible; the step says that scores saved from then on are marked as not blind, as
  `merged.csv` and the Methods draft already mark them (Holman et al. 2015; ARRIVE 2.0).
- Red words on red buttons and choices are easier to read (4.5:1 or more, also while pointed at), and so are
  the hints in empty fields on the scoring page. The second-scorer card has a plain edge, not a dashed one.
- README: the picture of the demo video shows on PyPI too.
- **Who is affected:** a project unblinded again after updating gets the intervals and the new rounding in
  `summary.txt`, two more columns in the two tables, and one more sentence in `methods_text.md`. The Results
  card shows them at once, worked out from the counts already saved. A script that reads the tables by column
  name is not affected; one that reads columns by position should be checked.

## 1.28.1

Gene names in italics, and the *p* of a test. No result number changes.

- Genotype names show their genetic parts in italics, as the *C. elegans* nomenclature sets them (WormBase;
  Horvitz et al. 1979): gene names with their alleles (*unc-86(e1416)*, *egl-1(n1084)/+*), transgenes and
  balancers (*otIs123*, *nT1*), reporter fusions as a whole (*flp-17::GFP*, *mec-7p::gfp*) and species
  (*C. elegans*). Stages (L1 larvae), protein names (FLP-17), strain names (N2) and other words stay upright.
  This is on the home screen's Results card, the gut autofluorescence check and the image counts in Project
  settings, and in Browse: the list, the image's details and All fields in the file.
- The Results card writes Fisher's exact *p* in italics, as journal style has it (APA).
- The Methods draft (`methods_text.md`) sets the same parts in Markdown italics (`_flp-17::GFP_`), in the
  table of images and in every sentence that names a genotype, and writes `_p_-value`. `summary.txt` and the
  CSV tables are plain text and do not change.
- **Who is affected:** a project unblinded again after updating gets the italics in `methods_text.md`; no
  name, number or test changes. Genotype names are typed freely, so a word that only looks like a gene name
  (lowercase letters, a hyphen and a number) is set in italics too; day-1, rep-2 and line-3 stay upright.

## 1.28.0

Open image: look at one microscope file in wormscore's viewer without making a project. No result number changes.

**Open image.**
- **Open image...**, on the home screen under New project, or `wormscore open FILE`, shows one file in the Browse
  viewer: planes, 3D, both display ranges, suggested cells, measuring an outline, and All fields in the file. Each
  image in the file (each series of a .lif, say) is a line on the left. Nothing is saved. Fiji, QuPath and napari
  open single files the same way; wormscore's viewer adds its suggested cells, measurements and reading of the
  microscope's metadata.
- A file with more than one fluorescence channel asks which one to show and measure, the GFP reporter (if found)
  first; `--channel 2` from the command line. The channel is drawn in its fluorescent protein's colour when its
  name matches one (mCherry, YFP...), otherwise white under its own name.
- **Blinding.** A file inside an image folder of a project on the home screen's list does not open while that
  project is scored blind, so Open image cannot get around the Browse lock (checked on every request, as Browse
  is). Otherwise each image viewed is recorded in that project, as Browse images records it (log.md and
  outputs/browsed_images.csv), and the Build log and the Methods draft name Open image ("with file names visible"
  when every view was made with it). A project not on the list is not checked.
- **Who is affected:** no one, until it is used. A project whose file is opened this way gets the record above.

**Screens: a review against design guidance.** Two reviews checked every page against Nielsen Norman Group,
Apple's and Microsoft's guidelines, WCAG 2.2, Refactoring UI, Primer and Carbon, and how Fiji, QuPath and OMERO list
metadata. Contrast, focus rings, target sizes and the type scale already passed, and the mostly grey look is
right for this kind of tool (colour only where it means something), so the changes are few:
- **All metadata:** search matches are marked, in the section titles too, so a row found by its section says why.
  Section titles keep the shared path quiet (Information / Image / ... / **Channel Ch1-T1**) and stay in view
  under the search bar while their fields scroll. A value the file does not hold ("not recorded in the file") is
  muted, here and in the settings report, so it reads as absent and not as data.
- **Scoring:** "I have read this" is a checkbox, which can be unticked; a single radio button read as a choice. The
  value saved is the same.
- **Home:** a greyed-out step button says why on hover ("Scan data first.", "Tick I have finished scoring first.").
  The buttons on the left read New project, Open project, Open image, Try a demo, and Try a demo no longer looks
  disabled in light mode. The four welcome cards sit in two rows of two. Settings rows' titles were 16 px by
  accident and are body size again.
- **Keyboard:** a field reached with Tab is scrolled clear of the sticky Save bars (WCAG 2.2, 2.4.11).
- Open image's panel keeps amber for warnings only, and its folder path breaks between folders.
- **Who is affected:** no one's results; screens only.

**Roadmap.** Open a single image is done. A review of the reporting guidelines (ARRIVE 2.0, MDAR, QUAREP-LiMi) adds
example images for figures, results by imaging day and animal details in the Methods draft; four more wait for a
user to ask (ROADMAP.md).

The suite has 1,359 tests (1,348 in 1.27.0); docs/METHODS.md and the paper give the number.

## 1.27.0

Two pages that show what an image's file holds and prove which settings compared images share, and new lines in
the results when spots reach the detector maximum, when a group's genotypes were imaged on different days, and
when brightest spots sit at the stack's edge. No result number changes.

**Imaging settings report.**
- **Settings report** at the top of Browse images, or `wormscore report <project>`, makes a page to print or save
  as PDF, with a CSV. For each settings group it lists what all images share (microscope, objective, detector
  gain, laser lines and power, averaging, scan settings, pixel size, z-step, image size, bit depth) and the range
  of what differs (zoom 1.09 to 1.44, say), by genotype too. Then it lists every image: code and genotype (after
  unblinding), file and image in file, acquired date, its settings, zoom, pixel size, z-step, planes, objective,
  and whether it is counted in the results. Images not in the blind set follow, with the reason. Each group
  says where to check a row in the microscope's software.
- The page carries the wormscore logo, the project name, the version and the date it was made, page numbers
  ("Page 2 of 5") and a table header on every printed page. It prints light, with the accent only on the logo
  and the rule under the title. The CSV has a BOM, so Excel reads it correctly.
- It is made from the project's records (inventory.csv, the key, merged.csv). A value an older Scan data did not
  record says so: "not recorded at Scan data (scanned with wormscore 0.14.0)"; scan settings have their own
  column since 1.26.23, Leica start times since 1.26.18.
- It names files and genotypes, so it works only when Browse images does: before Build blind set and after
  Unblind. It is refused while a project is scored blind and in a second scorer's package, and the scoring server
  has no route to it. Before the build the groups are numbered S1, S2 as Build will form them.
- **Who is affected:** no one, until it is opened. Opening it writes nothing (`wormscore report` writes the page
  and CSV you ask for, by default in `outputs/`).

**All metadata.**
- In Browse images, the last line of an image's details, **All fields in the file**, opens a page with every
  metadata field the reader gets from the original file, as Fiji's Show Info or LAS X's Properties list them:
  searchable, with Copy, **Download .txt** (to attach to an email) and **Save as PDF**. wormscore's own reading is
  at the top, with where the vendor's software shows each value (from Check the reading). docs/METHODS.md says what
  is read from each format.
- It reads the file's metadata when opened (never a pixel plane) and writes nothing, and it follows the same lock
  as the report.
- **Who is affected:** no one, until it is opened.

**Spots at the detector maximum are reported.**
- Each suggested spot and outlined region was measured with its pixels at the detector maximum
  (`saturated_px_mip`), but no result said so. A clipped spot measures dimmer than it is, so when the brighter
  genotype's spots reach the maximum, the difference in brightness is underestimated: the brighter genotype still
  measures brighter, but not by its full amount. Unblind's summary now gives, by settings group and genotype, how
  many brightest spots (S1) and outlined regions reached the maximum among the counted images, with a warning for
  each group where any did; the Methods draft adds a sentence. The settings report shows the same count, and its
  CSV each image's `brightest_spot_saturated_px`. (BAG group J: 26 of 32 hlh-16 brightest spots, no double
  mutant's.)
- **Who is affected:** every project at its next Unblind: summary.txt gains the counts, and where a spot or region
  reached the maximum, a warning and a Methods sentence. No number changes.

**Imaging days, stack edges and a shorter summary.** Found by checking the BAG project's results; each is one line,
shown only when it applies.
- When the genotypes of a settings group share no imaging day (BAG group J: every double mutant on 16 October,
  every hlh-16 on 30 October), Unblind's summary warns and the Methods draft says so: day-to-day differences are
  not controlled for brightness in that group. The settings report lists each genotype's days. The day is Scan
  data's `acquired_day`; a project scanned before its reader read dates says the date was not recorded.
- When a brightest spot is sharpest in the first or last plane (the stack may cut the cell off, which can look like
  a missing or dim cell), the summary gives the count by genotype.
- The stack-shape warning ("stack_sum_minus_bg is comparable only between stacks of the same shape") was one long
  line per settings group, 13 in BAG, also when no region was outlined. It is now one line listing the groups, and
  only when an outlined region's sum over planes is reported.
- **Who is affected:** projects at their next Unblind where these apply; no number changes.

**Browse images shows scores kept in scores.csv.**
- Projects scored with early versions keep their scores in `scoring/scores.csv` only, and Browse images said "No
  score was saved" for every code. It now reads them.
- **Who is affected:** projects scored with early versions, after unblinding.

**Browse images opens coded images whose blind set folder was deleted.**
- After unblinding, a coded image whose folder under `blind/` was gone (deleted to save space) did not open; it is
  now read from its original file, as images not in the blind set are.
- **Who is affected:** unblinded projects without their `blind/` folder.

**A calmer light mode.**
- The owner found light mode flat and bright. Its greys are now tinted toward the green accent (as Radix's Sage
  scale), the page sits below the cards (Apple's grouped style, Fluent's neutral steps), the top bar and project
  list form a tinted frame, and cards have a small resting shadow. Edges and text keep their contrast (typing boxes
  3:1, text 4.5:1). Dark mode and the scoring page are unchanged.
- **Who is affected:** anyone using light mode; nothing else changes.

The suite has 1,348 tests (1,314 in 1.26.32); docs/METHODS.md and the paper give the number.

## 1.26.32

Fixes from a review of 1.26.31, carried out with Claude, one item at a time. Most add a warning, a record
or a Methods sentence and change no number. What can change a number in an existing project, and when:
- a neuron with an answer left on a question its call skips is now "not assessed" there (next Unblind);
- "10X" falls below the minimum magnification for images coded from now on;
- flat-field pixels above 65535 count as saturated (next Build);
- the copy kept under `duplicate_preference` can differ, and six file readings are corrected (next Scan
  data). Each entry's **Who is affected** note says more.

**Unblind no longer stops when a genotype has one animal with a scale or count value.**
- With SciPy 1.18, the Mann-Whitney test refused a group of one animal, and Unblind stopped with an error
  ("each sample in `data` must contain two or more observations"). Such a group is now tested exactly,
  against all n + 1 rearrangements, as the test is described in docs/METHODS.md.
- **Who is affected:** projects where a genotype had one animal with a value for a scale or count outcome
  in a microscope; Unblind now finishes. Nothing else changes.

**A deleted analysis plan is a changed plan.**
- An analysis plan recorded before scoring and then deleted from `config.json` (or cleared in the app with a
  reason) was read as no plan: two-sided tests ran on every pair, unmarked, and a planned interaction test
  disappeared. Deleting the plan by hand now runs no planned test, like any other hand edit; clearing it in
  the app with a reason runs the tests on the defaults, marked as exploratory with the reason, like any other
  change made in the app. A plan cleared before scoring is recorded in `log.md` and still reads as no plan.
- **Who is affected:** projects whose analysis plan was recorded before scoring and later removed. At the
  next Unblind their tests are marked or not run, as described. Projects that never set a plan read exactly
  as before.

**Genotype rules corrected after scoring are reported.**
- A genotype rule changed in the app after scoring began was applied to the coded images and listed in
  `key/changes_after_scoring.csv`, but the results never said so. Unblinding now adds a summary warning, a
  `genotype_changed_after_scoring` column in merged.csv and a Methods sentence with the number of images,
  the date, the reason and whether the change came after the first unblinding. Each change now records its
  reason and whether genotypes had been revealed; older changes take the reason from `log.md`.
- **Who is affected:** projects whose genotype rules were changed in the app after scoring began. At the
  next Unblind they get the new warning, column and sentence; no number changes.

**Exclusion rules added after scoring say when.**
- The Methods draft said "Inclusion rules were set before scoring and applied without regard to genotype"
  even when a rule that left out coded images was added after scoring began, or after unblinding. `log.md`
  now records the exclusion rules at the first score, at each folder change and at each unblinding, and the
  draft, the summary and a new `late_exclusion` column on every test say whether such a rule came before
  scoring, after scoring began, or after the first unblinding ("so not blind to genotype"). Where no record
  says, the draft leaves a bracket for you to fill in.
- **Who is affected:** projects with an exclusion rule added after the images were coded. At the next
  Unblind the wording changes and the tests may gain the `late_exclusion` column; no number changes.

**The Methods draft describes only the tests that ran.**
- With the analysis plan changed by hand (no test runs), the draft still said "compared by greater Fisher's
  exact test ... with Bonferroni correction for 0 tests" and described the interaction, question and rank
  tests. It now says no statistical test was run and why, names a planned interaction test as planned but
  not run, and does not call the dim cutoff "recorded before scoring". A planned comparison that could not
  be made with the counted animals is said so, instead of "Bonferroni correction for 0 tests".
- **Who is affected:** projects whose planned tests did not run, or could not be made, at their last
  Unblind. Run Unblind again to rewrite methods_text.md; no number changes.

**A count is reported as higher or lower, not better or worse.**
- For a count question the effect size was named "scores worse", which only meant "higher": mutants with
  fewer cells than controls read as "mutant scores worse in 0% of animal pairs". For counts the column is
  now `prob_a_higher` and the summary and Methods draft say "has the higher count". Scale questions are
  unchanged.
- **Who is affected:** projects with a count outcome in `rank_outcomes`. At the next Unblind the column is
  renamed and the wording changes; the number is the same.

**Unblinding again keeps the date genotypes were first revealed.**
- The Methods draft gave the day of the latest Unblind as the day codes were linked back to genotypes. It
  now gives the first unblinding date from `log.md`, and the date the results were computed again.
- **Who is affected:** projects unblinded more than once. Run Unblind again to rewrite methods_text.md.

**One-sided tests are named as one-sided in the Methods draft.**
- The draft said "compared by greater Fisher's exact test" and named one-sided Mann-Whitney, cutoff and
  interaction tests without their direction. It now says "one-sided" and which way each was tested, for
  example "one-sided Fisher's exact test (whether the first genotype of each pair is more often affected)".
- **Who is affected:** projects with a one-sided `alternative`. Run Unblind again to rewrite
  methods_text.md; no number changes.

**A question for each neuron can no longer share the neuron's call or side column.**
- A per-neuron question labelled "Side" or "Call" got the id `side` or `call`, so its answers were saved in
  the same column as the neuron's side or call (`n1_side`, `n1_call`). The builder now gives such a question
  another id (`side_2`, `call_2`), and the settings check refuses a hand-written neuron question with either
  id.
- **Who is affected:** none known. A project whose config.json already has such a question is refused at
  the next Scan data, Build or Unblind with a message naming it; its scores for that column hold whichever
  answer was saved last and should be checked.

**The "worst" roll-up's exception is counted and warned about.**
- Under the default "worst" roll-up an animal with a neuron not assessed was kept only when its other neuron
  was at the worst level, so a genotype with more unseen neurons was pushed toward the worst level (with
  equal levels in both genotypes and 40% of one genotype's neurons unseen, p < 0.05 in about 10% of
  simulated runs at 30 animals per group and 19% at 60). The rule is unchanged, so no result changes; such
  animals are now counted per group (`kept_at_worst_with_neuron_unassessed`), and the summary and the
  Methods draft warn.
- **Who is affected:** projects with a scale outcome rolled up as "worst" in which an animal was kept this
  way. At the next Unblind they get the new column, warning and Methods sentence.

**Question outcomes say how many animals had a neuron not assessed.**
- An animal is defective if any assessed neuron is, so penetrance depends on how many neurons were
  assessed: 30% defective neurons give 51% penetrance with both neurons seen and 39% with 40% unseen. The
  rule is unchanged; `question_outcomes.csv` now counts the animals with a neuron not assessed, the summary
  warns when that share differs by more than 20 points between groups, and the Methods draft states it.
- **Who is affected:** projects with a question outcome where some neuron was not assessed. At the next
  Unblind they get the new column and sentences; no number changes.

**`exclude_animal` is described as it is applied.**
- The docs and the Methods draft said an unclear answer under `"unclear": "exclude_animal"` left the animal
  out; the code counts the animal defective when another neuron (or side) is defective, and leaves it out
  only otherwise. The text now says so. The rule, and every number, is unchanged.
- **Who is affected:** projects with a question outcome using `exclude_animal`. Run Unblind again to
  rewrite methods_text.md.

**The interaction test states its limits and every result.**
- The draft now says that Mani et al.'s models are relative to the wild type and that wormscore takes the
  wild type as never affected; when the reference genotype has affected animals, the summary warns and the
  draft says the expected value is not Mani et al.'s. It also gives the Bonferroni count, the result on every
  microscope (not only the first), and, for the likelihood-ratio test, that it rejects a true model too often
  when few animals are affected (9% of simulated runs at 5% penetrance and 20 animals per genotype).
- **Who is affected:** projects with an interaction test. Run Unblind again to rewrite methods_text.md and
  summary.txt; no number changes.

**The cutoff test's correction is described as it is made.**
- A rank outcome's cutoff test (Fisher's exact) is Bonferroni-corrected over its own pairs, apart from the
  Mann-Whitney test of the same outcome, while the docs said "Bonferroni within each outcome". The docs and
  the Methods draft now say so; the correction itself is unchanged.
- **Who is affected:** projects with a rank outcome that has a cutoff. Run Unblind again to rewrite
  methods_text.md; no number changes.

**The neuron-call kappa gets an interval that resamples images.**
- With `extra_statistics`, the bootstrap interval for the neuron-call kappa resampled neurons one by one, as
  if the neurons of an image were independent, which makes it too narrow. The neuron-call row now also has
  an interval that resamples whole images (`kappa_ci95_low_by_image`, `kappa_ci95_high_by_image`), and the
  Methods draft says that is the one to report. The old columns are unchanged.
- **Who is affected:** projects with `reliability.extra_statistics` and hidden repeats or a second scorer.
  At the next Unblind reliability.csv gets the two columns.

**The bleed-through sentence says what was checked.**
- The draft said the single-label controls were "taken at the same settings"; nothing checked it. Each
  control's recorded settings are now compared with the project's images, and the draft says so only when
  all match, or gives the number that do not, or asks the author when the files do not record settings.
- "Saturated pixels left out" meant pixels at the image's own highest value; the draft and docs now say so.
- At low signal (for example photon counting with few counts) the slope is biased; the draft now says so in
  brackets when the labelled channel's median signal is below 100 grey levels.
- **Who is affected:** projects with a bleed-through check. Measure again to record the settings check and
  signal level; the measured percentages are unchanged. Until then the draft asks the author whether the
  controls were taken at the project's settings.

**The autofluorescence paragraph says how its channel and plane were chosen.**
- The draft said the checked channel "carries no label"; the check uses any channel the project does not use
  (a blue one first), which may be labelled. It now names the channel as unused by the project and asks you
  to confirm it carries no label. It also says the plane is where the region's unfiltered reporter mean is
  highest, which can differ by a plane from the measurements' sharpest plane (median-filtered).
- **Who is affected:** projects that ran the gut autofluorescence check. Run it again, or Unblind again, to
  rewrite the paragraph; the flags are unchanged.

**The flat-field sentence says which sessions had dark images.**
- The draft said dark images "were subtracted" whenever a dark folder was given, also for sessions whose
  settings had no dark images (those are corrected with an offset of 0). It now gives the number of sessions
  with dark images subtracted, or says that none matched.
- **Who is affected:** projects with flat-field correction and a dark folder that did not cover every
  session. Run Unblind again to rewrite methods_text.md; no number changes.

**Images wider than the display frame are counted.**
- The scoring page draws every image at a common scale in a frame 188 um wide by default, but shrinks an
  image wider than that to fit the window, so it is shown smaller than the others. The Methods draft now
  counts such images and says so, and METHODS.md states the limit. The page itself is unchanged.
- **Who is affected:** projects with fields wider than the frame. Run Unblind again to add the sentence.

**Two counted images of one animal are named in the Methods draft.**
- When the scorer counted more than one image at the same stage position, the summary warned but the draft
  still said "Each animal was one image and the unit of analysis". It now says how many animals counted more
  than once and asks you to say why, or to count one image per animal.
- **Who is affected:** projects with such images counted. Run Unblind again to rewrite methods_text.md.

**Unblinding removes the results files it no longer writes.**
- A table an earlier unblinding wrote (for example `interaction_test.csv`, `dim_check.csv` or
  `question_outcomes.csv`) stayed after its setting was removed, looking current. Unblind now removes its own
  tables that it no longer writes and names them in the summary and `log.md`. Other steps' files are kept.
- **Who is affected:** projects whose settings changed between two unblindings.

**The second scorer's sentence gives the number scored; import checks the package's own criteria.**
- The Methods draft said the second scorer "scored" as many images as the package held. It now says how
  many were in the package and how many of them were scored.
- Import compared the criteria fingerprint stored in the package, not the package's criteria, so criteria
  edited in the package's config.json were accepted. It now works the fingerprint out from the package's
  config.json and refuses a package whose criteria differ.
- **Who is affected:** projects with a second scorer who did not score every packaged image (run Unblind
  again to rewrite methods_text.md); and any package whose config.json was edited, which import now refuses.

**Scores are checked when saved; an answer to a skipped question is not counted.**
- The scoring page's saves were stored without checking; a save with an answer the scoring criteria do not
  have is now refused with a message. The answer to a question the neuron's call skips (for example the
  dendrite of a neuron called missing) is cleared on saving, and a draft restored after a restart now hides
  and clears such questions, as choosing the call does.
- At unblinding, an answer left on a skipped question in older scores is no longer counted in scale and
  count outcomes (the neuron is "not assessed") or in question_answers.csv.
- **Who is affected:** projects whose scores hold an answer to a question the neuron's call skips, which a
  restored draft could leave. At the next Unblind such neurons are "not assessed", which can change a rank
  outcome's animals, medians and tests; the summary of earlier unblindings counted them.

**Browsing after unblinding follows the key's content, not file times.**
- Browse images opened after unblinding when the summary's file time was later than the key's, so a copy
  that changed file times, or a touched summary, could open it during blind scoring of a rebuilt set (or
  keep it closed after unblinding). Unblinding now records the key's checksum; browsing opens only while
  the key is unchanged and no Build or Add new images came after the last unblinding.
- **Who is affected:** projects unblinded before this version keep the old rule until their next Unblind.

**Smaller fixes from the review.**
- A setting saved in the same minute as, but after, the first score read as recorded before scoring; the
  first-score section of `log.md` now marks where scoring began.
- An objective written "10X" (capital X) was never below the minimum magnification; it now is.
- Regions outlined before the dim cutoff was set were reported as "robust SD 0"; they are now said to have
  been outlined before the cutoff.
- The Methods draft counted hidden repeats in "after N images had been scored" and read the share of repeats
  from the current settings; it now counts the images, names the repeats apart and gives the build's share.
- summary_by_genotype.csv and the summary now say how many animals had a neuron uncalled (left out of
  penetrance but counted there).
- **Who is affected:** projects with hidden repeats, a dim cutoff set after outlining, animals with a neuron
  uncalled, or "10X" objectives (at the next build with new codes such images are left out as below the
  minimum). Run Unblind again to rewrite the summary and the Methods draft; no result changes.

**Six findings of the test audit, reproduced and fixed.**
- A second scorer's package whose `scoring` folder is a Windows junction is refused, as a link was.
- The scoring server refuses a save that does not name its project, as every request of a loaded page does.
- Browse images shows NeuroPAL's extra identity channels in their colours instead of white.
- Scan data and Build choose the same copy of a duplicated image under `duplicate_preference`.
- Flat-field corrected values above 65535 are counted as saturated (they are clipped to fit the coded image).
- A settings error during an interim look shows a message instead of "lost connection".
- **Who is affected:** projects with flat-field correction whose 16-bit images held bright pixels that the
  correction raised above 65535 (at the next build those pixels count as saturated); projects with copies
  of one image in several places and a `duplicate_preference` list (at the next Scan data the copy kept can
  differ). Nothing else changes.

**A limit of blinding is stated.**
- docs/METHODS.md section 9 now says that the scoring page receives each image's size, plane count, pixel
  size, z-step and its microscope's display range, which can tell microscopes and sessions apart: if
  genotypes were imaged separately, blinding is weaker. The paper says so too. Nothing in the app changes.

**The Build log no longer names the codes built from other channels.**
- When a rebuild keeping the codes built coded images from other channels than before, the Build log
  (which the scorer can read) listed their codes; a reading changes for one file format, so the list grouped
  the images of one microscope. The log and the Build card now give the number, and the codes are written to
  `key/channels_changed.csv`.
- **Who is affected:** projects rebuilt after a reading changed which channel is the reporter.

**When no kappa interval is given is said.**
- No bootstrap interval is written when kappa is undefined in more than 10% of resamples; that was not
  documented. docs/METHODS.md and the Methods draft now say so. Nothing else changes.

**The Methods draft says which slide images stood in for a session without its own.**
- Images corrected with the average of several sessions' slide images, or with slide images taken at other
  settings, were described as corrected "with the slide images of the nearest session on the same
  microscope". The draft now names what was used, from the `flat_field` column of key.csv. docs/METHODS.md
  also says that the flat is smoothed by at least 2 pixels and that the 0.1% saturation limit counts every
  plane.
- **Who is affected:** projects with flat-field correction where some images had no slide images of their
  own session. Run Unblind again to rewrite methods_text.md; no number changes.

**The Methods draft gives the measurement settings Build used.**
- The filter size and background ring in the draft were read from config.json at Unblind, so a hand edit
  after scoring was reported as what was done. The draft now gives the values the last Build recorded in
  `log.md`, and adds a note naming any change, because outlines saved after it were measured with the new
  values.
- **Who is affected:** projects whose filter size or ring was changed by hand after Build. Run Unblind again
  to rewrite methods_text.md; no number changes.

**The summary names an outcome from a once-per-animal question as such.**
- summary.txt said a question outcome built from a question asked once per animal came "from the
  per-neuron questions". It now says "from the question asked once per animal".
- **Who is affected:** projects with such an outcome; run Unblind again to rewrite summary.txt.

**A refused save no longer reads as a lost connection.**
- The scoring, home and Browse servers answered some requests (a save from another project's window, a
  request without a project, a refused request) from the headers alone and closed with the body unread.
  When the body came in a second send, as a busy computer sends it, Windows reset the connection and the
  page showed "lost connection" instead of the answer; the same made a test fail under load. The servers now
  read the whole body first, once the checks that need only the headers have passed (a request from another
  site is still refused unread). A body larger than any page sends (16 MiB; 160 MiB on the home screen,
  for criteria files) is refused, and a sender that stops halfway is given up after 30 seconds.
- **Who is affected:** nobody's data; the message shown in that case is now the right one.

**The rank-test p-value is called exact when it was.**
- When one rank test had every value equal (p = 1, no rearrangement needed) and the others were exact, the
  draft said the p-values were "exact when there were at most 100,000 rearrangements ..., otherwise from
  100,000 random rearrangements". It now says "exact".
- **Who is affected:** projects with such a rank outcome; run Unblind again to rewrite methods_text.md.

**Scan data again says every change a rebuild would write.**
- After a newer reading, a rebuild that keeps the codes wrote new values into key.csv and the Methods draft
  without a word when coded images kept their settings group: settings read differently for a whole group
  (a newly read gain, for example), a microscope read under another name, a new z-step, or an objective read
  differently. The Build card, the Build log and `log.md` now say each, as they did for group moves and pixel
  sizes.
- Check the reading said a time series was read at its first time point; with the default
  `max_time_points` of 1 Build leaves it out, and Check the reading now says so.
- Exporting criteria refuses a file that importing would refuse (over 60 MiB with its reference images, or
  over 100 images), instead of writing it.
- **Who is affected:** projects scanned again by a newer version after coding: the Build card may show lines
  it did not show before. Nothing changes until the rebuild, and scores never change.

**Updating, going back and starting the app are safer.**
- A download or update check cut short (a dropped connection) showed no error or left the update box on
  "Downloading" for good; it now says the update did not finish, and no partial file is left.
- While an update downloads, no step, scoring window, Browse or tool can start ("wormscore is updating"),
  and the app never closes in the middle of a step. A double click on Update starts one install.
- Go back between Build and Unblind warns and asks to confirm, as an update does; `wormscore update
  --rollback` needs `--anyway` then.
- Starting wormscore again while it is still starting brings the first copy forward (it waits up to 20
  seconds) instead of opening a second copy on another port, which could build one project twice at once.
- The classic launcher (`--classic`) no longer wipes the home screen's settings (recent projects, theme,
  skipped version, window sizes, and the update-check switch, which it turned back on); after Open... another
  project, 3. Score opens that project, not the previous one; and it closes its scoring window before Build
  and Unblind.
- **Who is affected:** nobody's results. Users of the classic launcher should check Settings > Check for
  updates if they had turned it off.

**The scoring page and the criteria builder save what was chosen.**
- A save that finished after the next image had opened marked that image as saved and moved it to Outline
  cells, and the next save then warned of "another window". The page now keeps each save with its own image;
  if it fails, the message names the image it was for.
- An answer, side or unusable reason containing two spaces in a row was sent with one space, and the server
  refused the answer; lists now send the text as written.
- In the criteria builder, typing a new call could move another call's "skip when" tick; a call or answer
  typed with an extra space lost its skip rule or definition; a count limit of 5.5 was saved as 5 (now
  refused); a double click on Save saved and logged twice; and a new question could take the id of a
  question removed after scoring began, so its old answers were read as the new question's (ids used by saved
  answers are now reserved, however the form is saved).
- **Who is affected:** projects whose criteria were edited in the builder in these ways; check the criteria
  if a skip rule or definition looks wrong. No saved score changes.

**File readers: six readings corrected, checked against Bio-Formats and the sample files.**
- OME-TIFF sets (Micro-Manager companion files, Bio-Formats exports over several files) are matched file by
  file to their own OME image: a second position was read with the first position's channels, pixel size,
  date and plane count. A Nikon date that reads both ways is read day first when the file's own frame time
  agrees. A Leica line scan is no longer offered as an image. An OME-TIFF with more listed channels than
  pixel channels (ModuloAlongC) is left unresolved instead of read wrongly. OME 2008-09 files get their
  date. An ImageJ z spacing in another unit is no longer taken as micrometres. docs/METHODS.md lists each.
- **Who is affected:** projects with these files, at their next Scan data with 1.26.32 or later; until then
  nothing changes, and the Build card says what a rebuild would change for coded images. A project whose
  coded images came from a multi-position OME-TIFF set should scan again and check which channel and pixel
  size each image now has: its earlier results may have used another position's metadata.

**Score times written another way are read as local time.**
- A scores file edited or repaired outside the app can hold ISO times ("2026-10-31T13:23:15-04:00",
  "...T20:30:45Z", or UTC without a zone). They were compared as text with `log.md`'s times, so every score of
  the unblinding day read as saved after it (the summary warned that they were not blind), and the "recorded
  before the first score" checks could be off by hours. Such times are now converted to this computer's local
  time before they are compared. Found when the owner's own project was unblinded again.
- **Who is affected:** projects whose scores file holds such times; run Unblind again. No number changes.

**Citations checked against their sources.** Each source was opened and read for the sentence that cites it.
- Gut granules are brightest in blue: that is Coburn et al. 2013 (maximal at 340/430 nm), not Pincus et al.
  2016, which shows the broad spectrum and the overlap with GFP. The autofluorescence paragraph of the
  Methods draft, docs/METHODS.md and the help text now cite each for its own claim; "Aging" reads "Aging
  (Albany NY)".
- **Who is affected:** projects that ran the autofluorescence check; run it or Unblind again to rewrite the
  paragraph. No number changes.
- The paper and docs/COMPARISON.md: same display settings are asked for by Schmied et al. 2024, not Jost &
  Waters 2019; Waters 2009 is cited for exposure, gain, binning and saturation (it does not mention laser
  power); masking image names is in the QuPath documentation, not Bankhead et al. 2017; NeuroPAL ID's
  reporter levels are in its software instructions; "commonly" is now "papers from the Hobert lab, for
  example"; Ch'ng et al. 2003 is cited for cell position only; the templates' categories follow the
  published studies, the per-animal value and the tests are wormscore's; "the animal is the unit of
  analysis" is now "neurons within an animal are not independent replicates" (Lazic 2018); ties are exact
  only up to 100,000 rearrangements; the reader libraries, Fiji's Blind Analysis Tools and a napari plugin
  that can hide image names are cited; SIAL does save region measurements; Blinder's archive is MIT
  licensed; the Bio-Formats issues are described as their reports say; the forum threads were read again.
  paper.bib: the Zenodo data title without "(data)", napari as "napari contributors (2019)", three author
  lists that would have printed an author named "others", and three missing article numbers. The paper's
  title now matches CITATION.cff, the study it cites is given its own date (3 December 2026; the paper's
  own date is still the owner's to set), and it says that each source
  was read for its sentence, not only checked against its DOI.
- docs/METHODS.md and the code: the uncentred-VIF limit of 10 is the app's own (Kutner's 10 is for the
  centred VIF; Belsley calls such cut-offs ad hoc); the UCSF flat-field note now has its title and address,
  and the fallbacks to another objective and adding mean(dark) back are the app's own choice; "the same as
  Fiji's 3D Project" holds only with Fiji's depth cueing at 0; "0.013 by permutation" is 0.0137 exactly
  (the app gives 0.0135 by 100,000 random rearrangements); "at least 45%" is 44% (TagRFP-T at 571 nm);
  Jost & Waters and Willroth & Atherton have their journals and DOIs, and calling changed tests
  exploratory is wormscore's rule; "consistent with the genes acting redundantly" is replaced by what Mani
  et al. say about synergistic interactions; ARRIVE item 6b's "primary outcome" is not the app's; ARRIVE
  item 7b, GraphPad's exact p-values (up to 100 values per group), QUARTILE.INC (R's type 7), Vargha &
  Delaney, Cliff, Wilson, Brown-Cai-DasGupta and SuperPlots (Lord et al. 2020) are cited for what they
  say; Python's XML page's warning about Expat before 2.7.2 is given; the practice-set note no longer says
  Gibson-Corley et al. show that agreement checks catch drift; the Neurodegeneration template's scale was
  "developed" (not validated) in BY200, and its published analysis was per dendrite with a chi-squared
  test; the Fate template's "dim judged against wild type at the same settings" and the Counts template's
  cell count are wormscore's, not the cited papers'; vendor behaviour (photon counting, line accumulation,
  binning) says what each source does and does not state; a list of the numbers chosen by the app itself
  is in section 6; and Jost & Waters (bleed-through as a slope on single-label controls) and Bijwadia et
  al. (re-scoring a subset) are cited where they apply.
- A second pass, opening paywalled sources through free copies: Cliff 1993 is cited for Cliff's delta, Gwet 2008
  for AC1, and Cohen 1968 for weighted kappa (the choice of linear weights is the app's own); PABAK's formula
  is given without crediting a paper that could not be opened; "HyD and PMT gain are not simple
  multipliers" now cites the Hamamatsu PMT handbook and Leica; the Enhanced display range is listed among
  the app's own choices; the paper says ilastik can sort cells into trained classes.
- A third pass, from full copies of Cohen 1960, Cohen 1968, Byrt et al. 1993 and Vargha & Delaney 2000: kappa,
  weighted kappa, PABAK and A are pinned to the worked examples these papers print (tests/test_review_sources.py);
  all matched, so no number changes. PABAK now credits Byrt et al. for 2 po - 1 (their 2 x 2 case), and the
  form for more than two answers is named as the app's own; METHODS.md cites Cohen 1960 for kappa and the paper
  cites Cohen 1960 and 1968. METHODS.md said the Mann-Whitney test "is about" A; Vargha & Delaney show that its
  null is equal distributions and that, with unequal spread, its error rate for A = 0.5 drifts from 5%, so it now
  says that.
- The paper follows JOSS's 2026 rules: about 1,600 words (limit 1,750), plainer Summary, a reason for not
  extending an existing tool, the reading checks and demonstrations moved into the research impact
  statement, and the AI disclosure in the form JOSS asks for. The bib gives versions, years and Zenodo
  DOIs for the file readers. CONTRIBUTING.md says how to report a problem and what a change needs.
  Nobody is affected.
- docs/SOURCES.md lists every published source the app relies on: what each is cited for, the page or
  equation, how it was checked in the review (full text, cited page, or not yet checked), which choices are
  the app's own, and the test that pins the computation. README and METHODS.md link to it. Nobody is affected.
- Six citations not checked before were checked against their full texts. McHugh 2012 says kappa below
  0.60 is inadequate (its own scale, Table 3). Bolte & Cordelieres 2006 ask for single-labelled controls
  imaged as the double-labelled samples are (pp. 217-218). Schmitz et al. 2007 score commissures failing to
  reach their target, midline crossing and abnormal branching, and Xu et al. 2015 an HSN axon failing to
  reach the ventral cord: the Axon guidance template now says which paper each question follows and that
  calling the animal affected when any neuron is, is wormscore's. Heiman & Shaham 2009 and Low et al. 2019
  count amphids as full-length or short; the Dendrite length template now says taking each animal's
  shortest dendrite is wormscore's. **Who is affected:** projects started from those two templates from now
  on get the new rule text; existing projects keep theirs. No number changes.
- Cohen 1968 says kappa weights are set before the data are collected. `reliability.call_weights` is now
  recorded in log.md at Build and at the first score; if it differs at Unblind, the summary warns and the
  Methods draft asks why. The tests still run. **Who is affected:** none until the next Build or first score,
  which adds the log line; a project already scored has no record, so nothing is said for it.
- The Methods draft says the additive model's cap at 1 is wormscore's own and cites Wilson 1927 for its
  intervals. **Who is affected:** projects with an additive interaction model or a secondary definition;
  run Unblind again to rewrite methods_text.md. No number changes.

**Tests from the review.** No change to the app; nobody is affected.
- The real-file tests read a Leica .lif and a Zeiss .czi as well as the Nikon and Olympus samples (public
  OME samples, CC BY 4.0, checked by SHA-256). Their sizes, pixel sizes and z-steps agree with Bio-Formats
  8.5.0 and their planes are the ones Bio-Formats writes. The .oir test expected the acquisition time without
  its UTC offset (stale since 1.26.24) and now expects it. A new job in tests.yml runs these tests and the
  scoring-page and home-page tests in Chromium and WebKit on every push; the main job lists what it skips.
- Flat-field: how the flat is made (a linear ramp and a single bright pixel against the documented Gaussian),
  the mean over slides and planes, the median dark image, the 0.1% and 20% limits on either side, the
  formula pixel by pixel with rounding and clipping, the session factor as the median of three sessions, and
  the numbers in the Build log and Methods sentence are pinned to hand values. The fingerprint comparison
  reports a skip on other library versions instead of passing silently.
- Measurements: every number of a region (sharpest-plane mean and its background, peak after the 3x3
  filter, integrated value, each plane's own background in the sum, the ring 2 um out and 4 um wide that
  leaves out other regions, 1.4826 x MAD noise, saturation, stack-edge flag, scan-line rule) and the
  suggested-cell defaults are pinned to hand values. Agreement: AC1, the three kappa weightings, the kappa
  interval as percentiles and the 10% rule; quartiles; the exact/random switch at 100,000 rearrangements;
  bleed-through through the origin, median over controls and the VIF limit of 10; autofluorescence over three
  planes with a cutoff of 3 SD; the dim check per settings group and at the cutoff.
- Methods draft: the numbers in each sentence are asserted, on a fixture with four genotypes and images left
  out: images included and left out (by reason), coded_by, scored_by and the imaging answer, first and last
  scoring dates, images scored, filter size and ring, the number of tests each correction counts (3 against a
  reference, 6 for every pair, 2 planned), exact or random rank p-values, the interaction, repeat and
  second-scorer agreement and kappa, and the flat-field, bleed-through and autofluorescence numbers.
- Blinding and Build: codes are shuffled (and added images with a new seed) whatever the Pillow version; no
  route or page file the scorer gets names a genotype, folder or file; meta.json holds an exact list of
  fields; the scoring app reads nothing from key/; a Browse window left open is refused /api/worm and
  /api/config after Build; the Enhanced range per microscope and the blind planes are checked against the
  source pixels; hidden repeats (eligibility, each genotype's share, spacing, none added with new images),
  the second-scorer package and two more import refusals; time points, z extent and minimum objective at
  their limits; same stage position as one animal (Leica files written by the test); duplicates, hidden
  files, Fiji-made names and SHA-256 in the manifest. docs/METHODS.md now says the 15% repeat spacing is
  rounded to whole codes and that a package too small for it places a repeat without a warning.
- Who is counted and which tests run, on a fixture of 34 images in four genotypes of unequal size on two
  microscopes, with dates: an unusable image, one not counted and one left out by a late rule are out of
  every table; reference against each genotype versus every pair versus planned pairs, one-sided both ways;
  Bonferroni with up to 12 tests and its cap; question, rank, cutoff and interaction tests on the same pairs;
  pooling over microscopes; the interaction on a question outcome and its verdicts; the warnings for stack
  shapes, uneven shares left out and two images of one animal (Leica files at one stage position); every
  plan setting stops the tests when changed by hand; a plan never recorded reads "NO"; and a plan recorded
  after the first score (real dates, not 2099) is not "set before scoring". P-values are hypergeometric,
  binomial and rearrangement sums written in the tests.
- Scoring page, in Chromium: Standard and Enhanced are drawn linearly from the ranges in meta.json; each code
  shows its own pixels; the 10 um scale bar; a field wider than 188 um drawn whole and shrunk; reporter and
  identity colours added and capped; brightfield at half strength; the 3D view at 0/0 equal to the
  projection, 5-degree steps to 60, z stretch, blended planes, the identity channel, half size above 1.5
  million pixels, nothing saved; the brightest plane under the cursor; arrow keys in their documented
  direction; required answers, skip rules (also after a restored draft), drafts, the four confirmations and
  drawn coordinates in image pixels. These run in the browsers-and-samples job.
- Entry points: the version is the same in the package, pyproject.toml and CITATION.cff; Unblind from the home
  screen uses the override only when asked; the interim look, practice set, bleed-through, flat-field,
  autofluorescence, demo, open-project, theme, update check, go back and second-scorer routes; every command
  of the command line; copying data; 53 settings-check refusals and 26 form-builder refusals with their exact
  messages, starting from settings that pass; 16 criteria-file refusals; "Not now" is the default update
  answer between Build and Unblind.
- The suite has 1,314 tests (865 before the review); docs/METHODS.md and the paper give the number and say
  which tests run where and which skip, with the reason.

## 1.26.31

**Every question you ask is counted and named in the Methods draft.**
- Unblind writes `question_answers.csv`: how often each answer was given, per microscope and genotype, to
  every question besides the calls: the count for each image, each neuron's side and extra questions (such
  as "dendrite to the nose visible?"), each side's and the animal's questions, and the confidence. The
  summary lists the same counts. Counts only: a question is tested only when the analysis plan names it as
  an outcome, as before.
- The draft Methods names each of these questions with its answers, and says which a planned outcome also
  tested. Before, questions not named as an outcome were only in merged.csv and the draft left them out,
  though ARRIVE 2.0 asks for every outcome assessed.
- **Who is affected:** every project, at its next Unblind: a new file, new summary lines and new Methods
  sentences. No score, existing table or test changes.

## 1.26.30

**Dark or light is set in Settings; light mode is easier to read.**
- Dark or light is chosen in **Settings > Appearance** instead of by a button in the top bar, which now holds
  only Guide and Settings. The choice applies at once. The scoring window stays dark either way.
- Light mode: buttons are white and finished or waiting steps are lightly filled, so they stand out from
  the grey page instead of blending into it.

## 1.26.29

**The Methods draft's first sentence is a sentence again.**
- Since 1.26.24 the draft Methods text began "Blinded scoring." with a Python list (the imaging-parameters
  table, or `[]` in projects scanned before 1.26.24) where the sentence on whether the person imaging knew
  the genotype belongs, and the ARRIVE table's Imaging row showed the same. The new imaging-parameters
  table had taken that sentence's name in the code. Both read as before 1.26.24 now; the imaging-parameters
  table itself was right and is unchanged.
- The Build blind set message lists images per microscope as "Zeiss LSM 880: 4" instead of a Python
  dictionary (log.md records them as before). summary.txt lists the neuron calls ("normal 4, dim 1") and
  the stack shapes of a mixed settings group the same way.
- A second scorer's package says in its README.txt where to download wormscore, for a colleague who does not
  have it yet.
- **Who is affected:** projects unblinded with 1.26.24 to 1.26.28. Run Unblind again to rewrite
  methods_text.md; no score, table or test changes.

## 1.26.28

**An Olympus line scan is no longer read as an image; LEXT and .poir files say what they are; a rebuild without
room on the drive says so at once.**
- Olympus line scans (FVMPE-RS, lines stored one under the other) were read as tall images, 24 x 30000
  pixels, and their reporter channel was found, so they could be coded and scored. Scan data now lists them
  as "a line scan, not an image". Found in public line-scan files (oirfile's test files; image.sc).
- Files from a LEXT surface-measuring microscope (Olympus OLS) are listed as such, not as a z-stack "set to
  62 planes" or a file that "holds no image", and a .poir archive is named as one instead of "reference
  (not an image)".
- Build says at once when the drive may not have room for the coded images it makes; a full drive used to show
  only when the build ran out, possibly after half an hour (the blind set, key and scores stay as they were).
- The Mac check on GitHub now opens the home and scoring pages in real Safari as well as in WebKit (Safari was
  left open before the test, so no automation session could start). Safari there cannot draw on screen (the
  hosted Macs have no graphics card for it), so it checks that the pages load and decode images exactly; the
  image on screen stays checked in WebKit.
- **Who is affected:** projects with Olympus line scans or LEXT files in their folders, after the next Scan
  data (images scanned before read as then). Nothing else changes.

## 1.26.27

**Outlines saved in another window are never replaced without asking; exclusion rules added after coding apply
the same way in every project; the second-scorer table names answers as the form does; a STELLARIS detector's
operating mode is recorded.**
- Two scoring windows on one image: when the other window saved other outlines after this one opened the
  image, Save outlines now asks "Replace the other window's outlines?" (Cancel has the focus) and saves nothing
  unless you choose Replace. Outlines keep no history, so the later save used to replace them with only a
  warning. Scores are still saved with a warning, as every saved score stays in score_history.csv.
- Exclusion rules added after the images were coded: Build keeps such images in the blind set with their
  codes and says so in its log and on the Build card; a rebuild that keeps the codes, and Add new images,
  no longer stop. Unblinding leaves them out of every table (with their hidden repeats, and from the
  agreement with a second scorer) and lists them, however the rule was added. Before, a rule written into
  config.json by hand was counted with a warning, a rule added in the app was applied, and either stopped
  the next rebuild. Browse images notes them. Before scoring begins, a rebuild with new codes still leaves
  them out of the blind set.
- scorer_disagreements.csv names each answer as the scoring form does ("AWC call" instead of "neuron 1
  call") and also compares the neuron, left/right and per-animal questions, which it left out.
- Leica STELLARIS: each image's detector Operating Mode is recorded in scan_settings as LAS X shows it
  ("Analog mode", "Digital mode" or "Counting mode"), with the Scan data flag when an image differs from
  most images with the same settings. The file's own word for it misleads (a HyD S saved as photon counting
  is Analog in LAS X); the mode was read off LAS X Office for four public STELLARIS files. An SP8 records
  no mode that LAS X shows, so none is read there.
- Keyboard: in Browse images the search box keeps the keyboard while you type (it took one letter, then
  lost it), and opening an image from the list keeps the keyboard on it. Removing an outline moves the
  keyboard to the next outline's Remove button (after the last one, to Draw as), not to the top of the page.
  Save outlines and Settings' Check now give the keyboard back when they finish, unless you moved on.
- Scoring criteria: "Adding..." stays on the answer whose reference image is being added when a row above
  it is removed meanwhile.
- **Who is affected:** projects with a second scorer (the disagreements table's answer names, after the next
  Unblind); projects with an exclusion rule that matches coded images (left out at the next Unblind, if a
  hand-written rule counted them before); STELLARIS projects (the scan_settings column after the next Scan
  data; images scanned before read as then). Nothing else changes.

## 1.26.26

**The image fits its area again when the area changes; the keys line under the image keeps its height; the update
dialog keeps its place when its box is ticked.**
- The image re-fitted only when the window was resized. When something above or below it changed size (the
  warning about a window that changes image data, or the keys line), the image kept its old size and could
  run past its area. It now re-fits whenever its area changes size.
- In a narrow window the keys line under the image takes two or three lines, and the one-line note "Brightest
  here: plane ..." that replaces it while the cursor is over the image made the image move. The note now
  shows over the keys, so the line keeps its height.
- The canvas is no longer cleared and made again for every redraw, and drawing a circle redraws at most once
  per screen frame. The picture is the same pixel for pixel (checked in Chromium and WebKit).
- Home screen: more space between "I have finished scoring" and the Unblind button, so the text reads as part
  of its tick box.
- Update dialog: ticking "I understand the Methods would cite two versions" no longer takes the notes back to
  the top or moves the keyboard to "Not now"; it only turns "Update anyway" on or off. Skipping a version
  clears the tick, so a later version's dialog opens with it unticked.
- Project settings and the scoring criteria: changing a tick box, an option or a list no longer scrolls the page
  up (by up to a thousand pixels in a long form) or drops the keyboard focus; the control stays where it was
  on the screen and keeps the focus; a text box keeps its caret. After a Remove button the keyboard goes to the
  list's Add button, never to another Remove button. Found by trying every control in both forms.
- Scoring criteria: a click or Tab right after typing in a box such as a call's name works. Leaving the box
  drew the criteria again at once, so the button being clicked did nothing and Tab left the keyboard nowhere.
- While a step runs, the home page updates its progress, time and log in place instead of rebuilding the page
  and the project list every 0.7 seconds. A log scrolled up to read an earlier line stays there (it jumped
  back to its end); scrolled to its end, it follows new lines. Screen readers hear when a step starts and ends.
- Scoring page: "1. Score" and "2. Outline cells" are buttons that say which one is shown (screen readers
  heard tabs without the rest of a tab list); the arrow keys still move through the planes from them.
- Home screen: the welcome tiles are buttons, so Space opens them as well as Enter. They look as before.
- The Brightfield box says what the overlay is for (landmarks such as the pharynx), and the guide says where
  the nerve ring lies in it.
- **Who is affected:** nobody's results; the display only.

## 1.26.25

**A Leica zoom is read to two decimals, as LAS X shows it, so one zoom is one flat-field session; a white
light laser's output is recorded.**
- A Leica file records the zoom with many decimals, and images taken at one zoom differ in the last of them: a
  TCS SP5 recorded "3" as 2.99875025381001, 2.99879313401932 and 2.99878455787935 in one session (a public
  dataset, Zenodo 7688944), and a TCS SP8 records 1.21130609 and 1.21130795, both 1.21 in LAS X. The zoom is
  part of the flat-field session, so such images were each put in a session of their own and corrected with
  the nearest or the average session instead of their own. The zoom is now read to two decimals, as LAS X
  shows an SP8 or STELLARIS zoom (it shows one decimal for a file saved by LAS AF); zooms that differ in LAS X
  (1.17 and 1.20) stay apart.
- A white light laser's output, which LAS X shows as "WLL On, 70.00 %", is recorded in scan_settings
  ("WLL 70%"), with the Scan data flag when an image differs from most images with the same settings. It
  scales every line the laser gives. The file does not say which laser gave a line, so it is recorded whenever
  the laser is on. Detector modes stay unread: the file records a number whose meaning differs by system.
- Scoring with the keyboard: after Ctrl+Enter opens the next image, the keyboard is at its first question
  again (one Tab reaches the answers; the arrow keys still move through planes), and after Save opens the
  Outline tab the keyboard is there. Typing boxes have an edge that can be seen, the step list and the flag
  questions are read out properly by screen readers, and Project settings puts the score preview under the
  editor in windows narrower than 1250 px, where the editor had become too narrow to use. Found in an
  accessibility check of the scoring page and the home screen.
- **Who is affected:** from its next Scan data, a Leica project's zoom column and, with flat-field correction,
  its sessions may change; the Build card says so first ("choose the slide images again"). Images already
  scored keep their session. Leica projects with a white light laser get "WLL ..%" in scan_settings. A project
  scanned before reads its slide and control images as then until it scans again.

## 1.26.24

**Nikon and Olympus files checked against NIS-Elements Viewer and OlyVIA: an old Nikon file's reporter is
found; binning, pinholes and scan speed are recorded; a time keeps its offset; the Methods draft lists each
settings group's imaging parameters.**
- Check the reading was compared with NIS-Elements Viewer on five Nikon files and with OlyVIA 5.1 on two
  Olympus files. In files saved by older NIS-Elements the channel's excitation and emission (Exception_2.nd2:
  PSM_GFP, 488 and 520 nm, as NIS-Elements shows them) were lost by the nd2 library, so the reporter was
  never found. wormscore now reads them from the same record. Only a peak is read: a filter cube's band is a
  range, not a laser line, and is never used as one. Of the 25 sample ND2 files wormscore reads, this finds
  the reporter in two; every other image reads as in 1.26.23 (checked on the sample files).
- Camera binning (4x4 sums 16 pixels into one) and the pinhole and scan speed of a Nikon point-scanning
  confocal are
  read into the scan_settings column, as is an Olympus .oir channel's pinhole, with the Scan data flag that
  Leica images have had since 1.26.23. They are not added to the settings, so no settings group moves.
- The model of a Nikon A1, AX, C1 or C2 confocal is shown as "Nikon A1plus" in Check the reading, Browse images
  and the Methods draft; the microscope's name in the project stays "Nikon Nikon A1plus", so no group or
  session moves.
- A time a file writes with its own offset is shown with it: "2024-12-02 09:37:02 (UTC+08:00)" for an
  FV4000 in Asia. In the sample files only Olympus .oir files write such a time (82 of 226 images). The
  clock and the day are the file's, as before. OlyVIA shows such a time in this computer's zone, and Check
  the reading now says so.
- Check the reading says "not calibrated in the file" where NIS-Elements says Uncalibrated, and names the
  camera values as NIS-Elements does: Visual Gain is not the camera's Calibrated Gain, and an exposure of
  "Triggered" is a mode, not a time. The names are kept in a new inventory column, camera_fields.
- The Methods draft has a table of each settings group's imaging parameters (microscope, objective, zoom,
  laser or light and power, detector and gain, exposure, averaging, scan settings, pixel size, z-step), as
  journals' reporting checklists ask, with the labels Check the reading uses.
- LAS X Office shows FrameAverage 16383 for every image of a Leica FLIM file, as wormscore reads it; it is
  shown as recorded.
- After choosing another project, Start scoring now shows that project in the open scoring window. Before,
  the window kept the last project's page and asked to be closed (nothing could be saved to the wrong
  project). Found while scoring in the app's own window.
- **Who is affected:** from its next Scan data, a project with old Nikon files whose channel was not
  resolved may find its reporter (Build then codes those images; images already coded keep their codes);
  Nikon and Olympus projects get scan_settings values and, where images differ, the flag; images whose file
  records a time with its own offset show it in inventory.csv and, after the next build, in key.csv's
  acquired column (the day is unchanged). A Nikon A1, AX, C1 or C2 project's Methods draft names the model in its
  table of images. The Methods draft's new table appears only in a project scanned by 1.26.24 or later. A project scanned
  before reads its slide and control images as then until it scans again. Images already scored never
  change, and every results table keeps its columns.

## 1.26.23

**Leica files checked against LAS X: a TCS SP5's objective and zoom are read; scan speed, pinhole and
accumulation are recorded and flagged; the Build card warns before a rebuild would stop.**
- Check the reading was compared field by field with LAS X Office 1.4.11 on 21 Leica images (two SP8 files,
  a TCS SP5 file and a STELLARIS 5 file). Every value matched except one: for a file saved by LAS AF (TCS
  SP5) wormscore did not read the objective or the zoom, which LAS X and Bio-Formats both show. It now
  reads them from the same records. This changes 10 of 768 Leica images in the sample files, all SP5;
  apart from the new column below, every other image reads exactly as in 1.26.22 (checked on 424 sample
  files).
- Scan speed, pinhole, frame averaging and line and frame accumulation are read for Leica files and
  written to a new inventory column, scan_settings. They change how bright an image is, and real files mix
  them (400 and 600 Hz in one SP8 file), but they were not recorded. An image whose values differ from most
  images with the same settings is now flagged at Scan data. They are not added to the settings, so no
  settings group or flat-field session moves.
- The Build card now says when a coded image no longer passes the inclusion rules (an identity channel no
  longer found, say). A rebuild that keeps the codes, and Add new images, stop in that case; before, the
  card said nothing until the build stopped. It also says when a coded image's objective is now read, and,
  with flat-field correction, when a TCS SP5 image's session changes (choose the slide images again).
- The minimum objective magnification decides which images are coded. A coded image is no longer left out
  for it by a rebuild that keeps the codes or by Add new images: those used to stop, and a TCS SP5 project
  scored at 20x would have been stopped by its first build after a new scan (found in review). The Build
  log says when such an image is kept; a rebuild with new codes applies the minimum to every image.
- Check the reading says where LAS X shows the zoom and the scan settings; that in a sequential scan, and on
  a STELLARIS, the laser and gain are under the reporter's own Setting "Seq. n" (the top tables show one
  sequence only); and, for a file saved by LAS AF, the sections LAS X uses for it.
- **Who is affected:** a project with TCS SP5 (LAS AF) images gets their objective and zoom from its next
  Scan data: the Methods draft names the objective, key.csv's objective column holds it after the next
  build (the columns are as before), new images below a minimum magnification are left out and, with
  flat-field correction, the SP5 images' sessions change; the Build card says so first. Coded images stay
  in. Every Leica project gets the scan_settings column and, where images differ, the new flag. A project
  whose minimum magnification was raised after coding now builds with the codes kept instead of stopping
  (the Build log says so); after a new Scan data its Methods draft says how many coded images are below the
  minimum. Images
  already scored never change, and every results table keeps its columns (merged.csv's objective column
  names the SP5 objective once the key does).

## 1.26.22

**The Build card says when a new scan reads other channels for coded images; a second import of a scorer's
package says what it replaces; the practice sentence names its kappa correctly.**
- Build now records which channel of its file each coded image was built from (key/channels.csv: the
  channel names and roles, and the reporter, identity and brightfield channel). After a new Scan data, the
  Build card says when coded images would be built from other channels, and how many of them are already
  scored (they would look different) or in a second scorer's package (which could then no longer be
  imported). The rebuild's Build log names the codes. A channel read in addition, which the coded image
  does not use, is not counted. Before, nothing compared a coded image's channels with a new scan, so a newer reading could
  change a scored image on a rebuild without a word. Found in the audit; no reading in this version
  changes channels. A project built before this version has a record from its next full build; until then
  only whether each image has its identity channel is compared (in a project with an identity channel). key.csv and every results table are as
  before.
- Importing the same second-scorer package again replaces the answers imported before, as it did, and now
  says so, with how many answers (including notes and confidence) differ, on screen and in log.md. Before, it was silent. The package's files are
  also checked before the earlier answers are removed. Found in an end-to-end test of the released 1.26.21
  app on two computers' worth of app folders.
- The Methods draft's practice sentence called a weighted kappa "Cohen's kappa" and described the answer
  key as "an experienced scorer's saved answers", which wormscore cannot know. It now says "weighted kappa"
  when it is one (as the second-scorer sentence does) and "an answer key made from that project's saved
  answers". The Guide and the app's help text say kappa is weighted for ordered answers where it is.
- **Who is affected:** a project with a recorded practice result gets the corrected practice sentence at
  its next Unblind; nothing else in its results changes. Everything else applies from the next build or
  import.

## 1.26.21

**Every scan change on the Build card, each with its own next step; lifetime images, near laser lines and the
Leica TCS SP5 settled.**
- The Build card lists every change the last scan found for coded images, not the first and "(and N more)".
  Each line says its own next step. Only a change that a rebuild applies says Rebuild. A change to the
  flat-field day or zoom says to choose the slide images again, which rebuilds the blind set itself. A
  scan on a computer in another time zone says to scan on the first computer, and not to rebuild before
  that. Once scoring has begun, flat-field lines are left out: coded images keep their correction.
- The reporter also matches an excitation within 10 nm of its laser lines, together with the emission,
  when no channel matches exactly and only one channel fits (the identity channel only exactly, so no
  coded image gains one). The image is flagged so the scan shows it.
  Found with idr0011's widefield LEDs (mRFP at 590 nm, mCherry's line 587 nm). Why 10 nm is in
  METHODS.md (FPbase spectra).
- Leica FLIM: the results LAS X computes from a lifetime scan (29 kinds in one public file: Fast Flim,
  Phasor images, FlimDecayTime and others) were flagged "0 detectors for 1 channels". They are now flagged as lifetime results; they
  were never scored. A scan's own series no longer lists the channels of the results nested in it. A
  channel type wormscore does not know is flagged.
- Leica TCS SP5 files (written by LAS AF) name their model in Check the reading, Browse images and the
  Methods draft's table of images. The microscope's name for flat-field sessions, settings groups and
  results stays "Leica", so nothing moves.
- Zeiss files with only a CreationDate keep no acquisition date, now with the reason in METHODS.md. In
  64 of 70 files checked, CreationDate is within 0.5 s of the acquisition time. The other 6 have only a
  CreationDate: 4 are processing results, whose CreationDate can be when they were made, and nothing in
  the other 2 can confirm theirs.
- The Methods draft took the day the codes were assigned from the modified time of key/seed.txt, so a
  copy of a project that did not keep file times gave the day of the copy. Build now also writes the day
  in key/coded_on.txt. Found by recomputing a real project's results on a copy.
- Slide and control images are read as the project's images were scanned, now also for a project scanned
  by 1.26.20. Found by review.
- Check the reading says where ZEN shows the scan zoom (Info view, track table, Scan Zoom). Checked in
  ZEN lite 3.15 on an LSM 800 file: zoom, date, scaling, planes, bit depth, objective, detector voltage
  and laser all matched; ZEN's Scan Zoom 1.0 is the value wormscore reads since 1.26.20.
- METHODS.md says how the reading was checked (tests, the vendors' software, 33 public datasets, parity
  runs). Docs and app text: guesses and unsourced claims replaced by facts with their source, measured
  numbers, or a plain statement of what is not known.
- **Who is affected:** projects scanned before this version read their files as before until Scan data
  runs again. After it: images whose reporter was found only near a preset's line get a reporter and a
  flag; Leica FLIM result series and SP5 files get the new flag or model; nothing else changes. A
  rebuild keeps images already scored as they were. The results of a real project of 210 scored images
  (Leica SP8, Zeiss LSM 800, widefield) were recomputed with this version, also after a new Scan data and
  Build: every count, penetrance and p-value is the same; its SP8 images gain the acquisition date that
  versions before 1.26.18 did not read. The Methods draft words two sentences differently (kappa,
  gut autofluorescence) at its next unblinding; no number in it changes.

## 1.26.20

**UTC times in the lab's time zone; Check the reading, held against NIS-Elements Viewer and OlyVIA.**
- Zeiss, the FV3000 software 2.x and some OME-TIFF files record the acquisition time in UTC. wormscore
  showed it unchanged, so an FV3000 image that OlyVIA shows as 11:45 AM on a computer in US Eastern
  time was shown as 16:45 (ZEN shows a Zeiss file's Acquisition Start the same way), and an evening session in the Americas (or a morning one in Asia) was put on
  the next or the previous day. Scan data now gives such a time in the computer's time zone, as it
  does for Leica (for example 2019-12-16 11:45:40 -05:00). Times written with their own offset (older
  FluoView) or with no zone are unchanged.
- Check the reading names the fields of NIS-Elements Viewer and of OlyVIA (Evident's free viewer), as
  checked on real Nikon and Olympus files: every value matched. For example, a Nikon channel's gain
  and exposure are under Image Fields, Capturing, and its laser power under Description. For older
  FluoView files, where every value is in the image's properties, one line says so instead of six.
- Nikon N-SIM files: the reporter's laser line and power are read (for example 488nm@30), as the N-SIM
  records them only in the channel's camera settings. Before, two SIM sessions at different laser
  power shared a settings group. Found by comparing wormscore with what a dataset's authors wrote.
- Zeiss laser scanning microscopes: the scan zoom is read (as ZEN shows it); before, every image read as
  zoom 1, the value of a detector's setting. Only the flat-field correction uses zoom: images at
  different scan zooms could be matched with slide images taken at another zoom.
- Nikon: a channel whose name starts with a space (" mCherry") had the exposures of all channels as its
  settings; it now has its own. A light source left on behind a closed shutter is no longer counted as
  in use, so it cannot split a session into two settings groups.
- A new project that chose its slide images before its first Scan data read them as an older version
  would have (Leica slide images without a date since 1.26.18; day-first dates; and now UTC times and
  Zeiss zoom), so its images could miss their own session. With nothing scanned yet, slide images are
  now read as the images will be. Found by review.
- Leica TCS SP5 and older SP8 files: a sequential step that lists its detector or laser line several
  times (an SP5 lists them three times) is read once. Before, such files had more detectors than
  channels, so no channel was resolved and their images could not be used; a laser line could also
  appear twice in the settings text.
- Leica STELLARIS with TauContrast or other lifetime imaging: the lifetime channels LAS X computes (mean
  arrival times) are set aside, with a note, and the measured channels are given their detectors when each
  names the same detector as the scan settings. Before, such files had more channels than detectors and
  could not be used.
- The presets know more names for their fluorophores, as files and worm labs write them: YFP also as
  TagYFP, TaYFP and mCitrine; mScarlet also as wrmScarlet; GFP (and the default reporter) also as sfGFP
  and mEGFP. A channel named so was read as another fluorophore and not used as the reporter.
- Olympus FluoView FV1000 (.oib, .oif): the zoom and the PMT gain (when not 1x) are read, as FV10-ASW
  shows them. Nikon confocal: line averaging that is off ("line none 0") is left out of the settings.
- Whatever these readings change, an existing project corrects as before until Scan data runs again: its
  slide images, even if chosen again, are read as 1.26.19 read them. After the new Scan data, an image
  already scored keeps the slide images it was scored with (the session each build records for its code),
  through any number of builds. Found by review.
- These, and the N-SIM laser below, were found by reading 33 public datasets and comparing what
  wormscore reads with what their authors wrote about the acquisition.
- **Who is affected:** projects whose reporter is named as above, and STELLARIS projects with lifetime
  channels: after the next Scan data their images can have a reporter where they had none.
- **Who is affected:** Leica SP5 or older SP8 projects with sequential scans: after the next Scan data,
  images whose channels were not resolved can be used, and some settings texts lose a repeated laser
  line (the Build card shows any moves between settings groups). FV1000 projects: after the next Scan
  data the settings name a PMT gain other than 1x, and the zoom is handled for the flat-field
  correction as for Zeiss below.
- **Who is affected:** Zeiss confocal projects with the flat-field correction: nothing changes until Scan
  data runs again; then, for images at a scan zoom other than 1, the Build card asks to choose the slide
  images again; images already scored keep their correction. Nikon projects with such channel names or
  light sources: after the next Scan data their settings text is shorter or corrected, and the Build
  card shows any images that move to another settings group. inventory.csv gets a column,
  `scanned_with`, the version that ran Scan data.
- **Who is affected:** Nikon N-SIM projects: after the next Scan data the settings text names the
  laser, and if their images were taken at different powers the Build card shows them moving to new
  settings groups. Projects with Zeiss, FV3000 or OME-TIFF images whose time is in UTC and that use
  the flat-field correction. Nothing changes until Scan data runs again. If a new scan moves coded images
  to another day, the Build card says so; choose the slide images again so theirs are read the same way.
  Images already scored keep the correction they were scored with, and their `imaging_date` keeps the
  recorded day. For the other images, `imaging_date` follows the next Scan data and Build.

## 1.26.19

**Check the reading, held against ZEN lite.**
- Check the reading names the fields of ZEN's Info view as ZEN 3.15 (ZEN lite) shows them, checked
  on a real Zeiss LSM 880 file: every value matched. ZEN names the objective by its model (for example
  C-Apochromat 40x/1.2 W Korr FCS M27, where wormscore writes 40x/1.2 Water), and its Lasers row lists
  the first scan track's lasers only; the reporter's laser and power are in the file with its channel.
- **Who is affected:** nobody's results change; only the text of Check the reading.

## 1.26.18

**Check the reading of a file against the microscope software; Micro-Manager z-stacks read whole; faster builds.**
- **Check the reading...** under Scan data (`wormscore check-reading <file>`) shows what wormscore reads
  from one microscope file (objective, pixel size, z-step, planes, bit depth, each channel's role, the
  reporter's detector, laser and averaging settings) and where LAS X, ZEN, NIS-Elements or the FluoView
  software shows each value. It reads the file's metadata only and changes nothing. A Leica TCS SP8
  gain is shown with the unit LAS X uses: percent for a HyD, volts for a PMT. For Leica files the
  places are the sections of LAS X's Properties window, as checked against LAS X Office on a real TCS
  SP8 file.
- Leica files have a date. Scan data records each image's start time, which LAS X shows as Start Time,
  in the computer's time zone (for example 2026-10-15 16:20:58 -04:00). Before, Leica images had none,
  so `imaging_date` was empty and flat-field correction could not tell their days apart. A scan on a
  computer in another time zone can move a Leica image to the day before or after; the Build card
  then says so.
- Clearer wording for the notices about two scoring windows, for example "Another window changed
  this image's score. Open the image again to see it, or save yours."
- The update box showed each line of the release notes as a paragraph of its own, breaking sentences
  in the middle. Lines of one paragraph or list item are now joined.
- The user guide has pictures of the main screens: the home page, the criteria editor, the scoring
  page, the Results card and Browse images, in dark or light to match the reader's GitHub.
- Light mode is less faded: cards, buttons and step circles have clearer edges (about as clear as in
  dark mode), and typing boxes have edges at 3:1 contrast in both themes, as WCAG asks.
- OME-TIFF from Micro-Manager whose planes are described only in the `.companion.ome` file next to it
  was read as its first plane, with the flag "illuminations (2)". The pages are now read as the planes,
  channels or time points that file gives them. Pages it does not place are flagged plainly.
- OME-TIFF written by a development build of Bio-Formats (schema name 2016-DEV0) is read. It was listed
  as not used.
- When two scoring windows save a score or outlines for the same image one after the other, the later
  save is kept, as before, and both windows now say so.
- Scan data reads dates written day first with AM or PM or with no time (for example 17/7/2009 4:01:38
  PM), so such
  images get their flat-field imaging day. Before, they used the average of the microscope's sessions.
- Build blind set is about 2.4 times faster on large stacks, and with an identity channel uses 2.5 GB
  instead of 6.1 GB at most (4 images of 2048 x 2048 x 50). Opening an image in Browse before the build
  is about 3 times faster. Every file a build writes is the same, byte for byte.
- Scan data flags an image whose reporter or identity channel the file names for a fluorophore of another colour,
  for example a channel named mCherry that was taken as GFP because it was excited at 488 nm (16 public
  Olympus files did this). The channel keeps its role; the flag asks you to check it.
- A Build-card line about a new scan could stay as it was when the key or the scan was written twice
  within a second or two (drives formatted FAT32 or exFAT keep file times to 2 seconds).
- The real-worm demo shows one reporter, flp-17::GFP, which marks the BAG pair, in two L1 and two L2
  heads, and the form asks about BAG 1 and BAG 2. It compared flp-17 with nlp-45, a reporter of other
  neurons, and asked for the two brightest GFP cells. It downloads about 230 MB (was 150 MB).
- The user guide is organised by step and feature; the app's Guide button opens it. What changed in
  each version is now in this file; ROADMAP.md lists what is planned.
- **Who is affected:**
  - Projects with Micro-Manager OME-TIFF z-stacks: after the next Scan data such images have all their
    planes. If any of them already has a code, the Build card says "the number of planes of N coded
    images changes from 1 to 2", and a rebuild keeping the codes records it in `log.md`. Images of a
    stack shallower than the minimum z extent stay left out.
  - Projects with 2016-DEV0 OME-TIFF files in an image folder: after the next Scan data they are listed
    as images, and join a blind set only through Add new images or a build with new codes.
  - Flat-field projects whose microscope writes such dates: nothing changes until Scan data runs again.
    After it, the Build card names the coded images whose day is now read. Before scoring, a rebuild
    uses the new day (choose the slide images again so theirs are read the same way); once scoring has
    begun, coded images keep the correction they were scored with.
  - Leica projects: nothing changes until Scan data runs again. After it, `inventory.csv` has each
    image's date, and after the next build `key.csv` and the `imaging_date` column have it too (a
    label; nothing is tested by it). With flat-field correction, slide images keep their undated
    session, so the correction stays the same, and the Build card says "the flat-field imaging day of
    N coded Leica images is now read from the file; choose the slide images again so theirs are read
    the same way". Before scoring, choosing them again gives each day its own slide images; once
    scoring has begun, coded images keep the correction they were scored with.
  - Projects whose files name a fluorophore of another colour for the reporter or identity channel: the
    next Scan data adds the flag; roles, codes and results do not change.
  - Everyone else: nothing changes in scores, measurements or reports. `inventory.csv` gains an
    `acquired_day` column at the next Scan data.

## 1.26.17

**Olympus `.oir`: a laser's power that the file records twice is settled from the file.**
- In 10 of 23 real files the first plane's record of a laser's share differs from the image's (1% against
  0.1%). 1.26.14 wrote both and flagged the image, which also put it in another settings group than
  images taken at the same settings.
- The file records the share a second time in both places, as the value set in the software. That
  record agreed between the image and the plane in all 23 files and fits the image's share, and in four
  series of one session the pixels follow the image's share (equally bright, where the plane's value
  would mean ten times brighter). The image's share is now used alone when that second record agrees.
- A file without the second record, or where it does not agree, still gets both values and the flag.
- **Who is affected:** projects with `.oir` files scanned with 1.26.14 to 1.26.16. After the next Scan data
  the settings text of such images loses "(first plane: ...)"; the Build card says if coded images
  change settings group.

## 1.26.16

**Fixes from an independent review of 1.26.13 to 1.26.15.**
- **Add new images** never gives a new image a code that already has a saved score or outlines. An Add new images that failed in an earlier version could leave a coded image without a key row;
  1.26.15 replaced it with another image under the same code, with its score still saved.
- **Rebuild with new codes:** if the new coded images could not be put in place (a file held by another
  program), the key, seed and drafts that had been set aside stayed aside. They are put back, and the
  message says to close other programs, not to check the free space.
- **Flat-field correction after scoring:** `key.csv` records how an image was corrected in words that
  can fit two sessions, so slide images added later could take a scored image under the same words.
  Each build now records the session of each code (`key/flat_field_sessions.json`), and a rebuild holds
  each coded image to it. For a key built before, slide images added after the image got its code are
  not used for it; if the words still fit two sessions, the build warns.
- **Settings worded anew (1.26.13):**
  - A PMT and a HyD at the same gain number, once both written "HyD gain", are two settings: the new
    scan is shown as a change and Add new images warns, where the two could share a group unnoticed.
  - Add slide images for a session that is only worded anew stored it as a new setting with its own
    brightness factor; it is now that session. A rebuild after scoring no longer warns of a flat-field
    change that was wording alone.
- **OME-TIFF in the 2008 schema:** the exposure is read (two exposures shared a settings group), and an
  image with two pixel sets is left unresolved, not read from the first.
- Text from a file that would be a spreadsheet formula gets its leading `'` in every reading of the file,
  so slide images and control images name a microscope as its images do.
- **Mac, app on another disk:** of two kept copies, Go back uses the one kept last (1.26.15 could delete
  the real previous version); a folder that cannot be written gives a plain message.
- The real-worm demo also tries again when a download ends early. The Methods draft names an objective
  once when the key holds it in two wordings.
- **Who is affected:** none of 1.26.13 to 1.26.15 was published as a release. A project with flat-field
  correction gets `key/flat_field_sessions.json` at its next build; nothing else changes for it.

## 1.26.15

**Rebuilds after scoring, builds that fail, outlines saved from two windows, and the Mac updater on another disk.**
- **Flat-field correction:** slide images added after scoring began, followed by "Rebuild, keeping the
  current codes", corrected every image again with all sessions. Scored images changed (planes, display
  ranges, `key.csv`) with no warning. Such a rebuild now corrects each coded image as `key.csv` records
  it; slide images added since are used only for images added after them, and `log.md` says how many
  images were kept. A correction that cannot be kept (the setting removed by hand, a new scan) is built
  as set now, with a recorded warning.
- **Build:** the coded images are made in `blind_building/` and replace `blind/` in one step when all are
  made. A rebuild that failed midway (a file that cannot be read, a full disk) used to leave only part of
  the coded images until the next rebuild, and a failed Add new images stopped every later one. Both now
  leave the blind set, key, scores and drafts as they were, and the Build log says so. A rebuild needs
  free space for a second copy of the blind set while it runs. A failed build is started again, not resumed.
- **Save outlines:** with two scoring windows on one image, the save clicked first could be written last.
  The later click now wins, and the other window says its outlines were not saved.
- **Mac update with the app on another disk than the home folder:** the swap copied the app between disks
  and could stop halfway, leaving part of an app while reporting "The previous version was kept". The kept
  copy and the download now stay in hidden folders next to the app, so every move is one rename. Windows
  was not affected.
- The real-worm demo tries a download that stalls three times, then says to check the connection. One
  timeout ended it with a Python error.
- Text from a microscope file (a channel or microscope name) that a spreadsheet would run as a formula is
  written to `inventory.csv` and the key with a leading `'`, as answers in `scores.csv` are.
- **Who is affected:**
  - Projects where flat-field slide images were added after scoring began and the blind set was then
    rebuilt with 1.21.1 to 1.26.12: images scored before that rebuild were scored on the earlier
    correction (`key.csv`, column `flat_field`, shows the later one). None of those versions was
    published as a release.
  - Mac users whose app is not on the home folder's disk.
  - Everyone else: nothing changes in scores, measurements or reports.

## 1.26.14

**Olympus `.oir` files are read (FV3000, FV4000, FVMPE-RS).**
- Read from the file's own metadata with [oirfile](https://github.com/cgohlke/oirfile) (BSD-3-Clause):
  the reporter, identity and brightfield channels (brightfield is the channel on the transmitted
  detector, TD), the reporter's detector voltage, gain, offset, laser share and averaging, bit depth,
  pixel size, z-step, objective and date. Checked against Bio-Formats 8.5.0 on 23 public files; the
  pixels of 11 of them are identical.
- Flagged instead of guessed: lambda scans, a tile of a tile scan (from `matl.omp2info`), a scan
  stopped inside its last plane (that plane is left out), images made by the Olympus software
  ("Modified"), brightness correction along z, and files that record two values for a laser's share
  (both are written; check in the Olympus software).
- Not read: `.poir` archives, line scans, and the stage position (the files do not record it).
- Still wanted: an FV4000 file with a transmitted-light channel, and a file whose laser power is known
  from the Olympus software. Tell us if `outputs/inventory.csv` differs from what the microscope shows.
- Text from a file that is not a date is never written to `per_neuron.csv` as a spreadsheet formula.
- **Who is affected:** labs with an FV3000 or FV4000, who had to export to OME-TIFF; and projects whose
  image folders already hold `.oir` files. After their next Scan data those files are listed as raw
  images (before: "reference (not an image)"). Codes, scores and results do not change; the new images
  join a blind set only through Add new images or a rebuild. No other reader changed.

## 1.26.13

**Imaging dates from Nikon files, OME-TIFF in the 2008 schema, and how settings are worded.**
- `per_neuron.csv`: the `imaging_date` column held the first 10 characters of the date, which for Nikon
  files is written as the acquiring computer shows it ("11/3/2009 1"). It is now YYYY-MM-DD when the date
  has one reading (17/7/2009), and the date as written, marked "day or month first: not known", when it
  has two (11/3/2009). Dates already written as 2026-01-02 give the same text as before.
- OME-TIFF files in the 2008 schema were read with no channels. Their channels are now read where the
  file says which is which, and are flagged and left unresolved where it does not.
- Leica: the settings text said "HyD gain" for every detector. A PMT is now named "PMT gain".
- OME-TIFF written by Bio-Formats: the objective read "40.0x/1.2000000000000002 Water" and now reads
  "40x/1.2 Water" (it is named in the Methods draft).
- Nikon colour-camera files (histology, brightfield pictures) are still not used; `manifest.csv` now says why.
- **Who is affected:**
  - Projects with Nikon `.nd2` images: the `imaging_date` column of `per_neuron.csv` changes the next
    time they unblind. It is a label; no count, test or other number changes.
  - Leica projects with the reporter on a PMT, and OME-TIFF projects from Bio-Formats: after the next Scan
    data the settings or objective text is worded anew. Wording alone moves no image to another settings
    group, also for images added later; nothing is warned, and flat-field slide images measured before
    still match. "Rebuild, keeping the current codes" writes the new wording into the key.

## 1.26.12

**OME-TIFF files converted with Bio-Formats, flat-field slide images after a new scan, and the Windows zip.**
- OME-TIFF: Bio-Formats writes the detector gain on the instrument's detector and has the channel point
  to it. Only the channel was read (1.26.7), so two real Zeiss files converted to OME-TIFF (gain 550 and
  800) still shared a settings group. The value is now followed to the detector or light source named.
- Flat-field correction: slide images measured before 1.26.7 carry the settings text of that time, so
  after a new scan an image no longer matched its own slide images. Slide images of the same objective
  and zoom now stand in first; before, the nearest day alone could pick another objective's taken that
  day. Build still warns "other settings" for such images. Measure the slide images again (before
  scoring) to have them match exactly.
- Zeiss camera files that give a channel only its dye list the dye as the channel name in `inventory.csv`.
- The Windows zip is built by GitHub's `win-app` check on every change (the same build it updates and
  goes back with) and kept with the run, with the versions of everything inside it. It was built by hand.
- **Who is affected:** projects with OME-TIFF files written by Bio-Formats, after their next Scan data
  (the Build card says which coded images would change group).

## 1.26.11

**Nikon A1 and AX confocal files: laser power and detector voltage are read.** These microscopes
write them in a form of their own, so every such image had empty settings and one settings group,
whatever its laser power or detector voltage. The reporter channel's laser power, detector voltage (HV)
and line averaging are now read. Checked against a real A1 file (Zenodo 10814759).
**Who is affected:** projects with `.nd2` files from an A1 or AX confocal. As with 1.26.7, nothing
changes until Scan data runs again; the Build card then says which coded images would change group.

## 1.26.10

**Fixes from an independent review of 1.26.7 to 1.26.9, and faster Build and Browse on large images.**
- **Go back** with a file of the kept copy open in another program (a virus scanner) could leave the
  kept copy with one file; the next Go back then put that folder in the app's place and said it had
  worked. The kept copy is now checked and moved in one step, or nothing is changed.
- **Settings-group letters** after a new scan (1.26.7): the rebuild after the warned one could swap the
  letters A and B with no warning, and an image added later could get a letter already in use, so two
  settings shared a group. A rebuild that keeps the codes now keeps the letters from the key, and a new
  group always gets a letter no group has.
- A channel named "td-Tomato" or "TD Tomato" was read as brightfield in 1.26.8. Only a detector named
  TD or TPMT (alone, or with a number or track) is; a brightfield name the project lists itself is
  matched as before.
- The Methods draft found the build of the current blind set from a file's date, which copying a
  project can reset; the version that built it could be left out. It now reads `log.md` and the key folder.
- On Windows, an update that worked was reported as failed if the note of the kept version could not be written.
- **Build and Browse on large images:** the 3 x 3 median filter took about 40 s per 2048 x 2048 x 50
  stack and now takes about 3 s, with exactly the same values (a test compares them).
- METHODS: Bonferroni correction is per definition of a defect and per outcome, as the files' `n_tests`
  column shows; it said "for the tests in the file".
- **Who is affected:** a project that rebuilt after a 1.26.7 to 1.26.9 scan and then rebuilt again, or
  added images, may have settings-group letters that differ from its `log.md` line or are shared. Run
  "Rebuild, keeping the current codes" once more if images were added; `key/settings_groups.csv` lists
  one letter per setting when it is right. None of these versions was published as a release.

## 1.26.9

**Update and Go back, the scoring page, and the Methods draft** (independent audit).
- **Update and Go back never leave the app folder incomplete.** With a file in the app folder open in
  another program (a virus scanner, a second copy of the app), a failed swap on Windows moved some files
  and left the folder without `wormscore.exe`. Each move is now all or nothing: a swap that fails changes
  nothing, Go back still restores the copy that is kept, and a failed Go back can be tried again.
- **Update and Go back are checked with the real app on every change.** GitHub's Windows and Mac machines
  build the app twice, install the newer build over the older through the app's own updater, go back, and
  repeat with the app folder held so the swap fails. No release is involved: for this check only, the
  updater reads the "latest release" from a local file, and the checksum check stays in force.
- **The scoring page warns when the browser changes the images.** Safari Private windows, Brave, and
  Firefox with fingerprinting protection change the image data a page reads back, which shows as speckle.
  The page checks for this when it opens and shows a warning above the image. Score in a normal window.
- Number keys answer the questions after a click on an answer in Safari; they did nothing until Tab was pressed.
- **Save outlines** shows "Saving..." at once and no longer holds up saving a score. It is also much
  faster on large stacks (two cells on a 2048 x 2048 x 50 stack: about 46 s before, 6 s now); the numbers
  are exactly the same (a test compares them with the earlier method).
- **Browse images** on a laptop screen at 125% scaling: Next image was cut off at the edge of the window
  and the measurements were wider than their panel. The measurements now show one column for each region.
- The Methods draft names every wormscore version `log.md` records from building the blind set to
  unblinding, and says which one computed the results. It used to name only the version that ran Unblind.
  A project built and unblinded with one version gets the same text as before.
- An OME-TIFF that names the file holding its metadata is followed only to a file in the same folder.
- Mac: the README and the note in the zip give the "Open Anyway" steps as current macOS shows them, and a
  one-line Terminal command that does the same (`xattr -dr com.apple.quarantine /Applications/wormscore.app`).

## 1.26.8

**Leica sequential scans from current LAS X, and files that are flagged instead of guessed** (independent audit).
- Sequential scans from LAS X 3.5 (SP8) and 4.4 (Stellaris) never gave a reporter channel, so none of
  their images could be used. Each step records only what differs from the master setting; its
  detection band, averaging and gain are now taken from the master where the step has none. Checked
  against real Stellaris and SP8 files.
- Tile scans, lambda scans and other extra dimensions were read as their first entry with no word. They
  are now flagged at Scan data, and Build warns. The same for a Nikon file with no pixel calibration
  (read as 1 um per pixel).
- OME-TIFF: pixel sizes in nm or mm are converted (they were read as micrometres); files in the 2010 to
  2015 schemas and sets whose metadata is in another file are read; one file of a plane-per-file set is flagged.
- A channel named "BFP" or "TLR-4" is no longer read as brightfield; "TD" and "TPMT" are.
- Nikon `.nd2` files from before 2010, and one with a damaged header, say why they cannot be read.
- Scan data's progress covers the whole scan. It used to reach 100% after the file checksums and stay there.
- `tools/bioformats_referee.py` compares what wormscore reads from a folder of files with Bio-Formats
  (gain, laser, bit depth, pixel size, z-step, channels). It is how these readers were checked.
- **Who is affected:** nothing changes until Scan data runs again. After it, a project with a channel
  named like "BFP" loses that channel as brightfield, and one with OME-TIFF sizes in nm gets the true
  pixel size; the Build card names a pixel size that would change for coded images.

## 1.26.7

**Detector gain, laser power and bit depth are read for Zeiss, Nikon and OME-TIFF** (independent audit).
- Images taken at different gain or laser power shared a settings group, so their brightness could be
  compared. Zeiss files now give the reporter channel's gain and laser share (and exposure and lamp
  intensity for cameras), Nikon files its laser power, OME-TIFF files its detector and light-source
  settings. The four real demo files were taken at gain 550 and 800 and are now two settings groups.
- Zeiss camera files were read as 16-bit. Their true bit depth (12 or 14) is now read, so saturation is
  flagged and Standard display covers the real range. A 16-bit Zeiss or OME-TIFF file that does not
  record it is flagged "bit depth not recorded"; state the level under `saturation_value` in `config.json`.
- **Who is affected:** projects with Zeiss `.czi`, Nikon `.nd2` or OME-TIFF images. Leica and Olympus
  projects were already read this way. Nothing changes until the project runs Scan data again: a built
  project keeps its settings groups and saturation level, and "Rebuild, keeping the current codes" gives
  the same blind set. **What to do:** run Scan data again. If the Build card then says that coded images
  would change settings group or saturation level, rebuild, keeping the current codes; the change is
  recorded in `log.md`. Scores do not change. Brightness comparisons at unblinding then use the new groups.

## 1.26.6

**Build blind set is much faster on large images with few cells.** Suggested cells are found
in a square around each bright point, not with passes over the whole image; the regions and numbers
are exactly the same (a test compares them with the earlier method). A 2048 x 2048 image with one or
two cells took about 3 minutes for this step and now takes about 2 seconds. Found in the audit's check
with large stacks.

## 1.26.5

**Fixes from an independent audit: files that cannot be read, and the Mac app.**
- An OME-TIFF cut short (a copy that did not finish, or a set with a file missing) was coded with black
  planes, so a cell that was there looked missing. It is now flagged at Scan data and left out at Build.
- One image that could not be read, or a file with no pixel size, stopped the whole Build with an error
  that named no file; a file open in another program stopped Scan data. Each is now left out with the reason.
- An objective written as `63.0x` was read as 0x, so those images were left out as below the minimum.
- Mac app: the update check and the real-worm demo use a certificate list carried in the app. They could
  fail on a Mac without the Python the app was built with. The Mac check on GitHub now hides that
  Python's certificates and makes real requests, reads the real Zeiss files, records what Gatekeeper says
  about a downloaded copy, and opens the pages in Safari itself.
- The home page no longer needs Safari 16.4: one expression kept older Safari on the loading screen.
- A demo is refused in a folder that already holds a project; it used to replace that project's `config.json`.

## 1.26.4

**Fixes from an independent audit: unblinding says when a result is not what it seems.**
- Scores saved or changed after the first unblinding (when the scorer knows the genotypes) were counted
  with no mark. The summary and the Methods draft now warn, and `merged.csv` marks each one. Tests still run.
- Folders or genotype rules changed after Scan data: Scan data and Build show a warning until they have
  run again (it was a message shown for a few seconds), and unblinding warns if the key still has the
  old genotypes.
- A genotype in the analysis settings that no image has (a typing mistake in `config.json`) is named at
  Build and at unblinding, instead of only "no comparison possible".
- **Calls or answers that start with `+`, `-`, `=` or `@`** (for example calls named "+" and "-") were never
  counted as a defect at unblinding, because `scores.csv` stores them with a leading `'`. They are now read
  back as chosen. **This changes the results of an existing project that uses such names: unblind it again.**
  Projects without such names report exactly as before.
- A project with fewer images than the planned minimum unblinds without the override once every image is scored.
- Fix: a failed Save in Project settings raised a script error after showing the message.

## 1.26.3

**Fixes from an independent audit: a build never changes what was scored.**
- With the key folder moved away (some labs keep it elsewhere while scoring), Build blind set gave every
  image a new code, so saved scores then belonged to other images. It now stops and asks for the key
  when scores or a second-scorer package exist.
- A rebuild checks that every image file can be found before it deletes the coded images. With the
  image drive not connected, it used to leave a project that was being scored without them.
- "Rebuild, keeping the current codes" after Add new images keeps each microscope's display ranges,
  the settings-group letters and which images were added when. It used to work the ranges out again
  over all images, so images already scored could look different, and the Methods draft lost the batches.
- If `scores.json` is lost while `scores.csv` is still there, the scores are read from `scores.csv`;
  the next save used to write `scores.csv` again with that one score only.

## 1.26.2

**Fixes from an independent review of 1.24 to 1.26.**
- Markers lock while a second-scorer package exists (no Change anyway...), as the criteria and analysis do:
  the package keeps the images it was made with.
- The joint bleed-through fit checks collinearity with the uncentred variance inflation factor, which suits a fit
  through the origin; the centred one missed channels that share an offset.
- The Markers card warns when the reporter and an identity channel emit at similar wavelengths.
- The Methods draft gives the real reason a joint fit was not measured.
- A hand-written `"marker": "GFP"` shows as Custom instead of stopping Project settings; channel name prefixes
  under 3 letters no longer affect brightfield detection.

## 1.26.1

**Fix: the "Unlocked for this save" notes in Project settings** pushed a one-line text to the right
edge (their class clashed with the top bar's). Found in a check of the new screens at 125% scaling.

## 1.26.0

**Bleed-through of each NeuroPAL channel.** With several identity channels, identity-only controls
also fit the reporter channel to all of them together (multiple least squares), giving each channel's share,
such as CyOFP1's at 488 nm. Images where the channels are too alike to separate (variance inflation factor
over 10) are left out and counted. Shown on the card, in `log.md` and the Methods draft.
- Fix: a channel named "BFP" was read as brightfield (it begins like "BF"). In a project that uses BFP it
  is now that channel; other projects read as before.

## 1.25.0

**Gut autofluorescence flags in Browse.** After the check has run, Browse images marks each
flagged code in the list (searchable as "gut autofluorescence") and names the flagged outlines and the
channel in the image's details. Codes checked and not flagged say so; nothing changes in projects without the check.

## 1.24.0

**Markers in Project settings.** Choose the reporter and the identity channel (none, a
preset, or NeuroPAL) and where suggested cells come from, without editing `config.json`.
- A channel with its own settings shows as Custom and is kept unless another choice is made.
- A change goes to `log.md`. Scan data and Build then show a warning until they have run again.
- Locked once scoring has started; **Change anyway...** with a reason, written to `log.md`.
- Disabled lists in Project settings show one arrow again, not a repeated pattern.

## 1.23.1

**A wording pass and an audit of 1.21 to 1.23.**
- Wording:
  - Warnings say what happened and what to do next, in at most two lines, with correct plurals ("3 images", not "image(s)").
  - Dialogs that unlock a setting have a plain Cancel button, as in the Apple and Microsoft guidelines.
  - A typed reason is quoted in the unlocked note.
- Fixes:
  - Flat-field sessions now read Nikon and Olympus dates written in the computer's locale.
  - The objective and zoom are now part of an imaging session.
  - A stand-in dark image now always comes from a session of the right size.
  - One unreadable slide image is skipped, not fatal.
  - A rebuild that keeps codes logs the spacing its hidden repeats really have.
  - Images left out by exclusion rules changed after scoring are marked in `merged.csv` (`left_out_after_scoring`), and the gut autofluorescence check leaves them out.
  - Its noise is measured without filtering, as the dim-call check measures it.
  - On Nikon files, which name no dyes, CyOFP1's emission settles its 488 nm tie with the GFP reporter.
  - Extra identity channels are checked like the first one (colour, label, settings).

## 1.23.0

**Several identity channels, for NeuroPAL.** `"identity"` may list up to four channels, and
`{"preset": "NeuroPAL"}` shows its four colours together (TagRFP-T white, mNeptune2.5 red, CyOFP1 green,
mTagBFP2 blue) in Projection, Planes and 3D, each scaled per image and never measured. The first channel
is the identity channel as before. New presets: CyOFP1 and mNeptune2.5. The real-worm demo (Sun and Hobert
2021, CC BY 4.0) is NeuroPAL with a GFP reporter, so it now shows the NeuroPAL colours too, which serves as
the NeuroPAL example. (The Yemini et al. 2021 NeuroPAL datasets, MIT License, hold no reporter to score.)
Projects with one identity channel build and show exactly as before.

## 1.22.0

**Gut autofluorescence check.** After unblinding, in projects whose images also recorded a
channel with no label (for example blue), an optional card measures each outline (or the first
suggested cell) in that channel, in the reporter's sharpest plane for the region and the planes either
side. Gut granules glow in every channel, brightest in blue, while the reporter does not (Pincus et al.
2016; Coburn et al. 2013), so a region at least 3 times the background noise there is flagged as
possibly gut autofluorescence. Flags are reported by genotype in `outputs/unblinded/autofluorescence.csv`,
`log.md` and a paragraph of the Methods draft, and never change a call or leave an image out. It runs
only after unblinding, since a flag per image could hint at a genotype while scoring.

## 1.21.2

**Warnings instead of blocks.** Steps that were refused only to prevent a mistake the researcher
can knowingly accept are now allowed with a warning, recorded in `log.md` and, where it matters, the
Methods draft. **Change anyway...** unlocks the analysis settings after scoring began (the tests then run
and are reported as exploratory, with the reason) and the image folders (a moved folder is followed, a
corrected genotype rule is applied, a new exclusion leaves images out at unblinding and says so). Hidden
repeats that do not fit at the planned distance are placed as far apart as they fit. A practice set may
have fewer than 5 images (up to 500), and a practice result can be recorded before every image is
scored. A package or practice set may go anywhere except wormscore's own folders. Every warning has
one look (an icon, the next step, beside what it is about), and a finished step lists its warnings
instead of leaving them in the log. Blocks that protect blinding, saved scores or data stay.

## 1.21.1

**Flat-field correction that never gets in the way.** Nothing that can be worked around stops
the build any more. An image from a day without slide images uses the nearest day's (the pattern of
light across the field changes little unless the microscope is realigned), an image without a date
uses the average of its microscope's sessions, and slide images taken at other settings stand in when
they are the same size; the light across the field is then corrected, the brightness between sessions
is not. An image with no usable slide images is used as recorded. Each case is a warning in the Build
log, on the card, in `log.md`, in `key.csv` (column `flat_field`) and in the Methods draft. Slide
images for later days can be added at any time, also after scoring began, without changing any coded
image. Unusable slide images (saturated, another size, a slide that did not fill the field) are left
out with the reason instead of stopping. Slide and control images may sit in any folder, also inside
the project; only the project's own image folders are refused.

## 1.21.0

**Flat-field correction.** An optional card corrects the reporter for uneven light across the
field and for brightness drift between imaging sessions, from images of a uniform fluorescent slide
taken at the project's settings in each session (one microscope, settings group and acquisition day),
with optional dark images. Build applies it before anything is shown, suggested or measured, so the
scorer's calls and the numbers rest on the same corrected image. Saturated pixels are found before
correction and still counted. It is set before scoring, recorded in `log.md` (with checksums) and the
Methods draft, and locked from the first score. An image whose session has no slide images stops the
build. Raw files are never changed, and projects without the correction build exactly as before.

## 1.20.0

**Bleed-through check.** In projects with an identity channel, an optional card measures each
marker's light in the other channel from a folder of single-label control images (animals with one
marker, imaged at the project's settings; Bolte and Cordelieres 2006). Identity-only controls matter
most: their light would add to the measured reporter. The result is the least-squares slope over
pixels with signal in every plane, saturated pixels left out, as a percentage (median over images).
It goes to `outputs/bleed_through_*.csv`, `log.md` and the Methods draft. Nothing in the blind set or
the scores is read or changed.

## 1.19.0

**The identity channel in 3D.** In projects with an identity channel, 3D turns and tilts it with
the reporter, and the reporter, identity and both buttons (keys 1, 2 and 3) now work in 3D too. Each
channel keeps its own brightest point along the line of sight. Projects without an identity channel
draw 3D exactly as before.

## 1.18.0

**More 3D.** The 3D view also tilts the stack about the horizontal axis: up and down keys,
dragging up or down, or the new Tilt slider (each -60 to +60 degrees). At no tilt it is drawn exactly
as before. In Projection and 3D, the keys line under the image shows which plane holds the brightest
point under the cursor (only where the image is lit), and a double-click there opens that plane in
Planes. It shows a plane number, never a brightness value. Turn and Tilt fit in the Plane slider's
place, so the toolbar keeps one row on a 1366-pixel screen; each slider's tooltip gives its angle.

## 1.17.0

**Interim totals.** **Interim totals...** on the Score step shows totals of the answers so
far: images scored and not usable (and why), the calls, the share of animals with a defect call,
confidence, the time per image and the time left, and a check for drift (the first half of the
scored images against the second; the codes are in random order, so both halves hold the same mix
of genotypes on average). All images are pooled: nothing by genotype or about hidden repeats, not
even counts, because a count that changes after a save would reveal that image's group. Each look
is recorded in `log.md` as an interim look, and the Methods draft says how many were taken.

## 1.16.0

**Analysis settings in the app, part 2.** The Analysis card in Project settings now sets the
whole analysis plan: **Only the pairs I list** with a test **direction**, and under **More planned
tests** a **second definition of affected** (reported, or also tested), a **genetic interaction**
test (three genotypes, what counts as affected, the model in plain words, the likelihood-ratio
test by default for a new test, and the expected result), the **check of dim calls** and
**comparing across microscopes** with the reason for the Methods. Like part 1 they are recorded in
`log.md` at each save, at Build and at the first score, and locked from the first score. A setting
is written to `config.json` only when it changes, so a recorded plan stays exactly as it was.

## 1.15.0

**Analysis settings in the app, part 1.** Project settings has an **Analysis** card:
**Compare each genotype with** (the reference genotype, or every pair) and **Hidden repeats** (the
share of each genotype's images shown a second time). They are recorded in `log.md` at each save, at
Build and at the first score, and locked from the first score, like the scoring criteria. The
reference genotype is now recorded too: if it is changed in `config.json` after scoring began,
unblinding runs no planned test (projects that scored before 1.15.0 have no record and are checked as
before). A new share of hidden repeats once the blind set is built rebuilds it with new codes (only
before scoring), so the Methods draft never states a share the blind set does not have.

## 1.14.1

text from a practice set made elsewhere is also cleaned of the less common line breaks
(U+0085, U+2028, U+2029) before it goes into `log.md`, so it cannot add a false log entry.

## 1.14.0

**Questions for each side.** An extra question can be asked for each neuron, **for each side
(left and right)** or once per animal. The scoring page shows it once, with a Left and a Right row
of answers (saved as `left_<id>` and `right_<id>`). For a Yes / No or Choice outcome each side is
assessed like a neuron; a scale or count is rolled up over the two sides (the worse side, or the
total over both sides) and tested with the Mann-Whitney test. A new **Counts and position** template
counts marker-positive cells on each side and calls each neuron's cell body in place, anterior or
posterior (after Ch'ng et al. 2003, *Genetics*). A form can now ask no count for each image.
Criteria made before this release record, hash and analyse exactly as before.

## 1.13.1

a practice set from someone else is checked before its result is recorded: its id must be
one wormscore made (it names the file the result is stored in, so an edited set cannot write
outside the project), and its name, dates and answer names go into `log.md` and the Methods draft
as one plain line each (a line break could otherwise add a false log entry).

## 1.13.0

**Practice sets.** In a finished (unblinded) project, **Make a practice set...** copies a
few coded images, taken in turn from each genotype, with your saved answers as the answer key (by
default only images you marked sure). The set has no genotypes, file names or analysis plan. A new
scorer opens it like a second-scorer package and scores it; once every image is scored, the set
shows the agreement with the key for each answer and each image where the answers differ, side by
side. In their own project, **Add a practice result...** computes the agreement again from the
set's files and writes it to `log.md` with the key's checksum (also in the log of the project the
set came from), and the Methods draft says the scorer practised before scoring. Published scales
come with training images and a key (Bijwadia, Morton and Meyer 2021), and agreement checks catch
drift in how categories are judged (Gibson-Corley, Olivier and Meyerholz 2013). Projects without a
practice result report exactly as before. Also: a finished step's "Done in" time no longer keeps
counting, and another project's last step is no longer shown.

## 1.12.3

Project settings cards look like the Scoring criteria cards (the panel colour, a stronger
edge, the same padding), so the boxes to type in stand out from the card instead of matching it.

## 1.12.2

a new or changed project name is kept to 80 characters (it appears in window titles, the
project list and package names, and is the default name of exported criteria, which allow 80); a
longer name already in `config.json` is kept, so older projects still open and save. A long name
takes at most two lines at the top of the project, with the full name as its tooltip.

## 1.12.1

the home screen's project list reads like the recent-projects lists of other desktop apps
(JetBrains, VS Code, GitHub Desktop): one row per project with a folder icon, its name and its
status, a fill on hover and a soft green fill for the open project; the full path is the row's
tooltip and stays under the project's name on the right. The list scrolls on its own when it is
longer than the window. In a long image list the scoring window keeps the open image in view, with
a row of context around it (Next image, the N key, Ctrl+Enter).

## 1.12.0

**A wording pass and a tidier score panel.** Each step card and its "?" help now say
different things instead of the same thing twice; the welcome screen no longer asks a new user about
`config.json`; the Build dialog no longer points to Project settings for the criteria; what you draw
around a cell is an **outline** everywhere (**Outline cells**, **Save outlines**). On the scoring
page each neuron's side list sits on its border line, clear of the answers; sections with a "?" are
the same height as the others; Notes is one line until you type more. The panel now fits without
scrolling when the page is at least 735 pixels tall (for example a maximized window on a 1920 x 1080
laptop at 125%); in a smaller window Save score stays in view and Notes is one short scroll away.
Results are unchanged.

## 1.11.1

**Fixes from a review of 1.9 to 1.11.** Criteria written by hand in `config.json` that the
builder cannot show (a very long rule or question, a reason listed twice) again build and score; in
1.10 and 1.11 they stopped Build and the first score. Answering with a number key now counts as a
change like a click (draft kept, "Unsaved changes", skipped questions hidden, the reason asked for an
unusable image). In projects with an identity channel, 1, 2 and 3 switch the channel again instead of
changing an answer. A criteria file changed after export, or without a checksum, is no longer called
"used as published"; nothing is written until the file is checked. The Methods draft gives the full
checksum when `log.md` does not have it, and mentions the checksum only for imported criteria, so
other projects' Methods read as before. A package says when a reference image is missing. The key
numbers no longer move the answers.

## 1.11.0

**Calmer screens and faster scoring,** after a design review of the whole app. The scoring
criteria have their own page (Project settings keeps the name and image folders), templates are one
menu with their descriptions, definition fields appear when you add one, and a question's analysis
settings appear when you choose to test it. Finished and waiting steps on the home screen are one
line each, and only the next step explains itself. On the scoring page every question is a row of
buttons answered with one click or one number key (the focus then moves to the next question), each
neuron's side sits on its title line, the definitions box starts closed, and the progress, keys and
toolbar read more clearly. Saved scores look exactly as before.

## 1.10.0

**Share criteria between projects and labs.** **Export criteria...** saves the scoring
criteria as one file (questions, answers, definitions and reference images, outcomes, primary
outcome, a name, a version and an optional citation); **Import criteria...** uses it in another
project. The checksum of the criteria in use goes into `log.md` with the form, and the Methods draft
names the source and says whether they were used as published or adapted. This follows REDCap's
data dictionary and Label Studio's labeling configs. **Preset wording from the literature, and a
warning for long scales.** New projects and the
Fate reporter preset call each neuron **on / dim / off**, with dim judged against wild type at the
same settings (Reilly et al. 2022, *PLoS Genet*). Dendrite length is **full length / short**, with
partial optional (Heiman and Shaham 2009, *Cell*; Low et al. 2019, *Development*). Axon guidance
asks around the target ("fails to reach the ventral cord?") and adds a midline-crossing question
(Schmitz, Kinge and Hutter 2007, *PNAS*; Xu et al. 2015, *PLoS Genet*). Each preset names its
source in the app and in its rules. Above 5 levels the builder warns that agreement between scorers
usually drops (Gibson-Corley et al. 2013) and points to the weighted kappa at unblinding. Clearer
greys in the dark theme. Existing projects keep their wording and give identical results.

## 1.9.0

**A definition and a reference image for every answer.** Each call, and each answer of a
Choice or Scale question, can have its own short definition and a reference image (PNG or JPEG)
to compare against, set in the scoring criteria. The scoring page shows them in a **What each answer
means** box above the neurons, with thumbnails that open larger beside the image being scored. Scoring guidelines ask for clear
boundaries between categories (Gibson-Corley, Olivier and Meyerholz 2013, *Vet Pathol*), and
published scales come with a reference image per score (Bijwadia, Morton and Meyer 2021, *JoVE*
62894). Definitions are wording: they can be fixed after the lock without stopping the planned tests.
They are written to `log.md` with each image's SHA-256, go into second-scorer packages, and the
Methods draft says they were shown. The presets now put each call's and level's definition with
it instead of in the rules list. Existing projects give identical results.

## 1.8.1

**Browse images fixes.** Browse stays off when the key is moved away during scoring.
After Unblind, images that are not in the blind set (for example newly scanned ones) are
recorded when viewed, like images viewed before the build. An image is recorded before it is
shown, so a failed write never hides a view. A window of another project no longer keeps
Browse open. In the criteria builder, the count question's answers have their own label.

## 1.8.0

**Interface pass.** A small ? next to each term shows a one-sentence definition. After
Unblind, a Results card shows penetrance per genotype and the planned tests. Build blind set and
Unblind ask first and say what happens (how many images are unscored). The scoring window has a
Next image button, and Save score stays in view on small screens. Browse images moved to the top
of the project and shows a lock while it is off. Neuron 1 is pink instead of red, so it does not
read as an error. Clearer wording throughout, and a home screen that fits narrow windows.

## 1.7.0

**Browse images.** See each image with its file name and genotype in the scoring viewer
(planes, 3D, channels, both display ranges, suggested cells), and measure a region on screen,
without scoring or saving anything. It works before the blind set is built (to check images and
set the scoring criteria) and after unblinding (to look up a code). It is off between Build blind
set and Unblind, and in a second scorer's package. Browsing before the build is recorded in
`log.md` and `outputs/browsed_images.csv`, and the Build log and Methods draft say so. Projects
that never browse give exactly the same results.

## 1.6.3

the home screen appears at once: the project list no longer waits for the image libraries
(about 2 s to 0.2 s here), a skeleton of the screen shows while it loads, and the version and theme
are there from the first frame.

## 1.6.2

the score form is now called **scoring criteria** (the term papers use), and step 2 is **Set
scoring criteria**. ROI, intra-rater and inter-rater named where they apply. Dropdown arrows with room
to breathe. The Neurodegeneration preset's level 4 matches the published scale (Bijwadia et al. 2021).

## 1.6.1

closing the Windows app's own window with unsaved Project settings asks first (WebView2
windows close without asking the page). The home screen re-reads the log only when it changes. README
checked claim by claim against the code.

## 1.6.0

a locked score form can be changed on purpose: **change it anyway...** asks for a reason and
writes the change and the reason to the log, and unblinding lists each change with its reason in the
summary and the Methods draft. Wording fixes keep the planned tests; other changes stop them, as a hand
edit always did. Project settings asks before closing with unsaved changes.

## 1.5.0

**Score form** is its own step on the home screen (Scan data, Score form, Build blind set,
Score, Unblind). The card says what the scorer answers and whether the form is recorded in the log
or locked; checking the form and keeping it as it is also records it. Fixes an occasional "cannot
import name 'measure'" message a few seconds after the app opened. Results are unchanged.

## 1.4.0

scale and count questions. The builder adds **Scale** (levels in order, best first) and
**Count** answers, and any question can be asked for each neuron or once per animal. Each animal gets
one value (worst neuron by default), compared between genotypes with a Mann-Whitney test with an
exact permutation p-value and an effect size; an optional cutoff is also tested with Fisher's exact
test. New presets: Neurodegeneration (0 to 6) and Dendrite length. The builder and scoring page are
roomier. Existing projects give identical results.

## 1.3.0

the score form builder. The **Scoring form** section of Project settings sets the neurons,
calls, extra yes/no and choice questions (defect answers, "can't tell", required, skipped for some
calls), outcomes and a primary outcome, with presets and a live preview of the score panel. The form
is written to the log and locks at the first score; a form changed by hand afterwards stops the tests
at unblinding. Existing projects give identical results.

## 1.2.0

a second scorer. **Make a package** gives another person a random share of each genotype's
coded images, with no key, file names or analysis plan, in a new order; **Import scores** checks the
package came back unchanged and keeps the answers apart from yours. Unblinding adds agreement
between scorers and a list of disagreements; results still use only your answers. Image folders,
genotype rules and leave-out rules are now set in the app (**Project settings**), with a live count
of how the rules sort the scanned images, instead of by editing `config.json`.

## 1.1.0

checks from a review of the measurement and statistics methods. An optional likelihood-ratio
test for genetic interaction (`interaction.test`), which allows for the sampling error of the single
mutants (the binomial test, still the default, finds an interaction too often with small groups);
optional extra agreement statistics for hidden repeats (kappa interval, PABAK, Gwet's AC1) and a
choice of kappa weights; the measured dim check now counts regions it cannot use, and the Methods
text says so when no region was outlined. Clearer docs on suggested-cell spacing and display ranges.

## 1.0.0

presets for fluorescent proteins beyond GFP (mNeonGreen, YFP, mCherry, TagRFP, mScarlet,
mKate2, BFP) and an optional identity channel: a second marker that shows where the cell is. The
scoring page shows the reporter, the identity marker or both (keys 1, 2, 3), and suggested cells are
found on the identity marker and measured on the reporter, so a dim or missing reporter cell is still
found. GFP projects build exactly the same blind set as before.

## 0.14.0

3D view on the scoring page: turn the stack -60 to +60 degrees, same fixed display ranges.

## 0.13.0

reads Nikon `.nd2`, Olympus FluoView `.oib` and `.oif`, and (when turned on for a source)
ImageJ hyperstack TIFF.

## 0.12.0

safer saving (a held Ctrl+Enter, a slow image or a results file open in Excel can no
longer save the wrong answers or half a save), images never mixed up between projects or builds,
clear messages instead of "lost connection" for errors, and finishing touches on both screens.

## 0.11.0

faster start and image switching; keyboard and screen-reader fixes, clearer status and
wording, safer dialogs, and Ctrl+Enter to save and open the next unscored image.

## 0.10.0

hidden repeat images and a scorer-consistency report (percent agreement, Cohen's kappa); a
measured background cutoff, recorded before scoring, for checking calls afterwards.

## 0.9.0

the Windows app has its own windows (one taskbar button, no lost connections).

## 0.8.x

in-app updates (the app offers new versions and can go back to the previous one), drafts of
unsaved scoring answers, reconnecting windows.

## 0.7.x

the app window, a faster and lighter Build blind set, the macOS app.

## 0.5.0 to 0.6.x

an analysis plan locked before scoring, cross-microscope rules, test direction,
source labels, a real-image demo.
