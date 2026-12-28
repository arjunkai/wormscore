// Home screen: projects, the five steps, progress and the safety questions.
// Every action calls the same code as the command line (see home.py).
"use strict";

const $ = s => document.querySelector(s);
const MOD = /Mac|iPhone|iPad/.test(navigator.platform) ? "Cmd" : "Ctrl";   // the copy key the hint names
const $$ = s => [...document.querySelectorAll(s)];

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el[k] = v;
    else if (k === "class") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false)
    el.append(kid instanceof Node ? kid : String(kid));
  return el;
}

// Small line icons (24 x 24 grid, drawn with currentColor) so they match the text in both themes.
const ICONS = {
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  folder: '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2.5h7.5A2.5 2.5 0 0 1 21 10v7.5a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z"/>',
  lock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  warn: '<path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
  up: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  down: '<path d="M12 5v14M6 13l6 6 6-6"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
};
// One look for every warning (1.21.2): beside what it is about, an icon (not colour alone) with "Warning:"
// for screen readers, at most two lines, and what to do next (Carbon, GOV.UK warning text, NN/g).
function warnNote(text, extra = {}) {
  return h("p", { class: "warn-note", ...extra }, icon("warn", 16), h("span", { class: "sr" }, "Warning: "), h("span", {}, text));
}

// What the last scan reads differently, one line per change (1.26.21). 1.26.27: also an exclusion rule added
// since the images were coded, which is no new reading, so the heading names neither (found by review)
function scanNote(lines) {
  const head = "Since the blind set was built";
  if (lines.length === 1) return warnNote(`${head}: ${lines[0].charAt(0).toLowerCase()}${lines[0].slice(1)}`);
  return h("div", { class: "warn-note scan-note" }, icon("warn", 16), h("span", { class: "sr" }, "Warning: "),
    h("div", {}, h("p", {}, `${head}:`), h("ul", {}, lines.map(t => h("li", {}, t)))));
}

function icon(name, size = 16) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24");
  s.setAttribute("width", size);
  s.setAttribute("height", size);
  s.setAttribute("fill", "none");
  s.setAttribute("stroke", "currentColor");
  s.setAttribute("stroke-width", "2");
  s.setAttribute("stroke-linecap", "round");
  s.setAttribute("stroke-linejoin", "round");
  s.setAttribute("aria-hidden", "true");
  s.innerHTML = ICONS[name];
  return s;
}

const st = { data: null, since: 0, log: [], showLog: false, finished: false, lastRunning: false, timer: null,
  updOpen: false, updAgree: false, updKey: "", resultShown: false, closing: false, downSince: null };

const GONE = "wormscore is not running right now. This window reconnects by itself once it starts again.";

async function api(path, body) {
  let res;
  try {
    res = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    connectionLost();
    throw new Error(GONE);   // the browser's own "Failed to fetch" says nothing useful
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data.ok === false && data.error) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

// Errors (and notes the user must act on) stay until closed; other notes go after 6 s.
function toast(msg, kind = "error", stay = kind === "error") {
  const t = $("#toast");
  t.className = `toast ${kind}`;
  t.setAttribute("role", kind === "error" ? "alert" : "status");
  t.replaceChildren(h("span", {}, msg), stay ? h("button", {
    class: "ghost icon t-x", title: "Close", "aria-label": "Close message", onclick: () => (t.hidden = true),
  }, icon("close", 14)) : "");     // replaceChildren would print a null as the word "null"
  t.hidden = false;
  clearTimeout(toast.t);
  if (!stay) toast.t = setTimeout(() => (t.hidden = true), 6000);
}

async function act(path, body) {
  try {
    const r = await api(path, body);
    await refresh(true);
    return r;
  } catch (e) {
    toast(e.message);
    return null;
  }
}

// ---------------------------------------------------------------- modal

// Puts focus back on a control after the page was redrawn (controls carry a data-k name).
function refocus(k, fallback) {
  const el = k ? document.querySelector(`[data-k="${CSS.escape(k)}"]`) : null;
  const to = el || (fallback?.isConnected ? fallback : null);
  to?.focus({ preventScroll: !!to.closest(".ps-foot") });
}

// Before a form is drawn again: remembers where the page is scrolled and which control has the
// keyboard, and returns a function that puts both back once the new controls are in. Emptying a
// form shortens the page for a moment, which scrolls it up, and the focused control is replaced.
// A control is found again by its name (label, id or data-k) and which of that name it was, and
// the page scrolls so it stays where it was on the screen; a text box keeps its caret.
// After a Remove button, the rows after it move up and the same name can be another list's
// Remove button, so the keyboard goes to the list's own Add button instead (found by review:
// Enter again would have removed a rule nobody chose): the next Add button that is not part of
// the item being removed and not about one item (those have their own label, such as "Add a
// definition for Call 2").
const CONTROLS = "input, select, textarea, button, summary, [tabindex]";
let removedRow = false;          // a Remove button removed its row: set just before the redraw
let pointerDown = false;          // a mouse button or finger is down (see drawAllSoon)
addEventListener("pointerdown", () => { pointerDown = true; }, true);
for (const ev of ["pointerup", "pointercancel", "contextmenu"]) addEventListener(ev, () => { pointerDown = false; }, true);
addEventListener("blur", e => { if (e.target === window) pointerDown = false; });     // the window, not a box in it
function controlName(el) {
  return el.getAttribute("aria-label") || el.id || el.dataset?.k || el.name
    || (el.closest("label") || el.labels?.[0])?.textContent.trim() || el.textContent.trim().slice(0, 80);
}
function keepPlace(root) {
  let sc = null;
  for (let p = root; p && p !== document.body; p = p.parentElement) {
    if (/(auto|scroll)/.test(getComputedStyle(p).overflowY) && p.scrollHeight > p.clientHeight) { sc = p; break; }
  }
  sc ||= document.scrollingElement;
  const top = sc.scrollTop;
  const a = document.activeElement;
  const had = a && a !== document.body && root.contains(a) ? a : null;
  const controls = () => [...root.querySelectorAll(CONTROLS)];
  const spot = el => {
    const name = controlName(el);
    return { name, nth: controls().filter(c => controlName(c) === name).indexOf(el), y: el.getBoundingClientRect().top };
  };
  const self = had && spot(had);
  // after a Remove: the list's Add button, used only if the row was removed (a dialog that asked
  // first may have been cancelled, and then the Remove button keeps the focus)
  let add = null;
  if (had && had.tagName === "BUTTON" && /^Remove\b/.test(controlName(had))) {
    // the kind of item removed: a rule, a comparison, a row, or a whole question or image folder;
    // an Add button inside any item of that kind (another folder's "Add genotype rule") is skipped
    const kind = had.closest(".rule") ? ".rule" : had.closest(".an-pair") ? ".an-pair"
      : had.closest(".sf-q-head") ? ".sf-q" : had.closest(".src-head") ? ".src" : had.closest(".sf-row") ? ".sf-row" : null;
    const item = (kind && had.closest(kind)) || had.parentElement;
    const all = controls();
    const next = all.slice(all.indexOf(had) + 1).find(el => el.tagName === "BUTTON" && !el.hasAttribute("aria-label")
      && /^Add\b/.test(el.textContent.trim()) && !item.contains(el) && !(kind && el.closest(kind)));
    add = next ? spot(next) : { name: null };
  }
  const caret = had && typeof had.selectionStart === "number"
    ? [had.selectionStart, had.selectionEnd, had.selectionDirection] : null;
  return () => {
    sc.scrollTop = top;
    const removed = removedRow;
    removedRow = false;
    if (!had || had.isConnected) return;
    // nothing removed (a dialog was cancelled): the rows are the same, so the Remove button itself
    const { name, nth, y } = add && removed ? add : self;
    if (name === null) return;
    const el = controls().filter(c => controlName(c) === name)[nth];
    if (!el) return;
    el.focus({ preventScroll: true });
    // an Add button in a section that closed with its last row (Leave out images): its heading
    let at = el;
    if (document.activeElement !== el) {
      at = el.closest("details")?.querySelector("summary");
      if (!at) return;
      at.focus({ preventScroll: true });
    }
    if (caret && typeof el.selectionStart === "number") try { el.setSelectionRange(...caret); } catch { /* not a text box */ }
    const moved = at.getBoundingClientRect().top - y;
    if (moved) sc.scrollTop += moved;
    // never leave the keyboard on something out of sight
    const r = at.getBoundingClientRect(), view = sc === document.scrollingElement
      ? { top: 0, bottom: innerHeight } : sc.getBoundingClientRect();
    if (r.top < view.top || r.bottom > view.bottom) at.scrollIntoView({ block: "nearest" });
  };
}

// opts.wide: a wider box for forms. opts.check: runs when a choice is picked and returns an
// error to show (the dialog then stays open) or nothing to close it.
function ask(title, body, choices, cancel = "Cancel", opts = {}) {
  const opener = document.activeElement, openerKey = opener?.dataset?.k;
  return new Promise(resolve => {
    $("#mTitle").textContent = title;
    if (body instanceof Node) $("#mBody").replaceChildren(body);
    else $("#mBody").textContent = body;
    $("#mCancel").textContent = cancel;
    $("#mErr").hidden = true;
    // A plain yes/no question gets a small box with its button next to Cancel; choices that
    // need explaining are listed as cards.
    const simple = choices.length > 0 && choices.every(c => !c.desc);
    $("#modal .dialog").classList.toggle("sm", simple && !opts.wide);
    $("#modal .dialog").classList.toggle("wide", !!opts.wide);
    // two choices plus Cancel need a little more room than one
    $("#modal .dialog").classList.toggle("two", simple && !opts.wide && choices.length > 1);
    const box = simple ? $("#mFootChoices") : $("#mChoices");
    (simple ? $("#mChoices") : $("#mFootChoices")).replaceChildren();
    box.replaceChildren(...choices.map(c => simple
      // red only for what cannot be undone; plain for harmless ones like taking a project off the list
      ? h("button", { class: c.danger ? "btn danger" : c.plain ? "btn" : "primary", onclick: () => pick(c.value) }, c.label)
      : h("button", { class: "choice" + (c.danger ? " danger" : ""), onclick: () => pick(c.value) },
        h("b", {}, c.label), c.desc ? h("span", {}, c.desc) : null)));
    const m = $("#modal");
    const pick = async v => {
      const err = opts.check ? await opts.check(v) : null;
      // shown in the dialog, next to its buttons: a toast would cover them
      $("#mErr").textContent = err || "";
      $("#mErr").hidden = !err;
      if (err) $("#mErr").scrollIntoView({ block: "nearest" });
      if (!err) close(v);
    };
    const close = v => {
      m.hidden = true;
      $("#modal .dialog").classList.remove("wide");
      document.removeEventListener("keydown", esc);
      refocus(openerKey, opener);
      resolve(v);
    };
    const esc = e => { if (e.key === "Escape") close(null); };
    $("#mCancel").onclick = () => close(null);
    document.addEventListener("keydown", esc);
    m.hidden = false;
    // A choice that cannot be undone never gets the focus: one Enter press must not pick it.
    (choices.some(c => c.danger) ? $("#mCancel")
      : box.querySelector("button") || $("#mBody").querySelector("input, button") || $("#mCancel"))?.focus();
  });
}

// ---------------------------------------------------------------- formatting

const plural = (n, one, many = one + "s") => `${n.toLocaleString()} ${n === 1 ? one : many}`;

function duration(s) {
  if (s === null || s === undefined) return "";
  if (s < 60) return `${s} s`;
  const m = Math.round(s / 60);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`;
}

function cardStatus(p) {
  if (!p.has_config) return "Folder or config.json missing";
  if (p.package?.practice) return `Practice set: scored ${p.practice_set?.scored ?? p.scored} of ${p.practice_set?.total ?? p.coded ?? 0}`;
  if (p.package) return `Second-scorer package: scored ${p.scored} of ${p.coded ?? 0}`;
  if (p.unblinded) return "Unblinded";
  if (p.coded !== null && p.coded !== undefined) return `Scored ${p.scored} of ${p.coded}`;
  if (p.scanned !== null && p.scanned !== undefined) return "Scanned; blind set not built";
  return "Not scanned yet";
}

// ---------------------------------------------------------------- render

// The X only takes a project off this list; people reasonably fear it deletes the folder.
// Project settings with unsaved changes ask before the page is left (another project, a new
// one, the demo): save, discard, or keep editing. True when it is fine to go on.
const canLeaveSettings = async () => !st.leaveGuard || await st.leaveGuard();

async function forgetProject(name, path) {
  if (!(await canLeaveSettings())) return;
  const go = await ask(`Remove "${name}" from the list?`,
    h("span", {}, "The folder stays on your computer. Use ", h("b", {}, "Open project"), " to add it back."),
    [{ value: true, label: "Remove", plain: true }]);
  if (go) act("/api/forget", { path });
}

// The end of a path, where a project's own folder name is: "...\\parent\\folder".
function shortPath(path) {
  const parts = path.split(/[\\/]/).filter(Boolean);
  const sep = path.includes("\\") ? "\\" : "/";
  return parts.length > 2 ? "\u2026" + sep + parts.slice(-2).join(sep) : path;
}

// The list keeps the order it opened with while this window is open, with new projects on top. It moved the project
// that was clicked to the top, so the second press of a double click opened whichever one had come under the pointer.
let sideOrder = [];
function inOrder(recent) {
  const paths = recent.map(p => p.path);
  sideOrder = [...paths.filter(p => !sideOrder.includes(p)), ...sideOrder.filter(p => paths.includes(p))];
  return [...recent].sort((a, b) => sideOrder.indexOf(a.path) - sideOrder.indexOf(b.path));
}

function renderSide(d) {
  d = { ...d, recent: inOrder(d.recent) };
  const cur = d.project?.path;
  const names = d.recent.map(p => p.name || p.path.split(/[\\/]/).pop());
  const list = d.recent.map((p, i) => {
    const folder = p.path.split(/[\\/]/).filter(Boolean).pop();
    // two projects with the same name are told apart by their folder name
    const name = names[i] + (names.filter(n => n === names[i]).length > 1 && folder !== names[i] ? ` (${folder})` : "");
    return h("div", { class: "card-p" + (p.path === cur ? " cur" : "") },
      // a row like a recent-projects list (JetBrains, VS Code, GitHub Desktop): folder icon, name,
      // status; the full path is the tooltip and sits under the project's name on the right
      h("button", { class: "pick", "data-k": `pick:${p.path}`, "aria-current": p.path === cur ? "true" : null, title: p.path,
        onclick: async () => p.path !== cur && await canLeaveSettings() && act("/api/select", { path: p.path }) },
        h("span", { class: "ic" }, icon("folder", 16)),
        h("span", { class: "txt" }, h("span", { class: "nm" }, name), h("span", { class: "st" }, cardStatus(p)))),
      h("button", {
        class: "x", "data-k": `x:${p.path}`, title: "Remove from this list (the folder itself is not changed)",
        "aria-label": `Remove ${name} from the list`, onclick: () => forgetProject(name, p.path),
      }, icon("close", 14)));
  });
  $("#recent").replaceChildren(...(list.length ? list : [h("div", { class: "empty-side" }, "No projects yet.")]));
}

function welcome() {
  const tile = (act_, title, text) => h("button", { type: "button", class: "tile", "data-k": `tile:${act_}`,
    onclick: () => sideAction(act_) }, h("span", { class: "tile-in" }, h("b", {}, title), h("span", { class: "tile-d" }, text)));
  return h("div", { class: "welcome" },
    h("img", { src: "/static/icon.svg", width: 48, height: 48, alt: "" }),
    h("h2", {}, "Blind scoring for fluorescent neurons"),
    h("p", {}, "Every image gets a random code, so you score it without knowing its genotype. The key is opened when you have finished."),
    h("div", { class: "tiles" },
      tile("new-project", "New project", "Start in an empty folder, then choose your image folders."),
      tile("open-project", "Open project", "A folder you set up with wormscore before."),
      tile("open-image", "Open image", "Look at one microscope file without making a project."),
      tile("demo", "Try a demo", "20 simulated worms, or 4 real heads (CC BY 4.0).")));
}

// A long path may wrap only after a folder separator, never inside a folder name.
const breakable = path => (path.match(/[^\\/]*[\\/]?/g) || []).filter(Boolean).map(part => h("span", {}, part));

function stepCard(n, state, title, desc, fact, actions, extra) {
  // the check already says done; a waiting step says so by being quiet
  const chip = { next: ["next", "Next"], running: ["running", "Running"], changed: ["changed", "Changed"] }[state];
  const quiet = state === "done" || state === "wait";
  const bar = extra?.classList.contains("mini");     // the share scored stays by its words; warnings get a row of their own
  return h("li", { class: `step ${state}${quiet ? " compact" : ""}` },
    // the step's state as text for screen readers (an aria-label on a plain div is not read)
    h("div", { class: "num" }, state === "done" ? icon("check", 16) : h("span", { "aria-hidden": "true" }, String(n)),
      h("span", { class: "sr" }, state === "done" ? `Step ${n}, done` : state === "wait" ? `Step ${n}, waiting` : `Step ${n}`)),
    h("div", { class: "s-body" },
      h("div", { class: "s-title" }, title, chip ? h("span", { class: `chip ${chip[0]}` }, chip[1]) : null),
      quiet ? null : h("div", { class: "s-desc" }, desc),
      fact && state !== "wait" ? h("div", { class: "s-fact" }, fact) : null,
      bar ? extra : null),
    extra && !bar ? h("div", { class: "s-note" }, extra) : null,
    h("div", { class: "s-act" }, actions));
}

// After unblinding: the headline numbers, so the end of the work is visible here. The full tables,
// the other outcomes and the draft Methods text are in the results folder.
// A chosen image folder that is not there now: most often a drive that is not plugged in.
const missingText = xs => `${xs.length === 1 ? `The image folder ${xs[0]} was` : `The image folders ${listed(xs)} were`} not found. `
  + "If a drive or a network folder holds it, connect it. If the folder was moved, choose it again in Project settings.";
const listed = xs => xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;

function resultsCard(p) {
  const r = p.results;
  const old = (p.results_changed || []).filter(x => x !== "bleed-through measurement");      // that one is in the Methods draft only
  const systems = [...new Set(r.penetrance.map(x => x.system))];
  const many = systems.length > 1;
  // one number to a column, so genotypes compare down the page; share is "90%, 95% CI 60 to 98.2"
  const cells = x => x.left ? ["not counted", "", ""] : [`${x.affected}/${x.animals}`, ...(x.share ? x.share.split(", 95% CI ") : ["", ""])];
  // animals scored with a call that was renamed or removed since: neither affected nor not affected
  const left = r.penetrance.reduce((n, x) => n + (x.again ? 0 : x.left || 0), 0);
  // the second definition of affected (Analysis settings) gives every genotype a second row, and a second test
  const two = r.penetrance.some(x => x.definition), nth = x => x.definition === "second" ? "Second" : "First";
  const words = [...new Set(r.penetrance.flatMap(x => (x.which || "").split("; ").map(w => w.replace(/ \d+$/, "")).filter(Boolean)))];
  return h("section", { class: "results-card", "aria-labelledby": "resHead" },
    h("div", { class: "r-top" },
      h("h3", { id: "resHead" }, "Results"),
      h("button", { class: "primary", "data-k": "results-top", onclick: () => act("/api/open", { what: "results" }) }, "Open results")),
    h("p", { class: "r-sub" }, `Penetrance: the share of animals with at least one affected neuron. ${r.scored} of ${r.coded} images were scored`
      + (p.unusable ? `; ${p.unusable} ${p.unusable === 1 ? "was" : "were"} marked not usable and left out.` : ".")
      + (two ? " The second definition of affected is the one under Analysis in Project settings." : "")),
    old.length ? warnNote(`These results are old: the ${listed(old)} changed after they were made. Click Unblind again to make them again.`)
      : p.results_changed?.length ? warnNote("The bleed-through was measured after the Methods draft was written. Click Unblind again to put it in the draft.") : null,
    left ? warnNote(`${plural(left, "animal")} ${left === 1 ? "was" : "were"} scored with a call the criteria no longer have (${words.join(", ")}), `
      + `so ${left === 1 ? "its genotype has" : "their genotypes have"} no percentage. Change the criteria back, or score ${left === 1 ? "it" : "them"} again, then Unblind again.`) : null,
    r.files_changed ? warnNote(`The file${r.files_changed === 1 ? "" : "s"} of ${plural(r.files_changed, "coded image")} ${r.files_changed === 1 ? "holds" : "hold"} `
      + `another image now than when ${r.files_changed === 1 ? "it was" : "they were"} coded, or ${r.files_changed === 1 ? "has" : "have"} another name, so ${r.files_changed === 1 ? "its genotype" : "their genotypes"} may be wrong. summary.txt names ${r.files_changed === 1 ? "it" : "them"}.`) : null,
    r.not_blind ? warnNote(`${plural(r.not_blind, "score")} in these results ${r.not_blind === 1 ? "was" : "were"} saved after the genotypes were revealed, so not blind${r.not_blind_codes?.length ? `: ${r.not_blind_codes.slice(0, 5).join(", ")}${r.not_blind_codes.length > 5 ? ` and ${r.not_blind_codes.length - 5} more` : ""}` : ""}.`) : null,
    r.outlines_left ? warnNote(`${plural(r.outlines_left, "image")} ${r.outlines_left === 1 ? "has" : "have"} outlines named ${listed(r.outlines_named)}, `
      + "and the scoring criteria have no such neuron, so their brightness is not in the results."
      + (r.outlines_renamed ? " If it only got another name, outline the cell again under that name, then Unblind again." : "")) : null,
    r.other_image ? warnNote(`${plural(r.other_image, "image")} ${r.other_image === 1 ? "was" : "were"} scored or outlined while another image was shown. `
      + `Score and outline ${r.other_image === 1 ? "it" : "them"} again, then Unblind again. summary.txt names ${r.other_image === 1 ? "it" : "them"}.`) : null,
    ...(r.listed_otherwise || []).map(x => warnNote(x)),
    ...(r.scored_on || []).map(([reporter, n]) => warnNote(`${plural(n, "image")} ${n === 1 ? "was" : "were"} scored while ${reporter} was shown, the reporter `
      + `before the blind set was built again. ${n === 1 ? "It counts" : "They count"} here with the others. summary.txt names ${n === 1 ? "it" : "them"}.`)),
    r.outlined_late ? warnNote(`Cells of ${plural(r.outlined_late, "image")} were outlined, or their outlines changed, after the genotypes were revealed, so not blind.`) : null,
    h("table", { class: "r-table" },
      h("thead", {}, h("tr", {}, two ? h("th", { scope: "col" }, "Definition") : null, many ? h("th", { scope: "col" }, "Microscope") : null, h("th", { scope: "col" }, "Genotype"),
        ["Affected animals", "Penetrance", "95% CI"].map(t => h("th", { scope: "col", class: "n" }, t)))),
      h("tbody", {}, ...r.penetrance.map(x => h("tr", {}, two ? h("td", {}, nth(x)) : null, many ? h("td", {}, x.system) : null,
        h("th", { scope: "row" }, wsGeno.nodes(h, x.genotype)), cells(x).map(t => h("td", { class: "n" }, t)))))),
    // one test reads as a sentence; several as a list
    r.tests.length ? h(r.tests.length > 1 ? "ul" : "div", { class: "r-tests" + (r.tests.length > 1 ? "" : " one") },
      ...r.tests.map(t => h(r.tests.length > 1 ? "li" : "p", {},
      two ? `${nth(t)} definition: ` : "", many ? t.system + ": " : "", wsGeno.nodes(h, t.a), " vs ", wsGeno.nodes(h, t.b), ": Fisher's exact ", h("i", {}, "p"), ` = ${t.p}`,
      t.n > 1 ? [", corrected ", h("i", {}, "p"), ` = ${t.p_corr} (${t.n} tests)`] : null,
      t.role ? ` (${t.role})` : null))) : null,
    h("p", { class: "r-sub" }, "The results folder has the full tables and a draft Methods text. Fill in the [brackets] in the Methods before you use it."));
}

// The scoring criteria card: what the scorer answers, then whether they are recorded or locked.
function formFact(f) {
  const parts = [`a call (${f.calls} choices)`];
  if (f.neuron_questions) parts.push(plural(f.neuron_questions, "question"));
  const ask = `Each neuron: ${parts.join(" and ")}` + (f.side_questions ? `. Each side: ${plural(f.side_questions, "question")}` : "")
    + (f.animal_questions ? `. Each animal: ${plural(f.animal_questions, "question")}` : "") + ".";
  const status = f.changed_after_lock ? " Changed after scoring began: no planned test runs until they are changed back."
    : f.locked ? " Locked."
    : f.recorded ? "" : " Check them and press Save.";
  return ask + status;
}

// "24 images found: N2 8, egl-13(ku194) 16." Counts per genotype only until the blind set is built.
function scanFact(p, built) {
  const found = `${plural(p.scanned, "image")} found`;
  const g = Object.entries(p.groups || {});
  return built || !g.length ? `${found}.` : [`${found}: `, ...genoCounts(g), "."];
}
const genoCounts = g => g.flatMap(([k, n], i) => [i ? ", " : "", ...wsGeno.nodes(h, k), ` ${n}`]);

function renderMain(d) {
  const main = $("#main");
  const p = d.project;
  if (!p) return main.replaceChildren(welcome());
  if (p.package) return main.replaceChildren(packageView(p, d.job));
  const job = d.job;
  const busy = job.running;
  const runningHere = busy && job.project === p.path;
  const stepRunning = name => runningHere && job.title.toLowerCase().includes(name);

  const scanned = p.scanned !== null && p.scanned !== undefined;
  const built = p.coded !== null && p.coded !== undefined;
  const allScored = built && p.coded > 0 && p.scored >= p.coded;
  const ok = p.has_config && !p.config_error;
  const needFolders = p.has_config && !scanned && p.folders_found === 0;

  const missing = built ? [] : p.folders_missing || [];
  const building = stepRunning("build") || stepRunning("rebuild") || stepRunning("add new");
  const f = p.form;
  // checked = recorded in log.md (saved or checked on the form page, or at Build), or locked
  const formDone = !!f && (f.recorded || !!f.locked);
  // markers changed in Project settings after the last Scan data or Build (1.24.0)
  const ms = p.markers_stale, msScan = !!ms?.scan, msBuild = !!ms && !ms.scan && !!ms.build;
  // image folders or genotype rules changed after the last Scan data or Build (1.26.4)
  const fs = p.folders_stale, fsScan = !!fs?.scan, fsBuild = !!fs && !fs.scan && !!fs.build;
  // a new scan reads coded images differently than the key records (1.26.7): what a rebuild would change
  // 1.26.21: every line, each with its own next step (rescan.scan_change_lines)
  const sc = p.scan_changes || [];
  const s1 = stepRunning("scan") ? "running" : msScan || fsScan ? "next" : scanned ? "done" : "next";
  const sF = f?.changed_after_lock ? "changed" : formDone ? "done" : scanned ? "next" : "wait";
  const s2 = building ? "running" : msBuild || fsBuild ? "next" : built ? "done" : scanned && formDone && !msScan ? "next" : "wait";
  // after Unblind scoring stays possible, but it is not the next step: those scores are not blind (Holman 2015)
  const s3 = building ? "wait" : built ? (allScored ? "done" : ms || fs ? "wait" : p.unblinded ? "open" : "next") : "wait";
  const s4 = stepRunning("unblind") ? "running" : p.unblinded ? "done" : allScored ? "next" : "wait";

  const steps = h("ol", { class: "steps" },
    stepCard(1, s1, ["Scan data", wsHelp(h, "scan", "Scan data")], "Find every image in your folders.",
      needFolders && !missing.length ? "First tell wormscore where your images are and how file names show the genotype."
        : scanned ? scanFact(p, built) : null,
      [needFolders && !p.scoring_started ? h("button", { class: "primary", "data-k": "folders", disabled: busy, onclick: () => openProjectSettings("folders") }, "Set image folders...") : null,
       h("button", { class: s1 === "next" && !needFolders ? "primary" : "btn", "data-k": "step1", disabled: busy || !ok || needFolders, onclick: scan },
        scanned ? "Scan again" : "Scan data"),
       // for a new microscope, before the blind set exists; the command works at any time
       built ? null : h("button", { class: "btn", "data-k": "checkReading", title: "What wormscore reads from one file, to compare with the microscope software",
         onclick: checkReading }, "Check the reading...")],
      missing.length && s1 !== "running" ? warnNote(missingText(missing))
        : msScan && scanned && s1 !== "running" ? warnNote("The markers changed. Scan again to find their channels.")
        : fsScan && scanned && s1 !== "running" ? warnNote("The image folders or rules changed. Scan again to use them.")
        : p.rule_warnings?.length && s1 !== "running" ? h("div", {}, firstFour(p.rule_warnings, w => warnNote(w))) : null),
    stepCard(2, sF, ["Set scoring criteria", wsHelp(h, "criteria", "scoring criteria")], "Choose the calls and questions, and what counts as a defect.",
      f ? formFact(f) : null,
      [h("button", { class: sF === "next" ? "primary" : "btn", "data-k": "form", disabled: busy || !ok, onclick: () => openProjectSettings("form") },
        f?.locked ? "View criteria" : formDone ? "Edit criteria..." : "Set criteria...")]),
    stepCard(3, s2, ["Build blind set", wsHelp(h, "blind_set", "a blind set")], "Give every image a random code.",
      building ? "Building..." : built ? `${plural(p.coded, "image")} coded.` : null,
      [h("button", { class: s2 === "next" ? "primary" : "btn", "data-k": "step2", disabled: busy || !ok || !scanned, onclick: build,
         title: !scanned ? "Scan data first." : null },
        !built ? "Build blind set" : p.scoring_started ? "Add or rebuild..." : "Rebuild...")],
      msBuild && built && !building ? warnNote("The markers changed. Rebuild, keeping the current codes, to use them.")
        : fsBuild && built && !building ? warnNote("The image folders or rules changed. Rebuild to use them.")
        : sc.length && built && !building ? scanNote(sc) : null),
    stepCard(4, s3, ["Score", wsHelp(h, "score", "Score")], p.unblinded
        ? "The genotypes have been revealed. Scores you save from now on are marked as not blind; report them separately."
        : "Score each coded image. File names and genotypes stay hidden.",
      building ? "Available when the blind set is built." : built ? `Scored ${p.scored} of ${p.coded}.`
        + (p.unsaved?.length ? ` ${plural(p.unsaved.length, "image")} with changes that were never saved.` : "")
        + (p.begun?.length ? ` ${plural(p.begun.length, "image")} with answers that were never saved.` : "") : null,
      [h("button", { class: s3 === "next" ? "primary" : "btn", "data-k": "step3", disabled: busy || !built, onclick: score,
         title: !built && !building ? "Build the blind set first."
           : p.unblinded ? "Scores saved now are marked as not blind" : null },
        allScored ? "Open scoring" : p.scored ? "Continue scoring" : "Start scoring"),
       p.scored && !p.unblinded && !p.package ? h("button", { class: "btn", "data-k": "interim", disabled: busy,
         title: "Totals of your answers so far, all images together", onclick: interimReport }, "Interim totals...") : null],
      built && p.coded && !building && !allScored ? h("div", { class: "mini" }, h("div", { style: `width:${Math.min(100, 100 * p.scored / p.coded)}%` })) : null),
    stepCard(5, s4, ["Unblind", wsHelp(h, "unblind", "Unblind")], "Reveal the genotypes and write the results. Do this when scoring is finished.",
      p.unblinded ? "Results are in outputs\\unblinded." : null,
      p.unblinded
        ? [p.results && !busy ? null : h("button", { class: p.results ? "btn" : "primary", "data-k": "results", onclick: () => act("/api/open", { what: "results" }) }, "Open results"),     // else on the Results card
           h("button", { class: "btn", "data-k": "step4", disabled: busy || !built || !p.scored,
             title: "Run the results again, for example after more images were scored", onclick: () => unblind(true) }, "Unblind again...")]
        : [h("label", { class: "check" },
            h("input", { type: "checkbox", "data-k": "finished", checked: st.finished && !!p.scored, disabled: !p.scored, title: p.scored ? null : "Score at least one image first.", onchange: e => { st.finished = e.target.checked; render(); } }),
            "I have finished scoring"),
           h("button", { class: s4 === "next" && st.finished ? "primary" : "btn", "data-k": "step4", disabled: busy || !built || !p.scored || !st.finished,
             title: !built ? "Build the blind set first." : !p.scored ? "Score at least one image first."
               : !st.finished ? "Tick I have finished scoring first." : null,
             onclick: () => unblind() }, "Unblind")]));

  main.replaceChildren(h("div", { class: "wrap" },
    h("div", { class: "p-head" },
      h("div", { class: "p-name" }, h("h2", { title: p.name || null }, p.name || "Project"), h("div", { class: "p-path", title: p.path }, shortPath(p.path))),
      h("div", { class: "p-tools" },
        h("button", { class: "btn", "data-k": "folder", disabled: !p.exists, onclick: () => act("/api/open", { what: "folder" }) }, "Open folder"),
        p.browse && p.browse !== "none" ? h("button", {
          class: "btn" + (p.browse === "locked" ? " locked" : ""), "data-k": "browse", disabled: busy || !ok, onclick: browse,
          title: p.browse === "locked" ? "Off while this project is being scored blind. It opens again after Unblind."
            : p.browse === "after" ? "Look up a code with its genotype and file" : "See each image with its file name and genotype, without scoring",
        }, p.browse === "locked" ? [icon("lock", 14), " Browse images"] : "Browse images") : null,
        h("button", { class: "btn", "data-k": "settings", disabled: !p.has_config || busy, onclick: () => openProjectSettings() }, "Project settings..."))),
    !p.has_config && !busy ? h("div", { class: "banner" }, "This folder has no config.json. Open another project or make a new one.") : null,
    p.config_error ? h("div", { class: "banner" }, "config.json needs a fix before the next step:\n" + p.config_error) : null,
    busy && !runningHere ? h("div", { class: "banner" }, `"${job.title}" is running for another project.`) : null,
    activity(job),
    p.unblinded && p.results && !busy ? resultsCard(p) : null,
    steps,
    built && !building ? secondScorerCard(p, busy) : null,
    built && !building && p.practice ? practiceCard(p, busy) : null,
    p.autofluor ? autofluorCard(p, busy) : null,
    p.flat_field && p.scanned !== null && (p.flat_field.on || !p.flat_field.locked) ? flatFieldCard(p, busy) : null,
    p.bleed && p.scanned !== null ? bleedCard(p, busy) : null));
}

// What changes while a step runs (the share done, the time, the last line); the step card is built
// once and these are updated in place, so the page is not rebuilt every poll (the log kept jumping
// to its end while it was being read).
function activityNow(job) {
  const done = !job.running;
  const pct = job.frac !== null && job.frac !== undefined ? Math.round(100 * job.frac) : null;
  // warnings stay with the finished step, so they do not depend on opening the log (1.21.2)
  // the Scan data card already shows what is wrong with the genotype rules now: a rule put right since the scan was still called wrong here
  const ofRules = w => /^The genotype rule |no genotype rule and counts? as |^The rules in Project settings leave /.test(w);
  const warns = done && job.outcome === "done" ? (job.warnings || []).filter(w => !ofRules(w) && !st.data?.project?.rule_warnings?.includes(w)) : [];
  const meta = job.running
    ? [pct !== null ? `${pct}%` : "working", job.eta_s ? `about ${duration(job.eta_s)} left` : null, `${duration(job.elapsed_s)} so far`].filter(Boolean).join(" · ")
    : job.outcome === "done" ? `Done in ${duration(job.elapsed_s)}` + (warns.length ? ` · ${plural(warns.length, "warning")}` : "")
    : job.outcome ? "Stopped. See the log." : "";
  const width = done ? 100 : pct ?? 0;
  const shown = (st.data?.project?.rule_warnings || []).map(w => `Warning: ${w}`);      // on the Scan data card
  // nor its counts by genotype, once the rules changed
  const over = l => done && (ofRules(l.replace(/^Warning: /, "")) || (st.data?.project?.folders_stale?.scan && l.startsWith("Images per genotype: ")));
  const last = [...st.log].reverse().find(l => l.trim() && !l.startsWith("---") && !shown.includes(l) && !over(l)) || "";
  return { pct, warns, meta, width, last, indet: job.running && pct === null };
}

function activity(job) {
  if (!st.log.length) return null;
  // the last step of another project is not shown here (while it runs, a banner says so)
  if (job.project && st.data?.project?.path && job.project !== st.data.project.path) return null;
  const done = !job.running;
  const cls = done ? (job.outcome === "done" ? " ok" : job.outcome ? " bad" : "") : "";
  const { warns, meta, width, last, indet } = activityNow(job);
  const logBtn = h("button", { class: "btn subtle log-toggle", "data-k": "log", onclick: () => { st.showLog = !st.showLog; render(); } },
    st.showLog ? "Hide log" : "Show log");
  const logBox = st.showLog ? h("pre", { class: "log", id: "log", "data-n": st.log.length }, st.log.join("\n")) : null;
  // finished with nothing to say: one line, so the next step is not pushed down
  if (done && job.outcome === "done" && !warns.length) return h("section", { class: "activity ok brief" },
    h("div", { class: "a-head" }, h("span", { class: "a-title" }, `Last step: ${job.title}`), h("div", { class: "a-last", title: last }, last),
      h("span", { class: "a-meta" }, meta), logBtn), logBox);
  return h("section", { class: "activity" + cls },
    h("div", { class: "a-head" }, h("span", { class: "a-title" }, job.running ? job.title : `Last step: ${job.title}`),
      h("span", { class: "a-meta" }, meta)),
    h("div", { class: "bar" + (indet ? " indet" : "") }, h("div", { style: `transform:scaleX(${width / 100})` })),
    warns.length ? null : h("div", { class: "a-last", title: last }, last),
    warns.length ? h("ul", { class: "warn-list" }, warns.slice(0, 3).map(w => h("li", {}, warnNote(w))),
      warns.length > 3 ? h("li", { class: "a-meta" }, `${warns.length - 3} more in the log.`) : null) : null,
    logBtn, logBox);
}

// Between rebuilds: the running step's numbers, last line and new log lines, in place. The log
// follows new lines only when it is scrolled to its end, so earlier lines can be read meanwhile.
function updateActivity(job) {
  const sec = document.querySelector(".activity");
  if (!sec) return;
  const { meta, width, last, indet } = activityNow(job);
  const set = (sel, text) => { const el = sec.querySelector(sel); if (el && el.textContent !== text) el.textContent = text; };
  set(".a-meta", meta);
  set(".a-last", last);
  const lastEl = sec.querySelector(".a-last");
  if (lastEl) lastEl.title = last;
  const bar = sec.querySelector(".bar");
  if (bar) { bar.classList.toggle("indet", indet); bar.firstChild.style.transform = `scaleX(${width / 100})`; }
  const log = sec.querySelector("#log");
  if (!log) return;
  const shown = Number(log.dataset.n) || 0;
  if (shown === st.log.length) return;
  const atEnd = log.scrollTop + log.clientHeight >= log.scrollHeight - 8;
  if (shown < st.log.length && shown > 0) log.append("\n" + st.log.slice(shown).join("\n"));
  else log.textContent = st.log.join("\n");
  log.dataset.n = st.log.length;
  if (atEnd) log.scrollTop = log.scrollHeight;
}

// One sentence for screen readers when a step starts and when it ends (the numbers in between are
// not read out). The region is in the page from the start, so changes to it are announced. Only a
// change seen while the page is open is said: not the last step's result when the app opens (review).
function announceStep(job) {
  const now = JSON.stringify([job.running, job.title, job.outcome, job.project]);
  const seen = st.stepSeen;
  st.stepSeen = now;
  if (seen === undefined || seen === now) return;
  const text = !job.title ? "" : job.running ? `${job.title} started.`
    : job.outcome === "done" ? `${job.title} done.` : job.outcome ? `${job.title} stopped. See the log.` : "";
  const el = $("#stepStatus");
  if (el) el.textContent = text;
}

// ---------------------------------------------------------------- second scorer

const SCORER_NAME = /^[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}$/;

function secondScorerCard(p, busy) {
  const list = p.second_scorers || [];
  const rows = list.map(s => h("li", { class: "pk" },
    h("div", { class: "pk-text" }, h("b", {}, s.scorer),
      h("span", { class: "pk-meta" }, `${plural(s.images, "image")} · made ${s.made.slice(0, 10)}`)),
    h("span", { class: `chip ${s.imported ? "done" : "wait"}` },
      s.imported ? `Imported: ${s.scored} of ${s.images} scored` : "Waiting for scores"),
    !s.imported && s.folder_found ? h("button", { class: "btn subtle", "data-k": `pk:${s.id}`,
      title: "Zip this folder and send it to the second scorer",
      onclick: () => act("/api/open", { what: "package", id: s.id }) }, "Open package folder") : null));
  return h("section", { class: "extra" },
    h("div", { class: "x-head" },
      h("div", {},
        h("div", { class: "s-title" }, "Second scorer", wsHelp(h, "second_scorer", "a second scorer"), h("span", { class: "chip wait" }, "Optional")),
        h("div", { class: "s-desc" }, "Someone else scores a share of the images on their own. Unblinding reports how well "
          + "you agree; your results use only your answers.")),
      h("div", { class: "x-act" },
        h("button", { class: "btn", "data-k": "pk-make", disabled: busy, onclick: makePackage }, "Make a package..."),
        list.length ? h("button", { class: "btn", "data-k": "pk-import", disabled: busy, onclick: importScores }, "Import scores...") : null)),
    rows.length ? h("ul", { class: "pk-list" }, rows) : null);
}

async function makePackage() {
  const p = st.data.project;
  const name = h("input", { type: "text", id: "pkName", class: "f-input", maxlength: "40", autocomplete: "off", placeholder: "For example: Sam K" });
  const pct = h("input", { type: "range", id: "pkPct", min: "1", max: "100", value: "30" });
  const out = h("output", { for: "pkPct", class: "f-out" });
  const show = () => (out.textContent = `${pct.value}% · about ${plural(Math.max(1, Math.round(p.coded * pct.value / 100)), "image")}`);
  pct.oninput = show;
  show();
  const body = h("div", { class: "form" },
    h("label", { class: "f-label", for: "pkName" }, "Second scorer's name"), name,
    h("label", { class: "f-label", for: "pkPct" }, "Share of each genotype's images"), h("div", { class: "f-range" }, pct, out),
    h("p", { class: "f-help" }, "Images are picked at random within each genotype (at least one each) and shown in a new random order. "
      + "The package holds the coded images and the scoring criteria only: no key, file names or analysis plan. "
      + "Next, choose a new, empty folder outside this project."));
  const asked = ask("Make a package for a second scorer", body, [{ value: true, label: "Choose folder..." }], "Cancel", {
    check: () => SCORER_NAME.test(name.value.trim()) ? null
      : "Give the second scorer a short name: letters, digits, spaces, dots, dashes or underscores (up to 40)." });
  name.focus();
  // without preventDefault the same Enter also pressed the button that opened this window, and it opened again
  name.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); $("#mFootChoices button")?.click(); } };
  if (!(await asked)) return;
  st.log = []; st.since = 0; st.showLog = false;
  act("/api/second-scorer", { action: "export", scorer: name.value.trim(), percent: Number(pct.value) });
}

async function importScores() {
  const go = await ask("Import a second scorer's scores",
    h("span", {}, "Choose the package folder the second scorer sent back (unzip it first). wormscore checks that it is a package made here, "
      + "with the same images and scoring criteria, then keeps the scores in the scorers folder. Your own scores do not change. "
      + "Then run ", h("b", {}, "Unblind"), " again for the agreement tables."),
    [{ value: true, label: "Choose folder..." }]);
  if (!go) return;
  st.log = []; st.since = 0; st.showLog = false;
  act("/api/second-scorer", { action: "import" });
}

// ---------------------------------------------------------------- interim totals (1.17.0)

// Totals of the answers saved so far, all images together: nothing by genotype or about hidden
// repeats (either would show, after a save, which group the image belonged to). Each look is in log.md.
async function interimReport() {
  let r;
  try { r = (await api("/api/interim", {})).report; }
  catch (e) { return toast(e.message); }
  const row = (k, v) => [h("dt", {}, k), h("dd", {}, v)];
  const list = obj => Object.entries(obj).filter(([, n]) => n).map(([k, n]) => `${k} ${n}`).join(", ") || "none";
  const time = m => m >= 90 ? `about ${Math.round(m / 60)} hours` : `about ${m} minutes`;
  const d = r.drift;
  const body = h("div", { class: "interim" },
    h("dl", {},
      ...row("Scored", `${r.scored} of ${r.coded}` + (r.unusable ? ` (${r.unusable} not usable)` : "")),
      ...(r.unusable ? row("Not usable because", Object.entries(r.unusable_reasons).map(([k, n]) => `${k}: ${n}`).join("; ")) : []),
      ...(r.neurons ? row("Calls", list(r.calls)) : []),
      ...(r.judged ? row("Defect call in", `${r.affected} of ${r.judged} animals (${r.affected_pct}%)`) : []),
      ...(r.usable ? row("Confidence", list(r.confidence)) : []),
      ...(d ? row("First half, second half", `${d.first}% and ${d.second}% with a defect call`) : []),
      ...(r.minutes_per_image !== null ? row("Pace", `${r.minutes_per_image} min per image`
        + (r.left ? `; ${time(r.minutes_left)} left` : "")) : [])),
    d?.large ? h("p", { class: "pv warn" }, "The two halves differ by 20 points or more. The codes are in random order, "
      + "so both halves hold the same mix of genotypes on average: re-read the criteria and the reference images "
      + "before you go on.") : null,
    h("p", { class: "f-help" }, "All images together. Results by genotype stay hidden until you unblind. "
      + "This look is recorded in log.md."));
  await ask("Interim totals", body, [], "Close", { wide: true });
}

// ---------------------------------------------------------------- bleed-through check (1.20.0)

// Projects with an identity channel: measure each marker's light in the other channel on
// single-label control images. Identity-only controls matter most: that light would add to the
// measured reporter.
function bleedCard(p, busy) {
  const kinds = [["identity-only", `${p.identity_label}-only`], ["reporter-only", `${p.marker_label}-only`]];
  const rows = kinds.filter(([k]) => p.bleed[k]).flatMap(([k]) => {
    const r = p.bleed[k], j = r.joint;
    const one = h("li", { class: "pk" }, h("div", { class: "pk-text" },
      h("b", {}, `${r.from} into ${r.into}: ${r.median_pct}%`),
      h("span", { class: "pk-meta" }, `median of ${plural(r.images, "control image")}, range ${r.min_pct} to ${r.max_pct}% · ${r.measured.slice(0, 10)}`)));
    if (!j) return [one];
    // several identity channels (1.26.0): all fitted together, since they label the same cells
    const left = (j.not_separable || 0) + (j.missing || 0) + (j.too_little || 0);
    return [one, h("li", { class: "pk" }, h("div", { class: "pk-text" },
      h("b", {}, `All identity channels into ${r.into}: ` + (j.channels.length
        ? j.channels.map(c => `${c.from} ${c.median_pct}%`).join(", ") : "not measured")),
      h("span", { class: "pk-meta" }, j.channels.length
        ? `fitted together, medians of ${plural(j.images, "control image")}` + (left ? `; ${plural(left, "image")} left out` : "")
        : j.not_separable ? "The channels were too alike to separate in these images."
        : j.missing ? "Not every identity channel was found in these images." : "Too little signal in these images.")))];
  });
  return h("section", { class: "extra" },
    h("div", { class: "x-head" },
      h("div", {},
        h("div", { class: "s-title" }, "Bleed-through check", wsHelp(h, "bleed", "bleed-through"), h("span", { class: "chip wait" }, "Optional")),
        h("div", { class: "s-desc" }, `Image animals with one marker only, at this project's settings, and choose their folder. `
          + `${p.identity_label}-only controls matter most: their light would add to the measured ${p.marker_label}.`)),
      h("div", { class: "x-act" },
        kinds.map(([k, label]) => h("button", { class: "btn", "data-k": `bleed-${k}`, disabled: busy,
          onclick: () => { st.log = []; st.since = 0; st.showLog = false; act("/api/bleed", { kind: k }); } }, `${label} controls...`)))),
    rows.length ? h("ul", { class: "pk-list" }, rows) : null);
}

// ---------------------------------------------------------------- flat-field correction (1.21.0)

// Reference-slide images from each imaging session even out the light across the field and between
// sessions. Set before scoring; Build corrects the reporter planes before anything is shown or measured.
function flatFieldCard(p, busy) {
  const ff = p.flat_field, on = ff.on, sm = ff.summary;
  const range = (xs, unit = "") => {
    const lo = Math.min(...xs), hi = Math.max(...xs);
    return lo === hi ? `${lo}${unit}` : `${lo} to ${hi}${unit}`;
  };
  const what = on ? [on.across_field ? "across the field" : null, on.between_sessions ? "between sessions" : null]
    .filter(Boolean).join(" and ") : "";
  const row = on && sm ? h("ul", { class: "pk-list" }, h("li", { class: "pk" }, h("div", { class: "pk-text" },
    h("b", {}, `Corrected ${what}`),
    h("span", { class: "pk-meta" }, [
      `${plural(sm.sessions.length, "session")}, ${plural(sm.reference_images, "slide image")}`,
      on.across_field ? `dimmest point ${range(sm.sessions.map(s => Math.round(s.light_min_pct)))}% of the average` : null,
      on.between_sessions && sm.sessions.length > 1 ? `factors ${range(sm.sessions.map(s => s.factor))}` : null,
      sm.dark_folder ? "dark images subtracted" : "no dark images",
    ].filter(Boolean).join(" · "))))) : null;
  // after Build: images whose own session had no slide images (warned in the Build log too)
  const b = on && ff.build, warn = b && (b.other || b.none) ? [
    b.other ? `${plural(b.other, "image")} used another day's slide images` : null,
    b.none ? `${plural(b.none, "image")} could not be corrected` : null,
  ].filter(Boolean).join(", ") + (ff.locked ? ". Coded images stay as they were scored."
    : ". Add slide images for those days to correct them fully.") : null;
  return h("section", { class: "extra" },
    h("div", { class: "x-head" },
      h("div", {},
        h("div", { class: "s-title" }, "Flat-field correction", wsHelp(h, "flat_field", "flat-field correction"),
          h("span", { class: `chip ${on ? "done" : "wait"}` }, on ? "On" : "Optional")),
        h("div", { class: "s-desc" }, on ? "Build corrects the reporter in every image before it is shown or measured."
          : "Image a uniform fluorescent slide in each imaging session, at this project's settings. "
            + "The light is then evened out across the field and between sessions before you score.")),
      h("div", { class: "x-act" },
        on ? h("button", { class: "btn", "data-k": "ff-sessions", disabled: busy, onclick: () => flatFieldSessions(p) }, "Sessions...")
          : h("button", { class: "btn", "data-k": "ff-set", disabled: busy || !!ff.locked, title: ff.locked || null,
            onclick: () => flatFieldDialog(p) }, "Slide images..."))),
    row,
    warn ? warnNote(warn, { title: "Listed in key.csv, column flat_field" }) : null);
}

// With the correction on: add slide images for later days (allowed after scoring began: nothing
// already coded changes); start again or turn off only before scoring (either would change scored images).
async function flatFieldSessions(p) {
  const ff = p.flat_field;
  const choices = [{ value: "add", label: "Add slide images...",
    desc: ff.locked ? "For images you add later. Coded images stay as they were scored."
      : "For days imaged since. Sessions already in use do not change." }];
  if (!ff.locked) choices.push(
    { value: "change", label: "Start again with new slide images...", desc: "Replaces every session. The blind set is rebuilt with the same codes." },
    { value: "off", label: "Turn off", desc: "Images are used as recorded." });
  const v = await ask("Flat-field sessions", ff.locked ? ff.locked + " Slide images for later days can still be added." : "", choices);
  if (!v) return;
  if (v === "change") return flatFieldDialog(p);
  if (v === "off") return flatFieldOff();
  st.log = []; st.since = 0; st.showLog = false;
  act("/api/flat-field", { action: "add" });
}

async function flatFieldDialog(p) {
  const on = p.flat_field.on || { across_field: true, between_sessions: true };
  const box = (id, label, checked) => h("label", { class: "check" },
    h("input", { type: "checkbox", id, checked }), label);
  const built = p.coded !== null && p.coded !== undefined;
  const body = h("div", { class: "form" },
    box("ffAcross", "Even out the light across the field", on.across_field),
    box("ffBetween", "Even out the brightness between sessions", on.between_sessions),
    box("ffDark", "I also have dark images (taken with the light off)", false),
    h("p", { class: "f-help" }, "Take the slide images on the same microscope, with the same settings, on each day you imaged. "
      + "Images from a day without them use the nearest day's, with a warning."
      + (built ? " The blind set is rebuilt with the same codes." : "")));
  const go = await ask("Flat-field correction", body, [{ value: true, label: "Choose folder..." }], "Cancel", {
    check: () => $("#ffAcross").checked || $("#ffBetween").checked ? null : "Choose at least one thing to correct." });
  if (!go) return;
  st.log = []; st.since = 0; st.showLog = false;
  act("/api/flat-field", { action: "set", across_field: $("#ffAcross").checked, between_sessions: $("#ffBetween").checked,
    dark: $("#ffDark").checked });
}

async function flatFieldOff() {
  const p = st.data.project;
  const built = p.coded !== null && p.coded !== undefined;
  const go = await ask("Turn off flat-field correction?", "The images are then used as recorded."
    + (built ? " The blind set is rebuilt with the same codes." : ""), [{ value: true, label: "Turn off", plain: true }]);
  if (!go) return;
  st.log = []; st.since = 0; st.showLog = false;
  act("/api/flat-field", { action: "off" });
}

// ---------------------------------------------------------------- gut autofluorescence check (1.22.0)

// After unblinding, in projects whose images also recorded a channel with no label: outlines that are bright
// there too may be gut granules, which glow in every channel. Flags are reported, never used to change a call.
function autofluorCard(p, busy) {
  const af = p.autofluor, r = af.result;
  const row = r && !r.old ? h("ul", { class: "pk-list" }, h("li", { class: "pk" }, h("div", { class: "pk-text" },
    h("b", {}, `${r.flagged} of ${plural(r.regions, "region")} also bright in ${r.channel}`),
    h("span", { class: "pk-meta" }, Object.entries(r.by_genotype).flatMap(([g, v], i) =>
      [i ? ", " : "", ...wsGeno.nodes(h, g), ` ${v.flagged} of ${v.regions}`]), ` \u00b7 ${r.checked.slice(0, 10)}`)))) : null;
  return h("section", { class: "extra" },
    h("div", { class: "x-head" },
      h("div", {},
        h("div", { class: "s-title" }, "Gut autofluorescence check", wsHelp(h, "autofluor", "the gut autofluorescence check"),
          h("span", { class: "chip wait" }, "Optional")),
        h("div", { class: "s-desc" }, `Gut granules glow in every channel; the reporter does not. Each outline is also measured `
          + `in the ${af.channel} channel, which the project does not use. It should carry no label.`)),
      h("div", { class: "x-act" },
        h("button", { class: "btn", "data-k": "af-check", disabled: busy,
          onclick: () => { st.log = []; st.since = 0; st.showLog = false; act("/api/autofluor", {}); } }, r ? "Check again" : "Check outlines"))),
    row,
    r?.old ? warnNote(`Outlines, or the images in the results, changed after the check of ${r.checked.slice(0, 10)}, so its numbers are not shown. Click Check again.`) : null,
    r && r.flagged && !r.old ? warnNote(`${plural(r.flagged, "region")} may be gut autofluorescence rather than the cell. `
      + `Look at ${r.flagged === 1 ? "it" : "them"} again before you report; the list is in outputs\\unblinded\\autofluorescence.csv.`) : null);
}

// ---------------------------------------------------------------- practice sets (1.13.0)

// In a project: record a practice set you scored (before scoring), or make one from this project
// once it is unblinded, to train a new scorer.
function practiceCard(p, busy) {
  const pr = p.practice;
  const rows = pr.results.map(r => h("li", { class: "pk" },
    h("div", { class: "pk-text" }, h("b", {}, `${plural(r.total, "image")} from \u201c${r.source}\u201d`),
      h("span", { class: "pk-meta" }, [r.measure ? `${r.percent}% agreement on ${r.measure}s` + (r.kappa !== "" ? `, kappa ${r.kappa}` : "") : "",
        r.practised].filter(Boolean).join(" \u00b7 "))),
    r.same_criteria ? null : h("span", { class: "chip wait", title: "The practice set used other scoring criteria than this project" }, "Other criteria")));
  return h("section", { class: "extra" },
    h("div", { class: "x-head" },
      h("div", {},
        h("div", { class: "s-title" }, "Practice set", wsHelp(h, "practice", "a practice set"), h("span", { class: "chip wait" }, "Optional")),
        h("div", { class: "s-desc" }, p.unblinded
          ? "Train a new scorer with some of these images, using your saved answers as the key."
          : "Scored a practice set before this project? Record it, and the Methods draft says so.")),
      h("div", { class: "x-act" },
        p.unblinded ? h("button", { class: "btn", "data-k": "pr-make", disabled: busy, onclick: makePracticeSet }, "Make a practice set...")
          : h("button", { class: "btn", "data-k": "pr-add", disabled: busy, onclick: addPracticeResult }, "Add a practice result..."))),
    rows.length ? h("ul", { class: "pk-list" }, rows) : null,
    pr.sets_made && p.unblinded ? h("p", { class: "pk-meta pr-made" }, `${plural(pr.sets_made, "practice set")} made from this project.`) : null);
}

async function makePracticeSet() {
  const n = h("input", { type: "number", id: "prN", class: "f-input pr-n", min: "1", max: "500", step: "1", value: "20" });
  const sure = h("input", { type: "checkbox", id: "prSure", checked: true });
  const body = h("div", { class: "form" },
    h("label", { class: "f-label", for: "prN" }, "Number of images"), n,
    h("label", { class: "check pr-sure" }, sure, "Only images you marked sure"),
    h("p", { class: "f-help" }, "Images are taken in turn from each genotype, with your saved answers as the answer key. "
      + "The set has no genotypes or file names. Next, choose a new, empty folder outside this project."));
  const go = await ask("Make a practice set", body, [{ value: true, label: "Choose folder..." }], "Cancel", {
    check: () => { const v = Number(n.value); return Number.isInteger(v) && v >= 1 && v <= 500 ? null : "Choose 1 to 500 images."; } });
  if (!go) return;
  st.log = []; st.since = 0; st.showLog = false;
  act("/api/practice", { action: "make", n: Number(n.value), sure_only: sure.checked });
}

async function addPracticeResult() {
  const go = await ask("Add a practice result",
    "Choose the practice set folder you scored. wormscore compares your answers with its answer key again and "
    + "writes the result to log.md; the Methods draft then says you practised.",
    [{ value: true, label: "Choose folder..." }]);
  if (!go) return;
  const r = await act("/api/practice", { action: "add" });
  if (r?.result) toast(`Practice result recorded (${plural(r.result.total, "image")}).`, "ok");
}

const MEASURE_NAMES = { usable: "Usable image?", "animal affected (primary)": "Animal affected",
  "animal affected (secondary)": "Animal affected (secondary)", "neuron call": "Neuron calls", "cells seen": "Cells seen" };

// A practice set's own view: Score, then (once every image is scored) the comparison with the key.
function practiceView(p, job) {
  const busy = job.running, r = p.practice_set || {};
  const total = r.total ?? p.coded ?? 0, scored = r.scored ?? p.scored, all = !!r.done;
  const k = v => v === "" || v === null || v === undefined ? "\u2013" : v;
  const compare = all && r.measures ? h("section", { class: "results-card", "aria-labelledby": "prHead" },
    h("div", { class: "r-top" }, h("h3", { id: "prHead" }, "Your answers and the key")),
    h("table", { class: "r-table" },
      h("thead", {}, h("tr", {}, ...["Answer", "Same", "Agreement", "Kappa"].map(t => h("th", { scope: "col" }, t)))),
      h("tbody", {}, ...r.measures.map(m => h("tr", {}, h("th", { scope: "row" }, MEASURE_NAMES[m.measure] || m.measure),
        h("td", {}, `${m.same_answer} of ${m.pairs}`), h("td", {}, `${m.percent_agreement}%`), h("td", {}, k(m.kappa)))))),
    r.differences.length
      ? [h("h4", { class: "pr-h" }, `Where you differed (${r.differences.length})`),
         h("table", { class: "r-table" },
           h("thead", {}, h("tr", {}, ...["Image", "Answer", "Yours", "Key"].map(t => h("th", { scope: "col" }, t)))),
           h("tbody", {}, ...r.differences.map(d => h("tr", {}, h("th", { scope: "row" }, d.code), h("td", {}, d.answer),
             h("td", {}, d.yours), h("td", {}, d.key)))))]
      : h("p", { class: "r-sub" }, "Every answer matched the key."),
    h("p", { class: "r-sub" }, "Open scoring to look at an image again. To record this practice in your own project, "
      + "open it and use Add a practice result.")) : null;
  return h("div", { class: "wrap" },
    h("div", { class: "p-head" },
      h("div", { class: "p-name" }, h("h2", { title: p.name || null }, p.name || "Practice set"), h("div", { class: "p-path" }, breakable(p.path))),
      h("div", { class: "p-tools" },
        h("button", { class: "btn", "data-k": "folder", disabled: !p.exists, onclick: () => act("/api/open", { what: "folder" }) }, "Open folder"))),
    all ? null : h("div", { class: "note" }, h("b", {}, "Practice set"),
      h("span", {}, "Score every image on your own. When all are scored, your answers are compared with the answer key here.")),
    r.error ? h("div", { class: "banner" }, r.error) : null,
    p.config_error ? h("div", { class: "banner" }, "config.json needs a fix:\n" + p.config_error) : null,
    activity(job),
    compare,
    h("ol", { class: "steps" },
      stepCard(1, all ? "done" : "next", "Score", "Score each coded image.",
        all ? `All ${total} scored.` : `Scored ${scored} of ${total}.`,
        [h("button", { class: all ? "btn" : "primary", "data-k": "step3", disabled: busy || !total, onclick: score },
          all ? "Open scoring" : scored ? "Continue scoring" : "Start scoring")],
        total ? h("div", { class: "mini" }, h("div", { style: `width:${Math.min(100, 100 * scored / total)}%` })) : null)));
}

// A second scorer's own view of a package: only Score, and how to send it back.
function packageView(p, job) {
  if (p.package?.practice) return practiceView(p, job);
  const busy = job.running;
  const all = p.coded > 0 && p.scored >= p.coded;
  return h("div", { class: "wrap" },
    h("div", { class: "p-head" },
      h("div", { class: "p-name" }, h("h2", { title: p.name || null }, p.name || "Package"), h("div", { class: "p-path" }, breakable(p.path))),
      h("div", { class: "p-tools" },
        h("button", { class: "btn", "data-k": "folder", disabled: !p.exists, onclick: () => act("/api/open", { what: "folder" }) }, "Open folder"))),
    h("div", { class: "note" }, h("b", {}, `Second-scorer package for ${p.package.scorer}`),
      h("span", {}, "Score every image on your own, without asking how anyone else scored it. When you have finished, "
        + "zip this whole folder and send it back to the person who gave it to you. Do not rename or change its files.")),
    p.config_error ? h("div", { class: "banner" }, "config.json needs a fix:\n" + p.config_error) : null,
    activity(job),
    h("ol", { class: "steps" },
      stepCard(1, all ? "done" : "next", "Score", "Score each coded image in the scoring window. This package has no file names or genotypes.",
        all ? `All ${p.coded} scored. Zip this folder and send it back.` : `Scored ${p.scored} of ${p.coded ?? 0}.`,
        [h("button", { class: all ? "btn" : "primary", "data-k": "step3", disabled: busy || !p.coded, onclick: score },
          p.scored ? "Continue scoring" : "Start scoring")],
        p.coded ? h("div", { class: "mini" }, h("div", { style: `width:${Math.min(100, 100 * p.scored / p.coded)}%` })) : null)));
}

// ---------------------------------------------------------------- scoring form (in Project settings)

// The form as the scoring page reads it (config.json "scoring"), from the builder's answers.
function formForPreview(m) {
  const asQ = (q, i) => ({
    id: `p${i}`, label: q.label || "Untitled question", type: q.type, required: q.required,
    skip_when_calls: (q.ask || "neuron") === "neuron" ? q.skip_when : [],
    options: [...answersOf(q), ...(q.cant_tell ? [q.cant_tell] : [])],
    definitions: DEFINED.includes(q.type) ? q.defs || {} : {},
  });
  return {
    neurons: m.neurons.length ? m.neurons.map((n, i) => n || `Neuron ${i + 1}`) : ["Neuron 1"],
    calls: m.calls.map(c => c.text || "(call)"),
    call_definitions: Object.fromEntries(m.calls.map(c => [c.text || "(call)", { text: c.def || "", image: c.image || "" }])),
    sides: m.sides ? ["left", "right"] : [],
    count_question: { label: m.count.label || "(count question)", options: m.count.options },
    neuron_questions: m.questions.map(asQ).filter((_, i) => (m.questions[i].ask || "neuron") === "neuron"),
    side_questions: m.questions.map(asQ).filter((_, i) => m.questions[i].ask === "side"),
    animal_questions: m.questions.map(asQ).filter((_, i) => m.questions[i].ask === "animal"),
    rules: m.rules,
    neuron_order: (m.order || "").trim(),
  };
}

const splitList = text => text.split(",").map(s => s.trim()).filter(Boolean);
const splitLines = text => text.split("\n").map(s => s.trim()).filter(Boolean);
// The answers a question offers (without "can't tell"): a count's are its numbers, the last may be "N+".
function countAnswers(c) {
  const lo = Number(c?.min), hi = Number(c?.max);
  if (!Number.isInteger(lo) || !Number.isInteger(hi) || lo < 0 || hi <= lo || hi - lo > 40) return [];
  return [...Array(hi - lo).keys()].map(k => String(lo + k)).concat(c.top ? `${hi}+` : String(hi));
}
const answersOf = q => q.type === "yesno" ? ["yes", "no"] : q.type === "count" ? countAnswers(q.count) : q.options;
const RANKED = ["scale", "count"];
const DEFINED = ["choice", "scale"];     // answer types whose answers can each have a definition and image
const TYPE_NAMES = { yesno: "Yes / No", choice: "Choice", scale: "Scale", count: "Count" };
const ROLLUP_NAMES = {
  worst: "Worst neuron (the highest level of any neuron)", mean: "Mean level of the neurons that were assessed",
  sum: "Total over the neurons", mean_per_neuron: "Mean per assessed neuron",
};
const SIDE_ROLLUP_NAMES = {      // the same rollups for a question asked for each side (1.14.0)
  worst: "Worse side (the higher level)", mean: "Mean level of the sides that were assessed",
  sum: "Total over both sides", mean_per_neuron: "Mean per assessed side",
};
const ASK_NAMES = [["neuron", "For each neuron"], ["side", "For each side (left, right)"], ["animal", "Once per animal"]];
const ROLLUPS = { scale: ["worst", "mean"], count: ["sum", "mean_per_neuron"] };

// The Scoring form section: an editor on the left, a live preview on the right. Returns the
// element and payload(), which is null when the form cannot be changed here.
function formSection(info) {
  const m = structuredClone(info.model);
  // where each neuron stood when the page was opened, null for an added one: a neuron that is moved, renamed or taken out keeps
  // its saved calls and outlines, and one that is added in its place gets none of them
  m.neurons_from = m.neurons.map((_, i) => i);
  let off = !!(info.locked || info.readonly);
  let reason = "";      // why a locked form is changed anyway; written to log.md with the change
  let lastCount = null;  // the count answers while "Ask a count for each image" is off, to restore them
  const edit = h("div", { class: "sf-edit" });
  const prev = h("div", { class: "sf-prev" });
  const root = h("div", { class: "sf" });

  const move = (arr, j, d) => {
    const k = j + d;
    if (k < 0 || k >= arr.length) return;
    for (const xs of arr === m.neurons && m.neurons_from ? [arr, m.neurons_from] : [arr]) [xs[j], xs[k]] = [xs[k], xs[j]];
    drawAll();
  };
  // confirm(j): a question to ask before removing row j (a filled-in question), or null to remove at once.
  const tools = (arr, j, what, min = 0, confirm = null) => off ? null : h("span", { class: "sf-tools" },
    h("button", { class: "ghost icon sm", title: "Move up", "aria-label": `Move ${what} up`, disabled: j === 0, onclick: () => move(arr, j, -1) }, icon("up", 14)),
    h("button", { class: "ghost icon sm", title: "Move down", "aria-label": `Move ${what} down`, disabled: j === arr.length - 1, onclick: () => move(arr, j, 1) }, icon("down", 14)),
    h("button", { class: "ghost icon sm", title: "Remove", "aria-label": `Remove ${what}`, disabled: arr.length <= min,
      onclick: async () => {
        const q = confirm?.(j);
        if (q && !(await ask(q.title, q.body, [{ value: true, label: "Remove" }]))) return;
        arr.splice(j, 1);
        if (arr === m.neurons) m.neurons_from?.splice(j, 1);
        removedRow = true;
        drawAll();
      } }, icon("close", 14)));
  const confirmQuestion = j => m.questions[j].label.trim() ? {
    title: `Remove question ${j + 1}?`,
    body: `“${m.questions[j].label.trim()}” and its answers and analysis settings are removed from the criteria. `
      + "Nothing is saved until you press Save; Cancel at the bottom keeps the criteria as they were.",
  } : null;
  const text = (value, set, attrs = {}) => h("input", { type: "text", class: "f-input", value: value ?? "", autocomplete: "off",
    disabled: off, ...attrs, oninput: e => { set(e.target.value); drawPreview(); } });
  const check = (checked, label, set, attrs = {}) => h("label", { class: "sf-check" },
    h("input", { type: "checkbox", checked: !!checked, disabled: off, ...attrs, onchange: e => { set(e.target.checked); drawAll(); } }), label);
  const outcomes = () => [...new Set(m.questions.map(q => q.outcome).filter(Boolean))];
  // review of 1.26.31: a skip rule belongs to its call (the object), not to its text. Renaming every rule that named
  // a call's old text moved another call's rule while a new call was typed through its name ("missing (unsure)").
  const skips = new WeakMap();
  const skipsOf = q => {
    if (!skips.has(q)) skips.set(q, new Set(m.calls.filter(c => (q.skip_when || []).includes(c.text))));
    return skips.get(q);
  };
  const syncSkips = () => {
    for (const q of m.questions) q.skip_when = [...new Set(m.calls.filter(c => skipsOf(q).has(c)).map(c => c.text))];
  };
  m.questions.forEach(skipsOf);

  // One answer's definition and optional reference image, under the answer. get() is {text, image};
  // put(patch) changes it. The image is copied into the project's criteria/ folder when it is added.
  // which answers' images are being added: a redraw meanwhile keeps their button busy. Each answer has a
  // token tied to its call or question (not to its place, "Call 2", which changes when a row above is
  // removed during an upload: "Adding..." then showed on another row)
  const adding = new Set();
  const tokens = new WeakMap();
  const token = (obj, sub = "") => {
    let m = tokens.get(obj);
    if (!m) tokens.set(obj, (m = new Map()));
    if (!m.has(sub)) m.set(sub, {});
    return m.get(sub);
  };
  // the answer's image button: its thumbnail, or Add image
  const imageButton = tok => [...edit.querySelectorAll(".sf-thumb, .sf-add-img")].find(b => b.wsTok === tok);
  const addImage = (tok, put) => {
    const busy = on => {
      on ? adding.add(tok) : adding.delete(tok);
      drawAll();
      if (!on && document.activeElement === document.body) imageButton(tok)?.focus();
    };
    const pick = h("input", { type: "file", accept: "image/png,image/jpeg", hidden: true, onchange: () => {
      const file = pick.files?.[0];
      if (!file) return;
      busy(true);
      const read = new FileReader();
      read.onload = async () => {
        try {
          const r = await api("/api/project-settings", { action: "criteria-image", data: read.result, name: file.name });
          put({ image: r.path });
          busy(false);
        } catch (e) { busy(false); toast(e.message); }
      };
      read.onerror = () => { busy(false); toast("That file could not be read."); };
      read.readAsDataURL(file);
    } });
    document.body.append(pick);
    pick.click();
    setTimeout(() => pick.remove(), 60000);
  };
  const opened = new Set();     // answers whose empty definition line was asked for
  const defLine = (what, tok, get, put) => {
    const d = get();
    if (!d.text && !d.image && !opened.has(what)) return off ? null : h("button", { class: "linkish sf-def-add",
      "aria-label": `Add a definition for ${what}`, onclick: () => {
        opened.add(what);
        drawAll();
        edit.querySelector(`[aria-label="${CSS.escape(what)}: definition"]`)?.focus();
      } }, "Add definition");
    return h("div", { class: "sf-def" },
      h("span", { class: "sf-def-k", "aria-hidden": "true" }, "means"),
      text(d.text, v => put({ text: v }), { placeholder: "What it looks like (optional)", "aria-label": `${what}: definition`, maxlength: 300 }),
      d.image ? h("span", { class: "sf-img" },
        Object.assign(h("button", { class: "sf-thumb", title: "Show the reference image", "aria-label": `Show the reference image for ${what}`,
          onclick: () => wsForm.zoom(h, d.image, what, d.text) }, h("img", { src: "/" + d.image, alt: "" })), { wsTok: tok }),
        off ? null : h("button", { class: "ghost icon sm", title: "Remove the image", "aria-label": `Remove the reference image for ${what}`,
          onclick: () => { put({ image: "" }); drawAll(); imageButton(tok)?.focus(); } }, icon("close", 14)))
        : off ? null : Object.assign(h("button", { class: "btn subtle sm sf-add-img",
          title: "A PNG or JPEG example from outside this blind set, such as a pilot or a published figure. "
            + "The scorer compares its shape; its brightness depends on how it was saved.",
          "aria-label": `Add a reference image for ${what}`, disabled: adding.has(tok), onclick: () => addImage(tok, put) },
          adding.has(tok) ? "Adding..." : "Add image"), { wsTok: tok }));
  };
  const callDef = (c, j) => defLine(`Call ${j + 1}`, token(c), () => ({ text: c.def || "", image: c.image || "" }),
    p => { if ("text" in p) c.def = p.text; if ("image" in p) c.image = p.image; });
  // called by its place: a name that was just changed can't be found again when the page is drawn anew, and "Add definition" did nothing
  const answerDef = (q, j, i, what = "answer", a = () => q.options[i]) => defLine(`Question ${j + 1}, ${what} ${i + 1}`, token(q, a()),
    () => (q.defs ||= {})[a()] || { text: "", image: "" }, p => { q.defs ||= {}; q.defs[a()] = { text: "", image: "", ...q.defs[a()], ...p }; });
  // a renamed answer keeps its definition
  const renameDef = (q, from, to) => {
    if (!q.defs || from === to || !q.defs[from] || q.defs[to]) return;
    q.defs[to] = q.defs[from];
    delete q.defs[from];
  };

  const neuronsCard = () => h("div", { class: "s-card sf-card" },
    h("div", { class: "f-label" }, "Neurons in each image"),
    h("div", { class: "f-help" }, "Each one gets its own call and questions, in this order."),
    m.neurons.map((n, j) => h("div", { class: "sf-row" },
      text(n, v => { m.neurons[j] = v; }, { "aria-label": `Neuron ${j + 1} name` }), tools(m.neurons, j, `neuron ${j + 1}`, 1))),
    off || m.neurons.length >= 8 ? null : h("button", { class: "btn subtle add",
      onclick: () => { m.neurons.push(`Neuron ${m.neurons.length + 1}`); m.neurons_from?.push(null); drawAll(); } }, "Add neuron"),
    m.neurons.length > 1 ? [
      h("label", { class: "f-label", for: "sfOrder" }, m.neurons.length === 2 && m.neurons.every(n => n.trim())
        ? `How to tell ${m.neurons[0]} from ${m.neurons[1]} (optional)` : "How to tell the neurons apart (optional)"),
      h("div", { class: "f-help" }, "Shown while scoring. Go by position, not by brightness. Left empty, the results say that the "
        + "scorer chose the order."),
      text(m.order || "", v => { m.order = v; }, { id: "sfOrder", maxlength: 300, placeholder: "For example: Neuron 1 is the one nearer the nose" }),
    ] : null,
    check(m.sides, "Also ask which side each neuron is on (left / right)", v => { m.sides = v; }));

  const callsCard = () => h("div", { class: "s-card sf-card" },
    h("div", { class: "f-label" }, "Call for each neuron"),
    h("div", { class: "f-help" }, "Tick the calls that count as a defect. The last call means the neuron was not seen."),
    m.calls.flatMap((c, j) => [h("div", { class: "sf-row" },
      text(c.text, v => {
        c.text = v;
        syncSkips();
      }, { "aria-label": `Call ${j + 1}`, onchange: drawAllSoon }),
      h("label", { class: "sf-check tight" }, h("input", { type: "checkbox", checked: c.defect, disabled: off,
        onchange: e => { c.defect = e.target.checked; drawAll(); } }), "defect"),
      tools(m.calls, j, `call ${j + 1}`, 2)), callDef(c, j)]),
    off ? null : h("button", { class: "btn subtle add", onclick: () => {
      m.calls.splice(Math.max(m.calls.length - 1, 0), 0, { text: "", defect: true, def: "", image: "" });
      drawAll();
    } }, "Add call"));

  const radioRow = (j, key, label, choices, current, pick) => h("div", { class: "sf-opts", role: "radiogroup", "aria-label": `Question ${j + 1}: ${label}` },
    choices.map(([value, text]) => h("label", { class: "sf-check" },
      h("input", { type: "radio", name: `sf${key}${j}`, checked: current === value, disabled: off,
        onchange: () => { pick(value); drawAll(); } }), text)));

  const setType = (q, t) => {
    q.type = t;
    if ((t === "choice" || t === "scale") && !q.options.length) q.options = t === "scale" ? ["none", "mild", "severe"] : ["yes", "no"];
    if (t === "count" && !q.count) q.count = { min: 0, max: 5, top: true };
    if (RANKED.includes(t)) {
      q.defect = [];
      if (!ROLLUPS[t].includes(q.rollup)) q.rollup = ROLLUPS[t][0];
      q.cutoff = "";
    } else {
      q.defect = q.defect.filter(d => answersOf(q).includes(d));
    }
  };

  const countInputs = (q, j) => {
    const num = (key, label) => h("label", { class: "sf-inline" }, label,
      h("input", { type: "number", class: "f-input sf-number", min: 0, max: 999, step: 1, value: q.count[key], disabled: off,
        "aria-label": `Question ${j + 1}: ${label === "from" ? "lowest" : "highest"} count`,
        oninput: e => { q.count[key] = e.target.value === "" ? "" : Number(e.target.value); drawPreview(); },
        onchange: drawAllSoon }));
    return h("div", { class: "sf-count" }, num("min", "from"), num("max", "to"),
      check(q.count.top, `The last answer means that many or more (${q.count.max ?? "N"}+)`, v => { q.count.top = v; }));
  };

  // The cutoff, set before scoring: an animal at or past it is "affected", tested with Fisher's exact test.
  const cutoffSelect = (q, j) => {
    const answers = answersOf(q);
    const choices = q.type === "scale" ? answers.slice(1).map(a => [a, `${a} or worse`])
      // a whole number, and no more than the box allows: 2.5 stopped the form from drawing, 99999999 hung the window
      : [...Array(Math.min(Math.max(Math.floor(Number(q.count?.max)) || 0, 1), 999)).keys()].map(k => [String(k + 1), `${k + 1} or more`]);
    if (q.cutoff && !choices.some(([v]) => v === q.cutoff)) q.cutoff = "";
    return h("select", { class: "f-input sf-select", disabled: off, "aria-label": `Question ${j + 1}: cutoff`,
      onchange: e => { q.cutoff = e.target.value; } },
      [["", "No cutoff"], ...choices].map(([v, l]) => h("option", { value: v, selected: q.cutoff === v }, l)));
  };

  const questionCard = (q, j) => {
    const answers = answersOf(q);
    const ranked = RANKED.includes(q.type), perAnimal = q.ask === "animal", perSide = q.ask === "side";
    const row = (label, ...body) => [h("span", { class: "sf-k" }, label), h("div", { class: "sf-v" }, ...body)];
    return h("div", { class: "s-card sf-card sf-q" },
      h("div", { class: "sf-row sf-q-head" }, h("span", { class: "sf-num" }, `${j + 1}`),
        text(q.label, v => { q.label = v; }, { placeholder: "The question, e.g. Axon reaches the nerve ring?", "aria-label": `Question ${j + 1}` }),
        tools(m.questions, j, `question ${j + 1}`, 0, confirmQuestion)),
      h("div", { class: "sf-grid" },
        ...row("Asked", radioRow(j, "Ask", "asked", ASK_NAMES, q.ask || "neuron",
          v => {
            q.ask = v;
            if (v !== "neuron") { q.skip_when = []; skipsOf(q).clear(); }      // only a neuron has a call to skip on
            if (v === "animal") q.rollup = "";
            else if (ranked && !q.rollup) q.rollup = ROLLUPS[q.type][0];
          })),
        ...row("Answers",
          radioRow(j, "Type", "answer type", Object.entries(TYPE_NAMES), q.type, t => setType(q, t)),
          q.type === "choice" ? text(q.options.join(", "), v => {
            const old = q.options, nu = splitList(v);
            nu.forEach((a, k) => { if (old[k] !== undefined && !nu.includes(old[k])) renameDef(q, old[k], a); });
            q.options = nu;
          },
            { placeholder: "Answers, separated by commas", "aria-label": `Question ${j + 1}: answers`,
              onchange: () => { q.defect = q.defect.filter(d => q.options.includes(d)); drawAllSoon(); } }) : null,
          q.type === "choice" && q.options.length ? h("div", { class: "sf-defs", role: "group", "aria-label": `Question ${j + 1}: definitions` },
            q.options.map((a, i) => h("div", {}, h("div", { class: "sf-def-term" }, a), answerDef(q, j, i)))) : null,
          q.type === "scale" ? levelsEditor(q, j) : null,
          q.type === "count" ? countInputs(q, j) : null,
          check(!!q.cant_tell, `Add a “can't tell” answer (that ${perAnimal ? "animal" : perSide ? "side" : "neuron"} is left out of the results)`,
            v => { q.cant_tell = v ? "can't tell" : ""; })),
        ...(perAnimal || perSide ? [] : row("Skip when", h("div", { class: "sf-opts" }, m.calls.map(c => check(skipsOf(q).has(c), `call is ${c.text || "(call)"}`,
          v => { if (v) skipsOf(q).add(c); else skipsOf(q).delete(c); syncSkips(); }))))),
        ...row("", check(q.required, "Required (Save waits until it is answered)", v => { q.required = v; })),
        h("div", { class: "sf-split", role: "presentation" }, "Analysis"),
        ...row("", check(!!q.outcome, "Test this question at unblinding", v => {
          q.outcome = v ? (q.label.replace(/\?+$/, "").trim().toLowerCase().slice(0, 60) || `question ${j + 1}`) : "";
        })),
        ...(!q.outcome ? [] : row("Outcome",
          text(q.outcome, v => { q.outcome = v; }, { list: ranked ? null : "sfOutcomes",
            "aria-label": `Question ${j + 1}: outcome name`, onchange: drawAllSoon }),
          h("div", { class: "f-help" }, ranked ? "One value per animal, compared with the Mann-Whitney test."
            : "Questions with the same outcome name are combined; Fisher's exact test."))),
        ...(ranked || !q.outcome ? [] : row("Defect if", h("div", { class: "sf-opts" }, answers.map(a => check(q.defect.includes(a), a,
          v => { q.defect = answers.filter(x => x === a ? v : q.defect.includes(x)); }))))),
        ...(ranked && q.outcome && !perAnimal ? row("Per animal", h("select", { class: "f-input sf-select", disabled: off,
          "aria-label": `Question ${j + 1}: value per animal`, onchange: e => { q.rollup = e.target.value; } },
          ROLLUPS[q.type].map(r => h("option", { value: r, selected: (q.rollup || ROLLUPS[q.type][0]) === r },
            (perSide ? SIDE_ROLLUP_NAMES : ROLLUP_NAMES)[r])))) : []),
        ...(ranked && q.outcome ? row("Cutoff", cutoffSelect(q, j),
          h("div", { class: "f-help" }, "Optional: the share of animals at or past it is also compared.")) : [])));
  };

  // A scale's levels, one per row, best at the top and worst at the bottom: the order is what the test compares.
  const levelsEditor = (q, j) => h("div", { class: "sf-levels", role: "group", "aria-label": `Question ${j + 1}: levels, best first` },
    q.options.flatMap((lv, k) => [h("div", { class: "sf-row" },
      h("span", { class: "sf-end" }, k === 0 ? "best" : k === q.options.length - 1 ? "worst" : ""),
      text(lv, v => { renameDef(q, q.options[k], v.trim()); q.options[k] = v.trim(); },
        { "aria-label": `Question ${j + 1}: level ${k + 1}`, onchange: drawAllSoon }),
      tools(q.options, k, `level ${k + 1}`, 2)), h("div", { class: "sf-level-def" }, answerDef(q, j, k, "level"))]),
    q.options.length > (info.warn_levels || 5) ? h("div", { class: "pv warn sf-levels-warn" },
      `${q.options.length} levels. Scales with many levels are prone to reduced repeatability; 4 to 5 levels has been suggested (Gibson-Corley et al. 2013). `
      + "Keep a published scale as it is. Hidden repeats or a second scorer then report a weighted kappa for it.") : null,
    off || q.options.length >= info.max_levels ? null : h("button", { class: "btn subtle add sm", onclick: () => {
      q.options.push("");
      drawAll();
      edit.querySelector(`[aria-label="Question ${j + 1}: level ${q.options.length}"]`)?.focus();
    } }, "Add level"));

  const questionsCard = () => {
    const nNeuron = m.questions.filter(q => (q.ask || "neuron") === "neuron").length;
    const nSide = m.questions.filter(q => q.ask === "side").length;
    const nAnimal = m.questions.length - nNeuron - nSide;
    return h("section", { class: "sf-section", "aria-label": "Extra questions" },
      h("div", { class: "sf-section-head" },
        h("div", { class: "f-label" }, "Extra questions"),
        h("div", { class: "f-help" }, "Asked for each neuron, for each side or once per animal.")),
      h("datalist", { id: "sfOutcomes" }, outcomes().map(o => h("option", { value: o }))),
      m.questions.length ? m.questions.map(questionCard) : h("div", { class: "f-help sf-none" }, "None. The call is the only answer for each neuron."),
      nNeuron > info.warn_questions ? h("div", { class: "pv warn" },
        `${nNeuron} questions per neuron. More than ${info.warn_questions} makes scoring slower and less consistent.`) : null,
      off || [nNeuron, nSide, nAnimal].every(n => n >= info.max_questions) ? null : h("button", { class: "btn subtle add", onclick: () => {
        const last = m.calls.at(-1)?.text;
        const ask = nNeuron < info.max_questions ? "neuron" : nSide < info.max_questions ? "side" : "animal";
        m.questions.push({ id: null, label: "", type: "yesno", ask,
          options: [], count: null, cant_tell: "can't tell", defect: ["no"], required: true, defs: {},
          skip_when: last && ask === "neuron" ? [last] : [], outcome: "", rollup: "", cutoff: "" });
        skips.set(m.questions.at(-1), new Set(last && ask === "neuron" ? [m.calls.at(-1)] : []));
        drawAll();
        $$(".sf-q").at(-1)?.querySelector("input")?.focus();
      } }, "Add question"));
  };

  const resultsCard = () => {
    const names = outcomes();
    if (m.primary && m.primary !== "calls" && !names.includes(m.primary)) m.primary = "";
    return h("div", { class: "s-card sf-card" },
      h("div", { class: "f-label" }, h("label", { for: "sfPrimary" }, "Primary outcome"), wsHelp(h, "primary_outcome", "a primary outcome")),
      h("div", { class: "f-help" }, "The one result the study is about. Every other test is then secondary."),
      h("select", { id: "sfPrimary", class: "f-input sf-select", disabled: off, onchange: e => { m.primary = e.target.value; } },
        [["", "Not named"], ["calls", "Neuron calls (any defect call)"], ...names.map(n => [n, n])]
          .map(([v, l]) => h("option", { value: v, selected: m.primary === v }, l))));
  };

  let moreOpen = false;      // stays open when the form is drawn again: a tick inside it closed it
  const moreCard = () => h("details", { class: "s-card sf-card sf-more", open: moreOpen ? true : null, ontoggle: e => { moreOpen = e.target.open; } },
    h("summary", {}, "Per-image questions and general rules"),
    // a form can ask no count for each image (1.14.0), for example when cells are counted for each side
    check(m.count.options.length, "Ask a count for each image", v => {
      if (v) m.count.options = lastCount?.length ? lastCount : ["0", "1", "2", "3+"];
      else { lastCount = m.count.options; m.count.options = []; }
    }),
    ...(m.count.options.length ? [
      h("label", { class: "f-label", for: "sfCount" }, "Count question (one per image)"),
      text(m.count.label, v => { m.count.label = v; }, { id: "sfCount" }),
      // its own label, so the answers do not read as a second line of the question
      h("label", { class: "f-label", for: "sfCountAnswers" }, "Its answers, separated by commas"),
      text(m.count.options.join(", "), v => { m.count.options = splitList(v); }, { id: "sfCountAnswers", placeholder: "For example: 0, 1, 2, 3+" }),
    ] : []),
    h("label", { class: "f-label", for: "sfRules" }, "General rules shown above the questions, one per line"),
    h("div", { class: "f-help" }, "What each call or level means goes with that answer, below."),
    h("textarea", { id: "sfRules", class: "f-input", rows: 4, disabled: off,
      oninput: e => { m.rules = splitLines(e.target.value); drawPreview(); } }, m.rules.join("\n")),
    h("label", { class: "f-label", for: "sfReasons" }, "Reasons an image is not usable, one per line"),
    h("textarea", { id: "sfReasons", class: "f-input", rows: 4, disabled: off,
      oninput: e => { m.unusable_reasons = splitLines(e.target.value); } }, m.unusable_reasons.join("\n")));

  // Criteria as one file (1.11.0): export them to share, import someone else's. A file is read in
  // the page and sent as text; its reference images go into this project's criteria/ folder.
  const exportCriteria = async () => {
    const field = (id, label, value, help) => [h("label", { class: "f-label", for: id }, label),
      h("input", { id, class: "f-input", type: "text", value: value || "", autocomplete: "off" }),
      help ? h("div", { class: "f-help" }, help) : null];
    const src = m.source || {};
    const body = h("div", { class: "sf-export" },
      h("p", {}, "One file with these criteria, their definitions and reference images, for another project or lab to import."),
      ...field("sfExName", "Name", src.name || (info.project_name || "").slice(0, 80), null),
      ...field("sfExVersion", "Version (optional)", src.version || "", "For example 1.0. Change it when the criteria change."),
      ...field("sfExCite", "Citation (optional)", src.citation || "", "The paper or protocol these criteria come from."));
    const val = id => body.querySelector(`#${id}`).value.trim();
    const go = await ask("Export the scoring criteria", body, [{ value: true, label: "Choose a folder..." }], "Cancel",
      { wide: true, check: () => val("sfExName") ? null : "Give the criteria a name." });
    if (!go) return;
    try {
      const r = await api("/api/project-settings", { action: "export-criteria", form: m,
        name: val("sfExName"), version: val("sfExVersion"), citation: val("sfExCite") });
      if (r.path) toast(`Saved ${r.path}`, "ok");
    } catch (e) { toast(e.message); }
  };
  const importCriteria = () => {
    const pick = h("input", { type: "file", accept: ".json,application/json", hidden: true, onchange: () => {
      const file = pick.files?.[0];
      pick.remove();
      if (!file) return;
      const read = new FileReader();
      read.onload = async () => {
        let r;
        try { r = await api("/api/project-settings", { action: "import-criteria", text: read.result }); }
        catch (e) { return toast(e.message); }
        const s = r.source;
        const go = await ask(`Use “${s.name}”${s.version ? ` version ${s.version}` : ""}?`,
          [s.citation ? `From ${s.citation}.` : "", ...r.notes,
            "This replaces the criteria below. Nothing is saved until you press Save."].filter(Boolean).join("\n"),
          [{ value: true, label: "Replace the criteria" }]);
        if (!go) return;
        Object.assign(m, r.model, { neurons_from: null });
        drawAll();
      };
      read.onerror = () => toast("That file could not be read.");
      read.readAsText(file);
    } });
    document.body.append(pick);
    pick.click();
  };
  const template = async () => {
    const id = await ask("Start from a template", "This replaces the criteria below. Nothing is saved until you press Save.",
      info.presets.map(p => ({ value: p.id, label: p.title, desc: p.desc + (p.source ? ` After ${p.source}.` : "") })));
    if (!id) return;
    try { Object.assign(m, (await api("/api/project-settings", { action: "preset", preset: id })).model, { neurons_from: null }); drawAll(); }
    catch (e) { toast(e.message); }
  };
  const start = () => h("div", { class: "sf-start" },
    off ? null : h("button", { class: "btn", onclick: template }, "Start from a template..."),
    h("span", { class: "sf-share" },
      off ? null : h("button", { class: "btn subtle", title: "Use criteria exported from another project or lab", onclick: importCriteria }, "Import criteria..."),
      h("button", { class: "btn subtle", title: "Save these criteria as one file to share", onclick: exportCriteria }, "Export criteria...")),
    m.source ? h("div", { class: "f-help sf-source" }, `From “${m.source.name}”${m.source.version ? ` version ${m.source.version}` : ""}`
      + (m.source.citation ? ` (${m.source.citation})` : "") + ". Changes are fine; the Methods draft then says they were adapted.") : null);

  const drawPreview = () => {
    const sc = formForPreview(m);
    const f = h("form", { class: "sf-form", "aria-label": "Preview of the scoring panel", onsubmit: e => e.preventDefault(),
      onchange: e => { if (/^n\d+_call$/.test(e.target.name)) wsForm.syncSkips(f, sc); } },
      sc.rules.length ? h("ul", { class: "sf-rules" }, sc.rules.map(r => h("li", {}, r))) : null,
      sc.count_question.options.length ? h("fieldset", {}, h("legend", {}, sc.count_question.label),
        h("div", {}, wsForm.radios(h, "cells_seen", sc.count_question.options))) : null,
      ...wsForm.meanings(h, sc, { open: true }), ...wsForm.order(h, sc), ...wsForm.neurons(h, sc), ...wsForm.sides(h, sc), ...wsForm.animal(h, sc));
    wsForm.syncSkips(f, sc);
    prev.replaceChildren(h("div", { class: "sf-prev-head" }, h("span", { class: "f-label" }, "Preview"),
      h("span", { class: "f-help" }, "Click a call to see which questions it skips.")), f);
  };
  // A text box that redraws the form when it is left: the redraw waits until the Tab or the click
  // that left it is done. Redrawing at once replaced the control being clicked (the click was
  // lost) or the one Tab was moving to (the keyboard ended up nowhere); found by review.
  // It also waits while a dialog is open (the click asked something first), so the button the
  // dialog goes back to is still there; found by review.
  let soon = 0, cycle = 0;
  const drawAllSoon = () => {
    if (soon) return;
    const id = ++cycle;
    const go = () => {
      if (id !== cycle || !soon) return;          // drawn since, or a later wait owns it
      if (!$("#modal").hidden) return setTimeout(go, 200);
      soon = 0;
      drawAll();
    };
    soon = setTimeout(() => {
      if (!pointerDown) return go();
      addEventListener("click", () => setTimeout(go), { once: true, capture: true });
      const late = () => pointerDown ? setTimeout(late, 500) : go();
      setTimeout(late, 1500);     // a press that ends without a click (dragged away)
    });
  };
  // Redrawing removes the focused box, which can fire its change event again; that second call
  // is skipped, and the redraw already shows its value.
  let drawing = false;
  const drawAll = () => {
    if (drawing) return;
    if (soon) { clearTimeout(soon); soon = 0; cycle++; }
    drawing = true;
    try {
      syncSkips();      // review of 1.26.31: a removed or moved call takes its skip rules with it
      const back = keepPlace(edit);
      // same order as the scorer's panel (and the preview): what is asked once per image, then each
      // neuron, then the extra questions; the primary outcome picks from those, so it comes last
      edit.replaceChildren(...[start(), moreCard(), neuronsCard(), callsCard(), questionsCard(), resultsCard()].filter(Boolean));
      drawPreview();
      back();
    } finally {
      drawing = false;
    }
  };
  // Changing a locked form is possible but never quiet: a reason goes into log.md, and a change to
  // the answers (not just wording) means unblinding runs no planned test.
  const unlock = async () => {
    const box = h("textarea", { id: "sfReason", class: "f-input", rows: 3, maxlength: 500,
      placeholder: "For example: question 2's text was unclear; only the wording changes." });
    const go = await ask("Change the scoring criteria after scoring began?", h("div", { class: "sf-unlock" },
      h("p", {}, "The criteria were recorded in log.md before the first score, and the planned tests depend on them. "
        + "The usual way is to keep them, or to start a new blind set."),
      h("p", {}, h("b", {}, "Wording only"), " (question text, rules, or an answer's definition or image): safe. The planned tests still run."),
      h("p", {}, h("b", {}, "Answers, neurons, required or skipped questions, or what counts as a defect"),
        ": unblinding then writes only descriptive tables and runs no planned test, and the summary and Methods say why. "
        + "Images already scored keep their old answers. A call or an answer you rename or remove no longer counts for them, "
        + "and their genotypes then get no percentage. A neuron you rename or move keeps its calls and outlines. "
        + "Changing the criteria back brings the percentages and the tests back."),
      h("label", { class: "f-label", for: "sfReason" }, "Reason (written to log.md with the change)"), box),
      [{ value: true, label: "Unlock the criteria", danger: true }], "Cancel",
      { wide: true, check: () => box.value.trim() ? null : "Write a reason first. It goes into log.md with the change." });
    if (!go) return;
    reason = box.value.trim();
    off = false;
    drawBanner();
    drawAll();
    root.dispatchEvent(new Event("unlocked"));       // Close becomes Cancel and Save
    edit.querySelector("input, button")?.focus();   // the link that opened the dialog is gone
  };
  const banner = h("div", {});
  const drawBanner = () => banner.replaceChildren(...[
    info.locked && off ? h("div", { class: "sf-lock" }, h("span", { class: "chip wait" }, "Locked"),
      h("span", {}, `${info.locked} They were recorded in log.md and are what unblinding checks. To change them, start a new blind set`
        + (info.can_unlock ? ", or " : "."),
        info.can_unlock ? h("button", { class: "linkish", "data-k": "sfUnlock", onclick: unlock }, "change them anyway...") : null)) : null,
    info.locked && !off ? h("div", { class: "banner" }, "Unlocked for this save. Reason: " + reason
      + " Saving writes the change and the reason to log.md; a change beyond wording stops the planned tests.") : null,
    info.readonly && !info.locked ? h("div", { class: "banner" }, `These criteria use a setting the builder cannot show (${info.readonly}). `
      + "They are shown read-only here; change them in config.json.") : null].filter(Boolean));
  drawBanner();
  root.replaceChildren(banner, h("div", { class: "sf-cols" }, edit, prev));
  drawAll();
  // A save error about one question ("Question 3: ..." or "Question "Axon": ...") also marks that
  // question's card and scrolls to it, so the scorer's form is fixed where the problem is.
  const showError = msg => {
    const byNumber = /^Question (\d+)\b/.exec(msg), byLabel = /^Question "(.+?)"/.exec(msg);
    const j = byNumber ? Number(byNumber[1]) - 1 : byLabel ? m.questions.findIndex(q => q.label.trim() === byLabel[1]) : -1;
    const card = j >= 0 ? edit.querySelectorAll(".sf-q")[j] : null;
    if (!card) return;
    card.classList.add("sf-bad");
    card.scrollIntoView({ block: "center" });
    const level = /level (\d+) is empty/.exec(msg);
    (level && card.querySelector(`[aria-label="Question ${j + 1}: level ${level[1]}"]`) || card.querySelector("input"))
      ?.focus({ preventScroll: true });
  };
  return { el: root, payload: () => off ? null : m, reason: () => reason, showError };
}

// ---------------------------------------------------------------- project settings

const blankSource = () => ({ name: "", path: "", original_path: "", genotypes: [{ match: "", genotype: "" }],
  default_genotype: "UNKNOWN", exclude: [], from: null });

// shown where the counts will be; the folder field above already says what to do
const NO_FOLDER = ["", "The number of images per genotype appears here once you choose the folder."];

function previewText(pv, scanned, src) {
  if (src && !String(src.path || "").trim()) return NO_FOLDER;
  if (!pv) return "";
  if (!pv.folder_found) return ["warn", "Folder not found. Check the path or choose it with Browse."];
  // between Build blind set and Unblind a count would tell the genotype of images added since
  if (pv.blind) return ["ok", "Scanned. How many images it holds and how the rules sort them is hidden while you score blind."];
  if (!scanned || pv.images === null) return ["", "Not scanned with these settings yet. Save, then run Scan data to see how the rules sort the images."];
  const g = Object.entries(pv.genotypes).sort((a, b) => a[0].localeCompare(b[0]));
  const parts = g.flatMap(([k, n], i) => [i ? ", " : "", ...wsGeno.nodes(h, k), ` ${n}`]);
  const unknown = pv.genotypes.UNKNOWN;
  const wrong = (pv.warnings || []).filter(w => /^The genotype rule/.test(w));
  return [unknown || wrong.length ? "warn" : "ok", [`${plural(pv.images, "scanned image")}: `, ...(parts.length ? parts : ["none"]),
    (pv.left_out ? `; ${pv.left_out} left out` : "") + (unknown ? `. ${unknown} match no rule.` : wrong.length ? "." : "")
    + wrong.map(w => ` ${w.replace(" in Project settings", "")}`).join("")]];
}

async function openProjectSettings(section) {
  let cur;
  try { cur = await api("/api/project-settings", { action: "load" }); }
  catch (e) {
    const go = await ask("config.json cannot be read", `${e.message}\nOpen it in a text editor to fix it?`, [{ value: true, label: "Edit config.json" }]);
    if (go) act("/api/open", { what: "config" });
    return;
  }
  const scanned = st.data.project?.scanned !== null && st.data.project?.scanned !== undefined;
  const example = p => /^[A-Za-z]:[\\/]path[\\/]to[\\/]/.test(p || "");
  const model = { project_name: cur.project_name,
    sources: cur.sources.map((s, i) => ({ ...s, path: example(s.path) ? "" : s.path, from: i })) };
  if (!model.sources.length) model.sources.push(blankSource());
  const locked = cur.locked;
  // Analysis settings (1.15.0): recorded in log.md and locked at the first score, like the criteria
  const an = cur.analysis;
  const AN_KEYS = ["reference_genotype", "repeat_fraction", "comparisons", "alternative", "interaction", "secondary_defect_calls",
    "test_secondary", "dim_cutoff_sd", "allow_cross_microscope", "cross_microscope_reason"];
  model.analysis = structuredClone(Object.fromEntries(AN_KEYS.map(k => [k, an[k]])));
  let moreOpen = false;      // "More planned tests" stays open across redraws once opened
  let srcReason = "";        // 1.21.2: why coded image folders are changed after scoring began (to log.md)
  let anReason = "";         // 1.21.2: why the analysis settings are changed after scoring began (to log.md)
  // Markers (1.24.0): the reporter and identity channel, from presets; a custom one is kept unless changed
  const mk = cur.markers;
  model.markers = { reporter: mk.reporter, identity: mk.identity, spots_from: mk.spots_from };
  let mkReason = "";         // why the markers are changed after scoring began (to log.md)
  const foldersAtOpen = JSON.stringify(model.sources);
  // Two pages: the scoring criteria (opened from step 2) and the project's name and image folders.
  const criteria = section === "form";
  const form = criteria ? formSection(cur.form) : null;
  // form_checked: opened from the criteria step, so Save records the criteria even if unchanged
  const payload = () => criteria
    ? (form.payload() ? { form: form.payload(), form_checked: true, ...(form.reason() ? { unlock_reason: form.reason() } : {}) } : {})
    : { project_name: model.project_name, sources: model.sources, ...(srcReason ? { folders_reason: srcReason } : {}),
        analysis: anReason ? { ...model.analysis, unlock_reason: anReason } : model.analysis,
        markers: mkReason ? { ...model.markers, unlock_reason: mkReason } : model.markers };
  const box = h("div", { class: "settings ps" });
  const err = h("div", { class: "m-err", role: "alert", hidden: true });
  let pvTimer = null, previews = [];

  const preview = () => {
    clearTimeout(pvTimer);
    err.hidden = true;           // the message was about the answers before this change
    pvTimer = setTimeout(async () => {
      // no folder anywhere yet: nothing to count, so do not ask the server
      if (model.sources.every(s => !String(s.path || "").trim())) {
        $$(".ps .pv").forEach(el => { el.className = "pv"; el.textContent = NO_FOLDER[1]; });
        return;
      }
      try {
        const r = await api("/api/project-settings", { action: "preview", ...payload() });
        previews = r.sources;
        $$(".ps .pv").forEach((el, i) => {
          const [cls, text] = previewText(previews[i], r.scanned, model.sources[i]) || ["", ""];
          el.className = `pv ${cls}`;
          el.replaceChildren(...[text].flat());
        });
      } catch {     // a half-filled row: old counts would mislead, so say why there are none
        $$(".ps .pv").forEach((el, i) => {
          const empty = !String(model.sources[i]?.path || "").trim();
          el.className = "pv";
          el.textContent = empty ? NO_FOLDER[1] : "Fill in every name, folder and rule to see the counts.";
        });
      }
    }, 300);
  };
  const field = (obj, k, attrs = {}) => h("input", { type: "text", class: "f-input", value: obj[k] ?? "", autocomplete: "off",
    spellcheck: "false", ...attrs, oninput: e => { obj[k] = e.target.value; preview(); } });
  const removeBtn = (label, fn) => h("button", { class: "ghost icon rm", title: label, "aria-label": label,
    onclick: () => { removedRow = true; fn(); } }, icon("close", 14));

  const rules = (src, list, a, b, labels, off) => h("div", { class: "rules" },
    src[list].map((r, j) => h("div", { class: "rule" },
      field(r, a, { placeholder: labels[0], "aria-label": `${labels[0]}, rule ${j + 1}`, disabled: off }),
      h("span", { class: "arrow", "aria-hidden": "true" }, "\u2192"),
      field(r, b, { placeholder: labels[1], "aria-label": `${labels[1]}, rule ${j + 1}`, disabled: off }),
      off ? null : removeBtn(`Remove rule ${j + 1}`, () => { src[list].splice(j, 1); draw(); preview(); }))),
    off ? null : h("button", { class: "btn subtle add", onclick: () => { src[list].push({ [a]: "", [b]: "" }); draw(`${list}`); } }, labels[2]));

  // The analysis plan: who is compared with whom, hidden repeats, and the other planned tests
  // (1.15.0, 1.16.0). Recorded in log.md at each save, Build and the first score; locked from the first score.
  // Folders and rules after scoring began (1.21.2): a moved drive, a wrong genotype rule or a late exclusion
  // is allowed with a reason; each is recorded, and the results and Methods say so.
  const unlockFolders = async () => {
    const box = h("textarea", { id: "srcReason", class: "f-input", rows: 3, maxlength: 500,
      placeholder: "For example: the images moved to a new drive." });
    const go = await ask("Change the image folders after scoring began?", h("div", { class: "sf-unlock" },
      h("p", {}, h("b", {}, "Moved or renamed folder"), ": the coded images follow. Scores do not change."),
      h("p", {}, h("b", {}, "Genotype rules"), ": each coded image's genotype is worked out again; the changes are listed in key\\changes_after_scoring.csv. "
        + "If you only give a genotype another name, the planned tests go with it."),
      h("p", {}, h("b", {}, "Exclusion rules"), ": matching images keep their scores but are left out at unblinding, "
        + "and the summary and Methods draft say so."),
      h("label", { class: "f-label", for: "srcReason" }, "Reason (written to log.md with the change)"), box),
      [{ value: true, label: "Unlock the image folders", danger: true }], "Cancel",
      { wide: true, check: () => box.value.trim() ? null : "Write a reason first. It goes into log.md with the change." });
    if (!go) return;
    srcReason = box.value.trim().replace(/\s+/g, " ");
    draw();
  };
  // Changing the plan after scoring began is possible but never quiet: the reason goes into log.md, and
  // the tests are reported as exploratory (not set before scoring) in the summary and the Methods.
  const unlockAnalysis = async () => {
    const box = h("textarea", { id: "anReason", class: "f-input", rows: 3, maxlength: 500,
      placeholder: "For example: the reviewer asked for every pair to be compared." });
    const go = await ask("Change the analysis settings after scoring began?", h("div", { class: "sf-unlock" },
      h("p", {}, "These settings were recorded in log.md before the first score, so the tests count as planned."),
      h("p", {}, "If you change them, the tests run on the new settings and are reported as exploratory, "
        + "with your reason, in the summary and the Methods draft. Scores do not change. Hidden repeats stay as they are."),
      h("label", { class: "f-label", for: "anReason" }, "Reason (written to log.md with the change)"), box),
      [{ value: true, label: "Unlock the analysis settings", danger: true }], "Cancel",
      { wide: true, check: () => box.value.trim() ? null : "Write a reason first. It goes into log.md with the change." });
    if (!go) return;
    anReason = box.value.trim().replace(/\s+/g, " ");
    draw();
  };
  const unlockMarkers = async () => {
    const box = h("textarea", { id: "mkReason", class: "f-input", rows: 3, maxlength: 500,
      placeholder: "For example: the identity channel was set up wrongly." });
    const go = await ask("Change the markers after scoring began?", h("div", { class: "sf-unlock" },
      h("p", {}, "The change takes effect after Scan data and a rebuild that keeps the codes. "
        + "Images already scored may then look different. Scores do not change."),
      h("label", { class: "f-label", for: "mkReason" }, "Reason (written to log.md with the change)"), box),
      [{ value: true, label: "Unlock the markers", danger: true }], "Cancel",
      { wide: true, check: () => box.value.trim() ? null : "Write a reason first. It goes into log.md with the change." });
    if (!go) return;
    mkReason = box.value.trim().replace(/\s+/g, " ");
    draw();
  };
  const markersCard = () => {
    const m = model.markers, off = !!mk.locked && !mkReason;
    const CUSTOM = "custom";
    const opts = (list, value) => list.map(([v, l]) => h("option", { value: v, selected: value === v }, l));
    const presets = mk.presets.map(n => [n, n]);
    const custom = v => v === CUSTOM ? [[CUSTOM, "Custom (set in config.json)"]] : [];
    const select = (id, choices, value, set) => h("select", { id, class: "f-input sf-select", disabled: off,
      onchange: e => { set(e.target.value); draw(); } }, opts(choices, value));
    // two proteins whose emission overlaps are easily taken for each other at Scan data (warn, don't block)
    const used = m.identity === "NeuroPAL" ? mk.neuropal : mk.bands[m.identity] ? [m.identity] : [];
    const near = (a, b) => a && b && a[0] <= b[1] && b[0] <= a[1];
    const clash = used.find(x => x !== m.reporter && near(mk.bands[x], mk.bands[m.reporter]));
    return h("div", { class: "s-card src" + (off ? " locked" : "") },
      mk.locked && !off ? warnNote(`Unlocked for this save (reason: “${mkReason}”). `
        + "Run Scan data, then rebuild keeping the codes, to use the change.", { class: "warn-note first" }) : null,
      h("div", { class: "src-head" },
        h("label", { class: "f-label", for: "psReporter" }, "Reporter"),
        off ? h("span", { class: "chip wait" }, mk.packages ? "Locked: a second-scorer package exists" : "Locked: scoring has started") : null,
        off && !mk.packages ? h("button", { class: "linkish", "data-k": "mkUnlock", onclick: unlockMarkers }, "Change anyway...") : null),
      select("psReporter", [...custom(mk.reporter), ...presets], m.reporter, v => { m.reporter = v; }),
      h("div", { class: "f-help" }, "The fluorescent protein you score and measure."),
      h("label", { class: "f-label", for: "psIdentity" }, "Identity channel"),
      select("psIdentity", [["", "None"], ...custom(mk.identity), ...presets, ["NeuroPAL", "NeuroPAL (4 channels)"]], m.identity,
        v => { m.identity = v; }),
      h("div", { class: "f-help" }, "A second marker that shows which cells to score, such as a pan-neuronal marker. "
        + "It is shown with the reporter and never measured."),
      clash && !off ? warnNote(`${m.reporter} and ${clash} emit at similar wavelengths, so their channels may be confused. `
        + "After Scan data, check the flags in outputs\\inventory.csv.") : null,
      m.identity && m.identity !== CUSTOM ? [
        h("label", { class: "f-label", for: "psSpots" }, "Suggest cells from"),
        select("psSpots", [["identity", "The identity channel"], ["reporter", "The reporter"]], m.spots_from, v => { m.spots_from = v; })] : null);
  };
  const analysisCard = () => {
    const a = model.analysis, off = !!an.locked && !anReason;
    const pct = f => f ? `${Math.round(f * 100)}% of each genotype's images` : "Off";
    const built = an.repeats_in_key !== null && an.repeats_in_key !== undefined;
    const PAIRS = "\tpairs";        // the "only these pairs" choice: a genotype name never has a tab
    const mode = a.comparisons.length ? PAIRS : a.reference_genotype;
    const select = (attrs, choices, value, set) => h("select", { class: "f-input sf-select", disabled: off, ...attrs,
      onchange: e => { set(e.target.value); draw(); } },
      choices.map(([v, l]) => h("option", { value: v, selected: value === v }, l)));
    const genos = an.genotypes.map(g => [g, g]);
    const outcomeName = o => o === "calls" ? "Any defect call" : o;
    const box = (checked, label, set, attrs = {}) => h("label", { class: "sf-check" },
      h("input", { type: "checkbox", checked: !!checked, disabled: off, ...attrs, onchange: e => { set(e.target.checked); draw(); } }), label);

    const pairRows = () => [
      ...a.comparisons.map((c, j) => h("div", { class: "f-row an-pair" },
        select({ "aria-label": `Comparison ${j + 1}: first genotype` }, genos, c[0], v => { c[0] = v; }),
        h("span", { class: "an-vs" }, "vs"),
        select({ "aria-label": `Comparison ${j + 1}: second genotype` }, genos, c[1], v => { c[1] = v; }),
        off || a.comparisons.length < 2 ? null : removeBtn(`Remove comparison ${j + 1}`, () => { a.comparisons.splice(j, 1); draw(); }))),
      off ? null : h("button", { class: "btn subtle add", onclick: () => { a.comparisons.push([...an.genotypes.slice(0, 2)]); draw(); } }, "Add comparison"),
      h("label", { class: "f-label", for: "psDir" }, "Direction"),
      select({ id: "psDir" }, [["two-sided", "Either direction (two-sided)"], ["greater", "First genotype more often affected"],
        ["less", "First genotype less often affected"]], a.alternative, v => { a.alternative = v; }),
      h("div", { class: "f-help" }, "Only these pairs are tested, and the Bonferroni correction counts only them."),
    ];

    const ia = a.interaction;
    const iaRows = () => [
      h("div", { class: "an-grid" },
        ...[["single_a", "Single mutant"], ["single_b", "Other single mutant"], ["double", "Double mutant"]].flatMap(([k, l]) => [
          h("label", { class: "sf-k", for: `psIa_${k}` }, l),
          select({ id: `psIa_${k}` }, [["", "choose"], ...genos], ia[k] || "", v => { ia[k] = v; })]),
        h("label", { class: "sf-k", for: "psIaOut" }, "Affected means"),
        select({ id: "psIaOut" }, an.outcomes.map(o => [o, outcomeName(o)]), ia.outcome, v => { ia.outcome = v; }),
        h("label", { class: "sf-k", for: "psIaModel" }, "No interaction means"),
        select({ id: "psIaModel" }, [["product", "Independent effects (product)"], ["additive", "Effects add up (additive)"],
          ["min", "Same pathway (like the worse single)"]], ia.model, v => { ia.model = v; }),
        h("label", { class: "sf-k", for: "psIaTest" }, "Test"),
        select({ id: "psIaTest" }, [["likelihood_ratio", "Likelihood ratio (recommended)"], ["binomial", "Binomial"]], ia.test, v => { ia.test = v; }),
        h("label", { class: "sf-k", for: "psIaDir" }, "Expected result"),
        select({ id: "psIaDir" }, [["", "Not stated"], ["higher", "Double mutant more affected than expected"],
          ["lower", "Double mutant less affected than expected"]], ia.expected_direction, v => { ia.expected_direction = v; })),
    ];

    const extras = !!(a.secondary_defect_calls.length || Object.keys(ia).length || a.dim_cutoff_sd || a.allow_cross_microscope.length);
    return h("div", { class: "s-card src" + (off ? " locked" : "") },
      an.locked && !off ? warnNote(`Unlocked for this save (reason: \u201c${anReason}\u201d). The tests will run on the new settings and be reported as exploratory.`,
        { class: "warn-note first" }) : null,
      h("div", { class: "src-head" },
        h("label", { class: "f-label", for: "psRef" }, "Compare each genotype with"),
        off ? h("span", { class: "chip wait" }, an.packages ? "Locked: a second-scorer package exists" : "Locked: scoring has started") : null,
        off ? h("button", { class: "linkish", "data-k": "anUnlock", onclick: unlockAnalysis }, "Change anyway...") : null),
      select({ id: "psRef" }, [["", "Every other genotype (each pair)"], ...genos, ...(an.genotypes.length > 1 ? [[PAIRS, "Only the pairs I list"]] : [])],
        mode, v => {
          if (v === PAIRS) { if (!a.comparisons.length) a.comparisons = [[...an.genotypes.slice(0, 2)]]; return; }
          a.comparisons = []; a.alternative = "two-sided"; a.reference_genotype = v;
        }),
      mode === PAIRS ? null : h("div", { class: "f-help" }, "Pick the control to test each genotype against it, or test every pair (Fisher's exact test)."
        + (an.genotypes.length ? "" : " Scan data first to see the genotypes.")),
      ...(mode === PAIRS ? pairRows() : []),
      h("label", { class: "f-label", for: "psRepeats" }, "Hidden repeats"),
      h("select", { id: "psRepeats", class: "f-input sf-select", disabled: !!an.locked, onchange: e => { a.repeat_fraction = Number(e.target.value); } },
        an.repeat_choices.map(f => h("option", { value: f, selected: a.repeat_fraction === f }, pct(f)))),
      h("div", { class: "f-help" }, "Images shown a second time under a new code, to measure how consistently you score. "
        + "They never count in the results." + (built && !off ? " Changing this rebuilds the blind set with new codes." : "")),
      h("details", { class: "lo an-more", open: extras || moreOpen ? true : null, ontoggle: e => { moreOpen = e.target.open; } },
        h("summary", {}, "More planned tests"),
        h("div", { class: "f-label" }, "Second definition of affected"),
        h("div", { class: "f-help" }, "Also report animals with a neuron called one of these, for example dim or missing."),
        h("div", { class: "sf-opts" }, an.calls.map(c => box(a.secondary_defect_calls.includes(c), c,
          v => { a.secondary_defect_calls = an.calls.filter(x => x === c ? v : a.secondary_defect_calls.includes(x)); }))),
        a.secondary_defect_calls.length ? box(a.test_secondary, "Test it too (Fisher's exact; otherwise reported only)", v => { a.test_secondary = v; }) : null,
        h("div", { class: "f-label" }, "Genetic interaction"),
        box(Object.keys(ia).length, "Test whether the double mutant differs from what the single mutants predict", v => {
          a.interaction = v ? { single_a: "", single_b: "", double: "", model: "product", outcome: "calls", test: "likelihood_ratio",
            expected_direction: "" } : {};
        }),
        ...(Object.keys(ia).length ? iaRows() : []),
        h("label", { class: "f-label", for: "psDim" }, "Check of dim calls"),
        h("div", { class: "f-row" }, h("input", { id: "psDim", type: "number", class: "f-input sf-number", min: 0, max: 100, step: 0.5,
          value: a.dim_cutoff_sd, disabled: off, onchange: e => { a.dim_cutoff_sd = e.target.value === "" ? 0 : Number(e.target.value); } }),
          h("span", { class: "f-help an-unit" }, "times the background noise (0 = off)")),
        h("div", { class: "f-help" }, "At unblinding, counts the outlined neurons below this signal for each call. Calls are never changed."),
        h("div", { class: "f-label" }, "Compare across microscopes"),
        h("div", { class: "f-help" }, "By default, genotypes are compared only within one microscope. Tick a result to pool each genotype's animals over microscopes."),
        h("div", { class: "sf-opts" }, an.outcomes.map(o => box(a.allow_cross_microscope.includes(o), outcomeName(o),
          v => { a.allow_cross_microscope = an.outcomes.filter(x => x === o ? v : a.allow_cross_microscope.includes(x)); }))),
        a.allow_cross_microscope.length ? h("div", {},
          h("label", { class: "f-label", for: "psCrossWhy" }, "Why pooling is justified (for the Methods)"),
          field(a, "cross_microscope_reason", { id: "psCrossWhy", disabled: off, maxlength: 500 })) : null));
  };

  const draw = focusLast => {
    const cards = model.sources.map((s, i) => {
      const off = i < locked && !srcReason;
      const [cls, text] = previewText(previews[i], scanned, s) || ["", ""];
      return h("div", { class: "s-card src" + (off ? " locked" : "") },
        i === 0 && locked && srcReason ? warnNote(`Unlocked for this save (reason: \u201c${srcReason}\u201d). Coded images follow a moved folder; `
          + "changed genotypes and exclusions are recorded and used at unblinding.", { class: "warn-note first" }) : null,
        h("div", { class: "src-head" },
          h("label", { class: "f-label", for: `srcName${i}` }, "Folder name"),
          off ? h("span", { class: "chip wait" }, "Locked: scoring has started") : null,
          off ? h("button", { class: "linkish", "data-k": `srcUnlock${i}`, onclick: unlockFolders }, "Change anyway...") : null,
          i < locked || model.sources.length < 2 ? null : removeBtn("Remove this image folder", () => { model.sources.splice(i, 1); draw(); preview(); })),
        field(s, "name", { id: `srcName${i}`, placeholder: "For example: confocal 2026", disabled: off }),
        h("label", { class: "f-label", for: `srcPath${i}` }, "Folder with the images"),
        h("div", { class: "f-row" }, field(s, "path", { id: `srcPath${i}`, placeholder: "C:\\data\\my images (ideally a read-only copy)", disabled: off }),
          off ? null : h("button", { class: "btn", onclick: async () => {
            const r = await api("/api/project-settings", { action: "browse" }).catch(e => (toast(e.message), null));
            if (r?.path) { s.path = r.path; if (!s.name) s.name = r.path.split(/[\\/]/).filter(Boolean).pop(); draw(); preview(); }
          } }, "Browse...")),
        h("div", { class: "f-label" }, "Genotype rules"),
        h("div", { class: "f-help" }, "A pattern is matched against each file's path inside the folder and its name. "
          + "* stands for any text, so *ctrl* matches every file with ctrl in it. The first rule that matches wins."),
        rules(s, "genotypes", "match", "genotype", ["Pattern, e.g. *ctrl*", "Genotype", "Add genotype rule"], off),
        h("div", { class: "f-row dflt" }, h("label", { class: "f-label", for: `srcDef${i}` }, "Genotype of files no rule matches"),
          field(s, "default_genotype", { id: `srcDef${i}`, disabled: off })),
        h("details", { class: "lo", open: s.exclude.length ? true : null },
          h("summary", {}, `Leave out images${s.exclude.length ? ` (${s.exclude.length})` : ""}`),
          h("div", { class: "f-help" }, "Matching images are not coded or scored. They are listed in outputs/excluded.csv with the reason."),
          rules(s, "exclude", "match", "reason", ["Pattern, e.g. *test*", "Reason", "Add a rule"], off)),
        h("div", { class: `pv ${cls}`, "aria-live": "polite" }, text));
    });
    if (criteria) return box.replaceChildren(form.el);
    const back = keepPlace(box);
    box.replaceChildren(
      h("div", { class: "s-card src" }, h("label", { class: "f-label", for: "psName" }, "Project name"),
        field(model, "project_name", { id: "psName", maxlength: "80" })),
      h("h4", { id: "psFolders" }, "Image folders"),
      ...cards,
      h("button", { class: "btn add-src", onclick: () => { model.sources.push(blankSource()); draw("src"); } }, "Add image folder"),
      h("h4", { id: "psMarkers" }, "Markers"),
      markersCard(),
      h("h4", { id: "psAnalysis" }, "Analysis"),
      analysisCard(),
      h("div", { class: "f-help sf-config" }, "The other statistics settings and the rest are in config.json: ",
        h("button", { class: "linkish", onclick: () => tryLeave("config") }, "edit config.json"), "."));
    back();
    if (focusLast === "src") $$(".ps .src").at(-1)?.querySelector("input")?.focus();
    else if (focusLast) [...document.querySelectorAll(".ps .rules")].find(r => r.contains(document.activeElement))?.querySelector(".rule:last-of-type input")?.focus();
  };
  draw();
  if (!criteria) preview();
  // A page in the main area, not an overlay: the form is long, and the project list stays in view.
  const leave = what => {
    clearTimeout(pvTimer);
    st.leaveGuard = null;
    st.settingsDirty = null;
    setTimeout(reportDirty);
    st.settingsOpen = null;
    st.pageKey = "";
    if (what === "config") act("/api/open", { what: "config" });
    render();
    for (const e of [$(".main"), document.scrollingElement]) if (e) e.scrollTop = 0;
  };
  // review of 1.26.31: one save at a time; a double click on Save posted the settings twice and logged them twice
  let saving = false;
  const save = async () => {
    if (saving) return false;
    saving = true;
    try { return await saveNow(); } finally { saving = false; }
  };
  const saveNow = async () => {
    let r;
    // A new share of hidden repeats changes the codes: with a blind set built, it is saved only with a rebuild.
    const rebuild = !criteria && model.analysis.repeat_fraction !== an.repeat_fraction
      && an.repeats_in_key !== null && an.repeats_in_key !== undefined;
    if (rebuild && !(await ask("Rebuild the blind set with new codes?",
      "The share of hidden repeats decides the codes, so the blind set is built again with new codes. Nothing is scored yet, so nothing is lost.",
      [{ value: true, label: "Save and rebuild" }]))) return false;
    const send = replace => api("/api/project-settings", { action: "save", ...payload(), version: cur.versions[criteria ? "form" : "settings"],
      ...(replace ? { replace: true } : {}), ...(rebuild ? { analysis: { ...model.analysis, rebuild: true } } : {}) });
    try {
      r = await send(false);
      if (r.conflict) {
        // two windows: the second Save put back what the first had changed, without a word
        if (!(await ask("Replace the other window's settings?",
          `Another window saved ${criteria ? "the scoring criteria" : "these settings"} after you opened this page. Saving yours replaces them. `
          + "The ones before each save are kept in the project's config_backups folder. To see them first, keep editing, then close this page and open it again.",
          [{ value: true, label: "Replace them", danger: true }], "Keep editing"))) return false;
        r = await send(true);
      }
    }
    catch (e) {
      err.textContent = e.message;
      err.hidden = false;
      form?.showError(e.message);      // no criteria form on the folders page
      return false;
    }
    const foldersChanged = !criteria && JSON.stringify(model.sources) !== foldersAtOpen;       // not the project's name: that needs no scan
    const builtNow = st.data.project?.coded !== null && st.data.project?.coded !== undefined;
    if (!criteria && !scanned && r.folders_missing?.length) toast(`Saved. ${missingText(r.folders_missing)}`);
    else toast(r.markers_changed && scanned ? (builtNow ? "Saved. Next: Scan data again, then rebuild keeping the codes."
        : "Saved. Next: Scan data again, so the new markers are used.")
      : r.answers_left?.length ? `Saved. Images were scored with ${listed(r.answers_left)}, which the criteria no longer have. `
        + "They count again when you score them again or change the criteria back."
      : r.neurons_renamed?.length ? `Saved. What was scored and outlined for ${listed(r.neurons_renamed.map(([a]) => a))} `
        + `now stands under ${listed(r.neurons_renamed.map(([, b]) => b))}.`
      : r.genotypes_renamed?.length ? `Saved. The analysis plan now says ${listed(r.genotypes_renamed.map(([a, b]) => `${b} where it said ${a}`))}.`
      : r.after_lock ? "Saved. The change and your reason are in log.md."
      : r.form_changed ? "Saved and recorded in log.md."
      : rebuild ? "Saved and recorded in log.md. Rebuilding the blind set with new codes."
      : !foldersChanged ? (r.analysis_changed?.length ? "Saved and recorded in log.md." : "Saved.")
      : r.folders_followed ? (st.data.project?.unblinded ? "Saved. Click Unblind again, so the results use it." : "Saved. The coded images follow.")
      : scanned ?"Saved. Run Scan data again so the new folders and rules are used." : "Saved. Next: Scan data.", "ok");
    leave();
    refresh(true);
    if (rebuild) startStep({ step: "build", mode: "reassign" });
    return true;
  };
  // What the page held when it opened; anything different is an unsaved change. The reason typed to unlock something is none by
  // itself, and criteria that were unlocked are compared with what they were then: Cancel said "You changed" of nothing.
  const held = () => JSON.stringify(payload(), (k, v) => k === "unlock_reason" || k === "folders_reason" ? undefined : v);
  let snapshot = held();
  form?.el.addEventListener("unlocked", () => { snapshot = held(); });
  const confirmLeave = async () => {
    if (held() === snapshot) return true;
    const v = await ask("Save your changes?",
      criteria ? "You changed the scoring criteria, and the changes are not saved yet."
        : "You changed these settings, and the changes are not saved yet.",
      [{ value: "discard", label: "Discard changes", danger: true }, { value: "save", label: "Save" }], "Keep editing");
    if (v === "save") return await save();     // a save that fails keeps the page open, with the error
    return v === "discard";
  };
  const tryLeave = async what => { if (await confirmLeave()) leave(what); };
  st.leaveGuard = confirmLeave;
  st.settingsDirty = () => held() !== snapshot;
  const path = st.data.project.path;
  st.settingsOpen = path;
  // locked criteria cannot be saved, so their page has one button; it said "Saved." when nothing had been
  const foot = h("div", { class: "ps-foot" });
  const drawFoot = () => foot.replaceChildren(err, h("span", { class: "grow" }), ...(criteria && !form.payload()
    ? [h("button", { class: "btn", onclick: () => tryLeave() }, "Close")]
    : [h("button", { class: "btn subtle", onclick: () => tryLeave() }, "Cancel"), h("button", { class: "primary", onclick: save }, "Save")]));
  drawFoot();
  form?.el.addEventListener("unlocked", drawFoot);
  const page = h("div", { class: "wrap ps-page", // stopped here: the question tryLeave asks listens for Escape too, and closed on the very key that opened it
    onkeydown: e => { if (e.key === "Escape") { e.stopPropagation(); tryLeave(); } } },
    h("div", { class: "p-head" },
      h("div", {}, h("h2", { id: "psTitle", tabindex: "-1" }, criteria ? "Scoring criteria" : "Project settings"),
        h("div", { class: "p-path", title: path }, shortPath(path)))),
    box, foot);
  $("#main").replaceChildren(page);
  $("#main").scrollTop = 0;
  // Only a new project starts in its name box (cursor at the end). Otherwise the page opens
  // without typing into anything, so the name cannot be changed by accident.
  if (section === "form") {
    $("#psTitle")?.focus({ preventScroll: true });   // keyboard focus on the page, so Escape works
  }
  else if (section === "new") {
    const name = $("#psName");
    name?.focus();
    name?.setSelectionRange(name.value.length, name.value.length);
  } else if (section === "folders") $("#srcPath0")?.focus();
  else $("#psTitle")?.focus({ preventScroll: true });
}

// ---------------------------------------------------------------- updates

// Release notes as a short list: "- " lines become bullets, other lines paragraphs.
function notesList(text) {
  const out = [];
  let ul = null;
  const lines = text.split("\n").map(l => l.trim()).filter(Boolean);
  if (/^what'?s new:?$/i.test(lines[0] || "")) lines.shift();     // the dialog already says it
  for (const line of lines) {
    if (/^[-*] /.test(line)) {
      if (!ul) out.push(ul = h("ul", {}));
      ul.append(h("li", {}, line.slice(2)));
    } else {
      ul = null;
      out.push(h("p", {}, line));
    }
  }
  return out;
}

// The update dialog: shown once when the app opens and a newer version exists, and again from
// the pill next to the version number. Rebuilt only when what it shows changes, so a poll does
// not reset the tick box or the scroll position.
function renderUpdate(d) {
  const u = d.update;
  const busy = u.phase === "downloading" || u.phase === "restarting";
  const open = busy || u.phase === "error" || (u.result && !u.result.ok) || ((u.show || st.updOpen) && u.newer);
  const pill = $("#updPill");
  pill.hidden = !(u.newer && !open && !busy);
  pill.textContent = u.latest ? `${u.latest} available` : "";
  if (u.result?.ok && !st.resultShown) {
    st.resultShown = true;
    toast(`wormscore is now ${d.version}.` + (u.previous ? ` Settings can go back to ${u.previous}.` : ""), "ok");
    api("/api/update", { action: "dismiss" }).catch(() => {});
  }
  const key = JSON.stringify([open, u.phase, u.latest, u.warning, u.kind, u.can_install, u.message,
    u.result, busy && u.frac !== null ? Math.round(100 * u.frac) : null, st.closing]);
  if (key === st.updKey) return;
  st.updKey = key;
  const m = $("#updModal");
  m.hidden = !open;
  if (!open) return;

  const head = (title, sub) => h("div", { class: "ud-head" },
    h("img", { src: "/static/icon.svg", width: 40, height: 40, alt: "" }),
    h("div", {}, h("h2", { id: "udTitle" }, title), sub));
  const versions = h("div", { class: "ud-ver" }, h("span", { class: "vtag" }, d.version), " \u2192 ",
    h("span", { class: "vtag new" }, u.latest));
  let kids;
  if (busy) {
    const pct = u.frac !== null && u.frac !== undefined ? Math.round(100 * u.frac) : null;
    kids = [head(u.phase === "restarting" ? "Restarting wormscore" : `Updating to ${u.latest}`, versions),
      h("div", { class: "bar" + (u.phase === "downloading" && pct === null ? " indet" : "") },
        h("div", { style: `transform:scaleX(${(u.phase === "restarting" ? 100 : pct ?? 0) / 100})` })),
      h("p", { class: "ud-msg" }, st.closing ? "wormscore is restarting. This window reconnects by itself when it is back."
        : u.message || "Starting the download...")];
    // The new version answers on the same address, and refresh() reloads this page when it does.
    if (u.phase === "restarting") st.closing = true;
  } else if (u.phase === "error" || (u.result && !u.result.ok)) {
    kids = [head("The update did not finish", null), h("p", { class: "ud-msg" }, u.phase === "error" ? u.message : u.result.message),
      h("div", { class: "ud-foot" }, h("span", { class: "grow" }),
        h("button", { class: "primary", onclick: () => { st.updOpen = false; act("/api/update", { action: "dismiss" }); } }, "OK"))];
  } else {
    const warn = !!u.warning;
    const later = () => { st.updOpen = false; st.updAgree = false; act("/api/update", { action: "later" }); };
    const skip = () => { st.updOpen = false; st.updAgree = false; act("/api/update", { action: "skip" }); };
    let main;
    if (u.can_install) {
      main = h("button", { class: warn ? "btn" : "primary", disabled: warn && !st.updAgree,
        onclick: () => act("/api/update", { action: "install", confirmed: warn }) }, warn ? "Update anyway" : "Update and restart");
    } else if (u.kind === "pip") {
      main = h("button", { class: "primary", onclick: () => copyText(u.pip_command) }, "Copy command");
    } else {
      main = h("button", { class: "primary", onclick: () => act("/api/update", { action: "releases" }) }, "Open download page");
    }
    kids = [head("Update available", versions),
      u.notes ? h("div", { class: "ud-label" }, "What's new") : null,
      u.notes ? h("div", { class: "ud-notes" }, notesList(u.notes)) : null,
      u.kind === "pip" ? h("p", { class: "ud-msg" }, "This copy was installed with Python. To update, run ",
        h("code", {}, u.pip_command), " in a terminal.") : null,
      warn ? h("div", { class: "ud-warn" }, h("b", {}, "A project is in progress"), h("span", {}, u.warning)) : null,
      warn && u.can_install ? h("label", { class: "check ud-agree" },
        h("input", { type: "checkbox", checked: st.updAgree, onchange: e => { st.updAgree = e.target.checked; main.disabled = !st.updAgree; } }),
        "I understand the Methods would cite two versions") : null,
      h("div", { class: "ud-foot" },
        h("button", { class: "btn subtle", onclick: skip }, "Skip this version"),
        h("span", { class: "grow" }),
        h("button", { class: warn ? "primary" : "btn", onclick: later }, "Not now"),
        main)];
    m.onkeydown = e => { if (e.key === "Escape") later(); };
  }
  const box = $("#updBox");
  box.replaceChildren(...kids.filter(Boolean));
  (box.querySelector("button.primary:not(:disabled)") || box.querySelector("button"))?.focus();
}

async function copyText(text, done = "Copied. Paste it in a terminal.", failed = `Run this in a terminal: ${text}`) {
  try { await navigator.clipboard.writeText(text); toast(done, "ok"); }
  catch { toast(failed, "ok", true); }
}

// The same two formats GitHub's "Cite this repository" makes from CITATION.cff; keep the title,
// year and DOI in step with it. The DOI covers all versions; the version number says which one.
const CITE_TITLE = "wormscore: blind scoring and fluorescence measurement of neurons in confocal z-stacks";
const CITATIONS = {
  APA: v => `Bansal, A. (2026). ${CITE_TITLE} (Version ${v}) [Computer software]. https://doi.org/10.5281/zenodo.23520610`,
  BibTeX: v => `@software{Bansal_wormscore_2026,
  author = {Bansal, Arjun},
  doi = {10.5281/zenodo.23520610},
  title = {{${CITE_TITLE}}},
  url = {https://github.com/arjunkai/wormscore},
  version = {${v}},
  year = {2026}
}`,
};

// One settings row: title and a short description on the left, its control on the right.
const sRow = (title, desc, control, forId) => h("div", { class: "s-row" },
  h("div", { class: "s-text" }, forId ? h("label", { class: "s-title", for: forId }, title) : h("div", { class: "s-title" }, title),
    desc ? h("div", { class: "s-desc" }, desc) : null),
  control);

function citeBlock(v) {
  let fmt = "APA";
  const text = h("pre", { class: "cite-text", tabindex: "0", "aria-label": "Citation" });
  const copy = h("button", { class: "ghost icon cite-copy", title: "Copy", "aria-label": "Copy citation" }, icon("copy", 16));
  // Tabs as the ARIA pattern expects: one Tab stop (the selected tab), arrow keys move between them.
  const tabs = Object.keys(CITATIONS).map(f => h("button", { role: "tab", class: "cite-tab", id: `cite-tab-${f}`,
    "aria-controls": "cite-panel", onclick: () => show(f) }, f));
  const panel = h("div", { class: "cite-box", role: "tabpanel", id: "cite-panel" }, text, copy);
  const show = (f, focus = false) => {
    fmt = f;
    text.textContent = CITATIONS[f](v);
    text.classList.toggle("mono", f === "BibTeX");
    panel.setAttribute("aria-labelledby", `cite-tab-${f}`);
    for (const t of tabs) {
      const on = t.textContent === f;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      if (on && focus) t.focus();
    }
  };
  const onKey = e => {
    const names = Object.keys(CITATIONS), i = names.indexOf(fmt);
    const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: names.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    show(names[(to + names.length) % names.length], true);
  };
  copy.onclick = async () => {
    try { await navigator.clipboard.writeText(CITATIONS[fmt](v)); }
    catch { return toast(`Could not copy. Select the citation and press ${MOD}+C.`, "error"); }
    copy.replaceChildren(icon("check", 16));
    copy.setAttribute("aria-label", "Copied");
    setTimeout(() => { copy.replaceChildren(icon("copy", 16)); copy.setAttribute("aria-label", "Copy citation"); }, 1500);
  };
  show(fmt);
  return h("div", { class: "cite" },
    h("div", { class: "cite-tabs", role: "tablist", "aria-label": "Citation format", onkeydown: onKey }, tabs), panel);
}

async function openSettings() {
  const u = st.data.update, v = st.data.version;
  const statusText = x => x.checking ? "Checking..." : x.error ? x.error
    : x.newer ? `${x.latest} is available.` : x.latest ? "You have the latest version." : "Not checked yet.";
  // Buttons sit next to what they act on; picking one closes Settings and acts on it below.
  let pick = null;
  const choose = c => () => { pick = c; $("#mCancel").click(); };
  // Check now works inside Settings. If it finds a newer version, Settings closes and the update
  // dialog opens by itself; otherwise the status line just changes.
  const status = h("span", {}, statusText(u));
  const checkNow = async () => {
    // a button turned off while it has the keyboard loses it; it gets it back when it is on again
    const keyboard = document.activeElement === verBtn;
    verBtn.disabled = true;
    verBtn.textContent = status.textContent = "Checking...";
    try { await api("/api/update", { action: "check" }); } catch (e) { toast(e.message); }
    const now = await api("/api/state").catch(() => null);
    if (now?.update?.newer) {        // close first, so the update dialog keeps the focus
      pick = "found";
      return $("#mCancel").click();
    }
    await refresh(true);
    status.textContent = statusText(st.data.update);
    verBtn.disabled = false;
    verBtn.textContent = "Check now";
    if (keyboard && verBtn.isConnected && [document.body, verBtn].includes(document.activeElement)) verBtn.focus();
  };
  const verBtn = u.newer
    ? h("button", { class: "primary", onclick: choose("see") }, "See update")
    : h("button", { class: "btn", disabled: u.checking, onclick: checkNow }, "Check now");
  // 1.26.30: the theme is set here, not by a button in the header; it applies at once
  const theme = h("select", { class: "f-input s-select", id: "themeSel",
    onchange: e => act("/api/theme", { theme: e.target.value }) },
    ...[["dark", "Dark"], ["light", "Light"]].map(([value, label]) =>
      h("option", { value, selected: st.data.theme === value }, label)));
  const box = h("div", { class: "settings" },
    h("h4", {}, "Appearance"),
    h("div", { class: "s-card" },
      sRow("Theme", "The scoring window is always dark, so dim cells are easier to judge.", theme, "themeSel")),
    h("h4", {}, "Updates"),
    h("div", { class: "s-card" },
      sRow("Check for updates at start", "Asks GitHub for the latest version. Nothing about you or your projects is sent.",
        h("input", { type: "checkbox", role: "switch", class: "switch", id: "updSwitch", checked: u.enabled,
          onchange: e => act("/api/settings", { update_check: e.target.checked }) }), "updSwitch"),
      sRow(`Version ${v}`, status, verBtn),
      u.kind === "pip" ? sRow("Installed with Python", h("span", {}, "Update with ", h("code", {}, u.pip_command)), null) : null,
      u.previous ? sRow("Previous version", `${u.previous} is still on this computer. Projects and scores are not affected.`,
        h("button", { class: "btn", onclick: choose("rollback") }, `Go back to ${u.previous}`)) : null),
    h("h4", {}, "About"),
    h("div", { class: "s-card" },
      sRow("License", "MIT. Free and open source, with no warranty.", null),
      h("div", { class: "s-row s-col" },
        h("div", { class: "s-text" }, h("div", { class: "s-title" }, "Cite wormscore"),
          h("div", { class: "s-desc" }, "Cite the version you scored with. log.md records it.")),
        citeBlock(v))));
  await ask("Settings", box, [], "Close", { wide: true });      // wide: rows and the citation wrap less
  if (pick === "found") return refresh(true);      // the update dialog opens from the new state
  if (pick === "see") {
    st.updOpen = true;
    st.updKey = "";
    return render();
  }
  if (pick === "rollback") {
    // review of 1.26.31: between Build and Unblind, Go back warns and is confirmed as an update is
    const warn = !!u.back_warning;
    const text = `wormscore closes and reopens as ${u.previous}. ${st.data.version} is kept, and projects and scores are not changed.`;
    const go = await ask(`Go back to ${u.previous}?`,
      warn ? h("div", {}, h("p", {}, text),
        h("div", { class: "ud-warn" }, h("b", {}, "A project is in progress"), h("span", {}, u.back_warning))) : text,
      [{ value: true, label: warn ? "Go back anyway" : `Go back to ${u.previous}` }]);
    if (go) act("/api/update", { action: "rollback", confirmed: warn });
  }
}

function render() {
  const d = st.data;
  if (!d) return;
  renderUpdate(d);
  document.documentElement.dataset.theme = d.theme;
  $("#ver").textContent = d.version;
  // "I have finished scoring" is about one project: switching projects clears it.
  const path = d.project?.path ?? null;
  if (path !== st.tickedFor) { st.tickedFor = path; st.finished = false; $("#main").scrollTop = 0; }
  // The state is polled every few seconds. Rebuilding the page each time would throw keyboard
  // focus back to the top and make screen readers read it again, so only redraw on a change.
  // the step's share done, times and log lines change every poll while it runs: they are updated in
  // place (updateActivity), not by rebuilding the page
  const { frac, eta_s, elapsed_s, lines, next, ...job } = d.job;
  announceStep(d.job);
  const key = JSON.stringify([d.recent, d.project, job, st.finished, st.showLog, st.log.length > 0]);
  if (key === st.pageKey) return updateActivity(d.job);
  st.pageKey = key;
  const focused = document.activeElement;
  const sideKey = JSON.stringify([d.recent, path]);
  if (sideKey !== st.sideKey) { st.sideKey = sideKey; renderSide(d); }
  // a log being read keeps its place; one at its end (or new) follows new lines
  const oldLog = $("#log");
  st.logAt = oldLog && oldLog.scrollTop + oldLog.clientHeight < oldLog.scrollHeight - 8 ? oldLog.scrollTop : null;
  // Project settings stay open while the page polls; picking another project closes them.
  if (st.settingsOpen && st.settingsOpen !== path) st.settingsOpen = null;
  if (!st.settingsOpen) renderMain(d);
  // after any page (a second scorer's package has its own): a log being read keeps its place
  const log = $("#log");
  if (log) log.scrollTop = st.logAt == null ? log.scrollHeight : st.logAt;
  if (focused && !focused.isConnected) refocus(focused.dataset?.k);
}

// ---------------------------------------------------------------- actions

async function sideAction(which) {
  if (!(await canLeaveSettings())) return;
  if (which === "demo") {
    const real = await ask("Try a demo", "Pick the kind of demo, then choose an empty folder for it.", [
      { value: "sim", label: "Simulated worms", desc: "20 heads with known normal, dim and missing cells. Instant, works offline." },
      { value: "real", label: "Real worm images", desc: "4 larval heads with the BAG neurons marked, from Sun and Hobert 2021 (Zenodo, CC BY 4.0). Downloads 231 MB once." },
    ]);
    if (!real) return;
    st.log = []; st.since = 0;
    return act("/api/demo", { real: real === "real" });
  }
  if (which === "open-image") return openImage();
  const r = await act(`/api/${which}`, {});
  if (r?.settings) openProjectSettings("new");      // a new project starts with its name and image folders
}

// Open image (1.28.0): one microscope file in the Browse viewer, without a project. A file with several fluorescence
// channels asks which one to show and measure first.
async function openImage(body = {}) {
  let r;
  try { r = await api("/api/open-image", body); } catch (e) { return toast(e.message); }
  if (r?.choose) {
    const ch = await ask("Which channel?", `${r.name} has ${r.choose.length} fluorescence channels. Choose the one to show and measure.`,
      r.choose.map(c => ({ value: String(c.index), label: c.name, desc: c.found || `Channel ${c.index + 1}` })));
    if (ch == null) return;
    return openImage({ path: r.path, channel: +ch });
  }
  if (r?.url && r.recorded_in?.length)
    toast(`This file is in ${r.recorded_in.join(", ")}. Each image you view is recorded there, as Browse images does.`, "ok");
}

// What wormscore reads from one microscope file, to hold against the microscope software (wormscore
// check-reading). The Windows app has no console, so the text is shown here with a Copy button.
async function checkReading() {
  let r;
  try { r = await api("/api/check-reading", {}); } catch (e) { return toast(e.message, "error"); }
  if (!r.text) return;
  const copy = h("button", { class: "btn", onclick: () => copyText(r.text, "Copied.", `Could not copy. Select the text and press ${MOD}+C.`) }, "Copy");
  await ask("Check the reading", h("div", { class: "settings" },
    h("p", {}, "Compare these values with what the microscope software shows for the same image."),
    h("pre", { class: "log reading" }, r.text), h("p", {}, copy)), [], "Close", { wide: true });
}

// Four warnings, and the others behind a line that says how many: with six rules that match nothing, two were never told of.
function firstFour(warnings, show) {
  const more = warnings.slice(4);
  return [...warnings.slice(0, 4).map(show), more.length ? h("details", { class: "lo", open: st.moreWarnings ? true : null,
    ontoggle: e => { st.moreWarnings = e.target.open; } }, h("summary", {}, plural(more.length, "more warning")), ...more.map(show)) : null].filter(Boolean);
}

async function scan() {
  const p = st.data.project;
  if (p.scanned !== null && p.scanned !== undefined) {
    const why = p.folders_stale?.scan ? "The image folders or rules changed, so every file is checked again with the new ones."
      : p.markers_stale?.scan ? "The markers changed, so every file is checked again to find their channels."
      : "Scanning checks every file again. Do it if you added or removed files.";
    const go = await ask("Scan again?", `${why} This takes a while on large data.`,
      [{ value: true, label: "Scan again" }]);
    if (!go) return;
  }
  startStep({ step: "scan" });
}

async function build() {
  const p = st.data.project;
  let mode = "new";
  if (p.coded === null || p.coded === undefined) {
    const f = p.form;
    const saved = !!f && (f.recorded || !!f.locked);
    const go = await ask("Build the blind set?", h("div", { class: "m-list" },
      h("p", {}, `Each scanned image that passes the inclusion rules gets a random code (${plural(p.scanned || 0, "image")} scanned). The analysis plan and scoring criteria are written to log.md, and the key stays sealed until Unblind.`),
      Object.keys(p.groups || {}).length ? h("p", {}, "Images per genotype: ", ...genoCounts(Object.entries(p.groups)), ".") : null,
      ...firstFour(p.rule_warnings || [], w => h("p", { class: "m-warn" }, w)),
      saved ? null : h("p", { class: "m-warn" }, "You have not saved the scoring criteria yet, so the current ones will be used. You can change them until the first image is scored."),
      h("p", {}, "After this, ", h("b", {}, "Browse images"), " is off until you unblind.")),
      saved ? [{ value: "go", label: "Build blind set" }]
        : [{ value: "form", label: "Set criteria first", plain: true }, { value: "go", label: "Build with these criteria" }]);
    if (go === "form") return openProjectSettings("form");
    if (go !== "go") return;
  } else {
    if (p.scoring_started) {
      mode = await ask("Scoring has already started",
        "Existing codes never change once scoring has started. Do not score while this runs.", [
          { value: "add", label: "Add new images", desc: "Run Scan data first. Existing codes and images stay the same; new images get codes after the last one. They form a later batch, which the Methods text reports. Check their names against the genotype rules first: whether they fit is only said after Unblind." },
          { value: "keep", label: "Rebuild, keeping the current codes", desc: "Only if settings changed. Takes a while." },
        ]);
    } else if (p.second_scorers?.length) {
      mode = await ask("A second scorer has a package of this blind set",
        "Their scores can only come back to the codes there are, so those stay. Do not score while this runs.", [
          { value: "add", label: "Add new images", desc: "Run Scan data first. Existing codes and images stay the same; new images get codes after the last one. They are not in the package. Check their names against the genotype rules first: whether they fit is only said after Unblind." },
          { value: "keep", label: "Rebuild, keeping the current codes", desc: "Only if settings changed." },
        ]);
    } else {
      mode = await ask("A blind set already exists",
        "You can go straight to scoring. Rebuild only if images or settings changed. Do not score while it runs.", [
          { value: "keep", label: "Rebuild, keeping the current codes", desc: "Only if settings changed." },
          { value: "reassign", label: "Rebuild with NEW codes", danger: true, desc: "Only if images were added or removed. Allowed only because nothing is scored yet." },
        ]);
    }
    if (!mode) return;
  }
  startStep({ step: "build", mode });
}

async function score() {
  const r = await act("/api/score", {});
  if (r?.url) toast("The scoring window is open. Keep this app open while you score.", "ok");
}

// Browse images: file names and genotypes visible, nothing scored. Off between Build blind set and
// Unblind (the server refuses too); before the build each image opened is recorded.
async function browse() {
  const state = st.data.project.browse, pkg = !!st.data.project.package;
  if (state === "locked") {
    const open = pkg ? [] : [{ value: true, label: "Open scoring" }];
    const why = pkg ? "This is a second scorer's package. It is scored blind, so browsing is off."
      : "Browsing is off while this project is scored blind, because it shows file names and genotypes. "
        + "It opens again after Unblind. You can keep scoring the coded images.";
    if (await ask("Browse images is off", why,
      open, open.length ? "Cancel" : "Close")) score();
    return;
  }
  if (state === "before" && !(await ask("Browse images?",
    "Browse shows each image with its file name and genotype. Looking before the blind set is built is normal, "
    + "for example to check the images and set the scoring criteria. Each image you open is recorded in log.md "
    + "and outputs\\browsed_images.csv, and the Methods draft says so. Once the blind set is built, Browse is off until Unblind.",
    [{ value: true, label: "Browse images" }]))) return;
  const r = await act("/api/browse", {});
  if (r?.url) toast("Browse images is open. File names and genotypes are visible there.", "ok");
}

async function unblind(again = false) {
  const p = st.data.project;
  const left = Math.max(0, (p.coded || 0) - p.scored);
  const counts = `${p.scored} of ${p.coded} images are scored.`;
  // answers changed after the last Save and never saved: only the saved ones reach the results
  const late = p.unsaved || [], one = late.length === 1;
  const unsaved = late.length ? h("p", { class: "m-warn" }, `${plural(late.length, "image")} ${one ? "has" : "have"} answers that were changed after ${one ? "its" : "their"} last Save and never saved `
    + `(${late.slice(0, 5).join(", ")}${late.length > 5 ? ` and ${late.length - 5} more` : ""}). The results use the saved answers. To use the changed ones, open ${one ? "it" : "each"} and click Save score first.`) : null;
  // answered and never saved: to the results nobody has looked at these images
  const begun = p.begun || [], single = begun.length === 1, some = codes => codes.slice(0, 5).join(", ") + (codes.length > 5 ? ` and ${codes.length - 5} more` : "");
  // scored when the neurons were listed differently (an earlier version): the last moment to score them again blind
  const listed = [begun.length ? h("p", { class: "m-warn" }, `${plural(begun.length, "image")} ${single ? "was" : "were"} answered and never saved (${some(begun)}), so ${single ? "it is" : "they are"} left out. `
    + `To use the answers, open ${single ? "it" : "each"} and click Save score first.`) : null,
    ...(p.listed_otherwise || []).map(x => h("p", { class: "m-warn" }, x))].filter(Boolean);
  let anyway = false;
  if (p.scored < p.min_scored && left > 0) {
    anyway = await ask("Fewer images scored than the minimum",
      h("div", { class: "m-list" }, h("p", {}, counts), unsaved, ...listed,
        h("p", {}, (p.min_set ? `Your plan set a minimum of ${p.min_scored}${p.coded < p.min_scored ? `, so here all ${p.coded}` : ""}.`
          : `wormscore asks for at least ${Math.min(p.min_scored, p.coded)} scored images before Unblind.`)
          + " If you unblind anyway, log.md notes that you did.")),
      [{ value: true, label: "Unblind anyway", danger: true }]);
    if (!anyway) return;
  } else {
    const go = await ask(again ? "Unblind again?" : "Unblind now?",
      h("div", { class: "m-list" },
        h("p", {}, counts + (left ? ` The ${plural(left, "unscored image")} ${left === 1 ? "is" : "are"} left out of the results.` : "")),
        unsaved, ...listed,
        h("p", {}, again ? "The results are made again from the scores, outlines and genotypes as they are now. Scores saved since the first Unblind are marked as not blind."
          + (p.browse === "locked" ? " You will see which genotype each code was." : "")
          : "You will see which genotype each code was. A score saved after this is no longer blind: report it as a separate, unblinded look.")),
      [{ value: true, label: left ? `Unblind with ${plural(p.scored, "scored image")}` : "Unblind", danger: left > 0 }]);
    if (!go) return;
  }
  startStep({ step: "unblind", finished: true, anyway: anyway === true });
}

async function startStep(body) {
  st.log = []; st.since = 0; st.showLog = false;
  await act("/api/run", body);
}

// ---------------------------------------------------------------- polling

// Connection to the wormscore program. Like chat and editor apps: a short "Reconnecting..."
// first, retrying every 2 s and at once when the computer wakes or the window gets focus; only
// if the program stays away does the window explain what happened, with a button to start it.
const GONE_AFTER_MS = 8000;
const OWN_WINDOW = new URLSearchParams(location.search).get("window") === "own";

function leftOverWindow() {
  clearTimeout(st.timer);
  $("#reconn").hidden = true;
  $("#goneModal").hidden = true;
  $("#movedModal").hidden = false;
}

function connectionLost() {
  if (st.closing) return;              // an update is restarting the app; its dialog says so
  st.downSince ??= Date.now();
  const long = Date.now() - st.downSince > GONE_AFTER_MS;
  $("#reconn").hidden = long;
  $("#goneModal").hidden = !long;
  $("#goneStart").hidden = !st.data?.can_start;
  $("#goneHow").textContent = st.data?.can_start
    ? "Click Start wormscore, then Open when your browser asks. This window reconnects by itself."
    : "Open wormscore again the way you usually do. This window reconnects by itself.";
}

function connectionBack() {
  if (st.downSince === null || st.downSince === undefined) return;
  const long = Date.now() - st.downSince > GONE_AFTER_MS;
  st.downSince = null;
  $("#reconn").hidden = true;
  $("#goneModal").hidden = true;
  if (long) toast("Connected to wormscore again.", "ok");
}

async function refresh(soon) {
  try {
    const res = await fetch(`/api/state?since=${st.since}`);
    const d = await res.json();
    if (!res.ok) throw Object.assign(new Error(d.error || `Request failed (${res.status})`), { fromApp: true });
    st.stateError = null;
    // Another version answers on this address (after an update or a go back): load its page.
    if (st.data && d.version !== st.data.version) return location.reload();
    // wormscore now shows its pages in its own window; this one is left over from before.
    if (d.own_window && !OWN_WINDOW) return leftOverWindow();
    connectionBack();
    // the program started again, or its log did (another project, a new blind set)
    if (d.job.next < st.since || d.job.first !== st.logFirst) { st.log = []; st.since = 0; }
    st.logFirst = d.job.first;
    st.log.push(...d.job.lines);
    st.since = d.job.next;
    if (st.lastRunning && !d.job.running && d.job.outcome !== "done") st.showLog = true;
    st.lastRunning = d.job.running;
    st.data = d;
    render();
  } catch (e) {
    if (e.fromApp) {
      connectionBack();
      if (e.message !== st.stateError) toast((st.stateError = e.message));
    } else {
      connectionLost();       // polling goes on, so the window recovers by itself
    }
  }
  clearTimeout(st.timer);
  const fast = st.data?.job.running || st.data?.update.phase === "downloading" || st.data?.update.checking;
  st.timer = setTimeout(refresh, st.downSince ? 2000 : fast ? 700 : soon ? 1500 : 4000);
}

// Waking the computer, getting the network back or clicking into the window: check at once.
for (const ev of ["focus", "online"]) window.addEventListener(ev, () => refresh(true));
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(true); });
$("#goneStart").onclick = () => { location.href = "wormscore://start"; };

// Tab and Shift+Tab stay inside an open dialog.
document.addEventListener("keydown", e => {
  if (e.key !== "Tab") return;
  const m = $$(".modal").reverse().find(x => !x.hidden);
  if (!m) return;
  const els = [...m.querySelectorAll("button, input, a[href], [tabindex]")].filter(x => !x.disabled && x.offsetParent !== null);
  const i = els.indexOf(document.activeElement);
  if (!els.length) e.preventDefault();
  else if (e.shiftKey && i <= 0) { els.at(-1).focus(); e.preventDefault(); }
  else if (!e.shiftKey && (i === -1 || i === els.length - 1)) { els[0].focus(); e.preventDefault(); }
});

$$("[data-act]").forEach(b => (b.onclick = () => sideAction(b.dataset.act)));
// Closing the window with unsaved Project settings asks first, like any editor. In wormscore's own
// window (WebView2) closing never asks the page, so the page tells wormscore whenever that changes and
// the window asks (desktop.py); in a browser or Edge window the page asks itself.
let reportedDirty = false;
const reportDirty = () => {
  const dirty = !!st.settingsDirty?.();
  if (dirty === reportedDirty) return;
  reportedDirty = dirty;
  api("/api/dirty", { dirty }).catch(() => { reportedDirty = !dirty; });   // try again on the next change
};
// after the page's own handlers have updated the form
["input", "change", "click", "keyup"].forEach(t => document.addEventListener(t, () => setTimeout(reportDirty), true));
window.addEventListener("beforeunload", e => {
  if (!OWN_WINDOW && !st.closing && st.settingsDirty?.()) { e.preventDefault(); e.returnValue = ""; }
});
$("#guideBtn").onclick = () => act("/api/guide", {});
$("#updPill").onclick = () => { st.updOpen = true; st.updKey = ""; render(); };
$("#settingsBtn").replaceChildren(icon("gear", 18));
$("#settingsBtn").onclick = () => st.data && openSettings();
refresh();
