"""Project configuration.

A project is a folder holding config.json plus everything wormscore writes
(outputs/, blind/, key/, scoring/, log.md). Every analysis parameter lives in
config.json; anything left out falls back to DEFAULTS below. Each run copies the
full, merged configuration into log.md so the analysis can be repeated.
"""
import copy
import fnmatch
import json
import re
from functools import lru_cache
from pathlib import Path

DEFAULTS = {
    "project_name": "Untitled project",

    # Folders of images. path = where the files are read from (ideally a read-only copy);
    # original_path = where they first came from, recorded in the key for traceability.
    # genotypes: first matching pattern (on the path relative to the source folder) wins.
    # exclude (optional): [{"match": pattern, "reason": text}]; matching images are left out of
    # the blind set and listed in outputs/excluded.csv with the reason.
    # note (optional): a label such as "collected by others" shown with an asterisk next to
    # this source in the results tables.
    # imagej_tiff (optional): read ImageJ hyperstack TIFFs in this source. They carry no dye or laser
    # metadata, so give the channel order, for example {"channels": ["marker", "brightfield"]}
    # ("marker", "brightfield" or "other"), and optionally "objective" (e.g. "60x/1.4 oil") and
    # "system" (the microscope). Without it, ImageJ TIFFs are listed but not used.
    "sources": [],

    # Which channel is the reporter. Identified from metadata only, never guessed.
    # emission_nm (optional): [low, high]; a channel whose recorded emission wavelength (Nikon,
    # Olympus FluoView) falls in this range also counts as the marker, e.g. [500, 550] for GFP.
    # preset (optional): a fluorescent protein from PRESETS below ("mCherry", "YFP", ...). It fills
    # in every other field; any field given next to it overrides the preset's value. Without a
    # preset these GFP settings are used, exactly as in earlier versions.
    "marker": {
        "label": "GFP",
        "excitation_nm": [488],
        "emission_band_start_nm": [490, 530],
        "dye_names": ["EGFP", "GFP", "Leica/EGFP", "sfGFP", "mEGFP"],
        "channel_name_prefixes": ["GFP", "EGFP"],
        "leica_lut": "Green",
    },
    "brightfield_channel_names": ["BF", "Brightfield", "DIC", "Trans", "T-PMT", "T PMT", "TL"],

    # Optional second marker that shows where the cell is, independently of the reporter being
    # scored (for example a pan-neuronal or cell-identity mCherry). Same fields as "marker",
    # usually just {"preset": "mCherry"}. When set:
    #   - the scoring page can show the reporter, the identity channel or both;
    #   - suggested cells are found on the identity channel, and the reporter is measured there,
    #     so a dim or missing reporter cell is still found (spots_from: "identity"; set
    #     "reporter" to find them on the reporter as before);
    #   - required (default true): an image without an identity channel is left out of the blind
    #     set with the reason in outputs/excluded.csv; false keeps it, scored on the reporter alone.
    # Left out (null), nothing changes.
    "identity": None,

    "inclusion": {
        "min_objective_magnification": 40,
        "min_z_extent_um": 9.0,
        "max_time_points": 1,
        "same_field_tolerance_um": 5.0,
    },
    # For byte-identical copies of an image, keep the one whose path contains the first
    # matching text here; otherwise the one that has a code, otherwise the shortest path.
    "duplicate_preference": [],

    "display": {
        "display_um_per_px": 0.20,
        "frame_px": 940,
        "brightfield_contrast_percentiles": [1, 99],
        # Identity channel only (display, never measured): each image from the median of its
        # projection to this high percentile, so its brightness cannot hint at the genotype.
        "identity_contrast_percentiles": [50, 99.9],
    },
    # Highest value each microscope can record, by system name. Missing systems use the
    # bit depth from the file metadata (255 for 8-bit, 65535 for 16-bit).
    "saturation_value": {},

    "measurement": {
        "median_filter_px": 3,
        "smooth_um": 1.5,
        "min_separation_um": 6.0,
        "spot_ring_um": [6.0, 10.0],
        "max_radius_um": 8.0,
        "min_object_area_um2": 4.0,
        "n_candidates": 4,
        "background_ring_gap_um": 2.0,
        "background_ring_width_um": 4.0,
        "streak_jump_fraction": 0.04,
        "other_channel_qc": True,
    },

    "scoring": {
        "neurons": ["Neuron 1", "Neuron 2"],
        "calls": ["normal", "dim", "missing"],
        "defect_calls": ["dim", "missing"],
        "sides": ["left", "right"],
        "count_question": {"label": "Marker-positive cell bodies seen", "options": ["0", "1", "2", "3+"]},
        # neuron_questions: [{"id", "label", "options"}], asked for each neuron. Optional (1.3.0, set by
        # the score form builder): "required": true, and "skip_when_calls": calls for which the question
        # is hidden and left empty (it must match not_visible_calls of the outcome that uses it).
        "neuron_questions": [],
        "unusable_reasons": [
            "wrong region of the animal",
            "out of focus or moving",
            "wrong stage",
            "looks like a different marker",
            "damaged animal",
            "other (see notes)",
        ],
        "rules": [
            "Normal: cell body clearly visible at the expected brightness.",
            "Dim: visible but weaker than controls imaged at the same settings.",
            "Missing: no cell body in any plane.",
            "Score each neuron separately. The animal is the unit for statistics.",
        ],
    },

    # reference_genotype: the control that each other genotype is tested against (Fisher's
    # exact, within each microscope). Empty: every pair of genotypes is tested.
    # question_outcomes (optional): tables built from the per-neuron questions, for example
    #   {"name": "process defect", "questions": ["q1", "q2"], "defect_answers": ["no"],
    #    "unclear_answers": ["can't tell"], "unclear": "exclude_neuron", "not_visible_calls": ["missing"]}
    # A neuron is defective if any listed question has a defect answer. Neurons whose call is in
    # not_visible_calls are not assessed; animals with no assessed neuron are left out.
    # unclear: "exclude_neuron" drops a neuron with an unclear answer, "exclude_animal" drops the animal.
    # interaction (optional): {"single_a": genotype, "single_b": genotype, "double": genotype,
    #   "model": "product" | "additive" | "min", "outcome": "calls" or a question_outcomes name,
    #   "test": "binomial" (default) | "likelihood_ratio"}. The binomial test treats the singles'
    #   shares as exact, so with small groups it finds an interaction too often when there is none;
    #   likelihood_ratio fits all three genotypes and allows for that (recommended for new projects).
    # Chosen before scoring; prepare records it in log.md and unblinding tests only that model.
    # secondary_defect_calls (optional): a second "affected" definition (for example dim or
    #   missing), reported with 95% intervals within each microscope only; tested (Fisher's
    #   exact, within one microscope) only if test_secondary is true.
    # allow_cross_microscope (optional): measures ("calls" or a question_outcomes name) whose
    #   tests may compare genotypes imaged on different microscopes; animals of each genotype
    #   are then pooled over microscopes and every table says which microscopes contributed.
    # alternative: "two-sided" (default), "greater" or "less" for the binomial and Fisher tests.
    #   One-sided Fisher tests need comparisons, which give the direction (genotype_a vs _b).
    # comparisons (optional): the planned [genotype_a, genotype_b] pairs for Fisher's exact
    #   tests; Bonferroni counts only these.
    # These settings and the interaction test form the analysis plan: prepare records it in
    # log.md, and unblinding runs no test if it changed after the first score was saved.
    # dim_cutoff_sd (optional): a measured line for checking calls at unblinding. A drawn region is
    #   "above the cutoff" if its background-subtracted mean in the sharpest plane is at least this
    #   many times the background noise (robust SD of the ring). Calls are never changed by it.
    #   Part of the analysis plan; 0 = off.
    # primary_outcome (optional, 1.3.0): "calls" or a question_outcomes name, named before scoring;
    #   the results label it primary and every other test secondary. Part of the analysis plan.
    # rank_outcomes (optional, 1.4.0; not in these defaults so older plans still match): ordered
    #   scale and count questions (scoring.neuron_questions or scoring.animal_questions with
    #   "type": "scale" or "count"), each reduced to one value per animal and compared with the
    #   Mann-Whitney test (permutation p). See ranks.py:
    #   [{"name", "question", "rollup": "worst" | "mean" (scale), "sum" | "mean_per_neuron" (count),
    #     "cutoff" (optional), "unclear_answers": ["can't tell"], "unclear": "exclude_neuron"}]
    # scoring.animal_questions (optional, 1.4.0): questions asked once per image instead of for each
    #   neuron, saved as a_<id>; usable in question_outcomes (not mixed with neuron questions) and
    #   rank_outcomes.
    # scoring.side_questions (optional, 1.14.0): questions asked for the left and for the right side of
    #   the animal, saved as left_<id> and right_<id>; usable in question_outcomes (each side is assessed
    #   like a neuron; not mixed with other questions) and rank_outcomes (rolled up over the two sides).
    # scoring.count_question with "options": [] (1.14.0, set by the builder) asks no count per image.
    # cross_microscope_reason and methods_notes (optional) only add text to methods_text.md.
    "unblinding": {"min_scored_worms": 30, "reference_genotype": "", "question_outcomes": [],
                   "interaction": {}, "secondary_defect_calls": [], "test_secondary": False,
                   "allow_cross_microscope": [], "alternative": "two-sided", "comparisons": [],
                   "dim_cutoff_sd": 0, "cross_microscope_reason": "", "methods_notes": []},

    # Hidden repeats: this share of each genotype's images (at least one) is shown a second time
    # under a new code, mixed in with the rest, to measure how consistently one person scores.
    # Repeats are never counted in results; unblinding compares them with their originals. 0 = off.
    # Optional: "extra_statistics": true adds a 95% bootstrap interval for kappa, PABAK and Gwet's AC1
    # (useful when most animals get the same answer, where kappa can be low despite high agreement);
    # "call_weights": "linear" (default), "quadratic" or "none" (for calls that are not ordered).
    "reliability": {"repeat_fraction": 0.0},

    # Used only for the Methods text written at unblinding. Left empty, it says [name].
    # imager_knew_genotype: "yes", "no" or "" (unknown).
    "blinding": {"coded_by": "", "scored_by": "", "imager_knew_genotype": ""},
}


# Fluorescent protein presets for "marker" and "identity". Values follow FPbase peaks (excitation /
# emission): EGFP 488/507, mNeonGreen 506/517, EYFP 513/527, mCherry 587/610, TagRFP-T 555/584,
# mScarlet-I 569/593, mKate2 588/633, mTagBFP2 399/454.
#   excitation_nm: laser lines that excite it, as recorded in metadata;
#   emission_band_start_nm: [low, high] for where a Leica detection band starts;
#   emission_nm: [low, high] for a recorded emission wavelength (Nikon, Olympus);
#   dye_names / channel_name_prefixes: names microscopes write for it;
#   color: how it is drawn on the scoring page (red, green, blue, 0 to 1).
# GFP is exactly the settings used before presets existed (no emission_nm), so GFP projects build
# the same blind set as before.
# The fluorophore names the presets learned in 1.26.20, found in real files or common in worm work; files
# read as 1.26.19 read them (readers.as_before) do not know them.
DYE_NAMES_1_26_20 = frozenset({"sfGFP", "mEGFP", "mCitrine", "Leica/mCitrine", "TagYFP", "TaYFP", "wrmScarlet"})

PRESETS = {
    "GFP": {"label": "GFP", "excitation_nm": [488], "emission_band_start_nm": [490, 530],
            "dye_names": ["EGFP", "GFP", "Leica/EGFP", "sfGFP", "mEGFP"], "channel_name_prefixes": ["GFP", "EGFP"],
            "leica_lut": "Green", "color": [0, 1, 0]},
    "mNeonGreen": {"label": "mNeonGreen", "excitation_nm": [488, 505, 506], "emission_band_start_nm": [495, 535],
                   "emission_nm": [505, 545], "dye_names": ["mNeonGreen", "mNG", "Leica/mNeonGreen"],
                   "channel_name_prefixes": ["mNeonGreen", "mNG"], "leica_lut": None, "color": [0, 1, 0]},
    "YFP": {"label": "YFP", "excitation_nm": [514, 515], "emission_band_start_nm": [515, 545],
            "emission_nm": [520, 555], "dye_names": ["EYFP", "YFP", "Venus", "mVenus", "Citrine", "Leica/EYFP",
                          "mCitrine", "Leica/mCitrine", "TagYFP", "TaYFP"],
            "channel_name_prefixes": ["YFP", "EYFP", "Venus"], "leica_lut": None, "color": [1, 1, 0]},
    "mCherry": {"label": "mCherry", "excitation_nm": [561, 587, 594], "emission_band_start_nm": [575, 625],
                "emission_nm": [595, 645], "dye_names": ["mCherry", "mCherry2", "Leica/mCherry"],
                "channel_name_prefixes": ["mCherry"], "leica_lut": None, "color": [1, 0, 1]},
    "TagRFP": {"label": "TagRFP", "excitation_nm": [555, 561], "emission_band_start_nm": [560, 600],
               "emission_nm": [570, 605], "dye_names": ["TagRFP", "TagRFP-T", "tagRFP", "Leica/TagRFP"],
               "channel_name_prefixes": ["TagRFP"], "leica_lut": None, "color": [1, 0, 1]},
    "mScarlet": {"label": "mScarlet", "excitation_nm": [561, 569], "emission_band_start_nm": [565, 610],
                 "emission_nm": [580, 625], "dye_names": ["mScarlet", "mScarlet-I", "mScarlet3", "Leica/mScarlet", "wrmScarlet"],
                 "channel_name_prefixes": ["mScarlet"], "leica_lut": None, "color": [1, 0, 1]},
    "mKate2": {"label": "mKate2", "excitation_nm": [561, 588, 594], "emission_band_start_nm": [590, 650],
               "emission_nm": [615, 675], "dye_names": ["mKate2", "Leica/mKate2"],
               "channel_name_prefixes": ["mKate"], "leica_lut": None, "color": [1, 0, 1]},
    # 1.23.0, for NeuroPAL: CyOFP1 is excited at 488 nm like GFP; as an extra identity channel it only
    # claims a channel the reporter did not (the reporter wins by its dye name, as before).
    "CyOFP1": {"label": "CyOFP1", "excitation_nm": [488], "emission_band_start_nm": [560, 600],
               "emission_nm": [570, 610], "dye_names": ["CyOFP1", "CyOFP"], "channel_name_prefixes": ["CyOFP"],
               "leica_lut": None, "color": [1, 0.6, 0]},
    "mNeptune2.5": {"label": "mNeptune2.5", "excitation_nm": [594, 600, 633, 640], "emission_band_start_nm": [640, 690],
                    "emission_nm": [640, 700], "dye_names": ["mNeptune2.5", "mNeptune2", "mNeptune"],
                    "channel_name_prefixes": ["mNeptune"], "leica_lut": None, "color": [1, 0, 0]},
    "BFP": {"label": "BFP", "excitation_nm": [402, 405], "emission_band_start_nm": [410, 460],
            "emission_nm": [430, 485], "dye_names": ["TagBFP", "mTagBFP2", "EBFP2", "BFP", "Leica/TagBFP"],
            "channel_name_prefixes": ["BFP", "TagBFP"], "leica_lut": None, "color": [0, 0.6, 1]},
}
MARKER_KEYS = ("label", "excitation_nm", "emission_band_start_nm", "emission_nm", "dye_names",
               "channel_name_prefixes", "leica_lut", "color")
IDENTITY_KEYS = MARKER_KEYS + ("preset", "spots_from", "required")
SPOTS_FROM = ("identity", "reporter")


def preset_names():
    return ", ".join(PRESETS)


def _preset(name, where):
    """The preset of that name (case does not matter), or a plain error naming the choices."""
    for k, v in PRESETS.items():
        if k.lower() == str(name).lower():
            return copy.deepcopy(v)
    raise SystemExit(f"{where}.preset {name!r} is not known. Choose one of: {preset_names()}.")


def resolve_marker(raw, where="marker"):
    """Marker settings from what config.json gives: a preset filled in, then any field given next
    to it. Without a preset, the given fields over the GFP defaults (as before presets existed)."""
    raw = dict(raw or {})
    if raw.get("preset"):
        out = _preset(raw["preset"], where)
        out["preset"] = PRESETS[next(k for k in PRESETS if k.lower() == str(raw["preset"]).lower())]["label"]
    else:
        out = copy.deepcopy(DEFAULTS["marker"])
    for k, v in raw.items():
        if k != "preset":
            out[k] = v
    return out


# NeuroPAL (Yemini et al. 2021): four landmark fluorophores shown together. TagRFP-T (pan-neuronal) is the
# primary identity channel, where suggested cells are found; the other three are shown with it, never measured.
NEUROPAL = [{"preset": "TagRFP", "label": "NeuroPAL", "color": [1, 1, 1]},
            {"preset": "mNeptune2.5", "color": [1, 0, 0]},
            {"preset": "CyOFP1", "color": [0, 1, 0]},
            {"preset": "BFP", "label": "mTagBFP2", "color": [0, 0, 1]}]
MAX_IDENTITY = 4


def identity_entries(raw):
    """The identity channels config.json asks for, as a list (first = primary), or [] for none.
    identity may be one entry (as before), a list of entries, or {"preset": "NeuroPAL"}."""
    if not raw:
        return []
    if isinstance(raw, dict) and str(raw.get("preset", "")).lower() == "neuropal":
        return [dict(NEUROPAL[0], **{k: v for k, v in raw.items() if k != "preset"})] + [dict(x) for x in NEUROPAL[1:]]
    if isinstance(raw, list):
        if not raw or len(raw) > MAX_IDENTITY or not all(isinstance(x, dict) for x in raw):
            raise SystemExit(f"identity: give 1 to {MAX_IDENTITY} channels, each like {{\"preset\": \"mCherry\"}}.")
        return raw
    return [raw]


def apply_identity(cfg, raw):
    """cfg["identity"] = the primary channel (or None); cfg["identity_extra"] = the others, set only when
    there are any, so the merged settings of every other project stay exactly as before."""
    items = identity_entries(raw)
    cfg["identity"] = resolve_identity(items[0]) if items else None
    cfg.pop("identity_extra", None)
    if len(items) > 1:
        cfg["identity_extra"] = [resolve_identity(x) for x in items[1:]]
    return cfg


def resolve_identity(raw):
    """Identity-channel settings with defaults filled in, or None if none is configured."""
    if not raw:
        return None
    if not isinstance(raw, dict):
        raise SystemExit('identity must be an object, for example {"preset": "mCherry"}.')
    if not raw.get("preset") and not (raw.get("dye_names") or raw.get("excitation_nm") or raw.get("emission_nm")):
        raise SystemExit('identity needs a "preset" (for example "mCherry") or its own channel rules '
                         '(dye_names, excitation_nm, emission_band_start_nm or emission_nm).')
    base = _preset(raw["preset"], "identity") if raw.get("preset") else \
        {"label": "Identity", "excitation_nm": [], "emission_band_start_nm": [0, 0], "dye_names": [],
         "channel_name_prefixes": [], "leica_lut": None, "color": [1, 0, 1]}
    if raw.get("preset"):
        base["preset"] = base["label"]
    out = {**base, "spots_from": "identity", "required": True}
    for k, v in raw.items():
        if k != "preset":
            out[k] = v
    return out


def marker_color(cfg):
    """The reporter's drawing color (red, green, blue, 0 to 1); green unless set."""
    return list(cfg["marker"].get("color") or [0, 1, 0])


def identity_color(cfg):
    """The identity channel's color, changed to a contrasting one if it would match the reporter's,
    so the two can be told apart when shown together."""
    ident = cfg.get("identity")
    if not ident:
        return None
    col = list(ident.get("color") or [1, 0, 1])
    if col == marker_color(cfg):
        col = [0, 1, 0] if col == [1, 0, 1] else [1, 0, 1]
    return col


def merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    return out


def load(project):
    path = Path(project) / "config.json"
    if not path.exists():
        raise FileNotFoundError(f"No config.json in {project}. Run 'wormscore init {project}' first.")
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    cfg = merge(DEFAULTS, raw)
    # Marker and identity are not merged field by field: a preset replaces the GFP defaults as a
    # whole, so an mCherry marker never keeps GFP's laser line or dye names.
    if isinstance(raw.get("marker"), dict) and raw["marker"].get("preset"):
        cfg["marker"] = resolve_marker(raw["marker"])
    return apply_identity(cfg, raw.get("identity"))


def minimum_set(project):
    """Whether this project's config.json sets the number of scored images Unblind asks for, or it is
    wormscore's own default: what is said to the user must not call a default their plan."""
    try:
        raw = json.loads((Path(project) / "config.json").read_text(encoding="utf-8"))
        return "min_scored_worms" in (raw.get("unblinding") or {})
    except (OSError, ValueError, AttributeError):
        return False


def minimum_said(project, need, coded):
    """The minimum as a sentence part: "the project plan says at least 5", or wormscore's own number, which is
    every image when there are fewer."""
    if minimum_set(project):
        return f"the project plan says at least {need}"
    return f"wormscore asks for at least {min(need, coded) if coded else need}"


BRACKETS = re.compile(r"\[([^\[\]]*)\]")


def _bracket_readings(before, inside):
    """How one [...] of a rule is read: as itself, as a set of letters ([12], [a-c], [!0-9]), or as both."""
    left = re.sub(r"[A-Za-z0-9]-[A-Za-z0-9]", "", inside.removeprefix("!"))      # what is not a range
    if inside and not re.search(r"[A-Za-z*?]", left):
        return ("set",)                                     # digits, ranges and separators only
    if re.search(r"(?<![A-Z])(Ex|Is|Si|Ti)\d*$", before):
        return ("itself",)                                  # a transgene: egSi1[...], Ex[...]
    if re.search(r"[^A-Za-z0-9]", left) and re.search(r"[A-Za-z0-9]{3}|[*?]", inside):
        return ("itself",)                                  # a name with ::, spaces, +: never a set of letters
    return ("set", "itself")


@lru_cache(maxsize=512)
def _patterns(pattern):
    """The pattern as fnmatch reads it, once for each reading of its brackets."""
    out, last = [""], 0
    for m in BRACKETS.finditer(pattern):
        both = {"set": m.group(), "itself": f"[[]{m.group(1)}]"}
        out = [o + pattern[last:m.start()] + both[r] for o in out for r in _bracket_readings(pattern[:m.start()], m.group(1))]
        last = m.end()
        if len(out) > 64:
            out = out[:64]
    return tuple(o + pattern[last:] for o in out)


def matches(pattern, rel_path):
    """* and ? stand for any text or letter. A transgene's square brackets match themselves only: read as a set of
    letters, *Ex[flp-17p::GFP]* also took "Experiment 1/w1.tif" and gave wild-type images the transgene's genotype.
    A set such as [12] or [a-c] is still a set, and a word that could be either ([ab]) matches both ways."""
    rel = rel_path.replace("\\", "/")
    return any(fnmatch.fnmatch(x, p) for p in _patterns(pattern) for x in (rel, Path(rel).name))


def neuron_order(cfg):
    """How the scoring criteria tell the neurons apart (scoring.neuron_order, optional), or ""."""
    said = cfg["scoring"].get("neuron_order")
    return said.strip() if isinstance(said, str) else ""


def only_numbered(cfg):
    """True when the neurons' names differ only by a number (Neuron 1, Neuron 2) and the criteria do not say which
    is which: the numbers are then the order the scorer chose."""
    names = cfg["scoring"]["neurons"]
    return len(names) > 1 and not neuron_order(cfg) and len({re.sub(r"\s*\d+$", "", n) for n in names}) == 1 \
        and all(re.search(r"\d$", n) for n in names)


def genotype_for(source, rel_path):
    for rule in source.get("genotypes", []):
        if matches(rule["match"], rel_path):
            return rule["genotype"]
    return source.get("default_genotype", "UNKNOWN")


def exclude_rule_for(cfg, source_name, rel_path):
    """The config exclude rule matching this image, or None."""
    for src in cfg["sources"]:
        if src.get("name") == source_name:
            for rule in src.get("exclude", []):
                if matches(rule["match"], rel_path):
                    return rule
    return None


# Review of 1.26.31: the exclusion rules as log.md records them at the first score, each in-app folder change and
# each unblinding, so unblinding can say when a rule that left out coded images was added.
EXCLUDE_LOG = "Exclusion rules in config.json: "


def exclude_record(cfg):
    """{folder name: [match, ...]} of the exclusion rules, as a JSON string."""
    import json
    return json.dumps({s.get("name"): sorted(r["match"] for r in s["exclude"])
                       for s in cfg["sources"] if s.get("exclude")}, sort_keys=True)


INTERACTION_MODELS = ("product", "additive", "min")
INTERACTION_TESTS = ("binomial", "likelihood_ratio")


def interaction(cfg):
    """The interaction test settings with defaults filled in, or {} if none is configured."""
    ia = cfg["unblinding"]["interaction"]
    return {"model": "product", "outcome": "calls", "expected_direction": "", **ia} if ia else {}


ALTERNATIVES = ("two-sided", "greater", "less")
PLAN_KEYS = ("secondary_defect_calls", "test_secondary", "allow_cross_microscope", "alternative", "comparisons",
             "question_outcomes")


def analysis_plan(cfg):
    """Everything that decides which tests run, or {} if only defaults are used (then nothing
    is recorded or locked)."""
    un = cfg["unblinding"]
    plan = {k: un[k] for k in PLAN_KEYS} | {"interaction": interaction(cfg),
                                            "defect_calls": cfg["scoring"]["defect_calls"]}
    if un["dim_cutoff_sd"]:      # only when set, so plans recorded before it existed still match
        plan["dim_cutoff_sd"] = un["dim_cutoff_sd"]
    if un.get("primary_outcome"):        # 1.3.0; same rule
        plan["primary_outcome"] = un["primary_outcome"]
    if un.get("rank_outcomes"):          # 1.4.0; same rule
        plan["rank_outcomes"] = un["rank_outcomes"]
    used = un["secondary_defect_calls"] or un["allow_cross_microscope"] or un["comparisons"] \
        or un["alternative"] != "two-sided" or un["interaction"] or un["question_outcomes"] or un["dim_cutoff_sd"] \
        or un.get("primary_outcome") or un.get("rank_outcomes")
    return plan if used else {}


def duplicate_rank(cfg, rel_path, coded=False):
    """How to choose among copies of one image: the copy whose path (inside its folder) contains the earliest
    duplicate_preference text, then the one that has a code, then the shortest path. Review of 1.26.31: Scan data took any matching text
    and Build the earliest, so they could keep different copies. A copy with a shorter path made the coded file "missing"."""
    prefs = cfg["duplicate_preference"]
    first = next((i for i, t in enumerate(prefs) if t in rel_path), len(prefs))
    return first, not coded, len(rel_path), rel_path


def identity_extra_page(cfg):
    """The extra identity channels' labels and colours, as the scoring and Browse pages read them ({} without)."""
    if not cfg.get("identity_extra"):
        return {}
    return {"identity_extra": [{"label": x["label"], "color": list(x.get("color") or [1, 1, 1])}
                               for x in cfg["identity_extra"]]}


def dim_cutoff(cfg):
    return cfg["unblinding"]["dim_cutoff_sd"] or 0


def repeat_fraction(cfg):
    return cfg["reliability"]["repeat_fraction"] or 0


def check(cfg):
    """Stop with a plain message if the optional results settings do not fit the scoring setup."""
    un, sc = cfg["unblinding"], cfg["scoring"]
    scope = {q.get("id"): "neuron" for q in sc["neuron_questions"] if isinstance(q, dict)}
    for where in ("animal", "side"):
        scope.update({q.get("id"): where for q in sc.get(f"{where}_questions") or [] if isinstance(q, dict)})
    questions = {q["id"]: q for q in sc["neuron_questions"]}
    for where in ("animal", "side"):
        questions.update({q["id"]: q for q in sc.get(f"{where}_questions") or [] if isinstance(q, dict) and "id" in q})
    names = []
    for oc in un["question_outcomes"]:
        name = oc.get("name", "")
        if not name or name in names or name == "calls":
            raise SystemExit(f"question_outcomes: each entry needs a unique 'name' other than 'calls' (got {name!r}).")
        names.append(name)
        if not oc.get("questions") or not oc.get("defect_answers"):
            raise SystemExit(f"question_outcomes '{name}': set 'questions' and 'defect_answers'.")
        for qid in oc["questions"]:
            if qid not in questions:
                raise SystemExit(f"question_outcomes '{name}': no neuron question, side question or animal question with "
                                 f"id {qid!r} in scoring.neuron_questions, scoring.side_questions or scoring.animal_questions.")
        if len({scope.get(q) for q in oc["questions"]}) > 1:
            if all(scope.get(q) in ("neuron", "animal") for q in oc["questions"]):
                raise SystemExit(f"question_outcomes '{name}': combine either neuron questions or animal questions, not both.")
            raise SystemExit(f"question_outcomes '{name}': combine questions asked the same way (for each neuron, "
                             "for each side or once per animal), not a mix.")
        for qid in oc["questions"]:
            unknown = set(oc["defect_answers"]) | set(oc.get("unclear_answers", []))
            unknown -= set(questions[qid]["options"])
            if unknown:
                raise SystemExit(f"question_outcomes '{name}': {sorted(unknown)} are not options of question {qid!r}.")
            skipped = set(questions[qid].get("skip_when_calls") or []) - set(oc.get("not_visible_calls", ["missing"]))
            if skipped:
                raise SystemExit(f"question_outcomes '{name}': question {qid!r} is skipped when the call is "
                                 f"{sorted(skipped)}, so not_visible_calls must include those calls.")
        if oc.get("unclear", "exclude_neuron") not in ("exclude_neuron", "exclude_animal"):
            raise SystemExit(f"question_outcomes '{name}': 'unclear' must be exclude_neuron or exclude_animal.")
    from . import ranks
    rank_names = ranks.check(cfg, names)
    for q in sc["neuron_questions"]:
        if q.get("id") in ("call", "side"):          # review of 1.26.31
            raise SystemExit(f"neuron question {q.get('id')!r}: this id is used for each neuron's own {q['id']} "
                             f"(saved as n1_{q['id']}); give the question another id.")
        if not isinstance(q.get("required", False), bool):
            raise SystemExit(f"neuron question {q.get('id')!r}: required must be true or false.")
        skip = q.get("skip_when_calls", [])
        if not isinstance(skip, list) or set(skip) - set(sc["calls"]):
            raise SystemExit(f"neuron question {q.get('id')!r}: skip_when_calls must be a list of scoring.calls.")
    if un.get("primary_outcome", "") not in ["", "calls"] + names + rank_names:
        raise SystemExit("primary_outcome must be 'calls', a question_outcomes name or a rank_outcomes name.")
    ia = un["interaction"]
    if ia:
        for k in ("single_a", "single_b", "double"):
            if not ia.get(k):
                raise SystemExit(f"interaction: set '{k}' to a genotype name.")
        if ia.get("model", "product") not in INTERACTION_MODELS:
            raise SystemExit(f"interaction: model must be one of {', '.join(INTERACTION_MODELS)}.")
        if ia.get("outcome", "calls") in rank_names:
            raise SystemExit("interaction: the interaction test needs a share of affected animals, so it cannot use "
                             "a scale or count outcome (rank_outcomes).")
        if ia.get("outcome", "calls") not in ["calls"] + names:
            raise SystemExit("interaction: outcome must be 'calls' or a question_outcomes name.")
        if ia.get("expected_direction", "") not in ("", "higher", "lower"):
            raise SystemExit("interaction: expected_direction must be 'higher', 'lower' or left out.")
        if ia.get("test", "binomial") not in INTERACTION_TESTS:
            raise SystemExit(f"interaction: test must be one of {', '.join(INTERACTION_TESTS)} (default binomial).")
    for key in ("defect_calls",):
        if set(sc[key]) - set(sc["calls"]):
            raise SystemExit(f"scoring.{key}: {sorted(set(sc[key]) - set(sc['calls']))} are not in scoring.calls.")
    if set(un["secondary_defect_calls"]) - set(sc["calls"]):
        raise SystemExit("secondary_defect_calls: "
                         f"{sorted(set(un['secondary_defect_calls']) - set(sc['calls']))} are not in scoring.calls.")
    for m in un["allow_cross_microscope"]:
        if m == "secondary":
            raise SystemExit("allow_cross_microscope: the secondary measure is compared only within one microscope.")
        if m in rank_names:
            raise SystemExit(f"allow_cross_microscope: {m!r} is a scale or count outcome; those are compared only "
                             "within one microscope.")
        if m not in ["calls"] + names:
            raise SystemExit(f"allow_cross_microscope: {m!r} is not 'calls' or a question_outcomes name.")
    if un["alternative"] not in ALTERNATIVES:
        raise SystemExit(f"alternative must be one of {', '.join(ALTERNATIVES)}.")
    if any(not isinstance(c, (list, tuple)) or len(c) != 2 for c in un["comparisons"]):
        raise SystemExit("comparisons: each entry must be a pair [genotype_a, genotype_b].")
    k = un["dim_cutoff_sd"]
    if isinstance(k, bool) or not isinstance(k, (int, float)) or k < 0:
        raise SystemExit("dim_cutoff_sd must be a number of 0 or more (0 = off).")
    for src in cfg["sources"]:
        ij = src.get("imagej_tiff")
        if ij is None:
            continue
        chans = ij.get("channels") if isinstance(ij, dict) else None
        if not isinstance(chans, list) or not chans \
                or any(c not in ("marker", "identity", "brightfield", "other") for c in chans):
            raise SystemExit(f"source '{src.get('name', src.get('path'))}': imagej_tiff needs \"channels\", a list of "
                             "\"marker\", \"identity\", \"brightfield\" or \"other\" in the order the file stores them.")
        if chans.count("marker") != 1 or chans.count("brightfield") > 1 or chans.count("identity") > 1:
            raise SystemExit(f"source '{src.get('name', src.get('path'))}': imagej_tiff channels need exactly one "
                             "\"marker\", and at most one \"identity\" and one \"brightfield\".")
        if "identity" in chans and not cfg.get("identity"):
            raise SystemExit(f"source '{src.get('name', src.get('path'))}': imagej_tiff names an \"identity\" channel, "
                             "but config.json has no \"identity\" settings.")
    for where, m in (("marker", cfg["marker"]), ("identity", cfg.get("identity"))):
        if not m:
            continue
        em = m.get("emission_nm")
        if em is not None and (not isinstance(em, list) or len(em) != 2
                               or not all(isinstance(x, (int, float)) for x in em) or em[0] > em[1]):
            raise SystemExit(f"{where}.emission_nm must be [low, high] in nm, for example [500, 550].")
        col = m.get("color")
        if col is not None and (not isinstance(col, list) or len(col) != 3
                                or not all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in col) or not any(col)):
            raise SystemExit(f"{where}.color must be [red, green, blue] with values from 0 to 1, for example [1, 0, 1].")
    ident = cfg.get("identity")
    if ident:
        if ident.get("spots_from") not in SPOTS_FROM:
            raise SystemExit(f"identity.spots_from must be one of {', '.join(SPOTS_FROM)}.")
        if not isinstance(ident.get("required"), bool):
            raise SystemExit("identity.required must be true or false.")
        unknown = set(ident) - set(IDENTITY_KEYS)
        if unknown:
            raise SystemExit(f"identity: unknown setting(s) {sorted(unknown)}.")
        if ident.get("label", "").lower() == cfg["marker"]["label"].lower():
            raise SystemExit("identity and marker have the same label; give the identity channel its own \"label\".")
    labels = [cfg["marker"]["label"].lower()] + ([ident["label"].lower()] if ident else [])
    for k, x in enumerate(cfg.get("identity_extra") or [], start=2):     # 1.23.0
        unknown = set(x) - set(IDENTITY_KEYS)
        if unknown:
            raise SystemExit(f"identity channel {k}: unknown setting(s) {sorted(unknown)}.")
        col = x.get("color")
        if not (isinstance(col, list) and len(col) == 3 and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                                and 0 <= v <= 1 for v in col)):
            raise SystemExit(f"identity channel {k} ({x.get('label')}): color must be three numbers from 0 to 1, "
                             "for example [1, 0, 0] for red.")
        if str(x.get("label", "")).lower() in labels:
            raise SystemExit(f"identity channel {k}: the label {x.get('label')!r} is already used; give each channel its own.")
        labels.append(str(x.get("label", "")).lower())
    rel = cfg["reliability"]
    unknown = set(rel) - {"repeat_fraction", "extra_statistics", "call_weights"}
    if unknown:
        raise SystemExit(f"reliability: unknown setting(s) {sorted(unknown)}.")
    if not isinstance(rel.get("extra_statistics", False), bool):
        raise SystemExit("reliability.extra_statistics must be true or false.")
    if rel.get("call_weights", "linear") not in ("linear", "quadratic", "none"):
        raise SystemExit("reliability.call_weights must be linear (default), quadratic or none.")
    f = cfg["reliability"]["repeat_fraction"]
    if isinstance(f, bool) or not isinstance(f, (int, float)) or not 0 <= f <= 0.5:
        raise SystemExit("reliability.repeat_fraction must be between 0 and 0.5 (0 = off).")
    if un["alternative"] != "two-sided" and not un["comparisons"]:
        raise SystemExit("A one-sided alternative needs 'comparisons', so each test has a direction "
                         "(genotype_a vs genotype_b).")


# What a new project (and the Fate reporter preset) starts with since 1.10.0: on / dim / off, the
# categories of Reilly et al. 2022 (PLoS Genet); judging dim against wild type imaged at the same settings
# is wormscore's rule. DEFAULTS keeps normal / dim / missing, so projects made earlier are unchanged.
FATE_SCORING = {
    "calls": ["on", "dim", "off"],
    "defect_calls": ["dim", "off"],
    "call_definitions": {
        "on": {"text": "The reporter is in the cell body, as bright as in wild type imaged at the same settings."},
        "dim": {"text": "The reporter is visible but clearly weaker than in wild type imaged at the same settings."},
        "off": {"text": "No reporter in the cell body in any plane."},
    },
    "rules": ["Score each neuron separately. The animal is the unit for statistics.",
              "Categories after Reilly et al. 2022, PLoS Genet."],
}


# The template held this hint as a value until 1.28.1, and the key and results gave it as each image's folder.
ORIGINAL_HINT = "where the files first came from (for the record)"
TEMPLATE_FOLDER = "C:/path/to/read-only/copy/of/images"


def original_path(source):
    """Where a source's files first came from, or "" when it was not filled in."""
    given = source.get("original_path") or ""
    return "" if given == ORIGINAL_HINT else given


def template(name="My project"):
    return {
        "project_name": name,
        "sources": [
            {
                "name": "my images",
                "path": TEMPLATE_FOLDER,
                "genotypes": [
                    {"match": "*control*", "genotype": "control"},
                    {"match": "*mutant*", "genotype": "mutant"},
                ],
                "default_genotype": "UNKNOWN",
            }
        ],
        "marker": DEFAULTS["marker"],
        # no count of cells: it is in no percentage, and cost a press for every image. The source of the categories stands with the template that
        # has it; here the line stayed when somebody used other calls
        "scoring": {"neurons": DEFAULTS["scoring"]["neurons"], **copy.deepcopy(FATE_SCORING), "rules": FATE_SCORING["rules"][:1],
                    "count_question": {**DEFAULTS["scoring"]["count_question"], "options": []}},
    }
