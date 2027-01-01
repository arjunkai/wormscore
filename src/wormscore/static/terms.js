// Short definitions of the terms wormscore uses, shown by a small "?" button next to the term
// (a toggletip: click or Enter shows it, Escape or a click elsewhere hides it; screen readers
// hear it through a live region). Shared by the home screen and the scoring window.
// One sentence or two each, plain words, no em dashes.
const WS_TERMS = {
  scan: "Reads each file's metadata (microscope, channels, planes) to list every image. Your files are never changed.",
  criteria: "The questions the scorer answers for each image. They are recorded in log.md and lock at the first score, so they cannot change after you have seen data.",
  blind_set: "Copies of your images under random codes (W0001, W0002, ...), so you score without knowing genotype or file name. The key linking codes to files stays sealed until Unblind.",
  code: "The random name an image gets in the blind set, such as W0012. It says nothing about genotype or the order images were taken.",
  score: "One coded image at a time. Each score is saved when you click Save score, so you can stop and come back at any time.",
  unblind: "Links each code back to its genotype and writes the results tables and a draft Methods text. A score saved afterwards is no longer blind.",
  display: "Standard shows the detector's full range. Enhanced runs from background to a typical bright spot, so dim cells are easier to see. Both stay the same for every image from one microscope, so images are always shown alike.",
  display_one: "Standard shows the detector's full range, the same for every image from one microscope. Enhanced runs from background to a typical bright spot, so dim cells are easier to see. Here Enhanced is set from each image alone, so compare brightness between images with Standard.",
  display_faint: "Extra bright has a lower top than Enhanced, so dim cells and thin processes show, and every bright cell looks equally bright: do not judge how bright a cell is with it.",
  roi: "ROI (region of interest): an outline you draw around a cell body so wormscore can measure its brightness. Optional: skip it if there is nothing to outline. Each cell is measured against a ring around it, so no background is needed; one you draw adds a second set of numbers.",
  cells_seen: "Every cell body you can see in the reporter counts, dim ones too. The percentages come from the calls below, not from this number.",
  suggested: "Spots wormscore found automatically, brightest first (S1). A spot can be empty background, and two touching cells can share one, so check it against the image. Use one as a neuron's outline or draw your own.",
  settings_group: "Images taken on the same microscope with the same settings. Brightness is compared only within one group.",
  hidden_repeats: "Images shown a second time under new codes (a share you set, at least one per genotype that has an image to repeat), so your own consistency can be measured (intra-rater agreement). They never count in the results.",
  primary_outcome: "The one result you choose in advance as the main test. Every other test is reported as secondary.",
  penetrance: "The share of animals with at least one affected neuron.",
  defect: "An animal counts as affected when at least one of its neurons has a ticked call. The results give the share of affected animals.",
  brightness: "The mean of each outlined cell above the background around it, in its sharpest plane, in the detector's own units. Compared only within one settings group. A cell that is not outlined, or not there, has no dot.",
  answer_types: "Choice: answers without an order. Scale: levels from best to worst. Count: a number. The kind decides how the answers are compared after Unblind.",
  kappa: "Cohen's kappa measures agreement between two scorers beyond what chance alone would give: 1 is perfect, 0 is no better than chance.",
  second_scorer: "Agreement between two people scoring the same coded images (inter-rater reliability), reported at unblinding as percent agreement and kappa (the results say whether each kappa is weighted).",
  bleed: "Light from one marker recorded in the other's channel. It is measured on control animals that carry one marker only, imaged at this project's settings.",
  flat_field: "The light can be uneven across the field, and it can change from day to day. Images of an evenly fluorescent slide, taken in each session, measure both so they can be evened out.",
  autofluor: "Gut granules in C. elegans fluoresce across the spectrum, brightest in blue (Coburn et al. 2013; Pincus et al. 2016). A region that is bright in a channel with no label may be a gut granule rather than the cell.",
  practice: "Coded images from a finished project (20 by default), with that project's saved answers as the key. Scoring them first shows how your calls compare before you score for real.",
  browse: "See images with their file names and genotypes, without scoring. It is off from Build blind set until Unblind, so it can never break blinding.",
  log: "log.md is the project's record: every step, setting and software version, with the time. Reviewers can check the Methods against it.",
  usable: "Say No if the image cannot be judged (out of focus, wrong animal, damaged). Unusable images are counted separately, never as normal or affected.",
  confidence: "How sure you are about this image. It is saved with the score (scores.csv, and merged.csv after Unblind), so uncertain calls can be looked at again.",
};

function wsHelp(h, key, name, more) {
  if (!WS_TERMS[key]) return null;
  const text = more ? `${WS_TERMS[key]} ${WS_TERMS[more]}` : WS_TERMS[key];
  const tip = h("span", { class: "tip-bubble", role: "status" });
  const btn = h("button", {
    type: "button", class: "tip-btn", "aria-label": `What is ${name || key.replace(/_/g, " ")}?`, "aria-expanded": "false",
    onclick: e => {
      e.stopPropagation();
      e.preventDefault();
      const open = btn.getAttribute("aria-expanded") === "true";
      wsHelp.closeAll();
      if (!open) {
        btn.setAttribute("aria-expanded", "true");
        tip.textContent = "";
        // set after a tick, so screen readers announce the new text
        setTimeout(() => {
          // closed again meanwhile (a page still scrolling, a quick Escape): shown now, nothing could close it
          if (btn.getAttribute("aria-expanded") !== "true") return;
          tip.textContent = text;
          tip.style.left = tip.style.top = "0px";          // measured at the window's edge: near the right one it was squeezed into eight short lines
          tip.classList.add("on");
          // fixed to the window, so a scrolling panel never clips it; kept inside the window
          // in the row of controls under the image the buttons are taller than the "?": the text keeps clear of the row, not of the "?" alone
          const b = btn.getBoundingClientRect(), row = btn.closest(".toolbar .pair")?.getBoundingClientRect() || b, w = tip.offsetWidth, ht = tip.offsetHeight;
          const left = Math.max(8, Math.min(b.left + b.width / 2 - w / 2, document.documentElement.clientWidth - w - 14));
          const below = b.bottom + 6 + ht < innerHeight - 8;
          tip.style.left = `${left}px`;
          tip.style.top = `${below ? b.bottom + 6 : Math.max(8, row.top - 10 - ht)}px`;
        }, 30);
      }
    },
  }, "?");
  // A click on "?" leaves the keyboard where it was: on the scoring page the number keys go on answering.
  btn.addEventListener("mousedown", e => e.preventDefault());
  return h("span", { class: "tip" }, btn, tip);
}

wsHelp.closeAll = () => {
  for (const b of document.querySelectorAll(".tip-btn[aria-expanded=true]")) {
    b.setAttribute("aria-expanded", "false");
    const t = b.nextElementSibling;
    t.classList.remove("on");
    t.textContent = "";
  }
};
document.addEventListener("click", e => { if (!e.target.closest?.(".tip")) wsHelp.closeAll(); });
window.addEventListener("scroll", () => wsHelp.closeAll(), true);
window.addEventListener("resize", () => wsHelp.closeAll());
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && document.querySelector(".tip-btn[aria-expanded=true]")) {
    const b = document.querySelector(".tip-btn[aria-expanded=true]");
    wsHelp.closeAll();
    b.focus();
    e.stopPropagation();
  }
}, true);

// Genotype names as typed by the user, with the genetic parts in italics (WormBase / CGC nomenclature,
// Horvitz et al. 1979): gene names (flp-17, unc-86, lin-15B, Cbr-unc-119, sequence names such as F25B3.3)
// with their alleles (unc-86(e1416), egl-1(n1084)/+), transgenes and rearrangements (otIs123, kyEx45,
// nT1, with any [contents]), fusions to a reporter, which are italic as a whole (flp-17::GFP,
// mec-7p::gfp, Pflp-17::gfp), and species (C. elegans). The rest stays roman: stages (L1 larvae),
// protein names (FLP-17), strain names (N2) and other words. nomenclature.py has the same rules.
const wsGeno = (() => {
  // flp-17, lin-15B, mec-7p and Pmec-7 (promoter), Cbr-unc-119 (another species)
  const GENE = /^(?:[A-Z][a-z]{2}-)?P?([a-z]{3,4})-\d+(?:\.\d+)?[A-Za-z]?$/;
  const SEQ = /^(?=[^.]*\d)[A-Z][A-Z0-9]{2,}\.\d+[a-z]?$/;          // F25B3.3, ZK470.5
  // transgenes otIs123, kyEx45, ieSi38; rearrangements mIn1, sDf1, mnDp1, nT1, qC1
  const TG = /^[a-z]{1,4}(?:Is|Ex|Si|In|Df|Dp|T|C)\d+$/;
  // words that look like a gene name but are not a gene class: "day-1 adults", "rep-2", "line-3"
  const NOT_GENES = new Set(["day", "days", "rep", "line", "week", "hour"]);
  const SPECIES = "(?:C\\.|Caenorhabditis) (?:elegans|briggsae|remanei|brenneri|japonica|inopinata|tropicalis)|(?:E\\.|Escherichia) coli";
  const EL = "[A-Za-z0-9+][\\w.\\-'+]*(?:\\([^()\\s]*\\))?";      // one element, with its allele
  // an element, then more joined by :: (a fusion) or / (the other chromosome), then any [contents]
  const TOKEN = new RegExp(`(^|[^A-Za-z0-9_.\\-:/+])(${SPECIES}|${EL}(?:(?:::|/)${EL})*(?:\\[[^\\[\\]]*\\])?)`, "g");
  const SPECIES_ONLY = new RegExp(`^(?:${SPECIES})$`);
  const geneLike = el => {
    const m = el.replace(/\([^()]*\)$/, "").match(GENE);
    return (!!m && !NOT_GENES.has(m[1])) || SEQ.test(el.replace(/\([^()]*\)$/, ""));
  };
  const isGenetic = tok => {
    if (SPECIES_ONLY.test(tok)) return true;
    const body = tok.replace(/\[[^\[\]]*\]$/, "");
    return TG.test(body) || body.split(/::|\//).some(geneLike);
  };
  // [{text, italic}] in order; joined, the texts give back the name unchanged
  function parts(text) {
    const s = String(text ?? ""), out = [];
    let last = 0, m;
    const add = (t, italic) => {
      if (!t) return;
      const prev = out[out.length - 1];
      if (prev && prev.italic === italic) prev.text += t; else out.push({ text: t, italic });
    };
    TOKEN.lastIndex = 0;
    while ((m = TOKEN.exec(s))) {
      const start = m.index + m[1].length;
      let tok = m[2], tail = "";
      const t = tok.match(/[.\-']+$/);                              // a full stop after the name is not part of it
      if (t) { tail = t[0]; tok = tok.slice(0, -tail.length); }
      if (!tok || !isGenetic(tok)) continue;
      add(s.slice(last, start), false);
      add(tok, true);
      last = start + tok.length;
    }
    add(s.slice(last), false);
    return out;
  }
  // the name as page nodes for h(): text, with the genetic parts in <i>
  // A bracket, comma or semicolon that touches such a name stays with it (.g): a line ended in "L1 larvae (" and another began with ";".
  function nodes(h, text) {
    const P = parts(text).map(p => ({ ...p })), out = [];
    P.forEach((p, k) => {
      if (!p.italic) return p.text && out.push(p.text);
      const open = (P[k - 1]?.text.match(/[(\[\u201c"']+$/) || [""])[0], shut = (P[k + 1]?.text.match(/^[)\]\u201d"',;.:]+/) || [""])[0];
      const name = h("i", {}, p.text);
      if (!open && !shut) return out.push(name);
      if (open) { const before = out.pop().slice(0, -open.length); if (before) out.push(before); }
      if (shut) P[k + 1].text = P[k + 1].text.slice(shut.length);
      out.push(h("span", { class: "g" }, open, name, shut));
    });
    return out;
  }
  return { parts, nodes };
})();
