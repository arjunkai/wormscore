# What has been checked on the pages

Written by `python tools/page_coverage.py`; do not edit. The page tests are run in Chromium, and this lists every
button, box, list and link that was on a page, with a test that used it, and what page code never ran.
Answers a lab writes itself count as one kind of control; a fallback that shows and does nothing is not listed.
`python tools/page_coverage.py --check` says what changed since, so only that needs checking again.

Last run: 2026-12-31, on top of commit e18f685.

| | Done |
|---|---|
| Controls used by a test, or checked another way | 438 of 438 (100.0%) |
| Functions and branches of the page scripts that ran, or are explained | 1056 of 1078 (98.0%) |

## Still to do

- [ ] `home.js:612` in questionPart: ? h("p", { class: "r-sub" }, `${plural(q.left_out, "animal")} left out: no answer, or one 
- [ ] `home.js:600` in or: : `${xs.slice(0, -1).join(", ")} or ${xs[xs.length - 1]}`
- [ ] `home.js:609` in "n" }, t)))), h("tbody", {}, q.rows.map( =>: ? h("small", {}, x.system)
- [ ] `home.js:611` in "n" }, t)))), h("tbody", {}, q.rows.map( =>: ? "not counted"
- [ ] `home.js:621` in callsPart: : "The share of all neurons that were scored"
- [ ] `home.js:626` in  }), n)))), h("tbody", {}, rows.flatMap( =>: : "sqs share"
- [ ] `home.js:628` in  }), n)))), h("tbody", {}, rows.flatMap( =>: : x.counts.map((n, k) => n ? h("i", { class: kind(k), style: `flex-grow:${n}` }) : null)
- [ ] `home.js:761` in renderMain: ? "a hidden repeat"
- [ ] `home.js:762` in renderMain: ? "Add or rebuild"
- [ ] `home.js:786` in renderMain: : "btn"
- [ ] `home.js:819` in renderMain: ? "a hidden repeat"
- [ ] `home.js:829` ontoggle
- [ ] `home.js:2156` in st => { const cards = model.sources.map( =>: ? lockOf(false)
- [ ] `home.js:2674` in build: ? h("p", { class: "m-warn" }, "The markers changed. Scan again to find their channels.")
- [ ] `home.js:2822` in refresh: return location.reload();
- [ ] `app.js:131` in setConnected: : "Open wormscore again; this window reconnects by itself."
- [ ] `app.js:154` in checkIn: return outOfDate();
- [ ] `app.js:187` outOfDate
- [ ] `app.js:241` loadAgain
- [ ] `app.js:366` n loadList(); }).catch(() => setTimeout( =>
- [ ] `app.js:1981` ode) return void await loadList().catch( =>
- [ ] `app.js:2000` Available(true); await loadList().catch( =>

## Every control

### All fields page

| | Control | Checked by |
|---|---|---|
| x | copyFields (button) | `test_every_control_rest.py::test_the_rest_of_browse_and_the_fields_page` |
| x | copySummary (button) | `test_every_control_rest.py::test_the_rest_of_browse_and_the_fields_page` |
| x | q (input:search) | `test_settings_report.py::test_all_metadata_marks_search_matches_and_mutes_what_is_not_recorded` |

### All fields page: masthead

| | Control | Checked by |
|---|---|---|
| x | Download .txt (a) | `test_every_control_rest.py::test_the_rest_of_browse_and_the_fields_page` |
| x | print (button) | `test_every_control_rest.py::test_the_rest_of_browse_and_the_fields_page` |

### Browse

| | Control | Checked by |
|---|---|---|
| x | cv (canvas) | `test_click_a_cell_page.py::test_browse_measures_a_cell_that_was_clicked` and 2 more |
| x | loadErrRetry (button) | `test_click_a_cell_page.py::test_an_image_that_does_not_load_in_browse_can_be_tried_again` |

### Browse: Outline cells

| | Control | Checked by |
|---|---|---|
| x | All fields in the file (a) | `test_every_control_rest.py::test_every_control_of_browse` and 1 more |
| x | Change (button) | `test_first_day_later.py::test_one_image_is_moved_to_the_other_group_from_the_image` and 1 more |
| x | Remove the Neuron # outline (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | Use S# as Neuron # (button) | `test_every_control_rest.py::test_every_control_of_browse` and 1 more |
| x | What is a settings group? (button) | `test_every_control_scoring.py::test_browse_after_unblind_and_its_pages` |
| x | What is an ROI? (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | What is suggested spots? (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | label=Neuron # (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | label=background (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | nextBtn (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | saveRois (button) | `test_click_a_cell_page.py::test_browse_measures_a_cell_that_was_clicked` and 4 more |
| x | sugToggle (input:checkbox) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | tool=cell (button) | `test_click_a_cell_page.py::test_browse_measures_a_cell_that_was_clicked` and 1 more |
| x | tool=ellipse (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | tool=polygon (button) | `test_every_control_rest.py::test_every_control_of_browse` |

### Browse: list

| | Control | Checked by |
|---|---|---|
| x | an image in the list (button) | `test_every_control_rest.py::test_every_control_of_browse` and 1 more |
| x | listFind (input:search) | `test_every_control_rest.py::test_every_control_of_browse` and 4 more |

### Browse: p-top

| | Control | Checked by |
|---|---|---|
| x | General rules (summary) | `test_every_control_scoring.py::test_browse_after_unblind_and_its_pages` |
| x | Keys (summary) | `test_every_control_scoring.py::test_browse_after_unblind_and_its_pages` |
| x | Settings report (a) | `test_every_control_scoring.py::test_browse_after_unblind_and_its_pages` |
| x | aheadBtn (button) | `test_new_look_rest.py::test_a_button_whose_answer_does_not_come_breaks_nothing` |
| - | allBtn (button) | only ever shown switched off |
| x | backBtn (button) | `test_new_look_rest.py::test_a_button_whose_answer_does_not_come_breaks_nothing` |
| x | prevBtn (button) | `test_new_look_rest.py::test_a_button_whose_answer_does_not_come_breaks_nothing` |

### Browse: toolbar

| | Control | Checked by |
|---|---|---|
| x | What is Standard and Enhanced? (button) | `test_every_control_rest.py::test_the_rest_of_browse_and_the_fields_page` |
| x | What is Standard, Enhanced and Extra bright? (button) | `test_every_control_rest.py::test_every_control_of_browse` and 1 more |
| x | aSlider (input:range) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | bfToggle (input:checkbox) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | range=enhanced (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | range=faint (button) | `test_every_control_rest.py::test_every_control_of_browse` and 1 more |
| x | range=full (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | tSlider (input:range) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | view#d (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | view=mip (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | view=plane (button) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | zSlider (input:range) | `test_every_control_rest.py::test_every_control_of_browse` |
| x | zoom=# (button) | `test_every_control_rest.py::test_every_control_of_browse` |

### Home

| | Control | Checked by |
|---|---|---|
| x |  (input:file) | `test_every_control_rest.py::test_the_last_error_of_a_file_that_cannot_be_read` and 4 more |
| x | Cancel (button) | `test_every_control_home.py::test_the_first_screen_and_the_project_list` and 12 more |
| x | Close (button) | `test_polish.py::test_locked_criteria_have_one_button_and_it_closes` |
| x | Close message (button) | `test_every_control_home.py::test_the_first_screen_and_the_project_list` and 3 more |
| x | Move down (button) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 2 more |
| x | Move up (button) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 4 more |
| x | Save (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 32 more |
| x | Scan dataSet scoring criteriaBuild blind setScoreUnblindSteps (summary) | `test_shares.py::test_after_unblind_the_score_step_does_not_say_genotypes_stay_hidden` |
| x | interim (button) | `test_every_control_home.py::test_interim_totals_with_everything_in_them` and 3 more |
| x | log (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 3 more |
| x | results-top (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 2 more |
| x | step# (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 2 more |

### Home: Bleed-through check

| | Control | Checked by |
|---|---|---|
| x | What is bleed-through? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | bleed-identity-only (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |
| x | bleed-reporter-only (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |

### Home: Blind scoring for fluorescent neurons

| | Control | Checked by |
|---|---|---|
| x | tile:* (button) | `test_every_control_home.py::test_the_demo_the_guide_and_open_image` and 2 more |

### Home: Build blind set

| | Control | Checked by |
|---|---|---|
| x | What is a blind set? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | step# (button) | `test_after_1_30_2.py::test_images_found_later_are_said_without_a_number` and 5 more |

### Home: Flat-field correction

| | Control | Checked by |
|---|---|---|
| x | What is flat-field correction? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | ff-sessions (button) | `test_every_control_home.py::test_the_flat_field_card` and 1 more |
| x | ff-set (button) | `test_every_control_home.py::test_the_flat_field_card` |

### Home: Gut autofluorescence

| | Control | Checked by |
|---|---|---|
| x | What is the gut autofluorescence check? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | af-check (button) | `test_every_control_home.py::test_every_card_after_unblind` |

### Home: Penetrance

| | Control | Checked by |
|---|---|---|
| x | What is brightness? (button) | `test_brightness_on_the_page.py::test_every_outlined_cell_is_a_dot_and_the_median_is_right` |
| x | methods-copy (button) | `test_full_pass.py::test_the_results_page_speaks_plainly` and 1 more |
| x | methods-more (button) | `test_full_pass.py::test_the_results_page_speaks_plainly` and 1 more |

### Home: Practice set

| | Control | Checked by |
|---|---|---|
| x | What is a practice set? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | pr-add (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |
| x | pr-make (button) | `test_every_control_home.py::test_every_card_after_unblind` |

### Home: Project

| | Control | Checked by |
|---|---|---|
| x | browse (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | folder (button) | `test_every_control_home.py::test_a_practice_set` and 4 more |
| x | settings (button) | `test_every_control_rest.py::test_every_question_mark_says_something` and 5 more |

### Home: Project settings

| | Control | Checked by |
|---|---|---|
| x | Add a rule (button) | `test_every_control_rest.py::test_the_last_corners` and 3 more |
| x | Add comparison (button) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | Add genotype rule (button) | `test_every_control_settings.py::test_name_folders_and_rules` |
| x | Add image folder (button) | `test_every_control_rest.py::test_the_rest_of_the_settings` and 1 more |
| x | Browse (button) | `test_every_control_rest.py::test_the_rest_of_the_settings` and 1 more |
| x | Comparison #: first genotype (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | Comparison #: second genotype (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | Defect if (each answer) (input:checkbox) | `test_every_control_rest.py::test_the_last_corners` and 4 more |
| x | Genotype, rule # (input:text) | `test_every_control_settings.py::test_name_folders_and_rules` and 3 more |
| x | Leave out images (summary) | `test_every_control_rest.py::test_the_last_of_the_home_page` and 1 more |
| x | Leave out images (#) (summary) | `test_every_control_rest.py::test_the_last_corners` |
| x | More planned tests (summary) | `test_every_control_rest.py::test_the_last_corners` and 4 more |
| x | Move rule # (button) | `test_rows.py::test_genotype_rules_and_a_locked_form` |
| x | Pattern, e.g. *ctrl*, rule # (input:text) | `test_every_control_settings.py::test_name_folders_and_rules` and 3 more |
| x | Pattern, e.g. *test*, rule # (input:text) | `test_every_control_rest.py::test_the_last_of_the_home_page` and 1 more |
| x | Reason, rule # (input:text) | `test_every_control_settings.py::test_name_folders_and_rules` |
| x | Remove comparison # (button) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | Remove rule # (button) | `test_every_control_rest.py::test_the_last_of_the_home_page` and 3 more |
| x | Remove this image folder (button) | `test_every_control_settings.py::test_name_folders_and_rules` |
| x | Test it too (Fisher's exact; otherwise reported only) (input:checkbox) | `test_every_control_settings.py::test_the_analysis_plan` and 1 more |
| x | Test whether the double mutant differs from what the single mutants pr (input:checkbox) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | anUnlock (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 1 more |
| x | edit config.json (button) | `test_every_control_settings.py::test_leaving_asks_and_a_wrong_answer_is_said` and 1 more |
| x | mkUnlock (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 1 more |
| x | psCrossWhy (input:text) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psDim (input:number) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psDir (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psIaDir (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psIaModel (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psIaOut (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psIaTest (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psIa_double (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psIa_single_a (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psIa_single_b (select) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | psIdentity (select) | `test_every_control_settings.py::test_markers` |
| x | psName (input:text) | `test_every_control_rest.py::test_answers_the_program_gives_badly` and 5 more |
| x | psRef (select) | `test_every_control_settings.py::test_the_analysis_plan` and 3 more |
| x | psRepeats=# (input:radio) | `test_new_look_rest.py::test_what_the_rules_make_of_the_images_in_rare_cases` |
| x | psRepeats=#.# (input:radio) | `test_every_control_settings.py::test_the_analysis_plan` and 1 more |
| x | psReporter (select) | `test_every_control_rest.py::test_the_rest_of_the_settings` and 1 more |
| x | psSpots (select) | `test_every_control_settings.py::test_markers` |
| x | srcDef# (input:text) | `test_every_control_settings.py::test_name_folders_and_rules` |
| x | srcName# (input:text) | `test_every_control_rest.py::test_the_rest_of_the_settings` and 2 more |
| x | srcPath# (input:text) | `test_every_control_rest.py::test_the_rest_of_the_settings` and 1 more |
| x | srcUnlock# (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 3 more |

### Home: Scan data

| | Control | Checked by |
|---|---|---|
| x | # more warning (summary) | `test_polish_home.py::test_every_warning_about_a_rule_can_be_read` |
| x | # more warnings (summary) | `test_polish_home.py::test_every_warning_about_a_rule_can_be_read` |
| x | What is Scan data? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | checkReading (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | folders (button) | `test_every_control_home.py::test_the_first_screen_and_the_project_list` |
| x | step# (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 2 more |

### Home: Score

| | Control | Checked by |
|---|---|---|
| x | What is Score? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | step# (button) | `test_every_control_home.py::test_a_practice_set` and 2 more |

### Home: Scoring criteria

| | Control | Checked by |
|---|---|---|
| x | Add a reference image for (each answer) (button) | `test_every_control_rest.py::test_the_last_error_of_a_file_that_cannot_be_read` and 3 more |
| x | Add a “can't tell” answer (that one is left out of the results) (input:checkbox) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Add call (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 10 more |
| x | Add level (button) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` and 2 more |
| x | Add neuron (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 1 more |
| x | Add question (button) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` and 15 more |
| x | Also ask which side each neuron is on (left / right) (input:checkbox) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Ask a count for each image (input:checkbox) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Call # (input:text) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 14 more |
| x | Call # counts as a defect (input:checkbox) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 2 more |
| x | Call #: definition (textarea) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 2 more |
| x | Defect if (each answer) (input:checkbox) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Export criteria (button) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 1 more |
| x | Import criteria (button) | `test_every_control_rest.py::test_the_last_error_of_a_file_that_cannot_be_read` and 1 more |
| x | Move call # (button) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 3 more |
| x | Move level # (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Move neuron # (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 1 more |
| x | Move question # (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Neuron # name (input:text) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 5 more |
| x | Per-image questions and general rules (summary) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 2 more |
| x | Question # (input:text) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 13 more |
| x | Question #, answer (each): definition (textarea) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 6 more |
| x | Question #, level #: definition (textarea) | `test_every_control_settings.py::test_what_a_level_looks_like_right_after_it_was_named` and 1 more |
| x | Question #: answers (input:text) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 7 more |
| x | Question #: cutoff (select) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 1 more |
| x | Question #: highest count (input:number) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` and 7 more |
| x | Question #: level # (input:text) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 3 more |
| x | Question #: lowest count (input:number) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Question #: outcome name (input:text) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Question #: value per animal (select) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Remove call # (button) | `test_home.py::test_a_click_or_tab_right_after_typing_in_the_criteria_is_not_lost` and 2 more |
| x | Remove level # (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Remove neuron # (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 2 more |
| x | Remove question # (button) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 3 more |
| x | Required (Save waits until it is answered) (input:checkbox) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Show the reference image for (each answer) (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 1 more |
| x | Skip when call is (each call) (input:checkbox) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Start from a template (button) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 2 more |
| x | Test this question at unblinding (input:checkbox) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` and 3 more |
| x | The last answer means that many or more (#+) (input:checkbox) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` and 2 more |
| x | The last answer means that many or more (#.#+) (input:checkbox) | `test_every_control_rest.py::test_the_last_corners` |
| x | The last answer means that many or more (+) (input:checkbox) | `test_every_control_rest.py::test_the_last_corners` |
| x | What each answer means (#) (summary) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |
| x | What is a defect? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | What is the kind of answer? (button) | `test_rows.py::test_answers_and_levels_have_pictures_and_question_marks` |
| x | What is the primary outcome? (button) | `test_rows.py::test_answers_and_levels_have_pictures_and_question_marks` |
| x | cells_seen (its answers) (input:radio) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |
| x | n#_call (its answers) (input:radio) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` and 3 more |
| x | n#_side=left (input:radio) | `test_new_look_rest.py::test_the_preview_of_the_criteria_can_be_pressed` |
| x | n#_side=right (input:radio) | `test_new_look_rest.py::test_the_preview_of_the_criteria_can_be_pressed` |
| x | n#_side=unknown (input:radio) | `test_new_look_rest.py::test_the_preview_of_the_criteria_can_be_pressed` |
| x | sfAsk#=on (input:radio) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | sfCount (input:text) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 1 more |
| x | sfCountAnswers (input:text) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 1 more |
| x | sfOrder (input:text) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 1 more |
| x | sfPrimary (select) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 1 more |
| x | sfReasons (textarea) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | sfRules (textarea) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 1 more |
| x | sfType#=on (input:radio) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` and 12 more |
| x | sfUnlock (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 6 more |
| x | the answer to a question asked for each neuron (input:radio) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |
| x | the answer to a question asked for each neuron (select) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |
| x | the answer to a question asked for the left side (input:radio) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |
| x | the answer to a question asked for the left side (select) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |
| x | the answer to a question asked for the right side (input:radio) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |
| x | the answer to a question asked for the right side (select) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |
| x | the answer to a question asked once per animal (input:radio) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |
| x | the answer to a question asked once per animal (select) | `test_every_control_rest.py::test_answers_in_the_preview_of_the_criteria` |

### Home: Second scorer

| | Control | Checked by |
|---|---|---|
| x | What is a second scorer? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | pk-import (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |
| x | pk-make (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |
| x | pk:* (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |

### Home: Set scoring criteria

| | Control | Checked by |
|---|---|---|
| x | What is scoring criteria? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | form (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 8 more |

### Home: Unblind

| | Control | Checked by |
|---|---|---|
| x | What is Unblind? (button) | `test_every_control_rest.py::test_every_question_mark_says_something` |
| x | finished (input:checkbox) | `test_after_1_30_2.py::test_answers_the_criteria_no_longer_have_are_said_before_unblind` and 3 more |
| x | results (button) | `test_every_control_rest.py::test_every_cancel_of_the_steps` and 1 more |
| x | step# (button) | `test_after_1_30_2.py::test_answers_the_criteria_no_longer_have_are_said_before_unblind` and 4 more |

### Home: side

| | Control | Checked by |
|---|---|---|
| x | act=demo (button) | `test_every_control_home.py::test_the_demo_the_guide_and_open_image` and 1 more |
| x | act=new-project (button) | `test_every_control_home.py::test_the_first_screen_and_the_project_list` |
| x | act=open-image (button) | `test_every_control_home.py::test_the_demo_the_guide_and_open_image` and 1 more |
| x | act=open-project (button) | `test_every_control_home.py::test_the_first_screen_and_the_project_list` and 2 more |
| x | guideBtn (button) | `test_every_control_home.py::test_the_demo_the_guide_and_open_image` |
| x | pick:* (button) | `test_every_control_home.py::test_the_first_screen_and_the_project_list` and 1 more |
| x | settingsBtn (button) | `test_every_control_home.py::test_app_preferences` and 4 more |
| x | updPill (button) | `test_every_control_home.py::test_every_update_window` |
| x | x:* (button) | `test_every_control_home.py::test_the_first_screen_and_the_project_list` and 1 more |

### Home: window: A blind set already exists

| | Control | Checked by |
|---|---|---|
| x | Rebuild with NEW codesOnly if images were added or removed. Allowed on (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | Rebuild, keeping the current codesOnly if settings changed. (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | mCancel (button) | `test_every_control_rest.py::test_every_cancel_of_the_steps` and 1 more |

### Home: window: A second scorer has a package of this blind set

| | Control | Checked by |
|---|---|---|
| x | Add new imagesRun Scan data first. Existing codes and images stay the  (button) | `test_truthful_home_page.py::test_new_codes_are_not_offered_while_a_second_scorer_has_a_package` |
| x | Rebuild, keeping the current codesOnly if settings changed. (button) | `test_truthful_home_page.py::test_new_codes_are_not_offered_while_a_second_scorer_has_a_package` |
| x | mCancel (button) | `test_truthful_home_page.py::test_new_codes_are_not_offered_while_a_second_scorer_has_a_package` |

### Home: window: Add a practice result

| | Control | Checked by |
|---|---|---|
| x | Choose folder (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |
| x | mCancel (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |

### Home: window: Browse images is off

| | Control | Checked by |
|---|---|---|
| x | Open scoring (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | mCancel (button) | `test_every_control_home.py::test_a_second_scorers_package` |

### Home: window: Browse images?

| | Control | Checked by |
|---|---|---|
| x | Browse images (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | mCancel (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |

### Home: window: Build the blind set?

| | Control | Checked by |
|---|---|---|
| x | # more warnings (summary) | `test_polish_home.py::test_every_warning_about_a_rule_can_be_read` |
| x | Build blind set (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | Build with these criteria (button) | `test_every_control_rest.py::test_every_cancel_of_the_steps` |
| x | Set criteria first (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | mCancel (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 1 more |

### Home: window: Change the analysis settings after scoring began?

| | Control | Checked by |
|---|---|---|
| x | Unlock the analysis settings (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 1 more |
| x | anReason (textarea) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 1 more |
| x | mCancel (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` |

### Home: window: Change the image folders after scoring began?

| | Control | Checked by |
|---|---|---|
| x | Unlock the image folders (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 3 more |
| x | mCancel (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` |
| x | srcReason (textarea) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 3 more |

### Home: window: Change the markers after scoring began?

| | Control | Checked by |
|---|---|---|
| x | Unlock the markers (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 1 more |
| x | mCancel (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` |
| x | mkReason (textarea) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 1 more |

### Home: window: Change the scoring criteria after scoring began?

| | Control | Checked by |
|---|---|---|
| x | Unlock the criteria (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 6 more |
| x | mCancel (button) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` |
| x | sfReason (textarea) | `test_every_control_settings.py::test_what_scoring_locks_opens_with_a_reason` and 5 more |

### Home: window: Check the reading

| | Control | Checked by |
|---|---|---|
| x | Copy (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | mCancel (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |

### Home: window: Create a package for a second scorer

| | Control | Checked by |
|---|---|---|
| x | Choose folder (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |
| x | mCancel (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |
| x | pkName (input:text) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |
| x | pkPct (input:range) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |

### Home: window: Create a practice set

| | Control | Checked by |
|---|---|---|
| x | Choose folder (button) | `test_every_control_home.py::test_every_card_after_unblind` |
| x | mCancel (button) | `test_every_control_home.py::test_every_card_after_unblind` |
| x | prN (input:number) | `test_every_control_home.py::test_every_card_after_unblind` |
| x | prSure (input:checkbox) | `test_every_control_home.py::test_every_card_after_unblind` |

### Home: window: Export the scoring criteria

| | Control | Checked by |
|---|---|---|
| x | Choose folder (button) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 1 more |
| x | mCancel (button) | `test_every_control_rest.py::test_the_rest_of_the_criteria` |
| x | sfExCite (input:text) | `test_every_control_settings.py::test_templates_export_and_import` |
| x | sfExName (input:text) | `test_every_control_settings.py::test_templates_export_and_import` |
| x | sfExVersion (input:text) | `test_every_control_settings.py::test_templates_export_and_import` |

### Home: window: Fewer images scored than the minimum

| | Control | Checked by |
|---|---|---|
| x | Unblind anyway (button) | `test_every_control_rest.py::test_every_cancel_of_the_steps` |
| x | mCancel (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 1 more |

### Home: window: Flat-field correction

| | Control | Checked by |
|---|---|---|
| x | Choose folder (button) | `test_every_control_home.py::test_the_flat_field_card` |
| x | ffAcross (input:checkbox) | `test_every_control_home.py::test_the_flat_field_card` |
| x | ffBetween (input:checkbox) | `test_every_control_home.py::test_the_flat_field_card` |
| x | ffDark (input:checkbox) | `test_every_control_home.py::test_the_flat_field_card` |
| x | mCancel (button) | `test_every_control_home.py::test_the_flat_field_card` |

### Home: window: Flat-field sessions

| | Control | Checked by |
|---|---|---|
| x | Add slide imagesFor days imaged since. Sessions already in use do not  (button) | `test_every_control_home.py::test_the_flat_field_card` |
| x | Add slide imagesFor images you add later. Coded images stay as they we (button) | `test_every_control_rest.py::test_the_last_of_the_home_page` |
| x | Start over with new slide imagesReplaces every session. The blind set  (button) | `test_every_control_home.py::test_the_flat_field_card` |
| x | Turn offImages are used as recorded. (button) | `test_every_control_home.py::test_the_flat_field_card` |
| x | mCancel (button) | `test_every_control_home.py::test_the_flat_field_card` |

### Home: window: Give a file another genotype after scoring began?

| | Control | Checked by |
|---|---|---|
| x | Continue (button) | `test_first_day_later.py::test_it_is_said_that_a_file_moves_with_all_its_images` and 1 more |
| x | mCancel (button) | `test_first_day_later.py::test_one_image_is_moved_to_the_other_group_from_the_image` |
| x | srcReason (textarea) | `test_first_day_later.py::test_it_is_said_that_a_file_moves_with_all_its_images` and 1 more |

### Home: window: Go back to (version)?

| | Control | Checked by |
|---|---|---|
| x | Go back anyway (button) | `test_every_control_home.py::test_preferences_with_a_new_and_an_older_version` |
| x | Go back to #.#.# (button) | `test_every_control_home.py::test_preferences_with_a_new_and_an_older_version` |
| x | mCancel (button) | `test_every_control_rest.py::test_small_things_of_the_home_page` |

### Home: window: Import a second scorer's scores

| | Control | Checked by |
|---|---|---|
| x | Choose folder (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |
| x | mCancel (button) | `test_every_control_home.py::test_every_card_between_build_and_unblind` |

### Home: window: Interim totals

| | Control | Checked by |
|---|---|---|
| x | mCancel (button) | `test_every_control_home.py::test_interim_totals_with_everything_in_them` and 1 more |

### Home: window: Preferences

| | Control | Checked by |
|---|---|---|
| x | Check now (button) | `test_every_control_home.py::test_preferences_with_a_new_and_an_older_version` and 3 more |
| - | Checking... (button) | only ever shown switched off |
| x | Citation (pre) | `test_every_control_rest.py::test_small_things_of_the_home_page` |
| x | Copy citation (button) | `test_every_control_home.py::test_app_preferences` |
| x | Go back to #.#.# (button) | `test_every_control_home.py::test_preferences_with_a_new_and_an_older_version` and 1 more |
| x | Open download page (button) | `test_full_pass.py::test_preferences_link_to_the_download_page` |
| x | See update (button) | `test_every_control_home.py::test_preferences_with_a_new_and_an_older_version` |
| x | cite-tab-APA (button) | `test_every_control_rest.py::test_small_things_of_the_home_page` |
| x | cite-tab-BibTeX (button) | `test_every_control_home.py::test_app_preferences` and 1 more |
| x | mCancel (button) | `test_every_control_home.py::test_app_preferences` and 3 more |
| x | themeSel (select) | `test_every_control_home.py::test_app_preferences` |
| x | updSwitch (input:checkbox) | `test_every_control_home.py::test_app_preferences` |

### Home: window: Rebuild the blind set with new codes?

| | Control | Checked by |
|---|---|---|
| x | Save and rebuild (button) | `test_every_control_settings.py::test_the_analysis_plan` |
| x | mCancel (button) | `test_every_control_settings.py::test_the_analysis_plan` |

### Home: window: Remove "Demo (simulated worms)" from the list?

| | Control | Checked by |
|---|---|---|
| x | Remove (button) | `test_every_control_home.py::test_the_first_screen_and_the_project_list` |
| x | mCancel (button) | `test_every_control_home.py::test_the_first_screen_and_the_project_list` |

### Home: window: Remove question 1?

| | Control | Checked by |
|---|---|---|
| x | Remove (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` and 2 more |
| x | mCancel (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` |

### Home: window: Replace the other window's settings?

| | Control | Checked by |
|---|---|---|
| x | Replace them (button) | `test_every_control_settings.py::test_another_windows_save_is_not_lost` and 1 more |
| x | mCancel (button) | `test_every_control_settings.py::test_another_windows_save_is_not_lost` |

### Home: window: Save your changes?

| | Control | Checked by |
|---|---|---|
| x | Discard changes (button) | `test_every_control_rest.py::test_the_last_corners` and 6 more |
| x | Save (button) | `test_every_control_settings.py::test_leaving_asks_and_a_wrong_answer_is_said` |
| x | mCancel (button) | `test_every_control_rest.py::test_answers_the_program_gives_badly` and 3 more |

### Home: window: Scan again?

| | Control | Checked by |
|---|---|---|
| x | Scan again (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | mCancel (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 1 more |

### Home: window: Scoring has already started

| | Control | Checked by |
|---|---|---|
| x | Add new imagesRun Scan data first. Existing codes and images stay the  (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | Rebuild, keeping the current codesOnly if settings changed. Takes a wh (button) | `test_every_control_rest.py::test_every_cancel_of_the_steps` |
| x | mCancel (button) | `test_every_control_rest.py::test_every_cancel_of_the_steps` |

### Home: window: Start from a template

| | Control | Checked by |
|---|---|---|
| x | Axon guidanceCall each neuron, then yes/no questions about its axon: d (button) | `test_every_control_settings.py::test_templates_export_and_import` and 1 more |
| x | BlankOne neuron and a seen / not seen call. Add your own questions. (button) | `test_every_control_settings.py::test_templates_export_and_import` |
| x | Counts and positionMarker-positive cells counted on the left and on th (button) | `test_every_control_settings.py::test_templates_export_and_import` |
| x | Dendrite lengthEach neuron seen or not seen, then its dendrite called  (button) | `test_every_control_settings.py::test_templates_export_and_import` |
| x | Fate reporterEach neuron called on, dim or off (categories after Reill (button) | `test_every_control_rest.py::test_the_rest_of_the_criteria` and 1 more |
| x | NeurodegenerationEach neuron seen or not seen, then its dendrite score (button) | `test_every_control_settings.py::test_templates_export_and_import` |
| x | mCancel (button) | `test_every_control_settings.py::test_templates_export_and_import` |

### Home: window: Try a demo

| | Control | Checked by |
|---|---|---|
| x | Real worm images# larval heads with the BAG neurons marked, from Sun a (button) | `test_every_control_home.py::test_the_demo_the_guide_and_open_image` |
| x | Simulated worms# heads with known normal, dim and missing cells. Insta (button) | `test_every_control_home.py::test_the_demo_the_guide_and_open_image` |
| x | mCancel (button) | `test_every_control_settings.py::test_leaving_asks_and_a_wrong_answer_is_said` |

### Home: window: Turn off flat-field correction?

| | Control | Checked by |
|---|---|---|
| x | Turn off (button) | `test_every_control_home.py::test_the_flat_field_card` |
| x | mCancel (button) | `test_every_control_home.py::test_the_flat_field_card` |

### Home: window: Unblind again?

| | Control | Checked by |
|---|---|---|
| x | Unblind (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | mCancel (button) | `test_every_control_rest.py::test_the_last_corners` |

### Home: window: Unblind now?

| | Control | Checked by |
|---|---|---|
| x | Unblind (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` |
| x | Unblind with # scored images (button) | `test_every_control_rest.py::test_every_cancel_of_the_steps` |
| x | mCancel (button) | `test_every_control_home.py::test_the_five_steps_from_scan_to_results` and 1 more |

### Home: window: Update available

| | Control | Checked by |
|---|---|---|
| x | Copy command (button) | `test_every_control_home.py::test_every_update_window` |
| x | I understand the Methods would cite two versions (input:checkbox) | `test_every_control_home.py::test_every_update_window` and 1 more |
| x | Not now (button) | `test_every_control_home.py::test_every_update_window` and 1 more |
| x | Open download page (button) | `test_every_control_home.py::test_every_update_window` |
| x | Skip this version (button) | `test_every_control_home.py::test_every_update_window` |
| x | Update and restart (button) | `test_every_control_home.py::test_every_update_window` |
| x | Update anyway (button) | `test_every_control_home.py::test_every_update_window` |

### Home: window: Update failed

| | Control | Checked by |
|---|---|---|
| x | OK (button) | `test_every_control_home.py::test_every_update_window` |
| x | Open download page (button) | `test_full_pass.py::test_preferences_link_to_the_download_page` |

### Home: window: Use (name) version (version)?

| | Control | Checked by |
|---|---|---|
| x | Replace the criteria (button) | `test_every_control_settings.py::test_templates_export_and_import` |
| x | mCancel (button) | `test_every_control_settings.py::test_templates_export_and_import` |

### Home: window: Which channel?

| | Control | Checked by |
|---|---|---|
| x | GFPThe reporter (button) | `test_every_control_rest.py::test_the_last_corners` |
| x | mCancel (button) | `test_every_control_home.py::test_the_demo_the_guide_and_open_image` |
| x | mCherryChannel # (button) | `test_every_control_home.py::test_the_demo_the_guide_and_open_image` |

### Home: window: config.json cannot be read

| | Control | Checked by |
|---|---|---|
| x | Edit config.json (button) | `test_every_control_settings.py::test_leaving_asks_and_a_wrong_answer_is_said` |
| x | mCancel (button) | `test_every_control_rest.py::test_the_last_of_the_home_page` |

### Home: window: normal

| | Control | Checked by |
|---|---|---|
| x | Choose another (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | Remove (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` |
| x | mCancel (button) | `test_every_control_settings.py::test_every_part_of_the_criteria` |

### Home: window: wormscore is not running

| | Control | Checked by |
|---|---|---|
| x | goneStart (button) | `test_every_control_home.py::test_the_program_goes_away_and_comes_back` |

### Scoring

| | Control | Checked by |
|---|---|---|
| x | General rules (summary) | `test_every_control_rest.py::test_saving_while_something_else_happens` and 1 more |
| x | Keys (summary) | `test_new_look.py::test_around_the_image_there_are_only_black_and_neutral_greys` |
| x | connStart (button) | `test_every_control_rest.py::test_the_connection_while_scoring` |
| x | cv (canvas) | `test_click_a_cell_page.py::test_a_double_click_finds_one_cell_and_leaves_the_view` and 24 more |
| x | loadErrRetry (button) | `test_every_control_scoring.py::test_images_that_do_not_load_say_so_and_can_be_tried_again` |
| x | markTab (button) | `test_click_a_cell_page.py::test_a_double_click_finds_one_cell_and_leaves_the_view` and 27 more |
| x | tab=score (button) | `test_answers_given_on_faint.py::test_an_image_answered_on_faint_opens_on_it_again` and 16 more |

### Scoring: Outline cells

| | Control | Checked by |
|---|---|---|
| x | Remove the Neuron # outline (button) | `test_every_control_scoring.py::test_every_outline_tool_and_leaving_with_unsaved_ones` and 2 more |
| x | Remove the background outline (button) | `test_every_control_rest.py::test_saving_while_something_else_happens` |
| x | Use S# as Neuron # (button) | `test_every_control_rest.py::test_saving_while_something_else_happens` and 8 more |
| x | What is an ROI? (button) | `test_every_control_rest.py::test_saving_while_something_else_happens` and 1 more |
| x | What is suggested spots? (button) | `test_every_control_rest.py::test_saving_while_something_else_happens` and 1 more |
| x | label=Neuron # (button) | `test_click_a_cell_page.py::test_next_image_waits_for_a_cell_that_was_clicked` and 6 more |
| x | label=background (button) | `test_click_a_cell_page.py::test_what_is_not_a_cell_is_said` and 3 more |
| x | nextBtn (button) | `test_click_a_cell_page.py::test_next_image_waits_for_a_cell_that_was_clicked` and 5 more |
| x | saveRois (button) | `test_click_a_cell_page.py::test_next_image_waits_for_a_cell_that_was_clicked` and 14 more |
| x | sugToggle (input:checkbox) | `test_every_control_scoring.py::test_every_outline_tool_and_leaving_with_unsaved_ones` and 1 more |
| x | tool=cell (button) | `test_click_a_cell_page.py::test_a_double_click_finds_one_cell_and_leaves_the_view` and 7 more |
| x | tool=ellipse (button) | `test_click_a_cell_page.py::test_a_double_click_finds_one_cell_and_leaves_the_view` and 3 more |
| x | tool=polygon (button) | `test_click_a_cell_page.py::test_only_the_newest_click_counts` and 3 more |

### Scoring: Score

| | Control | Checked by |
|---|---|---|
| x | Reference image: dim. Zoom out (button) | `test_every_control_scoring.py::test_the_criteria_with_every_kind_of_question` and 1 more |
| x | Reference image: normal. Zoom out (button) | `test_new_look_rest.py::test_small_things_beside_the_image` |
| x | Save score (button) | `test_after_1_30_2.py::test_the_list_says_which_images_to_score_again` and 59 more |
| x | Show the reference image for (each answer) (button) | `test_every_control_scoring.py::test_the_criteria_with_every_kind_of_question` and 2 more |
| x | What each answer means (#) (summary) | `test_every_control_rest.py::test_the_last_corners` and 3 more |
| x | What is a cell body seen? (button) | `test_every_control_scoring.py::test_brightfield_and_every_help_button` and 1 more |
| x | What is a usable image? (button) | `test_every_control_scoring.py::test_brightfield_and_every_help_button` |
| x | What is confidence? (button) | `test_every_control_scoring.py::test_brightfield_and_every_help_button` |
| x | cells_seen (its answers) (input:radio) | `test_after_1_30_2.py::test_leaving_changed_answers_says_what_counts_and_can_be_left_alone` and 58 more |
| x | confidence=fairly sure (input:radio) | `test_new_look.py::test_any_answer_is_taken_back_by_pressing_it_again` and 1 more |
| x | confidence=sure (input:radio) | `test_after_1_30_2.py::test_leaving_changed_answers_says_what_counts_and_can_be_left_alone` and 57 more |
| x | confidence=unsure (input:radio) | `test_every_control_rest.py::test_saving_while_something_else_happens` and 7 more |
| x | flag_edge (its answers) (input:radio) | `test_review_part3_page.py::test_a_drawn_circle_and_outline_are_posted_and_saved_in_image_pixels` and 2 more |
| x | flag_new (its answers) (input:checkbox) | A made-up flag of a later version; the flags that exist are pressed in test_every_control_scoring.py. |
| x | flag_odd (its answers) (input:checkbox) | `test_new_look_rest.py::test_a_button_whose_answer_does_not_come_breaks_nothing` |
| x | flag_repeat (its answers) (input:radio) | `test_review_part3_page.py::test_a_drawn_circle_and_outline_are_posted_and_saved_in_image_pixels` and 2 more |
| x | flag_saturation (its answers) (input:checkbox) | `test_first_day.py::test_a_note_to_confirm_counts_among_the_answers` and 4 more |
| x | flag_streak (its answers) (input:checkbox) | `test_review_part3_page.py::test_a_drawn_circle_and_outline_are_posted_and_saved_in_image_pixels` and 2 more |
| x | n#_call (its answers) (input:radio) | `test_after_1_30_2.py::test_a_double_click_chooses_an_answer_and_a_second_press_takes_it_back` and 73 more |
| x | n#_side=left (input:radio) | `test_every_control_scoring.py::test_every_answer_every_refusal_and_the_last_image` and 1 more |
| x | n#_side=right (input:radio) | `test_every_control_scoring.py::test_every_answer_every_refusal_and_the_last_image` and 2 more |
| x | n#_side=unknown (input:radio) | `test_new_look.py::test_a_side_is_taken_back_by_pressing_it_again_and_is_saved_as_before` |
| x | nextBtn (button) | `test_after_1_30_2.py::test_leaving_changed_answers_says_what_counts_and_can_be_left_alone` and 14 more |
| x | notes (textarea) | `test_answers_given_on_faint.py::test_an_image_answered_on_faint_opens_on_it_again` and 13 more |
| x | reasonSelect (select) | `test_every_control_scoring.py::test_every_answer_every_refusal_and_the_last_image` and 7 more |
| x | the answer to a question asked for each neuron (input:radio) | `test_every_control_scoring.py::test_every_answer_every_refusal_and_the_last_image` and 12 more |
| x | the answer to a question asked for each neuron (select) | `test_every_control_scoring.py::test_the_criteria_with_every_kind_of_question` |
| x | the answer to a question asked for the left side (input:radio) | `test_every_control_scoring.py::test_the_criteria_with_every_kind_of_question` and 8 more |
| x | the answer to a question asked for the left side (select) | `test_every_control_scoring.py::test_the_criteria_with_every_kind_of_question` |
| x | the answer to a question asked for the right side (input:radio) | `test_review_part3_page.py::test_a_drawn_circle_and_outline_are_posted_and_saved_in_image_pixels` and 7 more |
| x | the answer to a question asked for the right side (select) | `test_every_control_scoring.py::test_the_criteria_with_every_kind_of_question` |
| x | the answer to a question asked once per animal (input:radio) | `test_every_control_scoring.py::test_the_criteria_with_every_kind_of_question` and 8 more |
| x | the answer to a question asked once per animal (select) | `test_review_part3_page.py::test_a_drawn_circle_and_outline_are_posted_and_saved_in_image_pixels` and 15 more |
| x | usable=no (input:radio) | `test_every_control_scoring.py::test_every_answer_every_refusal_and_the_last_image` and 10 more |
| x | usable=yes (input:radio) | `test_after_1_30_2.py::test_leaving_changed_answers_says_what_counts_and_can_be_left_alone` and 66 more |

### Scoring: list

| | Control | Checked by |
|---|---|---|
| x | an image in the list (button) | `test_click_a_cell_page.py::test_one_click_outlines_a_cell_and_save_keeps_it` and 5 more |

### Scoring: p-top

| | Control | Checked by |
|---|---|---|
| x | aheadBtn (button) | `test_every_control_scoring.py::test_every_answer_every_refusal_and_the_last_image` and 1 more |
| x | allBtn (button) | `test_click_a_cell_page.py::test_one_click_outlines_a_cell_and_save_keeps_it` and 9 more |
| x | backBtn (button) | `test_new_look.py::test_the_way_back_to_the_project` and 1 more |
| x | prevBtn (button) | `test_every_control_scoring.py::test_every_answer_every_refusal_and_the_last_image` and 2 more |

### Scoring: toolbar

| | Control | Checked by |
|---|---|---|
| x | What is Standard and Enhanced? (button) | `test_production_pass_2.py::test_browse_says_what_it_records_and_how_enhanced_is_set` and 3 more |
| x | What is Standard, Enhanced and Extra bright? (button) | `test_every_control_scoring.py::test_brightfield_and_every_help_button` and 3 more |
| x | aSlider (input:range) | `test_every_control_rest.py::test_neuropals_four_channels_are_drawn_and_turned` and 2 more |
| x | bfToggle (input:checkbox) | `test_every_control_scoring.py::test_brightfield_and_every_help_button` |
| x | chan=both (button) | `test_click_a_cell_page.py::test_planes_and_the_identity_channel_are_what_is_asked_for` and 2 more |
| x | chan=identity (button) | `test_click_a_cell_page.py::test_planes_and_the_identity_channel_are_what_is_asked_for` and 2 more |
| x | chan=reporter (button) | `test_click_a_cell_page.py::test_planes_and_the_identity_channel_are_what_is_asked_for` and 1 more |
| x | range=enhanced (button) | `test_answers_given_on_faint.py::test_an_image_answered_on_faint_opens_on_it_again` and 22 more |
| x | range=faint (button) | `test_answers_given_on_faint.py::test_an_image_answered_on_faint_opens_on_it_again` and 3 more |
| x | range=full (button) | `test_answers_given_on_faint.py::test_an_image_answered_on_faint_opens_on_it_again` and 3 more |
| x | tSlider (input:range) | `test_every_control_rest.py::test_neuropals_four_channels_are_drawn_and_turned` and 1 more |
| x | view#d (button) | `test_click_a_cell_page.py::test_planes_and_the_identity_channel_are_what_is_asked_for` and 4 more |
| x | view=mip (button) | `test_click_a_cell_page.py::test_planes_and_the_identity_channel_are_what_is_asked_for` and 4 more |
| x | view=plane (button) | `test_click_a_cell_page.py::test_planes_and_the_identity_channel_are_what_is_asked_for` and 4 more |
| x | zSlider (input:range) | `test_click_a_cell_page.py::test_planes_and_the_identity_channel_are_what_is_asked_for` and 3 more |
| x | zoom=# (button) | `test_every_control_scoring.py::test_every_view_button_slider_and_key` and 1 more |

### Scoring: window: Leave without keeping your answers?

| | Control | Checked by |
|---|---|---|
| x | leaveGo (button) | `test_every_control_rest.py::test_saving_while_something_else_happens` |
| x | leaveStay (button) | `test_every_control_rest.py::test_saving_while_something_else_happens` and 5 more |

### Scoring: window: Leave without saving the outlines?

| | Control | Checked by |
|---|---|---|
| x | leaveGo (button) | `test_every_control_scoring.py::test_every_outline_tool_and_leaving_with_unsaved_ones` and 1 more |
| x | leaveStay (button) | `test_click_a_cell_page.py::test_next_image_waits_for_a_cell_that_was_clicked` and 3 more |

### Scoring: window: Replace the other window's outlines?

| | Control | Checked by |
|---|---|---|
| x | leaveGo (button) | `test_scoring_page.py::test_two_windows_that_save_outlines_one_after_the_other_both_say_so` |
| x | leaveStay (button) | `test_scoring_page.py::test_two_windows_that_save_outlines_one_after_the_other_both_say_so` |

### Scoring: window: Save this score first?

| | Control | Checked by |
|---|---|---|
| x | leaveGo (button) | `test_first_day.py::test_an_answered_image_is_not_left_unsaved_without_a_word` |
| x | leaveHere (button) | `test_after_1_30_2.py::test_leaving_changed_answers_says_what_counts_and_can_be_left_alone` |
| x | leaveStay (button) | `test_after_1_30_2.py::test_leaving_changed_answers_says_what_counts_and_can_be_left_alone` and 1 more |

### Scoring: window: Save your changes first?

| | Control | Checked by |
|---|---|---|
| x | leaveGo (button) | `test_after_1_30_2.py::test_leaving_changed_answers_says_what_counts_and_can_be_left_alone` and 3 more |
| x | leaveHere (button) | `test_after_1_30_2.py::test_leaving_changed_answers_says_what_counts_and_can_be_left_alone` |
| x | leaveStay (button) | `test_after_1_30_2.py::test_leaving_changed_answers_says_what_counts_and_can_be_left_alone` and 1 more |

### Scoring: window: The images were built again

| | Control | Checked by |
|---|---|---|
| x | leaveGo (button) | `test_tab_left_open_page.py::test_answers_never_go_to_another_picture` |
| x | leaveStay (button) | `test_tab_left_open_page.py::test_answers_never_go_to_another_picture` |

### Scoring: window: The neurons changed

| | Control | Checked by |
|---|---|---|
| x | leaveGo (button) | `test_tab_left_open_page.py::test_a_page_whose_neurons_are_not_known_says_so_and_keeps_nothing` |
| x | leaveStay (button) | `test_tab_left_open_page.py::test_a_page_whose_neurons_are_not_known_says_so_and_keeps_nothing` |

### Scoring: window: The project changed

| | Control | Checked by |
|---|---|---|
| x | leaveGo (button) | `test_tab_left_open_page.py::test_what_was_not_saved_is_left_behind_when_the_scorer_says_so` |
| x | leaveStay (button) | `test_after_1_30_2.py::test_the_open_scoring_window_goes_on_with_the_new_criteria` and 3 more |

## Code no test runs, and why

| Where | What | Why |
|---|---|---|
| `home.js:6` | in (the script itself): ? "Cmd" | The Mac's name of the Ctrl key: the Mac app's own run on GitHub (mac-ui.yml). |
| `home.js:293` | in keepPlace: : { name: null } | A guard for a keyboard focus on something without a name; every control has one (tests/pagewalk.py). Read, not run. |
| `home.js:315` | in , had.selectionDirection] : null; return =>: catch { /* not a text box */ } | A guard for a kind of box the page does not have. Read, not run. |
| `home.js:320` | in , had.selectionDirection] : null; return =>: ? { top: 0, bottom: innerHeight } | For a layout where the whole window scrolls; the page's middle part always does. Read, not run. |
| `home.js:1407` | .append(pick); pick.click(); setTimeout( => | Takes an unused file box off the page after a minute; no test waits that long. Read, not run. |
| `home.js:2362` | i/update", { action: "dismiss" }).catch( => | The program goes away in the moment an update is confirmed; nothing is shown. Read, not run. |
| `home.js:2508` | nst now = await api("/api/state").catch( => | The program goes away between two requests; the lost-connection window follows, which is tested. Read, not run. |

