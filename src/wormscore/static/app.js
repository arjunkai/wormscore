// wormscore scoring page. Talks only to the local server. Shows images and saves
// answers; it never receives brightness numbers.
// The same page runs Browse images (browse.py) when the server says mode "browse": file names,
// genotypes and measurements are shown, and nothing can be saved.

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
// Mac keyboards: the hints name Cmd (Ctrl works there too)
const MOD = /Mac|iPhone|iPad/.test(navigator.platform) ? "Cmd" : "Ctrl";
$$(".mod").forEach(el => (el.textContent = MOD));

// Small DOM builder so text from config files is never parsed as HTML.
function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") el.className = v;
    else if (k === "style") el.style.cssText = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null) el.append(kid);
  return el;
}

// The page's small drawings, 16 x 16, in the colour of the words beside them.
const DRAWN = { warn: "M8 2.4 14.2 13H1.8L8 2.4ZM8 6.5v3M8 11.2v.1" };
function drawing(name) {
  const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg"), line = document.createElementNS(NS, "path");
  for (const [k, v] of Object.entries({ viewBox: "0 0 16 16", width: 15, height: 15, fill: "none", stroke: "currentColor",
    "stroke-width": 1.4, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) s.setAttribute(k, v);
  line.setAttribute("d", DRAWN[name]);
  s.append(line);
  return s;
}

// Region colours come from style.css, so the outlines and the page always match.
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const PALETTE = ["--l1", "--l2", "--l3", "--l4"].map(css);
const BG_COLOR = css("--lbg");
const SUGGEST = css("--suggest");
const MUTED = css("--muted");
const FLAG_QUESTIONS = {
  repeat: { q: "Count this image for this animal?", options: ["count", "do not count"] },
  edge: { q: "Is the whole cell inside the stack?", options: ["yes", "no", "can't tell"] },
  saturation: { q: "Before saving:", options: ["noted"] },
  streak: { q: "Before saving:", options: ["noted"] },
};
// What an answer says on screen, where that differs from the value saved with the score.
const ANSWER_TEXT = { noted: "I have read this" };

const st = {
  cfg: null, colors: {}, worms: [], code: null, meta: null, score: null, rois: [], roisDirty: false, formDirty: false,
  view: "mip", z: 0, range: "enhanced", bf: false, zoom: 1, tab: "score", tool: "ellipse", label: null,
  mip: null, bfVals: null, planes: [], drawing: null, geom: null,
  // Identity channel (projects that set one): which channel is shown, and its display-only images
  // (8-bit, scaled per image when the blind set was built, so they hold no brightness numbers).
  chan: "both", idMip: null, idPlanes: [],
  xMip: [], xPlanes: [],      // extra identity channels (1.23.0, NeuroPAL): one entry each, or null without it
  angle: 0, tilt: 0, rot: new Map(),   // 3D: the turn and tilt in degrees, and turned views already drawn for this image
  mipDepth: null,      // the plane of the brightest point at each pixel of the projection (1.18.0)
  next: null,   // the next image's projection and brightfield, decoded ahead: { code, mip, bfVals }
  // Scores on their way to the file, one for each image: { rev, next, done }. Each goes by itself, so a slow one (a network drive) holds
  // nothing up: Save on the next image did nothing until the one before was through.
  saves: new Map(),
  late: new Map(),   // answers whose save failed after another image was opened, until a copy of them is kept (keepLate)
  get saving() { return this.saves.size > 0; },
};
const savingThis = () => st.saves.has(st.code);

const browsing = () => st.cfg?.mode === "browse";

const cv = $("#cv");
const ctx = cv.getContext("2d");
// what the overlay is for: the fluorescence alone shows no landmarks
const BF_TIP = "Shows the animal in transmitted light, to find landmarks such as the pharynx";
const off = document.createElement("canvas");
const offCtx = off.getContext("2d", { willReadFrequently: true });

// ---------------------------------------------------------------- loading

const LOST = "lost connection to wormscore";

async function api(path, body, edition = st.cfg?.edition) {
  // Every request names this window's project: a window left open from another project is
  // refused (409) instead of saving into the project now being scored on this port. So is a window
  // that has old criteria or old images (outOfDate).
  const headers = st.projectId ? { "X-Wormscore-Project": st.projectId, ...(edition ? { "X-Wormscore-Edition": edition } : {}) } : {};
  let res;
  try {
    res = await fetch(path, body === undefined ? { headers } : {
      method: "POST", headers: { ...headers, "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    setConnected(false);
    checkAgain(2000);
    throw new Error(LOST);
  }
  if (res.status === 409) {
    if ((await res.json()).error === "changed") {
      outOfDate();
      throw new Error("the project changed, and this window loads it again.");
    }
    otherProject();
    throw new Error("this window belongs to another project");
  }
  if (st.downSince) setConnected(true);         // any answer says that wormscore is there
  if (!res.ok) {
    const said = await res.json().then(d => d.error).catch(() => null);
    throw new Error(said || `${res.status} ${res.statusText}`);
  }
  return res.json();
}

// ---------------------------------------------------------------- connection

// Connection to the wormscore program. The page checks in every 20 s; once a check, or any other request, fails it
// says "Reconnecting...", retries every 2 s and at once when the computer wakes or the window
// gets focus. If the program stays away it says so, with a button to start it. Unsaved answers
// stay in the form the whole time (and in the draft the app already has).
const GONE_AFTER_MS = 8000;

function setConnected(ok) {
  if (st.otherProject) return;
  const bar = $("#conn");
  if (!ok) {
    st.downSince ??= Date.now();
    const long = Date.now() - st.downSince > GONE_AFTER_MS;
    $("#connText").textContent = long
      ? "wormscore is not running. Your answers stay in this window. " +
        (st.cfg?.can_start ? "Click Start wormscore, then Open when your browser asks; this window reconnects by itself."
                            : "Open wormscore again; this window reconnects by itself.")
      : "Reconnecting to wormscore...";
    $("#connStart").classList.toggle("hidden", !(long && st.cfg?.can_start));
    bar.classList.remove("hidden");
    return;
  }
  const was = st.downSince;
  st.downSince = null;
  bar.classList.add("hidden");
  if (was) st.told = null;                     // wormscore started again: it does not know what is unsaved here
  if (!st.ready) start();
  if (was && st.formDirty && !savingThis()) {
    draftNow();
    saveMessage("Connected again. Click Save to save this image.");
  }
}

async function checkIn() {
  clearTimeout(st.checkTimer);
  let ok = true, now;
  try { now = await api("/api/ping"); } catch { ok = false; }
  if (ok) st.otherProject = false;             // wormscore's own window: its project was opened again
  if (ok) setConnected(true);
  if (now?.edition && st.cfg?.edition && now.edition !== st.cfg.edition) return outOfDate();
  if (ok) checkOutlines();
  if (ok) checkScore();
  if (now?.revealed) tellRevealed();
  if (ok) tellUnsaved();
  checkAgain(ok ? 20000 : 2000);
}

function checkAgain(ms) {
  clearTimeout(st.checkTimer);
  if (!st.otherProject) st.checkTimer = setTimeout(checkIn, ms);
}

// Two scoring windows on one image: the outlines saved last are the saved ones. A window whose outlines
// were replaced by another window's save says so when it is looked at again (and at each check-in), once
// for each change. st.roisV names the outlines this window loaded or last saved.
async function checkOutlines() {
  if (browsing() || !st.ready || !st.code || !st.roisV || st.loading || st.roisSaving) return;
  const code = st.code, had = st.roisV;
  let now;
  try { now = (await api(`/api/worm/${code}/rois-version`)).version; } catch { return; }
  if (!now || st.code !== code || st.roisV !== had || st.roisSaving || now === had || now === st.roisElsewhere) return;
  st.roisElsewhere = now;
  roiMessage("Another window changed these outlines. Open the image again, or save yours.", "warn");
}

// The criteria, the channels or the images were changed on the home page while this window was open. A browser tab stays open then, and
// connects again by itself: it asked the old questions, gave outlines a neuron's old name, and saved answers under a code that had
// another picture by then. Nothing is saved from it any more, and it loads the new ones, after offering to keep what is not saved yet:
// outlines are saved, and answers open again with the image, each with its neuron. After a new build nothing is kept, whether or not this
// image's picture changed: saying so would tell which code a replaced file has. Nor from a window whose list of neurons the app does not
// know (config.json was changed by hand, or by another version): a call could go to another neuron. Answers the app has a copy of open with
// the image again.
async function outOfDate() {
  if (st.renewing) return;
  st.renewing = true;
  const later = ms => { st.renewing = false; checkAgain(ms); };
  const code = st.code, page = { neurons_id: st.cfg.neurons_id };
  let now, r;
  try {
    await st.finding?.done;
    await st.roisSaving;
    await Promise.all([...st.saves.values()].map(s => s.done));
    now = await api("/api/config");
    r = code && await api(`/api/worm/${code}`);
  } catch (err) {
    if (!now || !err.message.startsWith("404")) return later(2000);      // 404: no image has this code any more
  }
  if (st.dialogOpen) return later(2000);           // a question that is open is answered first
  const u = unsaved(), picture = r && r.img_v === st.imgV;
  const known = [now.neurons_id, ...now.neurons_known].includes(st.cfg.neurons_id), same = picture && known;
  // answers of an image that was left while its save was refused, or failed: kept under the same rules
  for (const [other, d] of st.late) {
    try {
      if (known && (await api(`/api/worm/${other}`)).img_v === d.v) await api(`/api/worm/${other}/draft`, { ...d, ...page }, now.edition);
    } catch (err) {
      if (!err.message.startsWith("404")) return later(2000);
    }
    st.late.delete(other);
  }
  if (u.answers || u.outlines) {
    const what = `${u.answers ? "Your answers" : "The outlines you drew"}${u.answers && u.outlines ? " and the outlines you drew" : ""} on ${code} are not saved`;
    const drop = await confirmLeave(same
      ? { title: "The project changed", stay: "Keep them", go: "Load without them",
        text: `This window has the old scoring criteria or settings, and loads the new ones now. ${what} yet.`
          + (u.answers ? " Kept answers open again with the image, to check and save." : "") }
      : picture ? { title: "The neurons changed", stay: "Not yet", go: "Load the new list",
        text: `This window has an old list of neurons, so nothing can be saved from it any more. ${what}. Note them down, then load the new list.` }
      : { title: "The images were built again", stay: "Not yet", go: "Load the new images",
        text: `This window has the old ones, so nothing can be saved from it any more. ${what}.` });
    if (!drop && !same) return later(20000);
    try {
      if (!drop && u.outlines) await saveOutlines(page, now.edition);
      if (!drop && st.roisDirty) return later(20000);        // not saved: the message says why
      if (same && u.answers) await api(`/api/worm/${code}/draft`, drop ? { discard: true } : { values: formValues(), range: st.range, ...page }, now.edition);
    } catch (err) {
      saveMessage(`Not kept: ${err.message}`, true);
      return later(2000);
    }
  }
  Object.assign(st, { formDirty: false, roisDirty: false, finding: null });
  location.hash = code || "";                      // the same image opens again (start)
  location.reload();
}

// wormscore's own window has one address for all it shows: the app calls this when it opened something there. What is not saved stays on
// screen in its own project; before another one opens, outlines are asked about, as before another image (answers are kept as a draft).
async function loadAgain() {
  const u = unsaved();
  if (u.answers || u.outlines) {
    await checkIn();
    if (!st.otherProject || st.dialogOpen || (u.outlines && !(await confirmLeave()))) return;
  }
  Object.assign(st, { formDirty: false, roisDirty: false, finding: null });
  location.reload();
}

for (const ev of ["focus", "online"]) window.addEventListener(ev, checkIn);
document.addEventListener("visibilitychange", () => { if (!document.hidden) checkIn(); });

function otherProject() {
  st.otherProject = true;
  $("#connStart").classList.add("hidden");
  $("#connText").textContent = browsing() ? "This window belongs to another project. Close it, then open it again from the wormscore window."
    : "This scoring window belongs to another project. Close it, then click Continue scoring in the wormscore window.";
  $("#conn").classList.remove("hidden");
}

// ---------------------------------------------------------------- drafts

// Unsaved answers are kept by the app (scoring_drafts/ in the project) a moment after each
// change, so a crash or restart loses nothing. A saved score replaces its draft.
function formValues() {
  const out = {};
  for (const [k, v] of new FormData($("#scoreForm")).entries()) out[k] = String(v);
  for (const el of $("#scoreForm").querySelectorAll(".nq input[type=radio]")) if (!(el.name in out)) out[el.name] = "";
  return out;
}

// Number keys answer the group that has the focus (1 = its first answer), then move to the next
// group, so a whole image can be scored from the keyboard: Tab to the first group, then numbers.
// Not in projects with an identity channel, where 1, 2 and 3 switch the channel (since 1.0.0).
function answerByKey(radio, k) {
  const f = $("#scoreForm");
  const group = [...f.querySelectorAll(`input[type=radio][name="${CSS.escape(radio.name)}"]:not(.none)`)];       // .none: no side said
  const pick = group[wsForm.byKey(group.map(el => el.value), k)];
  if (!pick) return false;
  if (!pick.checked) {
    pick.checked = true;
    // the same events as a click, so the answer counts as a change (draft, "Unsaved changes") and
    // the form follows it (skipped questions hidden, the reason asked for an unusable image)
    pick.dispatchEvent(new Event("input", { bubbles: true }));
    pick.dispatchEvent(new Event("change", { bubbles: true }));
  }
  if (pick.name === "usable" && pick.value === "no") { $("#reasonSelect").focus(); return true; }
  const shown = el => el.offsetParent !== null && !el.disabled;
  // a neuron's side is passed over: it was never in this walk, and somebody who types 1 1 1 would give a side without knowing it
  const names = [...new Set([...f.querySelectorAll("input[type=radio]")].filter(shown).map(el => el.name))];
  const at = names.indexOf(radio.name);
  const next = at < 0 ? null : names.slice(at + 1).find(n => !/^n\d+_side$/.test(n));
  if (next) {
    const opts = [...f.querySelectorAll(`input[type=radio][name="${CSS.escape(next)}"]`)];
    (opts.find(el => el.checked) || opts[0]).focus();
  } else f.querySelector("button[type=submit]").focus();
  return true;
}

wsForm.takeBack($("#scoreForm"));

// Safari does not give a clicked radio button or check box the keyboard focus, so after a click the
// number keys (which act on the question that has the focus) did nothing. A clicked answer now takes
// the focus in every browser, as it already did in the app's own window.
$("#scoreForm").addEventListener("click", e => {
  const t = e.target;
  if (t.tagName === "INPUT" && (t.type === "radio" || t.type === "checkbox") && document.activeElement !== t) t.focus({ preventScroll: true });
});

// What is not saved on this image. A browser asks by itself before the tab closes (beforeunload); wormscore's own window never
// asks the page, so the page says whenever this changes, and the window asks (desktop.py).
const unsaved = () => ({ answers: !!st.formDirty, outlines: !browsing() && !!(st.roisDirty || st.finding) });
const onItsWay = () => st.saving || st.late.size > 0;      // the score of an image that was left before it was saved
function tellUnsaved() {
  const u = unsaved(), now = JSON.stringify({ ...u, answers: u.answers || onItsWay() });
  if (browsing() || !st.projectId || now === st.told) return;
  st.told = now;
  api("/api/unsaved", JSON.parse(now)).catch(() => { if (st.told === now) st.told = null; });      // said again at the next change or check-in
}

// The question that last had the keyboard, for a number key pressed on a "?".
$("#scoreForm").addEventListener("focusin", e => {
  if (e.target.type === "radio" || e.target.classList?.contains("qset")) st.lastAsked = e.target;
});

// Notes is one line until it holds more; it grows with its text (CSS caps it, then it scrolls). While the Outline tab is
// open it has no height to read: it became a strip 10 px high, without a word in it. setTab fits it when it is shown.
function fitNotes() {
  const t = $("#scoreForm").elements.notes;
  if (!t?.offsetParent) return;
  t.style.height = "auto";
  t.style.height = `${t.scrollHeight + t.offsetHeight - t.clientHeight}px`;
}

// The range on screen goes with them: answers given on Extra bright are opened on Extra bright again.
// Resolves to whether a copy is kept: answers that are the saved ones again need none.
async function saveDraft() {
  clearTimeout(st.draftTimer);
  if (!st.code || !st.formDirty) return false;
  return (await api(`/api/worm/${st.code}/draft`, { values: formValues(), range: st.range })).kept;
}

// While the image stays open: a draft that could not be kept is said and tried again. Without a connection
// the bar at the top says it, and the draft is sent once the window reconnects (setConnected).
function draftNow() {
  const code = st.code;
  saveDraft().catch(err => {
    if (st.code !== code || !st.formDirty || savingThis() || st.renewing || err.message === LOST) return;
    saveMessage(`Unsaved changes, and wormscore could not keep a copy of them: ${err.message} Trying again...`, "warn");
    clearTimeout(st.draftTimer);
    st.draftTimer = setTimeout(draftNow, 3000);
  });
}

// A save failed and its image was left: the answers are kept as a copy, as those of any image left without saving, tried again until
// that works. Until then this window has them, and shows them when the image is opened.
function keepLate(code, draft) {
  st.late.set(code, draft);
  const still = () => st.late.get(code) === draft;
  api(`/api/worm/${code}/draft`, draft).then(() => {
    if (!still()) return;
    st.late.delete(code);
    tellUnsaved();
    return loadList();
  }).catch(() => setTimeout(() => still() && keepLate(code, draft), 3000));
}

// Before another image opens: this image's unsaved answers are kept first. Resolves false to stay here,
// because they could not be kept and the scorer chose to stay, or because another image was picked meanwhile.
const LEAVE_ANSWERS = why => ({ title: "Leave without keeping your answers?", go: "Leave without them", stay: "Stay",
  text: `Your answers for this image are not saved, and wormscore could not keep a copy of them: ${why} `
    + "Stay, then click Save." });
async function keepAnswers() {
  const code = st.code, turn = (st.keepTurn = (st.keepTurn || 0) + 1);
  let err, rev, kept;
  do {
    rev = st.formRev;
    err = await saveDraft().then(k => { kept = k; return null; }, e => e);
    if (turn !== st.keepTurn || st.code !== code) return false;
  } while (!err && st.formRev !== rev);           // an answer changed while the copy was written
  if (err && !(await confirmLeave(LEAVE_ANSWERS(err.message)))) return false;
  const w = st.worms.find(x => x.code === code);
  if (w && !err) w.draft = kept;
  return true;
}

function applyDraft(draft) {
  const f = $("#scoreForm");
  for (const el of f.elements) {
    if (!el.name || !(el.name in draft.values)) continue;
    if (el.type === "radio" || el.type === "checkbox") el.checked = draft.values[el.name] === el.value;
    else el.value = draft.values[el.name];
  }
  // review of 1.26.31: a restored call hides and clears the questions it skips, as choosing it does
  wsForm.syncSkips(f, st.cfg.scoring);
  st.formDirty = true;
  syncUsable();
  fitNotes();
  // said: they were given when the neurons were listed differently, in an earlier version
  saveMessage(`Restored answers you had not saved (${draft.at}). ${draft.said ? `${draft.said}. ` : ""}Check them, then click Save.`, true);
}

// Decode a PNG into its values. Image planes hold exact 16-bit values packed as
// red = high byte, green = low byte; brightfield is plain 8-bit gray (packed = false).
// Same arrays in the same places (the extra identity channels' list is rebuilt on each draw).
function sameList(a, b) {
  if (a === b || (!a && !b)) return true;
  if (!a || !b || a.length !== b.length) return false;
  return a.every((x, i) => x === b[i]);
}

function loadValues(url, w, h, packed = true) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const c = document.createElement("canvas");
      c.width = w; c.height = h;
      const cx = c.getContext("2d", { willReadFrequently: true });
      cx.drawImage(img, 0, 0);
      const d = cx.getImageData(0, 0, w, h).data;
      const v = new Uint16Array(w * h);
      for (let i = 0; i < v.length; i++) v[i] = packed ? d[i * 4] * 256 + d[i * 4 + 1] : d[i * 4];
      resolve(v);
    };
    img.onerror = reject;
    img.src = url;
  });
}

// 1.26.9: some browser windows change what a page reads back from a canvas, to stop sites from telling
// browsers apart (Safari Private windows, Brave, Firefox with fingerprinting protection). The images
// here are decoded through a canvas, so they would show speckle that is not in the data. A small image
// with known values (pixel i holds (i * 61 + 7), packed like the planes) is decoded by the same path
// when the page starts; if a value comes back changed, a warning stays above the image.
const READBACK_PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAAe0lEQVR42u2TQQrAIAwENyDorS/y3G/mY/6lF0UoCRY0py54iMTFzeoIMlDnko3abKWsY9OABqhbz2NebcnlugPt9wm+2F+P4khS0TNRePJUdEu/vP4d0Vn7UkdEcR9pRBRjv0cUyoH1yOfsQ8kBOSAH5IAckANy8BcOHjlyOP0w3XoNAAAAAElFTkSuQmCC";
async function checkReadback() {
  let altered = false;
  try {
    // decoded twice: some browsers add different noise each time, others the same noise every time
    for (let k = 0; k < 2 && !altered; k++) {
      const v = await loadValues(READBACK_PNG, 32, 32);
      altered = v.some((x, i) => x !== i * 61 + 7);
    }
  } catch {
    return;       // the test image did not load: nothing is known, and the worm images report their own errors
  }
  st.readbackAltered = altered;
  $("#readbackWarn").classList.toggle("hidden", !altered);
}

const radios = (name, options) => wsForm.radios(h, name, options);

function addHelp() {
  rangeHelp(null);           // until an image is open, which says which ranges it has
  $("#usableHelp").replaceChildren(wsHelp(h, "usable", "a usable image") || "");
  $("#confHelp").replaceChildren(wsHelp(h, "confidence", "confidence") || "");
  $("#sugHelp").replaceChildren(wsHelp(h, "suggested", "suggested spots") || "");
  $("#markIntro").append(wsHelp(h, "roi", "an ROI") || "");
}

// The image after (or before) this one in the list: the two arrows beside its code.
function step(by) {
  const w = st.worms[st.worms.findIndex(w => w.code === st.code) + by];
  if (w) openWorm(w.code);
}
// The button at the bottom, and N: the next image that is not scored. It went to the one after this, scored or not, and after the last one
// nothing said that all were done. Then it is the way back to the project, where Unblind is. In Browse it goes through all of them.
const allScored = () => !browsing() && st.worms.length > 0 && st.worms.every(w => w.scored);
function nextImage() {
  if (browsing()) return step(1);
  if (allScored()) return step(1);
  const next = nextUnscored();
  if (next) openWorm(next.code);
}
$("#aheadBtn").onclick = () => step(1);
$("#prevBtn").onclick = () => step(-1);
$("#nextBtn").onclick = () => allScored() ? api("/api/home", {}).catch(() => {}) : nextImage();
function syncGoing() {
  const here = st.worms.findIndex(w => w.code === st.code), last = here === st.worms.length - 1, b = $("#nextBtn");
  const all = allScored(), home = all && !!st.cfg.has_home, on = browsing() ? !last : home || !all && !!nextUnscored();
  $("#aheadBtn").disabled = !st.meta || last;
  $("#prevBtn").disabled = !st.meta || here <= 0;
  b.disabled = !st.meta || !on;
  b.textContent = home ? "Back to project" : "Next image";
  b.title = browsing() ? (last ? "This is the last image in the list" : "Next image (N)")
    : all ? "Every image is scored. Unblind is on the project's page." : on ? "The next image that is not scored (N). Unsaved answers are kept as a draft."
    : "This is the last image to score";
}

// All images, opened from the line that names this one. In Browse the list always stands beside the image. picked: an image was
// chosen in it, so the keyboard goes to that image's first question (focusFirstQuestion) instead of back to the line.
function showList(on, picked = false) {
  if (browsing()) return;
  const nav = $("#list"), btn = $("#allBtn"), had = nav.contains(document.activeElement);
  nav.classList.toggle("hidden", !on);
  btn.setAttribute("aria-expanded", String(on));
  if (on) {
    const cur = nav.querySelector(".l-nums .cur"), all = cur?.parentElement;
    // three full rows above the open image, so the list starts with a whole row
    if (all) all.scrollTop = Math.max(0, cur.offsetTop - all.offsetTop - 3 * 33);
    cur?.focus({ preventScroll: true });
  } else if (had) picked ? document.activeElement.blur() : btn.focus();
}
$("#allBtn").onclick = () => showList($("#list").classList.contains("hidden"));
// Ten boxes to a row: the arrow keys go from box to box, not through the planes.
$("#list").addEventListener("keydown", e => {
  const by = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 10, ArrowUp: -10 }[e.key];
  if (!by || browsing()) return;
  const all = $$("#list .l-nums button"), to = all[all.indexOf(document.activeElement) + by];
  e.preventDefault();
  e.stopPropagation();
  to?.focus();
});

// Back to the project's own page, in the app's other window. Started from the command line there is none.
$("#backBtn").onclick = () => api("/api/home", {}).catch(() => {});

function buildForm() {
  addHelp();
  const sc = st.cfg.scoring;
  document.title = `Scoring: ${st.cfg.project_name} - wormscore`;   // the app finds its scoring windows by "Scoring"
  $("#projectName").textContent = $("#backBtn").title = st.cfg.project_name;      // cut with "..." in a small window
  $("#backBtn").disabled = !st.cfg.has_home;
  $("#backBtn").classList.toggle("still", !st.cfg.has_home);
  if (browsing()) setupBrowse();
  $("#rules").replaceChildren(...sc.rules.map(r => h("li", {}, wsGeno.nodes(h, r))));
  // review of 1.26.31: each option has its value, so a reason with two spaces is sent as spelled
  $("#reasonSelect").append(...sc.unusable_reasons.map(r => h("option", { value: r }, r)));
  // the usual question left open whether a dim cell counts. A question somebody wrote has their own words
  const usual = sc.count_question.label === "Marker-positive cell bodies seen";
  $("#countLabel").replaceChildren(sc.count_question.label, usual ? wsHelp(h, "cells_seen", "a cell body seen") : "");
  $("#countOptions").replaceChildren(...radios("cells_seen", sc.count_question.options));
  $("#countField").className = `qset${wsForm.fits(sc.count_question.options)}`;

  sc.neurons.forEach((name, i) => { st.colors[name] = PALETTE[i % PALETTE.length]; });
  $("#meanings").replaceChildren(...wsForm.meanings(h, sc));
  $("#neurons").replaceChildren(...wsForm.order(h, sc), ...wsForm.neurons(h, sc));    // form.js, shared with the form preview
  $("#sideQs").replaceChildren(...wsForm.sides(h, sc));
  $("#animalQs").replaceChildren(...wsForm.animal(h, sc));
  // a form can ask no count for each image (1.14.0)
  st.noCount = !sc.count_question.options.length;

  st.colors.background = BG_COLOR;
  const labels = [...sc.neurons, "background"];
  st.label = labels[0];
  $("#labelSeg").replaceChildren(...labels.map((l, i) =>
    h("button", { type: "button", "data-label": l, class: `${i === 0 ? "on " : ""}${l === "background" ? "lbg" : `l${i + 1}`}`,
      "aria-pressed": String(i === 0), title: l === "background" ? "Optional: each cell is already measured against a ring around it" : null,
      onclick: e => { st.label = l; $$("#labelSeg button").forEach(x => setOn(x, x === e.currentTarget)); } },
    l === "background" ? "Background" : l)));
}

// A small arrow out of a box: the link opens a page of its own (1.27.0). Drawn with currentColor, so it takes the text's colour.
function NEW_TAB() {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("width", "13"); s.setAttribute("height", "13");
  s.setAttribute("aria-hidden", "true"); s.setAttribute("class", "new-tab");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  for (const [k, v] of Object.entries({ d: "M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5",
    fill: "none", stroke: "currentColor", "stroke-width": "2", "stroke-linecap": "round", "stroke-linejoin": "round" })) path.setAttribute(k, v);
  s.append(path);
  return s;
}

// Browse images: the panel shows what the image is and measures regions on screen; no score form.
function setupBrowse() {
  document.title = `Browse: ${st.cfg.project_name} - wormscore`;     // the app finds this window by "Browse"
  document.body.classList.add("browse");
  $("main").prepend($("#list"));               // file names and genotypes need a column of their own
  $("#list").classList.remove("hidden");
  $("#allBtn").disabled = true;                // it names the image here, and opens nothing
  $(".tabs").classList.add("hidden");
  $("#scoreForm").classList.add("hidden");
  $("#markPanel .scroll").prepend($("#browseInfo"));      // what the image is, then the tools: one thing to scroll
  $("#browseInfo").classList.remove("hidden");
  $("#saveKeys").classList.add("hidden");
  // the "?" stays on the line of the word before it instead of wrapping onto a line of its own
  $("#markIntro").replaceChildren("Outline a cell to measure it, with the same measurements as scoring. "
    + "The numbers are shown here and not ", h("span", { class: "nowrap" }, "saved.", wsHelp(h, "roi", "an ROI")));
  $("#saveRois").textContent = "Measure";
  st.tab = "mark";
  $(".p-top").append(h("div", { class: "b-links" }, $$(".more > *")));          // the scoring rules and the keys
  // 1.27.0: the imaging settings report (report.py), opened as a page of its own to print or save as PDF. Not for
  // one file opened on its own (Open image, 1.28.0): it has no settings groups to compare.
  if (!st.cfg.single) $(".b-links").prepend(h("a", { class: "b-report", href: "/report", target: "_blank", rel: "noopener",
    title: "What each settings group's images share and what differs, with every image's settings. Opens in a new tab." },
    "Settings report", NEW_TAB()));
  st.listFind = h("input", { type: "search", id: "listFind", class: "list-find", placeholder: "Search images",
    "aria-label": "Find an image by code, file name or genotype", oninput: renderList });
}

// One line per image: its code (after unblinding) or file, then genotype, and whether it is left out.
function browseRow(w) {
  // after unblinding: outlines the gut autofluorescence check flagged (1.25.0)
  const af = w.autofluor ? "Possible gut autofluorescence" : null;
  // after Unblind: what was found to be wrong, each once ("2 missing"). The search knows every call, also "normal"
  const wrong = (w.calls || []).filter(c => c === "not usable" || (st.cfg.scoring.defect_calls || []).includes(c));
  const calls = [...new Set(wrong)].map(c => { const n = wrong.filter(x => x === c).length; return n > 1 ? `${n} ${c}` : c; }).join(", ");
  const said = [w.coded ? w.code : null, w.genotype, calls, w.file, w.location, w.note, af].filter(Boolean).join(", ");
  return h("button", { class: `brow${w.coded ? " coded" : ""}${w.code === st.code ? " cur" : ""}`, "aria-current": w.code === st.code ? "true" : null,
    title: said, "aria-label": said, onclick: () => openWorm(w.code) },
    // Open image: one file, so each row is an image in it
    h("span", { class: "b-main" }, w.coded ? w.code : st.cfg.single ? w.location || w.file : w.file || w.code),
    st.cfg.single ? null : h("span", { class: "b-sub" }, w.genotype ? wsGeno.nodes(h, w.genotype) : "no genotype"),
    calls ? h("span", { class: "b-sub b-calls" }, calls) : null,
    w.coded || st.cfg.single ? null : h("span", { class: "b-sub" }, w.location),
    w.note ? h("span", { class: "b-note" }, w.note.startsWith("Left out") ? "Left out" : w.note) : null,
    af ? h("span", { class: "b-note" }, "Gut autofluorescence?") : null);
}

// The criteria's own words for a saved answer's field (n1_call -> "Neuron 1: call").
function answerLabel(k) {
  const sc = st.cfg.scoring;
  const fixed = { usable: "Usable", unusable_reason: "Why not usable", count_this_image: "Counted for this animal",
    cells_seen: sc.count_question?.label || "Cells seen", confidence: "Confidence", notes: "Notes" };
  if (fixed[k]) return fixed[k];
  let m = /^n(\d+)_(.+)$/.exec(k);
  if (m) {
    const neuron = sc.neurons[+m[1] - 1] || `Neuron ${m[1]}`;
    const q = m[2] === "call" ? "call" : m[2] === "side" ? "side" : (sc.neuron_questions || []).find(x => x.id === m[2])?.label || m[2];
    return `${neuron}: ${q}`;
  }
  m = /^a_(.+)$/.exec(k);
  if (m) return (sc.animal_questions || []).find(x => x.id === m[1])?.label || m[1];
  m = /^(left|right)_(.+)$/.exec(k);
  const sq = m && (sc.side_questions || []).find(x => x.id === m[2]);
  if (sq) return `${m[1] === "left" ? "Left" : "Right"} side: ${sq.label}`;
  return k;
}

function renderInfo(r) {
  const it = st.worms.find(w => w.code === st.code);
  const rec = st.cfg.recorded_in || [];
  const note = !st.cfg.single ? "File names and genotypes are visible here. " + (st.cfg.stage === "before"
    ? "Nothing you do here changes the project; log.md records which images you opened." : "Nothing is saved.")
    : rec.length ? `Nothing is saved. This file is in ${rec.join(", ")}, so each image you view is recorded there.`
    : "Nothing is saved.";
  // amber only where genotypes are visible: a standing amber line elsewhere would teach that amber can be ignored
  const lines = [h("p", { class: st.cfg.single ? "small" : "browse-note" }, note),
    h("dl", {}, ...r.info.flatMap(x => [h("dt", {}, x.k, x.k === "Settings group" ? wsHelp(h, "settings_group", "a settings group") : null),
      // a folder breaks after a separator, never inside a folder name
      h("dd", {}, x.k === "Folder" ? (x.v.match(/[^\\/]*[\\/]?/g) || []).filter(Boolean).flatMap(p => [p, h("wbr")])
        : x.k === "File" ? (x.v.match(/[^_.-]*[_.-]*/g) || []).filter(Boolean).flatMap(p => [p, h("wbr")])
        : x.k === "Genotype" ? [...wsGeno.nodes(h, x.v), !st.cfg.has_home || st.cfg.single ? null
          : h("button", { type: "button", class: "b-link b-change", title: "Give this file another genotype, in Project settings", onclick: () => api("/api/home", { regroup: st.code }).catch(() => {}) }, "Change")]
        : x.v)]),
      // 1.27.0: every field of the original file, on a page of its own (metadata.py). The last row of the image's
      // details, as OMERO.web keeps Original Metadata at the end of the image's Acquisition panel
      h("dt", {}, "Metadata"), h("dd", {}, h("a", { class: "b-link", href: `/metadata/${encodeURIComponent(st.code)}`,
        target: "_blank", rel: "noopener",
        title: "Every metadata field of the original file, with where the microscope software shows each setting. Opens in a new tab." },
        "All fields in the file", NEW_TAB())))];
  if (r.meta.enhanced_this_image) lines.push(h("p", { class: "small" }, st.cfg.single
    ? "Enhanced and Extra bright are set from this image alone, so compare brightness between images with Standard."
    : "Enhanced and Extra bright are set from this image alone. Build blind set sets one range of each per microscope, so "
      + "compare brightness between images with Standard."));
  if (r.score) {
    const skip = new Set(["saved", "flag_answers", "display_preset_when_saved"]);
    const rows = Object.entries(r.score).filter(([k, v]) => !skip.has(k) && v !== "" && v != null && typeof v !== "object");
    lines.push(h("h2", { class: "b-head" }, `Saved score (${r.score.saved})`),
      h("dl", {}, ...rows.flatMap(([k, v]) => [h("dt", {}, answerLabel(k)), h("dd", {}, String(v))])));
  } else if (it?.coded) lines.push(h("p", { class: "small" }, "No score was saved for this code."));
  $("#browseInfo").replaceChildren(...lines);
}

const MEASURE_COLS = [["region", "Region"], ["area_um2", "Area (µm²)"], ["mean_best_minus_bg", "Mean − bg, sharpest plane"],
  ["stack_sum_minus_bg", "Sum − bg, all planes"], ["peak_minus_bg", "Peak − bg"], ["best_z", "Sharpest plane"],
  ["saturated_px_mip", "Saturated pixels"]];

function measureCell(k, r) {
  const v = r[k];
  if (k === "best_z") return `${v + 1} / ${st.meta.n_z}`;
  return typeof v === "number" ? String(Math.round(v * 10) / 10) : String(v ?? "");
}

function renderMeasure(rows) {
  const out = $("#measureOut");
  if (!rows) return out.replaceChildren();
  if (!rows.length) return out.replaceChildren();          // said beside the button (measure): here it was out of sight
  // One column for each region and one row for each measurement (1.26.9): six columns of numbers were
  // wider than the panel on a laptop screen. With many regions the table scrolls sideways and the
  // measurements' names stay in place.
  const head = h("tr", {}, h("th", { scope: "col" }, MEASURE_COLS[0][1]), ...rows.map(r => h("th", { scope: "col" }, measureCell("region", r))));
  const body = MEASURE_COLS.slice(1).map(([k, t]) => h("tr", {}, h("th", { scope: "row" }, t), ...rows.map(r => h("td", {}, measureCell(k, r)))));
  out.replaceChildren(h("div", { class: "m-wrap" }, h("table", { class: "m-table" }, h("thead", {}, head), h("tbody", {}, ...body))));
  out.scrollIntoView({ block: "nearest" });      // the numbers are the answer to the click
}

async function measure() {
  const code = st.code;
  roiMessage("Measuring...");
  try {
    const r = await api(`/api/worm/${code}/measure`, { rois: st.rois });
    if (st.code !== code) return;
    renderMeasure(r.rows);
    roiMessage(r.rows.length ? "Not saved" : "Draw round a cell first.");
  } catch (err) {
    roiMessage(`Could not measure: ${err.message}`, true);
  }
}

async function loadList() {
  const turn = (st.listAsked = (st.listAsked || 0) + 1);
  const { worms } = await api("/api/worms");
  if (turn < st.listShown) return;                 // two saves ended together: a newer list is there already
  st.listShown = turn;
  st.worms = worms;
  renderList();
}

function renderList() {
  const nav = $("#list");
  // Browse: the list is drawn again after each change; the keyboard stays in it, on the image just
  // opened (it was on a button that is replaced, so it went back to the top of the page). Scoring: an
  // image picked in the list takes the keyboard to its first question instead (focusFirstQuestion).
  const inList = nav.contains(document.activeElement) && document.activeElement !== st.listFind;
  const keep = () => {
    const cur = inList && nav.querySelector("button.cur");
    if (!cur) return;
    cur.focus({ preventScroll: true });
    cur.scrollIntoView({ block: "nearest" });      // N from the list: the new image's row is in view
  };
  if (browsing()) {
    const q = (st.listFind.value || "").trim().toLowerCase();
    const shown = st.worms.filter(w => !q || [w.code, w.file, w.genotype, w.location, (w.calls || []).join(" "), w.autofluor ? "gut autofluorescence" : ""].some(x => (x || "").toLowerCase().includes(q)));
    // The search box stays where it is: taking it out of the page while it is typed in lost the
    // keyboard after the first letter.
    if (nav.firstChild !== st.listFind) nav.prepend(st.listFind);
    while (st.listFind.nextSibling) st.listFind.nextSibling.remove();
    nav.append(...shown.map(browseRow), ...(shown.length ? [] : [h("p", { class: "small" }, "No image matches.")]));
    keep();
    const coded = st.worms.filter(w => w.coded).length;
    $("#progText").textContent = `Browsing ${st.worms.length} image${st.worms.length === 1 ? "" : "s"}` + (coded ? ` (${coded} coded)` : "")
      + (st.cfg.stage === "before" ? ". Each image you open is recorded in log.md." : "");
    return;
  }
  // A box for each image: empty, half full once it was begun, full once it is scored. A saved score is what counts. One that was
  // changed after its last Save, or has something new to confirm, gets a ring: the results use what is saved.
  const at = w => w.scored ? (w.draft || w.unanswered_flags || w.left ? "done again" : "done") : w.draft ? "begun" : "";
  const n = st.worms.filter(w => w.scored).length, marked = st.worms.filter(w => w.scored && w.has_roi).length;
  const changed = st.worms.filter(w => w.scored && w.draft).length, need = Math.min(st.cfg.min_scored, st.worms.length);
  const box = w => {
    const said = (w.scored ? (w.has_roi ? "scored, cells marked" : "scored") + (w.draft ? ", but changes not saved" : "")
      : w.draft ? "started, not saved" : "not scored") + (w.left ? ", with an answer the criteria no longer have" : "") + (w.unanswered_flags ? `, ${w.unanswered_flags} questions to confirm` : "");
    // the code's whole name is in the box; the eye gets its number
    const [, head, num] = /^(\D*0*)(.*)$/.exec(w.code);
    return h("button", { type: "button", class: `im ${at(w)}${w.code === st.code ? " cur" : ""}`, "aria-current": w.code === st.code ? "true" : null,
      "aria-label": `${w.code}, ${said}`, title: `${w.code}, ${said}`, onclick: () => { showList(false, true); openWorm(w.code); } },
      h("small", {}, head), num);
  };
  const key = [["done", "scored", true], ["", "to score", true], ["begun", "started", st.worms.some(w => at(w) === "begun")],
    ["cur", "open", true], ["done again", "look again", st.worms.some(w => at(w) === "done again")]];
  const old = nav.querySelector(".l-nums"), top = old?.scrollTop;
  const nums = h("div", { class: "l-nums" }, st.worms.map(box));
  nav.replaceChildren(h("div", { class: "l-key", "aria-hidden": "true" }, key.filter(k => k[2]).map(([c, words]) => h("span", {}, h("i", { class: `im ${c}` }), words))),
    nums, n < need || marked ? h("p", { class: "l-note" }, [n < need ? `At least ${need} scored images are needed to unblind.` : "",
      marked ? `Cells are outlined on ${marked}.` : ""].filter(Boolean).join(" ")) : "");
  if (old) nums.scrollTop = top;
  $("#allBtn").disabled = !st.worms.length;
  $("#progText").replaceChildren(`${n} of ${st.worms.length}`, changed ? ` \u00b7 ${changed} not saved` : h("span", { class: "wide-only" }, " scored"));
  syncGoing();
}

// Asks before unsaved outlines are left behind, in the app's own dialog. Stay has the focus, so one
// Enter press never throws outlines away; Escape stays too. Resolves true to leave. The same dialog
// asks before outlines saved from another window are replaced (words: REPLACE_OUTLINES).
const LEAVE_OUTLINES = { title: "Leave without saving the outlines?", go: "Leave without saving", stay: "Stay",
  text: "The outlines you drew on this image are not saved. Your score is not affected." };
// Every question is answered and Save was not pressed: the next image opened without a word, and in the results the animal was missing.
const SAVE_FIRST = { title: "Save this score first?", save: "Save and continue", go: "Continue without saving",
  here: true, text: "Every question is answered, but not saved. Only saved images count in the results." };
const SAVE_AGAIN = { ...SAVE_FIRST, title: "Save your changes first?",
  text: "This image was saved before. Until you save again, the results use the earlier answers." };
const REPLACE_OUTLINES = { title: "Replace the other window's outlines?", go: "Replace them", stay: "Cancel",
  text: "Another window saved outlines for this image after you opened it. Saving yours replaces them, and they cannot be got back." };
function confirmLeave(words = LEAVE_OUTLINES) {
  const m = $("#leaveDlg"), stay = $("#leaveStay"), go = $("#leaveGo"), here = $("#leaveHere"), opener = document.activeElement;
  const order = [stay, go, ...(words.here ? [here] : [])];
  here.classList.toggle("hidden", !words.here);
  $("#leaveTitle").textContent = words.title;
  $("#leaveText").textContent = words.text;
  stay.textContent = words.save || words.stay;
  go.textContent = words.go;
  stay.className = words.save ? "primary" : "btn";
  go.className = words.save ? "btn" : "btn danger";
  return new Promise(resolve => {
    const done = leave => {
      m.classList.add("hidden");
      st.dialogOpen = false;
      m.onkeydown = stay.onclick = go.onclick = here.onclick = null;
      if (!leave) opener?.focus?.();
      resolve(leave);
    };
    m.onkeydown = e => {
      if (e.key === "Escape") { e.preventDefault(); done(false); }
      else if (e.key === "Tab") { e.preventDefault(); order[(order.indexOf(document.activeElement) + (e.shiftKey ? order.length - 1 : 1)) % order.length].focus(); }
    };
    stay.onclick = () => done(words.save ? "save" : false);
    go.onclick = () => done(true);
    here.onclick = () => done(false);
    st.dialogOpen = true;
    m.classList.remove("hidden");
    stay.focus();
  });
}

// The image's saved score has a call or an answer that was renamed or removed since: that question stands empty here.
const leftBehind = () => !!st.worms.find(w => w.code === st.code)?.left;
const savedSaid = () => `Saved ${st.score.saved}` + (leftBehind() ? ", with an answer the criteria no longer have. Answer what is empty and save again." : "");

async function openWorm(code) {
  // Outlines are only kept once saved, so leaving them asks first. Unsaved answers stay as a
  // draft (never a score) and come back when this image is opened again.
  // A cell clicked a moment ago is waited for: its outline was lost without a word. When there was no cell the message is read.
  if (st.finding && !browsing() && await st.finding.done === false && st.tab === "mark") return;
  if (st.roisSaving) await st.roisSaving;      // outlines on their way to the file: no question about leaving them
  if (st.roisDirty && !(await confirmLeave())) return;
  // An answer changed while this image is saved is not in that save: it is asked about once the save is through.
  const own = st.saves.get(st.code), turn = (st.openTurn = (st.openTurn || 0) + 1);
  if (own && (code === st.code || own.rev !== st.formRev)) {
    saveMessage(`${st.code} is still being saved. ${code === st.code ? "It" : "The other image"} opens after that.`);
    await own.done;
    if (turn !== st.openTurn) return;            // another image was picked meanwhile
  }
  if (st.formDirty && !savingThis() && !st.loading && !st.renewing && !browsing() && st.code && st.code !== code && everythingAnswered()) {
    const said = await confirmLeave(st.worms.find(w => w.code === st.code)?.scored ? SAVE_AGAIN : SAVE_FIRST);
    if (!said) return;
    if (said === "save") { setTab("score"); st.goOnTo = code; return $("#scoreForm").requestSubmit(); }
  }
  // review of 1.26.31: no draft while this image's score saves; the draft would land after the score
  if (st.formDirty && !savingThis() && !(await keepAnswers())) return;
  st.formDirty = st.roisDirty = false;
  if (st.code !== code) st.lastAsked = null;       // a number key begins at the new image's first question
  // Clicking codes quickly starts several loads; only the latest may fill the page.
  const seq = (st.openSeq = (st.openSeq || 0) + 1);
  // Saving waits until this image is on screen, so a held Ctrl+Enter can never save a score
  // for an image the scorer has not seen.
  st.loading = true;
  let r, pixels;
  try {
    if (st.saves.has(code)) {                      // it was read before its answers were in the file, and opened empty
      saveMessage(`${code} is still being saved. It opens after that.`);
      await st.saves.get(code).done;
      if (seq !== st.openSeq) return;
    }
    r = await api(`/api/worm/${code}`);
  } catch (err) {
    if (seq === st.openSeq) loadFailed(code, err);
    return;
  }
  if (seq !== st.openSeq) return;
  const late = st.late.get(code);
  if (late) r.draft = late;
  // Extra bright is for finding a dim cell in one image: the next one is judged on Enhanced again, unless it is chosen there too,
  // or was: answers given on Extra bright open on it, else a note added to them saved them as given on Enhanced. After such an
  // image the range used before it comes back.
  if (!browsing() && st.code !== code) {
    if (st.range === "faint") st.range = st.rangeBefore || "enhanced";
    st.rangeBefore = null;
    if ((r.draft?.range || r.score?.display_preset_when_saved) === "faint" && hasFaint(r.meta)) Object.assign(st, { rangeBefore: st.range, range: "faint" });
  }
  Object.assign(st, {
    code, meta: r.meta, imgV: r.img_v, score: r.score, rois: r.rois || [], roisDirty: false, formDirty: false,
    roisV: r.rois_v || null, roisElsewhere: null, scoreV: r.score_v || null, scoreElsewhere: null,
    view: "mip", z: Math.floor(r.meta.n_z / 2), planes: new Array(r.meta.n_z), planeFailed: new Set(),
    drawing: null, finding: null, mip: null, bfVals: null, angle: 0, tilt: 0, rot: new Map(), mipDepth: null, planesDone: false,
    rendering: null, vol: null,
    idMip: null, idPlanes: new Array(r.meta.n_z),
    xMip: [], xPlanes: (r.meta.identity_extra || []).map(on => on ? new Array(r.meta.n_z) : null),
  });
  $("#aSlider").value = 0;
  $("#tSlider").value = 0;
  showDepth(0);
  // The form shows this image's answers at once, never the last image's under this code.
  $("#loadErr").classList.add("hidden");
  $("#bfToggle").disabled = !st.meta.has_brightfield;
  $("#bfToggle").parentElement.title = st.meta.has_brightfield ? BF_TIP : "No brightfield channel was recorded for this image";
  const item = browsing() ? st.worms.find(w => w.code === code) : null;
  $("#codeTitle").textContent = item && !item.coded ? item.file || code : code;
  cv.setAttribute("aria-label", `Image ${code}`);
  $("#zSlider").max = st.meta.n_z - 1;
  syncButtons();
  if (browsing()) {
    renderInfo(r);
    renderMeasure(null);
  } else {
    fillForm();
    renderFlags();
    markMissing([]);       // outlines from pressing Save on the last image do not carry over
    if (r.draft) applyDraft(r.draft);
    if (late) {
      st.late.delete(code);
      draftNow();
    }
  }
  renderSuggestions();
  renderRoiList();
  roiMessage("");
  setTab(browsing() ? "mark" : st.score ? st.tab : "score");
  renderList();
  try {
    const ahead = st.next && st.next.code === code ? await st.next.ready : null;
    st.next = null;
    pixels = ahead && ahead.v === r.img_v ? ahead.pixels : await loadImages(code, st.meta, r.img_v);
  } catch (err) {
    if (seq === st.openSeq) loadFailed(code, err);
    return;
  }
  if (seq !== st.openSeq) return;
  [st.mip, st.bfVals, st.idMip, ...st.xMip] = pixels;
  st.loading = false;
  draw();
  focusFirstQuestion();
  loadNext(code);
  preloadPlanes(code);
}

// After the next image opens, keyboard scoring starts again at its first question, if the keyboard was in
// the form (or nowhere, as after a pick in the image list, whose buttons are drawn again); elsewhere it keeps
// its place. The question's group gets the focus, not
// its first answer: a focused answer keeps the arrow keys, so moving through planes would change it.
// One Tab then reaches the answers.
function focusFirstQuestion() {
  const form = $("#scoreForm");
  let at = document.activeElement;
  if (at && !at.offsetParent && at !== document.body) at = document.body;      // on a control now hidden: nowhere
  if (at && at.closest(".tip-btn")) at = document.body;                        // on a "?": read, and done with
  if (!form || form.classList.contains("hidden") || (at && at !== document.body && !form.contains(at))) return;
  if (at && at.tagName === "TEXTAREA") return;      // typing a note while the image loaded: stay there
  const group = form.querySelector(".qset");
  if (!group) return;
  if (!group.hasAttribute("tabindex")) group.setAttribute("tabindex", "-1");
  group.focus({ preventScroll: true });
}

// An image that cannot be loaded says so and offers to try again; saving stays locked.
function loadFailed(code, err) {
  st.failedCode = code;
  $("#loadErrText").textContent = `Could not load ${code}: ${(err?.message || "the image file could not be read").replace(/\.$/, "")}.`;
  $("#loadErr").classList.remove("hidden");
  draw();
}
$("#loadErrRetry").onclick = () => st.failedCode && openWorm(st.failedCode);

// Image addresses carry the project and build (img_v): the browser keeps images for an hour, and
// every project scores on the same port, so a plain /img/W0001/... could show another image.
const imgUrl = (code, file, v) => `/img/${code}/${file}?v=${encodeURIComponent(v)}`;

function loadImages(code, meta, v) {
  const { width: w, height: hgt } = meta;
  return Promise.all([
    loadValues(imgUrl(code, "mip.png", v), w, hgt),
    meta.has_brightfield ? loadValues(imgUrl(code, "brightfield.png", v), w, hgt, false) : null,
    meta.has_identity ? loadValues(imgUrl(code, "identity_mip.png", v), w, hgt, false) : null,
    ...(meta.identity_extra || []).map((on, k) => on ? loadValues(imgUrl(code, `identity${k + 2}_mip.png`, v), w, hgt, false) : null),
  ]);
}

// Decode the next image in the list while this one is being scored, so moving on is instant.
// Only pixels are kept ahead; its answers and regions are always fetched fresh when it opens.
function loadNext(code) {
  if (browsing()) return;     // Browse reads (and records) an image only when it is opened
  const i = st.worms.findIndex(w => w.code === code);
  const next = st.worms[i + 1];
  if (!next) return;
  const ready = api(`/api/worm/${next.code}`)
    .then(r => loadImages(next.code, r.meta, r.img_v).then(pixels => ({ v: r.img_v, pixels })))
    .catch(() => null);
  st.next = { code: next.code, ready };
}

async function loadPlane(code, z) {
  const { width: w, height: hgt } = st.meta;
  try {
    const name = `z${String(z).padStart(2, "0")}.png`;
    const [vals, ivals, ...xvals] = await Promise.all([
      loadValues(imgUrl(code, `planes/${name}`, st.imgV), w, hgt),
      st.meta.has_identity ? loadValues(imgUrl(code, `identity/${name}`, st.imgV), w, hgt, false) : null,
      ...st.xPlanes.map((ps, k) => ps ? loadValues(imgUrl(code, `identity${k + 2}/${name}`, st.imgV), w, hgt, false) : null),
    ]);
    if (st.code !== code) return;
    st.planes[z] = vals;
    st.idPlanes[z] = ivals;
    xvals.forEach((x, k) => { if (st.xPlanes[k]) st.xPlanes[k][z] = x; });
    st.planeFailed.delete(z);
  } catch {
    if (st.code === code) st.planeFailed.add(z);
  }
  if (st.code === code && ((st.view === "plane" && st.z === z) || st.view === "3d")) draw();
}

async function preloadPlanes(code) {
  for (let z = 0; z < st.meta.n_z; z++) {
    if (st.code !== code) return;
    if (!st.planes[z]) await loadPlane(code, z);
  }
  if (st.code !== code) return;
  st.planesDone = true;
  if (st.view === "3d") { pump3d(); draw(); }
}

// ---------------------------------------------------------------- 3D view
// The stack turned about the vertical axis, drawn here from the planes the page already has:
// each output pixel is the brightest value along a straight line through the turned stack, so
// at 0 degrees it is the normal maximum projection. The z axis is stretched by z step / pixel
// size so depth looks true. Display only: nothing is measured or saved from it, and it uses the
// same fixed display range as every other view.

const TURN_STEP = 5, TURN_MAX = 60;

function why3dOff() {
  const m = st.meta;
  if (!m) return "No image";
  if (m.n_z < 2) return "This image has one plane only";
  if (!(m.z_step_um > 0) || !(m.pixel_um > 0)) return "3D needs a blind set built with wormscore 0.14.0 or later";
  return "";
}

// A turned view is kept under its turn and tilt (1.18.0: the stack also tilts about the horizontal axis).
const viewKey = (a, t) => `${a},${t}`;
const viewAt = k => k.split(",").map(Number);

// The turned projection for this turn and tilt, or null while it is still being drawn.
function turned(a, t = 0) {
  return a === 0 && t === 0 ? st.mip : st.rot.get(viewKey(a, t))?.img || null;
}
// The identity channel turned the same way (1.19.0), or null.
function turnedId(a, t = 0) {
  return a === 0 && t === 0 ? st.idMip : st.rot.get(viewKey(a, t))?.id || null;
}
// The extra identity channels turned the same way (1.23.0): one entry each, null where there is none.
function turnedX(a, t = 0) {
  return a === 0 && t === 0 ? st.xMip : st.rot.get(viewKey(a, t))?.x || null;
}

// The views worth keeping for this image: the nearest ones to the current turn and tilt, as many as
// fit in about 80 MB (more for a 512 x 512 image, fewer for very large ones).
function wantedViews() {
  const keep = Math.max(4, Math.floor(40e6 / (st.meta.width * st.meta.height)));
  const all = [];
  for (let a = -TURN_MAX; a <= TURN_MAX; a += TURN_STEP)
    for (let t = -TURN_MAX; t <= TURN_MAX; t += TURN_STEP) if (a || t) all.push([a, t]);
  const d = ([a, t]) => Math.abs(a - st.angle) + Math.abs(t - st.tilt);
  // the current tilt's row first: turning left and right is still the usual move
  all.sort((p, q) => d(p) - d(q) || (p[1] !== st.tilt) - (q[1] !== st.tilt) || p[0] - q[0] || p[1] - q[1]);
  return all.slice(0, keep).map(([a, t]) => viewKey(a, t));
}

// Draws the current view first, then the nearby ones while the page is idle.
async function pump3d() {
  if (st.rendering || st.view !== "3d" || !st.planesDone || st.planeFailed.size || why3dOff()) return;
  const want = wantedViews();
  for (const k of [...st.rot.keys()]) if (!want.includes(k)) st.rot.delete(k);
  const cur = viewKey(st.angle, st.tilt);
  const k = (st.angle || st.tilt) && !st.rot.has(cur) ? cur : want.find(x => !st.rot.has(x));
  if (k === undefined) return;
  // The open-image counter, not the code: opening A, then B, then A again starts afresh.
  const seq = st.openSeq;
  st.rendering = k;
  let out = null, failed = false;
  try {
    out = await render3d(seq, ...viewAt(k));
  } catch (err) {
    failed = true;          // the nearest drawn view stays on screen; the page never locks up
    console.warn("3D", err);
  } finally {
    if (st.openSeq === seq) st.rendering = null;
  }
  if (st.openSeq !== seq) return;
  if (out) st.rot.set(k, out);
  if (k === cur) draw();
  if (!failed) setTimeout(pump3d, 0);
}

// The planes 3D turns. Very large images (over 1.5 million pixels, such as 2000 x 2000) are turned
// at half size, each pixel the brightest of 2 x 2, so a cell never fades and a turn stays quick.
async function volume3d(seq) {
  if (st.vol) return st.vol;
  const m = st.meta;
  // the identity channel turns too (1.19.0), when this image has one and all its planes loaded
  const ids = m.has_identity && st.idPlanes.every(Boolean) ? st.idPlanes : null;
  // extra identity channels (1.23.0) turn with it, each only when all its planes loaded
  const xs = ids ? st.xPlanes.map(ps => ps && ps.every(Boolean) ? ps : null) : [];
  if (m.width * m.height <= 1.5e6) return (st.vol = { r: 1, W: m.width, H: m.height, P: st.planes, IP: ids, XP: xs });
  const W = Math.ceil(m.width / 2), H = Math.ceil(m.height / 2);
  const half = async stack => {
    const out = [];
    for (const p of stack) {
      const q = new Uint16Array(W * H);
      for (let y = 0; y < m.height; y++) {
        const row = y * m.width, qrow = (y >> 1) * W;
        for (let x = 0; x < m.width; x++) {
          const v = p[row + x], j = qrow + (x >> 1);
          if (v > q[j]) q[j] = v;
        }
      }
      out.push(q);
      await new Promise(r => setTimeout(r, 0));
      if (st.openSeq !== seq) return null;
    }
    return out;
  };
  const P = await half(st.planes), IP = ids ? await half(ids) : null;
  if (!P || (ids && !IP)) return null;
  const XP = [];
  for (const x of xs) {
    const q = x ? await half(x) : null;
    if (x && !q) return null;
    XP.push(q);
  }
  return (st.vol = { r: 2, W, H, P, IP, XP });
}

// {img, depth}: each output pixel is the brightest value along a straight line through the stack
// turned by a degrees about the vertical axis, then tilted by t degrees about the horizontal one;
// depth is the plane (1 = first) that brightest value came from, 0 where nothing landed.
async function render3d(seq, a, t = 0) {
  const vol = await volume3d(seq);
  if (!vol) return null;
  const m = st.meta, { W, H, P, IP, r } = vol, XP = vol.XP || [], nz = m.n_z;
  const zs = m.z_step_um / (m.pixel_um * r);
  const ra = (a * Math.PI) / 180, c = Math.cos(ra), s = Math.sin(ra);
  const rt = (t * Math.PI) / 180, ct = Math.cos(rt), sn = Math.sin(rt);
  // Between two planes, extra planes are blended in so a thin process does not break into
  // dots when the stack is turned (at most 6, so very large images stay quick).
  const sub = Math.max(1, Math.min(6, Math.ceil(zs * Math.max(Math.abs(s), Math.abs(sn)))));
  const cx = (W - 1) / 2, cy = (H - 1) / 2, cz = ((nz - 1) * zs) / 2;
  const out = new Uint16Array(W * H), depth = new Uint16Array(W * H), idOut = IP ? new Uint16Array(W * H) : null;
  const xOut = XP.map(x => x ? new Uint16Array(W * H) : null), xk = XP.map((x, k) => k).filter(k => XP[k]);
  const dv = -s * sn;          // how far the output row moves for each pixel along x
  let t0 = performance.now();
  for (let y = 0; y < H; y++) {
    const row = y * W, yy = y - cy;
    for (let z = 0; z < nz; z++) {
      const p0 = P[z], p1 = P[Math.min(z + 1, nz - 1)], q0 = IP?.[z], q1 = IP?.[Math.min(z + 1, nz - 1)];
      const steps = z === nz - 1 ? 1 : sub;
      for (let k = 0; k < steps; k++) {
        const f = k / steps, g = 1 - f, zz = (z + f) * zs - cz, plane = f < 0.5 ? z + 1 : z + 2;
        // output column u = x cos a + bu; output row v = x dv + bv (v = y when there is no tilt)
        const bu = cx - cx * c + zz * s + 0.5;
        const bv = yy * ct + (cx * s + zz * c) * sn + cy + 0.5;
        for (let x = 0; x < W; x++) {
          const u = x * c + bu, w = x * dv + bv;
          if (u < 0 || u >= W || w < 0 || w >= H) continue;
          const i = row + x;
          const v = f ? p0[i] * g + p1[i] * f : p0[i];
          const o = (w | 0) * W + (u | 0);
          if (v > out[o]) { out[o] = v; depth[o] = plane; }
          if (idOut) {      // each channel keeps its own brightest point along the line
            const iv = f ? q0[i] * g + q1[i] * f : q0[i];
            if (iv > idOut[o]) idOut[o] = iv;
            for (const k of xk) {
              const a0 = XP[k][z], a1 = XP[k][Math.min(z + 1, nz - 1)];
              const xv = f ? a0[i] * g + a1[i] * f : a0[i];
              if (xv > xOut[k][o]) xOut[k][o] = xv;
            }
          }
        }
      }
    }
    // Hand the page back now and then, so clicks and keys never wait for a large image.
    if (performance.now() - t0 > 25) {
      await new Promise(r => setTimeout(r, 0));
      if (st.openSeq !== seq || !wantedViews().includes(viewKey(a, t))) return null;
      t0 = performance.now();
    }
  }
  if (r === 1) return { img: out, depth, id: idOut, x: xOut };
  const n = m.width * m.height;      // back to the image's own size
  const full = new Uint16Array(n), fdepth = new Uint16Array(n), fid = idOut ? new Uint16Array(n) : null;
  const fx = xOut.map(x => x ? new Uint16Array(n) : null);
  for (let y = 0; y < m.height; y++) {
    const row = y * m.width, srow = (y >> 1) * W;
    for (let x = 0; x < m.width; x++) {
      const j = srow + (x >> 1);
      full[row + x] = out[j]; fdepth[row + x] = depth[j];
      if (fid) fid[row + x] = idOut[j];
      for (const k of xk) fx[k][row + x] = xOut[k][j];
    }
  }
  return { img: full, depth: fdepth, id: fid, x: fx };
}

// The plane (1 = first) of the brightest point at each pixel of the projection, worked out once
// all planes are loaded. Ties go to the first plane, as in the projection itself.
function mipDepth() {
  if (st.mipDepth) return st.mipDepth;
  if (!st.planesDone || st.planeFailed.size) return null;
  const m = st.meta, n = m.width * m.height, best = new Uint16Array(n), d = new Uint16Array(n);
  st.planes.forEach((p, z) => { for (let i = 0; i < n; i++) if (!d[i] || p[i] > best[i]) { best[i] = p[i]; d[i] = z + 1; } });
  return (st.mipDepth = d);
}

// The brightness ranges this image can be shown at. A blind set built before Extra bright has the first two.
const RANGES = ["full", "enhanced", "faint"];
const rangeOf = (m, name) => m[`${name}_range`] || m.enhanced_range;
const hasFaint = m => !!m?.faint_range;
const rangeHelp = m => $("#rangeHelp").replaceChildren(wsHelp(h, m?.enhanced_this_image ? "display_one" : "display",
  hasFaint(m) ? "Standard, Enhanced and Extra bright" : "Standard and Enhanced", hasFaint(m) ? "display_faint" : null) || "");

// The plane of the brightest point under the cursor in Projection or 3D, or 0 if not known yet.
function depthAt(x, y) {
  const m = st.meta;
  if (!m || !(st.view === "mip" || st.view === "3d") || m.n_z < 2) return 0;
  x = Math.floor(x); y = Math.floor(y);
  if (x < 0 || y < 0 || x >= m.width || y >= m.height) return 0;
  const flat = st.view === "mip" || (st.angle === 0 && st.tilt === 0);
  const map = flat ? mipDepth() : st.rot.get(viewKey(st.angle, st.tilt))?.depth;
  const vals = flat ? st.mip : turned(st.angle, st.tilt);
  // only where the image is lit: in the black background the brightest plane is just noise
  const [lo, hi] = rangeOf(m, st.range);
  const i = y * m.width + x;
  return map && vals && vals[i] > lo + 0.1 * (hi - lo) ? map[i] : 0;
}

function setAngle(a, t = st.tilt) {
  if (!st.meta || why3dOff()) return;
  const snap = v => Math.max(-TURN_MAX, Math.min(TURN_MAX, Math.round(v / TURN_STEP) * TURN_STEP));
  a = snap(a); t = snap(t);
  const changed = a !== st.angle || t !== st.tilt || st.view !== "3d";
  st.angle = a;
  st.tilt = t;
  st.view = "3d";
  if (!changed) return;
  syncButtons();
  draw();
  pump3d();
}

// A plane that failed to load is tried again when 3D is opened.
async function retryFailedPlanes() {
  const code = st.code;
  for (const z of [...st.planeFailed]) {
    if (st.code !== code) return;
    await loadPlane(code, z);
  }
  if (st.code === code && st.view === "3d") { pump3d(); draw(); }
}

// ---------------------------------------------------------------- drawing

function geometry() {
  const m = st.meta;
  const s = (m.pixel_um / m.display_um_per_px) * st.zoom;
  // The frame is frame_px wide and shaped like the window, the same for every image.
  const wrap = $("#canvasWrap");
  const frameH = Math.round((m.frame_px * wrap.offsetHeight) / Math.max(wrap.offsetWidth, 1)) || m.frame_px;
  const fw = Math.max(m.frame_px * st.zoom, Math.ceil(m.width * s));
  const fh = Math.max(frameH * st.zoom, Math.ceil(m.height * s));
  return { s, fw, fh, ox: (fw - m.width * s) / 2, oy: (fh - m.height * s) / 2 };
}

function draw() {
  if (!st.meta) return;
  const m = st.meta;
  const in3d = st.view === "3d";
  let vals = st.view === "mip" ? st.mip : in3d ? turned(st.angle, st.tilt) : st.planes[st.z];
  // In 3D, until this view is drawn, the nearest view already drawn stays on screen, labelled.
  let status3d = "";
  if (in3d && !vals && st.mip) {
    const dist = k => { const [a, t] = viewAt(k); return Math.abs(a - st.angle) + Math.abs(t - st.tilt); };
    const nearKey = [viewKey(0, 0), ...[...st.rot.keys()].filter(k => st.rot.get(k))].sort((p, q) => dist(p) - dist(q))[0];
    vals = turned(...viewAt(nearKey));
    st.nearKey = nearKey;
    const [na, nt] = viewAt(nearKey), deg = (a, t) => t ? `${a}°, tilt ${t}°` : `${a}°`;
    const near = deg(na, nt);
    const have = st.planes.filter(Boolean).length;
    status3d = st.planesDone && st.planeFailed.size ? "3D is not available for this image: a plane could not be loaded. Choose 3D again to retry."
      : have < m.n_z ? `Loading planes for 3D... ${have} / ${m.n_z}`
      : `Turning to ${deg(st.angle, st.tilt)}... (showing ${near})`;
  }
  // Identity channel: shown alone or with the reporter, in every view (3D since 1.19.0). It waits
  // for its own plane or view, so the two channels never show different planes or angles.
  const chan = m.has_identity && !(in3d && !st.vol?.IP && (st.angle || st.tilt)) ? st.chan : "reporter";
  const idVals = chan === "reporter" ? null : st.view === "mip" ? st.idMip
    : in3d ? (status3d ? turnedId(...viewAt(st.nearKey)) : turnedId(st.angle, st.tilt)) : st.idPlanes[st.z];
  if (chan !== "reporter" && !idVals) vals = null;
  // extra identity channels (1.23.0), each in its own colour; the image waits for all of them, so the
  // channels never show different planes or angles
  const xOn = m.identity_extra || [];
  const xVals = chan === "reporter" || !xOn.some(Boolean) ? null : st.view === "mip" ? st.xMip
    : in3d ? (status3d ? turnedX(...viewAt(st.nearKey)) : turnedX(st.angle, st.tilt)) : st.xPlanes.map(ps => ps ? ps[st.z] : null);
  if (xVals !== null && xOn.some((on, k) => on && !xVals?.[k])) vals = null;
  const g = (st.geom = geometry());
  // Setting a canvas's size, even to the size it has, clears it and makes the browser allocate it
  // again; only do that when the size changes. The black fill below covers the whole canvas, and
  // every drawing setting used here is set before it is used, so the picture is the same.
  if (cv.width !== g.fw || cv.height !== g.fh) {
    cv.width = g.fw;
    cv.height = g.fh;
  } else {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.shadowBlur = 0;
    ctx.setLineDash([]);
  }
  // At 1x the whole frame fills the window; 2x and 3x are that size doubled or tripled and scroll.
  // The frame is the same for every image, so every image is shown at the same scale.
  const wrap = $("#canvasWrap");
  const fit = Math.min((wrap.offsetWidth * st.zoom) / g.fw, (wrap.offsetHeight * st.zoom) / g.fh) * 0.995;
  cv.style.width = `${g.fw * fit}px`;
  cv.style.height = `${g.fh * fit}px`;
  ctx.fillStyle = "#000";
  ctx.fillRect(0, 0, g.fw, g.fh);
  $("#scale").hidden = true;
  if (!vals) {
    if (!$("#loadErr").classList.contains("hidden")) return;     // the error box says it instead
    ctx.fillStyle = MUTED;
    ctx.font = `${14 * st.zoom}px system-ui`;
    const failed = st.view === "plane" && st.planeFailed?.has(st.z);
    ctx.fillText(failed ? "Could not load this plane. Move to another plane and back to try again." : "Loading...", 16, 28);
    return;
  }
  // Fixed display range: the same numbers for every image from this microscope.
  const [lo, hi] = rangeOf(m, st.range);
  const showBf = st.bf && st.bfVals && !in3d;     // brightfield is one flat image; it cannot turn
  // The image itself is recomputed only when what is shown changes, not while a region is
  // being drawn (a large image has over a million pixels).
  const drawn = st.drawn;
  if (!drawn || drawn.vals !== vals || drawn.bf !== showBf || drawn.lo !== lo || drawn.hi !== hi
      || drawn.idVals !== idVals || drawn.chan !== chan || !sameList(drawn.xVals, xVals)) {
    off.width = m.width; off.height = m.height;
    const im = offCtx.createImageData(m.width, m.height);
    const d = im.data;
    // Each channel in its own color, added together (green reporter alone looks as it always has).
    const rc = st.cfg.marker_color || [0, 1, 0];
    const ic = (st.cfg.identity && st.cfg.identity.color) || [1, 0, 1];
    const showRep = chan !== "identity";
    const xs = (xVals || []).map((x, k) => x ? [x, st.cfg.identity_extra?.[k]?.color || [1, 1, 1]] : null).filter(Boolean);
    for (let i = 0; i < vals.length; i++) {
      const gv = showRep ? Math.min(255, Math.max(0, ((vals[i] - lo) / (hi - lo)) * 255)) : 0;
      const iv = idVals ? idVals[i] : 0;
      const base = showBf ? st.bfVals[i] * 0.5 : 0;
      let r0 = base + gv * rc[0] + iv * ic[0], g0 = base + gv * rc[1] + iv * ic[1], b0 = base + gv * rc[2] + iv * ic[2];
      for (const [x, c] of xs) { const xv = x[i]; r0 += xv * c[0]; g0 += xv * c[1]; b0 += xv * c[2]; }
      d[i * 4] = Math.min(255, r0);
      d[i * 4 + 1] = Math.min(255, g0);
      d[i * 4 + 2] = Math.min(255, b0);
      d[i * 4 + 3] = 255;
    }
    offCtx.putImageData(im, 0, 0);
    st.drawn = { vals, bf: showBf, lo, hi, idVals, chan, xVals };
  }
  ctx.imageSmoothingEnabled = st.zoom === 1;
  ctx.drawImage(off, g.ox, g.oy, m.width * g.s, m.height * g.s);
  Object.assign(st, { placed: [], named: [] });

  // Scale bar at the image's lower left corner, so it stays next to the worm.
  const len = (10 / m.display_um_per_px) * st.zoom;
  const bx = g.ox + 10 * st.zoom, by = g.oy + m.height * g.s - 10 * st.zoom;
  ctx.fillStyle = "#fff";
  ctx.shadowColor = "#000";
  ctx.shadowBlur = 3 * st.zoom;
  if (st.zoom === 1) {
    ctx.fillRect(bx, by, len, 3);
    ctx.font = "14px system-ui";
    ctx.fillText("10 µm", bx, by - 6);
  } else $("#scale i").style.width = `${len * fit}px`;        // larger than the window: the image's corner is out of view, so the bar stands in the window's
  $("#scale").hidden = st.zoom === 1;
  if (status3d) {
    const wrap = $("#canvasWrap");
    const sx = cv.width / (parseFloat(cv.style.width) || cv.width);    // canvas pixels per screen pixel
    ctx.font = `${14 * sx}px system-ui`;
    ctx.fillText(status3d, (wrap.scrollLeft + 16) * sx, (wrap.scrollTop + 26) * sx);
  }
  ctx.shadowBlur = 0;

  if (st.tab === "mark" && !in3d) {
    const spots = $("#sugToggle").checked ? m.candidates.filter(c => !st.rois.some(r => r.type === "candidate" && r.rank === c.rank)) : [];     // in use: it has its neuron's name
    st.placed = [...spots.map(spotBox), ...st.rois.map(roiBox)];
    st.named = [];
    spots.forEach(drawCandidate);
    for (const r of st.rois) drawRoi(r);
    if (st.drawing) drawRoi(st.drawing, true);
  }
}

const toScreen = (x, y) => [st.geom.ox + x * st.geom.s, st.geom.oy + y * st.geom.s];

// A name stands to the right of its outline, as ever, or where that place is taken, at the first free one around it: of two cells that touch
// the names lay on each other. st.placed: what is taken, the outlines themselves and the names written so far.
const around = (x, y, rx, ry) => [x - rx, y - ry, x + rx, y + ry];
const spotBox = c => around(...toScreen(c.x, c.y), Math.max(c.r * st.geom.s + 4, 8), Math.max(c.r * st.geom.s + 4, 8));
function roiBox(r) {
  if (r.type === "ellipse") return around(...toScreen(r.cx, r.cy), Math.max(r.rx * st.geom.s, 1), Math.max(r.ry * st.geom.s, 1));
  if (r.type === "candidate") { const c = st.meta.candidates.find(c => c.rank === r.rank), n = Math.max(c.r * st.geom.s, 3); return around(...toScreen(c.x, c.y), n, n); }
  const at = r.points.map(p => toScreen(...p)), xs = at.map(p => p[0]), ys = at.map(p => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}
function putName(text, x, y, own) {
  const z = st.zoom, w = ctx.measureText(text).width, up = 11 * z, gap = 5 * z, [x0, y0, x1, y1] = own, mid = (x0 + x1 - w) / 2;
  const takes = ([a, b]) => [a, b - up, a + w, b + 3 * z];
  const free = ([a, b]) => { const p = takes([a, b]);
    return p[0] >= 0 && p[1] >= 0 && p[2] <= cv.width && p[3] <= cv.height
      && !st.placed.some(q => q.join() !== own.join() && p[0] < q[2] && q[0] < p[2] && p[1] < q[3] && q[1] < p[3]); };
  const all = [[x, y], [x1 + gap, y1], [x0 - gap - w, y0 + up / 2], [x0 - gap - w, y1], [mid, y0 - gap], [mid, y1 + gap + up]];
  const clear = p => { const [a, b, c, d] = takes(p); return !st.named.some(q => a < q[2] && q[0] < c && b < q[3] && q[1] < d); };
  const at = all.find(free) || all.find(clear) || [x, y];          // in a crowd it may lie on an outline, but on no name
  st.placed.push(takes(at));
  st.named.push(takes(at));
  ctx.fillText(text, ...at);
}

function drawCandidate(c) {
  const [x, y] = toScreen(c.x, c.y);
  ctx.save();
  ctx.setLineDash([4, 4]);
  ctx.strokeStyle = SUGGEST;
  ctx.lineWidth = 1.5 * st.zoom;
  ctx.beginPath();
  ctx.arc(x, y, Math.max(c.r * st.geom.s + 4, 8), 0, Math.PI * 2);
  ctx.stroke();
  ctx.fillStyle = SUGGEST;
  ctx.font = `bold ${13 * st.zoom}px system-ui`;
  putName(`S${c.rank}`, x + c.r * st.geom.s + 6, y - 4, spotBox(c));
  ctx.restore();
}

function drawRoi(r, live = false) {
  ctx.save();
  ctx.strokeStyle = st.colors[r.label] || "#fff";
  ctx.lineWidth = 2 * st.zoom;
  if (live) ctx.setLineDash([3, 3]);
  ctx.beginPath();
  let lx, ly;
  if (r.type === "ellipse") {
    const [x, y] = toScreen(r.cx, r.cy);
    ctx.ellipse(x, y, Math.max(r.rx * st.geom.s, 1), Math.max(r.ry * st.geom.s, 1), 0, 0, Math.PI * 2);
    [lx, ly] = [x + r.rx * st.geom.s + 4, y - r.ry * st.geom.s];
  } else if (r.type === "candidate") {
    const c = st.meta.candidates.find(c => c.rank === r.rank);
    const [x, y] = toScreen(c.x, c.y);
    ctx.arc(x, y, Math.max(c.r * st.geom.s, 3), 0, Math.PI * 2);
    [lx, ly] = [x + c.r * st.geom.s + 4, y - c.r * st.geom.s];
  } else {
    r.points.forEach(([px, py], i) => {
      const [x, y] = toScreen(px, py);
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
    });
    if (!live) ctx.closePath();
    [lx, ly] = toScreen(...r.points[0]);
    if (r.clicked) ly -= 4 * st.zoom;      // its first point is the top of the cell: the name stands clear of the line
    else if (!live) { const [, y0, x1] = roiBox(r); [lx, ly] = [x1 + 5 * st.zoom, y0 + 11 * st.zoom]; }
  }
  ctx.stroke();
  ctx.fillStyle = st.colors[r.label] || "#fff";
  ctx.font = `bold ${13 * st.zoom}px system-ui`;
  if (live) ctx.fillText(r.label, lx, ly); else putName(r.label, lx, ly, roiBox(r));          // while it is drawn the name keeps its place
  ctx.restore();
}

// ---------------------------------------------------------------- region tools

function toRaw(e) {
  const rect = cv.getBoundingClientRect();
  const x = ((e.clientX - rect.left) * cv.width) / rect.width;
  const y = ((e.clientY - rect.top) * cv.height) / rect.height;
  return [(x - st.geom.ox) / st.geom.s, (y - st.geom.oy) / st.geom.s];
}

// err: true for an error, "warn" for a warning (an icon, "Warning:" for screen readers, and a row of its own)
function roiMessage(text, err = false) {
  showMessage($("#roiMsg"), text, err);
}

function showMessage(msg, text, err) {
  const warn = err === "warn";
  msg.replaceChildren(...(warn ? [] : text.split(/(\d{4}-\d\d-\d\d(?: \d\d:\d\d:\d\d)?)/).filter(Boolean).map(x => /^\d{4}-/.test(x) ? h("span", { class: "nowrap" }, x) : x)));
  // a longer message gets a row of its own above the buttons
  msg.className = `${warn ? "warn" : err ? "err" : ""}${warn || text.length > 32 ? " long" : ""}${text === "Unsaved changes" && msg.id === "saveMsg" && !st.score ? " sr" : ""}`.trim();
  msg.closest(".actions").classList.toggle("warned", warn);
  syncNext();
  if (!warn) return;
  const icon = $("#readbackWarn svg").cloneNode(true);
  icon.setAttribute("width", "14");
  icon.setAttribute("height", "14");
  msg.append(icon, h("span", { class: "sr" }, "Warning: "), h("span", {}, text));
}

function commitRoi(r) {
  const [x, y] = r.type === "ellipse" ? [r.cx, r.cy] : r.type === "polygon" ? r.points[0] : [0, 0];
  st.drawing = null;
  if (x < 0 || y < 0 || x >= st.meta.width || y >= st.meta.height) {
    roiMessage("That region is outside the image. Draw it on the animal.", true);
    draw();
    return;
  }
  st.rois = st.rois.filter(o => o.label !== r.label).concat([r]);
  if (browsing()) {
    roiMessage("Click Measure to see the numbers.");
  } else {
    st.roisDirty = true;
    roiMessage("Unsaved changes");
  }
  renderRoiList();
  draw();
}

// In 3D, dragging left or right turns the stack and dragging up or down tilts it (the full width
// or height of the view is 120 degrees).
cv.addEventListener("pointerdown", e => {
  if (st.view !== "3d" || e.button !== 0) return;
  const rect = cv.getBoundingClientRect();
  st.turnDrag = { x: e.clientX, y: e.clientY, a: st.angle, t: st.tilt, w: rect.width || 1, h: rect.height || 1 };
  cv.setPointerCapture(e.pointerId);
  cv.style.cursor = "grabbing";
  e.preventDefault();
});
cv.addEventListener("pointermove", e => {
  if (!st.turnDrag) return;
  const d = st.turnDrag;
  setAngle(d.a + ((e.clientX - d.x) / d.w) * 2 * TURN_MAX, d.t - ((e.clientY - d.y) / d.h) * 2 * TURN_MAX);
});

// Depth (1.18.0): in Projection and 3D, the plane of the brightest point under the cursor, and a
// double-click there opens that plane. A plane number only, never a brightness value.
function showDepth(z) {
  st.depthShown = z;
  const el = $("#depthTip");
  el.hidden = !z;
  // shown among the image's buttons, where the plane's slider is in Planes: nothing covers the image, and nothing moves
  if (z) el.textContent = `Brightest here: plane ${z} of ${st.meta.n_z}${clicking() ? "" : " · double-click to open it"}`;
}
cv.addEventListener("pointermove", e => {
  if (st.turnDrag || !st.meta || st.drawing) return showDepth(0);
  const [x, y] = toRaw(e);
  showDepth(depthAt(x, y));
});
cv.addEventListener("pointerleave", () => showDepth(0));
cv.addEventListener("dblclick", e => {
  if (st.drawing || !st.meta || clicking()) return;      // two clicks on a cell find it, and leave the view as it is
  const [x, y] = toRaw(e);
  const z = st.depthShown || depthAt(x, y);       // the plane that is shown, so the two agree
  if (!z) return;
  showDepth(0);
  setZ(z - 1);
});
const endTurnDrag = () => { if (st.turnDrag || st.pan) { st.turnDrag = st.pan = null; syncCursor(); } };
// At 2x and 3x the image is larger than the window: dragging moves it. On the Outline tab a drag draws.
const canPan = () => st.zoom > 1 && st.view !== "3d" && st.tab !== "mark";
cv.addEventListener("pointerdown", e => {
  if (!canPan() || e.button !== 0 || e.pointerType === "touch") return;          // a finger scrolls by itself
  const wrap = $("#canvasWrap");
  st.pan = { x: e.clientX, y: e.clientY, left: wrap.scrollLeft, top: wrap.scrollTop };
  cv.setPointerCapture(e.pointerId);
  cv.style.cursor = "grabbing";
});
cv.addEventListener("pointermove", e => {
  if (st.pan) $("#canvasWrap").scrollTo(st.pan.left - (e.clientX - st.pan.x), st.pan.top - (e.clientY - st.pan.y));
});
// In Planes the wheel goes from plane to plane, one for each notch, as in ImageJ. In the other views it scrolls.
let wheeled = 0;
$("#canvasWrap").addEventListener("wheel", e => {
  if (st.view !== "plane" || e.ctrlKey || !st.meta || !e.deltaY) return;
  e.preventDefault();
  if (Math.sign(e.deltaY) !== Math.sign(wheeled)) wheeled = 0;
  wheeled += e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY;          // lines (Firefox) or pixels
  if (Math.abs(wheeled) < 60) return;
  setZ(st.z + Math.sign(wheeled));
  wheeled = 0;
}, { passive: false });
cv.addEventListener("pointerup", endTurnDrag);
cv.addEventListener("pointercancel", endTurnDrag);

cv.addEventListener("mousedown", e => {
  if (st.tab !== "mark" || st.tool !== "ellipse" || st.view === "3d") return;
  const [x, y] = toRaw(e);
  st.drawing = { type: "ellipse", label: st.label, cx: x, cy: y, rx: 0, ry: 0, source: "drawn" };
});
// While a circle is dragged, draw at most once per screen frame, and only when its size changed.
function drawSoon() {
  if (!st.drawFrame) st.drawFrame = requestAnimationFrame(() => { st.drawFrame = 0; draw(); });
}
cv.addEventListener("mousemove", e => {
  if (!st.drawing || st.drawing.type !== "ellipse") return;
  const [x, y] = toRaw(e);
  const r = Math.hypot(x - st.drawing.cx, y - st.drawing.cy);
  if (r === st.drawing.rx) return;
  st.drawing.rx = st.drawing.ry = r;
  drawSoon();
});
cv.addEventListener("mouseup", () => {
  if (!st.drawing || st.drawing.type !== "ellipse") return;
  if (st.drawFrame) { cancelAnimationFrame(st.drawFrame); st.drawFrame = 0; }
  if (st.drawing.rx > 1.5) commitRoi(st.drawing);
  else st.drawing = null;
  draw();
});
cv.addEventListener("click", e => {
  if (st.tab !== "mark" || st.tool !== "polygon" || st.view === "3d") return;
  if (!st.drawing) st.drawing = { type: "polygon", label: st.label, points: [], source: "drawn" };
  st.drawing.points.push(toRaw(e));
  draw();
});
cv.addEventListener("dblclick", () => {
  if (!st.drawing || st.drawing.type !== "polygon") return;
  const pts = st.drawing.points;
  // a double-click also fires two clicks; drop the duplicate point
  while (pts.length > 1 && Math.hypot(pts.at(-1)[0] - pts.at(-2)[0], pts.at(-1)[1] - pts.at(-2)[1]) < 1) pts.pop();
  if (pts.length >= 3) commitRoi(st.drawing);
  else st.drawing = null;
  draw();
});

// Click a cell (1.30.0): wormscore finds the edge of the cell on the picture shown (measure.cell_at) and answers with an
// outline, never a brightness. The newest click counts: an answer that comes after another click, Esc or, in Browse, another
// image is dropped. "Draw as" is read at the click, so changing it meanwhile does not move the outline to another neuron.
const clicking = () => st.tab === "mark" && st.tool === "cell" && st.view !== "3d";
const NO_CELL = "No cell stands out there. Click the middle of a cell, or draw it with Circle or Outline.";
async function findCell(e) {
  const [x, y] = toRaw(e), m = st.meta, code = st.code, label = st.label;
  if (x < 0 || y < 0 || x >= m.width || y >= m.height) return roiMessage("That is outside the image. Click on a cell.", true);
  if (label === "background") return roiMessage("Click a cell finds cells. Draw the background with Circle or Outline.", true);
  const mine = (st.finding = {});
  roiMessage("Finding its edge...");
  mine.done = (async () => {
    let region = null, failed = "";
    try {
      region = (await api(`/api/worm/${code}/cell`, { x, y, view: st.view, z: st.z, ...(m.has_identity ? { channel: st.chan } : {}) })).region;
    } catch (err) {
      failed = `Could not find its edge: ${err.message}`;
    }
    if (st.finding !== mine || st.code !== code) return;
    st.finding = null;
    if (region) commitRoi({ ...region, label });
    else roiMessage(failed || NO_CELL, true);
    return !!region;
  })();
  return mine.done;
}
let pressed = null;
cv.addEventListener("mousedown", e => { pressed = [e.clientX, e.clientY]; });
cv.addEventListener("click", e => {
  if (!clicking() || !st.meta) return;
  if (pressed && Math.hypot(e.clientX - pressed[0], e.clientY - pressed[1]) > 6) {
    return roiMessage("Click once on the cell, without dragging. To draw it yourself, choose Circle.", true);
  }
  findCell(e);
});
function stopFinding() {
  if (!st.finding) return;
  st.finding = null;
  roiMessage(st.roisDirty ? "Unsaved changes" : "");
}

function renderSuggestions() {
  const box = $("#sugList");
  if (!st.meta.candidates.length) {
    box.replaceChildren(h("p", { class: "small" }, "No suggested spots for this image."));
    return;
  }
  const neurons = st.cfg.scoring.neurons;
  box.replaceChildren(...st.meta.candidates.map(c =>
    h("div", { class: "item" },
      h("span", { class: "sw suggest" }), h("span", { class: "nowrap" }, `Spot S${c.rank}`),
      h("span", { class: "btns" }, h("span", { class: "use", "aria-hidden": "true" }, "use as"), neurons.map(n =>
        h("button", { type: "button", title: `Use S${c.rank} as ${n}`, "aria-label": `Use S${c.rank} as ${n}`,
          onclick: () => commitRoi({ type: "candidate", rank: c.rank, label: n, source: `suggestion S${c.rank}` }) },
        n))))));
}

function renderRoiList() {
  $("#roiList").replaceChildren(...st.rois.map((r, i) =>
    h("div", { class: "item" },
      h("span", { class: "sw", style: `background:${st.colors[r.label] || "#fff"}` }), r.label,
      h("span", { class: "small" }, r.source),
      h("span", { class: "btns" }, h("button", { type: "button", "aria-label": `Remove the ${r.label} outline`, onclick: e => {
        const keyboard = document.activeElement === e.currentTarget;
        st.rois = st.rois.filter(x => x !== r);
        if (!browsing()) {
          st.roisDirty = true;
          roiMessage("Unsaved changes");
        }
        renderRoiList();
        draw();
        // The button is gone: the keyboard goes to the next outline's Remove (or the one before), and
        // after the last one to "Draw as", where outlines start and one more Enter changes nothing. Not
        // to Save or a suggested spot, where it would save or add an outline (found by review).
        if (keyboard) {
          const rm = $$("#roiList button");
          (rm[i] || rm[i - 1] || [...$$("#labelSeg button.on"), ...$$("#labelSeg button")].find(b => b.offsetParent))
            ?.focus({ preventScroll: true });
        }
      } }, "Remove")))));
}

// 1.26.9: says "Saving..." at once (measuring a large stack takes a few seconds, and nothing showed
// meanwhile). The button is off until the save has answered, so one click saves once; a score can be
// saved meanwhile. The message is only for the image the outlines belong to.
$("#saveRois").onclick = () => saveOutlines();
// page, edition: from a window that is out of date (outOfDate)
async function saveOutlines(page = {}, edition) {
  if (st.finding) {      // a cell clicked a moment ago is saved, or measured, too
    const here = st.code;
    await st.finding.done;
    if (st.code !== here) return;
  }
  if (browsing()) return measure();
  if (st.roisSaving) return;
  const code = st.code, sent = JSON.stringify(st.rois), n = st.rois.length, btn = $("#saveRois");
  // A button turned off while it has the keyboard loses it; it gets it back when it is on again, unless
  // the scorer clicked or pressed a key meanwhile (N for the next image, a click on the image: found by review).
  let keyboard = document.activeElement === btn;
  const moved = () => { keyboard = false; };
  if (keyboard) for (const ev of ["pointerdown", "keydown"]) document.addEventListener(ev, moved, { capture: true, once: true });
  roiMessage("Saving...");
  btn.disabled = true;
  st.roisSaving = (async () => {
    try {
      const send = replace => api(`/api/worm/${code}/rois`,
        { rois: JSON.parse(sent), ...(st.roisV ? { loaded: st.roisV } : {}), ...(replace ? { replace: true } : {}), ...page }, edition);
      let r = await send(false);
      if (r.conflict) {
        // another window saved other outlines for this image since this one loaded: nothing is replaced unless the scorer says so
        const had = keyboard;
        const replace = st.code === code && await confirmLeave(REPLACE_OUTLINES);
        keyboard = had;          // keys pressed in the dialog are not a move elsewhere
        if (had) for (const ev of ["pointerdown", "keydown"]) document.addEventListener(ev, moved, { capture: true, once: true });
        if (!replace) {
          if (st.code === code) roiMessage("Not saved. Another window saved outlines for this image: open it again.", "warn");
          return;
        }
        roiMessage("Saving...");
        r = await send(true);
      }
      // Two scoring windows saved this image's outlines and the other click came later: its outlines
      // are the saved ones, whichever finished first. These stay unsaved, and the message says so.
      if (r.superseded) throw new Error("another window saved this image's outlines just after you clicked; those are kept.");
      if (st.code === code) {
        if (r.version) Object.assign(st, { roisV: r.version, roisElsewhere: null });
        // outlines changed while it was saving are still unsaved
        const same = JSON.stringify(st.rois) === sent, saved = `Saved ${n} outline${n === 1 ? "" : "s"}`;
        if (same) st.roisDirty = false;
        // the later save wins; this one replaced outlines another window saved after this window loaded its own
        if (r.replaced) roiMessage(`${saved}, replacing those from another window. Use one scoring window at a time.`, "warn");
        else roiMessage(same ? saved : "Unsaved changes");
      }
      await loadList();
    } catch (err) {
      if (st.code === code) roiMessage(`Not saved: ${err.message}`, true);
    } finally {
      st.roisSaving = null;
      btn.disabled = false;
      for (const ev of ["pointerdown", "keydown"]) document.removeEventListener(ev, moved, { capture: true });
      if (keyboard && st.code === code && btn.offsetParent && [document.body, btn].includes(document.activeElement)) btn.focus({ preventScroll: true });
    }
  })();
  return st.roisSaving;
}

// ---------------------------------------------------------------- score form

function renderFlags() {
  const answers = (st.score && st.score.flag_answers) || {};
  $("#flags").replaceChildren(...st.meta.flags.map(f => {
    const q = FLAG_QUESTIONS[f.id] || { q: "Before saving:", options: ["noted"] };
    const qid = `flagq_${f.id}`;
    // 1.28.0: a single acknowledgement ("I have read this") is a checkbox, which can be unticked; a lone radio read
    // as a choice. The value saved is the same.
    const one = q.options.length === 1, name = `flag_${f.id}`;
    const input = o => h("input", { type: one ? "checkbox" : "radio", name, value: o, checked: answers[f.id] === o });
    return h("div", { class: "flag" }, drawing("warn"), h("p", {}, f.text), one ? null : h("div", { class: "q", id: qid }, q.q),
      one ? h("label", { class: "tick" }, input(q.options[0]), ` ${ANSWER_TEXT[q.options[0]] || q.options[0]}`)
        : h("div", { class: "opts", role: "radiogroup", "aria-labelledby": qid }, q.options.map(o => h("label", {}, input(o), ` ${ANSWER_TEXT[o] || o}`))));
  }));
}

// err as for roiMessage: true for an error, "warn" for a warning
function saveMessage(text, err = false) {
  showMessage($("#saveMsg"), text, err);
}

// The same check for the score: another window saved a score for this image since this window loaded it
// or last saved it (st.scoreV). Said once for each change.
// Unblind while this page is open: it says so, once, before anything is saved.
const REVEALED = "The genotypes have been revealed: a score you save now is marked as not blind.";
function tellRevealed() {
  if (browsing() || !st.cfg || st.cfg.revealed) return;
  st.cfg.revealed = true;
  saveMessage(REVEALED, "warn");
}

async function checkScore() {
  if (browsing() || !st.ready || !st.code || !st.scoreV || st.loading || savingThis()) return;
  const code = st.code, had = st.scoreV;
  let now;
  try { now = (await api(`/api/worm/${code}/score-version`)).version; } catch { return; }
  if (!now || st.code !== code || st.scoreV !== had || savingThis() || now === had || now === st.scoreElsewhere) return;
  st.scoreElsewhere = now;
  if (st.tab !== "score") setTab("score");      // the message sits on the Score tab: show it
  saveMessage("Another window changed this score. Open the image again, or save yours.", "warn");
}

function fillForm() {
  const f = $("#scoreForm");
  f.reset();
  const s = st.score || {};
  for (const el of f.elements) {
    if (!el.name || el.name.startsWith("flag_") || !(el.name in s)) continue;
    if (el.type === "radio") el.checked = s[el.name] === el.value;
    else el.value = s[el.name];
  }
  saveMessage(st.score ? savedSaid() : st.cfg.revealed ? REVEALED : "", !!st.score && leftBehind());
  markAvailable(!!st.score);
  syncUsable();
  wsForm.syncSkips(f, st.cfg.scoring);
  fitNotes();
}

// The reason only applies to an unusable image; the cell questions only to a usable one.
function syncUsable() {
  const usable = $("#scoreForm").querySelector('input[name="usable"]:checked')?.value;
  $("#reasonSelect").classList.toggle("hidden", usable !== "no");
  if (usable !== "no") $("#reasonSelect").value = "";
  $("#countField").classList.toggle("hidden", usable === "no" || !!st.noCount);
  $("#neurons").classList.toggle("hidden", usable === "no");
  $("#sideQs").classList.toggle("hidden", usable === "no");
  $("#animalQs").classList.toggle("hidden", usable === "no");
  $("#confField").classList.toggle("hidden", usable === "no");          // sure of what? Nothing was judged
}

// What a save still needs: said in words, and the places on the page.
function openAnswers(f, v, flag_answers) {
  const n = st.cfg.scoring.neurons.length;
  const box = name => f.querySelector(`[name="${name}"]`)?.closest(".qset, .flag");
  const problems = [], places = [];
  const need = (text, ...where) => { problems.push(text); places.push(...where.filter(Boolean)); };
  const unanswered = st.meta.flags.filter(fl => !flag_answers[fl.id]);
  if (unanswered.length) need("answer the questions at the top", ...unanswered.map(fl => box(`flag_${fl.id}`)));
  if (!v.usable) need("say whether the image is usable", box("usable"));
  if (v.usable === "no" && !v.unusable_reason) need("pick a reason it is not usable", box("usable"));
  if (v.usable === "yes") {
    if (!v.cells_seen && !st.noCount) need("count the cell bodies", box("cells_seen"));
    const open = [...Array(n)].map((_, i) => i + 1).filter(i => !v[`n${i}_call`]);
    if (open.length) need(`score all ${n} neurons`, ...open.map(i => box(`n${i}_call`)));
    const req = wsForm.missingRequired(v, st.cfg.scoring).filter(i => !open.includes(i));
    if (req.length) need("answer the questions marked *", ...req.map(i => box(`n${i}_call`)));
    if (wsForm.missingSide(v, st.cfg.scoring)) need("answer the left and right questions marked *", $("#sideQs .qset"));
    if (wsForm.missingAnimal(v, st.cfg.scoring)) need("answer the questions about this animal marked *", $("#animalQs .qset"));
    if (!v.confidence) need("pick a confidence", box("confidence"));
  }
  return { problems, places };
}

const everythingAnswered = () => { const f = $("#scoreForm"), { v, flag_answers } = answersNow(f); return !openAnswers(f, v, flag_answers).problems.length; };

// The answers as they stand: the score's fields, and the answers to what stands at the top.
function answersNow(f) {
  const fd = new FormData(f), flag_answers = {};
  const v = Object.fromEntries([...fd.entries()].filter(([k]) => !k.startsWith("flag_")));
  for (const fl of st.meta.flags) { const a = fd.get(`flag_${fl.id}`); if (a) flag_answers[fl.id] = a; }
  return { v, flag_answers };
}

// "3 answers to go" beside Save, until the image is scored.
function sayToGo() {
  const el = $("#toGo");
  if (browsing() || !st.meta || (st.score && !st.formDirty) || savingThis()) return void (el.textContent = "");
  const { v, flag_answers } = answersNow($("#scoreForm"));
  const left = wsForm.toGo(v, st.cfg.scoring, st.noCount) + st.meta.flags.filter(f => !flag_answers[f.id]).length;
  el.textContent = left ? `${left} ${left === 1 ? "answer" : "answers"} to go` : "Ready to save";
}

// Sections still missing an answer when Save was pressed are outlined until they are answered.
function markMissing(places) {
  $$("#scoreForm .missing").forEach(el => { el.classList.remove("missing"); el.removeAttribute("aria-invalid"); });
  for (const el of places) { el.classList.add("missing"); el.setAttribute("aria-invalid", "true"); }
}

// Whether the form says what was saved. Every place of the form is compared, also one that is empty now: a call that skips a question clears its
// answer. While a save runs, what is saved is about to change.
function asSaved(f) {
  if (!st.score || savingThis()) return false;
  const fd = new FormData(f), was = st.score, flags = was.flag_answers || {};
  const said = (k, v) => v === "unknown" && k.endsWith("_side") ? "" : String(v ?? "");          // the form fills in "unknown" for a side nobody gave
  for (const k of new Set([...f.elements].map(el => el.name).filter(Boolean))) {
    if (fd.get("usable") === "no" && (k === "confidence" || k === "cells_seen" || /^(n\d+|a|left|right)_/.test(k))) continue;       // not saved with it
    if (said(k, fd.get(k)) !== said(k, k.startsWith("flag_") ? flags[k.slice(5)] : was[k])) return false;
  }
  return true;
}

// An answer put back is no change: "Unsaved changes" stayed, with Save beside it, and after Unblind that save marks a blind score as not blind. The copy
// of the changed answers goes too, or it would come back as answers that were not saved.
function putBack() {
  clearTimeout(st.draftTimer);
  st.formDirty = false;
  saveMessage(savedSaid(), leftBehind());
  const w = st.worms.find(x => x.code === st.code);
  api(`/api/worm/${st.code}/draft`, { discard: true }).catch(() => {});
  if (w?.draft) { w.draft = false; renderList(); }
}

$("#scoreForm").addEventListener("input", e => {
  const sec = e.target.closest(".missing");
  if (sec) { sec.classList.remove("missing"); sec.removeAttribute("aria-invalid"); }
  st.formDirty = true;
  st.formRev = (st.formRev || 0) + 1;
  saveMessage(st.connected === false ? `Unsaved changes (${LOST}; they stay in this window)`
    : st.cfg.revealed ? "Unsaved changes. A score you save now is marked as not blind." : "Unsaved changes");
  if (e.target.name === "usable") syncUsable();
  if (e.target.name === "notes") fitNotes();
  if (/^n\d+_call$/.test(e.target.name)) wsForm.syncSkips(e.currentTarget, st.cfg.scoring);
  if (asSaved(e.currentTarget)) return putBack();
  clearTimeout(st.draftTimer);
  st.draftTimer = setTimeout(draftNow, 600);
});

// The first image after this one that is not scored, or before it when none after it is left. One that is being saved is on its way.
function nextUnscored() {
  const i = st.worms.findIndex(w => w.code === st.code);
  return [...st.worms.slice(i + 1), ...st.worms.slice(0, i)].find(w => !w.scored && !st.saves.has(w.code));
}

// Ctrl+Enter on the Outline tab: what is not saved is saved, on both tabs, then the next unscored image opens.
async function saveAllAndNext() {
  const code = st.code;
  if (st.finding && await st.finding.done === false) return;      // no cell stands out there: the message is read, as with Next image
  if (st.roisDirty) await (st.roisSaving || $("#saveRois").onclick());
  if (st.code !== code || st.roisDirty) return;       // not saved: the message says why
  if (st.formDirty) {
    setTab("score");
    st.saveAndNext = true;
    return $("#scoreForm").requestSubmit();
  }
  const next = nextUnscored();
  if (next) openWorm(next.code);
  else roiMessage("Every image is scored.");
}

$("#scoreForm").addEventListener("submit", async e => {
  e.preventDefault();
  const goOnTo = st.goOnTo, next = st.saveAndNext;     // "Save and continue": the image to open once this one is saved. Ctrl+Enter: the next one
  st.goOnTo = null;
  st.saveAndNext = false;
  // One save at a time for each image, and only for the one on screen. Ctrl+Enter pressed while it is saved: the next image opens after that.
  if (savingThis()) {
    st.saves.get(st.code).next ||= next;
    return;
  }
  if (st.loading) return saveMessage("Wait for the image to load, then save.", true);
  const { v, flag_answers } = answersNow(e.target);
  if (v.usable === "no") {
    // answers about cells do not apply to an unusable image, so they are not saved
    for (const k of Object.keys(v)) if (k === "cells_seen" || k === "confidence" || /^(n\d+|a|left|right)_/.test(k)) delete v[k];
  }
  const { problems, places } = openAnswers(e.target, v, flag_answers);
  markMissing(places);
  if (problems.length) {
    saveMessage(`Before saving: ${problems.join("; ")}.`, true);
    places[0]?.querySelector("input, select")?.focus();
    return;
  }
  const count = "repeat" in flag_answers ? (flag_answers.repeat === "count" ? "yes" : "no")
    : (st.meta.counted_by_default ? "yes" : "no");
  const body = { ...v, flag_answers, count_this_image: count, display_preset_when_saved: st.range };
  const code = st.code, rev = st.formRev, left = { values: formValues(), range: st.range, v: st.imgV, at: new Date().toLocaleString("sv") };
  let through;
  const mine = { rev, next: !!next, done: new Promise(ok => { through = ok; }) };
  st.saves.set(code, mine);
  sayToGo();
  const slow = setTimeout(() => { if (st.code === code && st.formRev === rev) saveMessage("Saving..."); }, 500);
  const ended = () => { clearTimeout(slow); st.saves.delete(code); sayToGo(); tellUnsaved(); };
  try {
    let r;
    try {
      r = await api(`/api/worm/${code}/score`, { ...body, ...(st.scoreV ? { loaded: st.scoreV } : {}) });
    } catch (err) {
      ended();
      // review of 1.26.31: a failed save of an image no longer on screen names that image
      if (st.code !== code) {
        keepLate(code, left);
        return saveMessage(`${code} not saved: ${err.message.replace(/[.]$/, "")}. Your answers are kept: open ${code} and click Save.`, true);
      }
      return saveMessage(err.message === LOST
        ? "Not saved: lost connection to wormscore. Your answers stay here; open wormscore again and click Save once this window reconnects."
        : `Not saved: ${err.message}`, true);
    }
    ended();
    // review of 1.26.31: another image opened while this one saved; its score, version, message and tab stay its own
    if (st.code !== code) return void await loadList().catch(() => {});
    st.score = { ...body, saved: r.saved };
    // after Unblind every image is scored, and "Every image is scored." took the place of "marked as not blind" at once
    const saved = `Saved ${r.saved}${r.not_blind ? ", marked as not blind" : ""}`;
    if (r.version) Object.assign(st, { scoreV: r.version, scoreElsewhere: null });
    if (st.formRev === rev) {
      clearTimeout(st.draftTimer);
      st.formDirty = false;
      // the later save wins; it replaced a score another window saved after this window opened the image.
      // The window stays on this image, so the warning is read.
      if (r.replaced) saveMessage("Score saved, replacing one from another window. Use one scoring window at a time.", "warn");
      else saveMessage(saved);
    } else {
      // an answer was changed while saving: that change is not in the saved score yet. A save that
      // replaced another window's score says that first; the unsaved change still shows as a draft.
      if (r.replaced) saveMessage("Score saved, replacing one from another window. Click Save again for your latest change.", "warn");
      else saveMessage(`Saved ${r.saved}, but you changed an answer while it saved. Click Save again.`, true);
    }
    markAvailable(true);
    await loadList().catch(() => {});                // it is saved: the list is read again at the next change
    const stays = () => st.code === code && !st.formDirty && !r.replaced;
    if (goOnTo && stays() && st.worms.some(w => w.code === goOnTo)) return void openWorm(goOnTo);
    if (mine.next && stays()) {
      // nothing left but images that are being saved: one of them can still fail
      if (!nextUnscored() && st.saving) await Promise.all([...st.saves.values()].map(s => s.done));
      const then = stays() && nextUnscored();
      if (then) return void openWorm(then.code);
      if (stays()) saveMessage(`${saved}. Every image is scored.`);
      return;
    }
    if (allScored() && stays()) {          // said on both tabs: the other one opens now
      saveMessage(`${saved}. Every image is scored.`);
      roiMessage(r.not_blind ? "Saved, marked as not blind. Every image is scored." : "Every image is scored.");
    } else if (r.not_blind && stays()) roiMessage("Saved, marked as not blind");
    // nothing to outline on an unusable image; after a warning the Score tab stays, so it is read
    if (v.usable === "yes" && stays()) {
      setTab("mark");
      const tab = $(".tabs button[data-tab=mark]");
      if (tab) tab.focus({ preventScroll: true });
    }
  } finally {
    through();
  }
});

// ---------------------------------------------------------------- controls

function setTab(t) {
  st.tab = t;
  $$(".tabs button").forEach(b => {
    b.classList.toggle("on", b.dataset.tab === t);
    b.setAttribute("aria-pressed", String(b.dataset.tab === t));
  });
  $$(".tab").forEach(el => el.classList.toggle("hidden", el.dataset.tab !== t));
  const bar = $(`.tab[data-tab="${t}"] .actions`), next = $("#nextBtn"), had = document.activeElement === next;
  if (next.parentElement !== bar) { bar.append(next); if (had) next.focus(); }
  if (t === "score") fitNotes();
  st.drawing = null;
  syncCursor();
  syncNext();
  draw();
}

// One green button at a time: Save while something is unsaved, Next image once this image is saved, on both tabs. What is
// unsaved on the tab that is not open is said on that tab.
function syncNext() {
  if (browsing()) return;
  tellUnsaved();
  sayToGo();
  const unsaved = { score: st.formDirty || !st.score, mark: st.roisDirty || !!st.finding };
  $("#scoreForm button[type=submit]").className = unsaved.score ? "primary" : "btn";
  $("#saveRois").className = unsaved.mark ? "primary" : "btn";
  $("#nextBtn").classList.toggle("primary", !unsaved.score && !unsaved.mark && !$("#nextBtn").disabled);
  $("#scoreSaved").classList.toggle("hidden", st.formDirty);
  const said = { score: st.formDirty, mark: unsaved.mark };
  $$(".tabs button").forEach(b => b.querySelector(".tab-mark").classList.toggle("hidden", !said[b.dataset.tab] || b.dataset.tab === st.tab));
}

function syncCursor() {
  cv.style.touchAction = st.view === "3d" ? "none" : "";    // a finger drag turns the stack instead of scrolling
  cv.style.cursor = st.view === "3d" || canPan() ? "grab" : st.tab === "mark" ? "crosshair" : "default";
}

// Toggle buttons show their state with a class and tell screen readers with aria-pressed.
function setOn(b, on) {
  b.classList.toggle("on", on);
  b.setAttribute("aria-pressed", String(on));
}

function syncButtons() {
  $$("[data-view]").forEach(b => setOn(b, b.dataset.view === st.view));
  const faint = $("[data-range=faint]");
  if (st.meta && st.helpFor !== st.meta) {
    st.helpFor = st.meta;
    faint.hidden = !hasFaint(st.meta);
    rangeHelp(st.meta);
  }
  if (st.meta && st.range === "faint" && !hasFaint(st.meta)) st.range = "enhanced";
  $$("[data-range]").forEach(b => setOn(b, b.dataset.range === st.range));
  // beside each neuron's calls, in room that is always there: as a line above them it pushed the answers down under the mouse
  $("#neurons").classList.toggle("on-faint", st.range === "faint");
  const own = !!st.meta?.enhanced_this_image;
  $("[data-range=enhanced]").title = own ? "Background to typical bright spot of this image only: the blind set will use one range per microscope"
    : "Background to typical bright spot, same for every image from this microscope";
  faint.title = own ? "For dim cells and thin processes: the bright spots of this image all look equally bright"
    : "For dim cells and thin processes: bright spots all look equally bright. Same for every image from this microscope";
  $$("[data-zoom]").forEach(b => setOn(b, +b.dataset.zoom === st.zoom));
  $("#zSlider").disabled = st.view !== "plane";
  syncGoing();
  $("#zSlider").value = st.z;
  $("#zText").textContent = st.meta ? (st.view === "plane" ? `plane ${st.z + 1} of ${st.meta.n_z}` : `all ${st.meta.n_z}`) : "-";
  const in3d = st.view === "3d", off3d = st.meta ? why3dOff() : "No image";
  $("#view3d").disabled = !!off3d;
  $("#view3d").title = off3d || "Rotate and tilt the stack to see depth (drag the image, or use the arrow keys)";
  $("#planeCtl").classList.toggle("off", in3d);
  $("#turnCtl").classList.toggle("off", !in3d);
  $("#aSlider").value = st.angle;
  $("#aText").textContent = `${st.angle}°`;
  $("#aSlider").setAttribute("aria-valuetext", `${st.angle} degrees`);
  $("#aSlider").title = `Turned ${st.angle}° (left and right keys, or drag sideways)`;
  $("#tSlider").value = st.tilt;
  $("#tText").textContent = `${st.tilt}°`;
  $("#tSlider").setAttribute("aria-valuetext", `${st.tilt} degrees`);
  $("#tSlider").title = `Tilted ${st.tilt}° (up and down keys, or drag up or down)`;
  if (st.meta) cv.setAttribute("aria-label", `Image ${st.code}, ${in3d ? `3D, turned ${st.angle} degrees, tilted ${st.tilt} degrees`
    : st.view === "plane" ? `plane ${st.z + 1}` : "projection"}`);
  $$("#toolSeg button").forEach(b => (b.disabled = in3d));
  $("#mark3d").classList.toggle("hidden", !in3d);
  syncChannel(in3d);
  $("#bfToggle").checked = st.bf && !!st.meta && st.meta.has_brightfield;
  $("#bfToggle").disabled = !st.meta || !st.meta.has_brightfield || in3d;
  if (st.meta) $("#bfToggle").parentElement.title = !st.meta.has_brightfield
    ? "No brightfield channel was recorded for this image" : in3d ? "Brightfield is one flat image, so 3D does not show it" : BF_TIP;
  syncCursor();
}

// Channel buttons (Reporter / Identity / Both) appear only in projects with an identity channel.
function syncChannel(in3d) {
  const idc = st.cfg && st.cfg.identity;
  $("#chanSeg").classList.toggle("hidden", !idc);
  if (!idc) return;
  const has = !!st.meta && !!st.meta.has_identity;
  $$("[data-chan]").forEach(b => {
    setOn(b, has ? b.dataset.chan === st.chan : b.dataset.chan === "reporter");
    b.disabled = !has;
  });
  $("#chanSeg").title = !st.meta ? "" : !has ? `No ${idc.label} channel was recorded for this image` : "";
}
function setChan(c) {
  if (!st.meta || !st.meta.has_identity) return;
  st.chan = c;
  syncButtons();
  draw();
}

function setView(v) {
  if (v === "3d" && (!st.meta || why3dOff())) return;
  st.view = v;
  st.drawing = null;
  syncButtons();
  draw();
  if (v === "3d") {
    if (st.planesDone && st.planeFailed.size) retryFailedPlanes();
    else pump3d();
  }
}
function setZ(z) {
  if (!st.meta) return;
  st.z = Math.max(0, Math.min(st.meta.n_z - 1, z));
  st.view = "plane";
  if (st.planeFailed.has(st.z)) loadPlane(st.code, st.z);
  syncButtons();
  draw();
}

$$("[data-view]").forEach(b => (b.onclick = () => setView(b.dataset.view)));
$$("[data-range]").forEach(b => (b.onclick = () => { st.range = b.dataset.range; syncButtons(); draw(); }));
$$("[data-chan]").forEach(b => (b.onclick = () => setChan(b.dataset.chan)));
// Zooming keeps the point at the middle of the view in the middle.
$$("[data-zoom]").forEach(b => (b.onclick = () => {
  const wrap = $("#canvasWrap");
  const cx = (wrap.scrollLeft + wrap.clientWidth / 2) / Math.max(wrap.scrollWidth, 1);
  const cy = (wrap.scrollTop + wrap.clientHeight / 2) / Math.max(wrap.scrollHeight, 1);
  st.zoom = +b.dataset.zoom;
  syncCursor();
  syncButtons();
  draw();
  wrap.scrollLeft = cx * wrap.scrollWidth - wrap.clientWidth / 2;
  wrap.scrollTop = cy * wrap.scrollHeight - wrap.clientHeight / 2;
}));
$$(".tabs button").forEach(b => (b.onclick = () => {
  if (b.getAttribute("aria-disabled") === "true") return saveMessage("Save the score first, then outline cells.", true);
  setTab(b.dataset.tab);
}));

function markAvailable(on) {
  const b = $("#markTab");
  b.setAttribute("aria-disabled", String(!on));
  b.title = on ? "" : "Save the score first";
}
$$("#toolSeg button").forEach(b => (b.onclick = () => {
  st.tool = b.dataset.tool;
  st.drawing = null;
  stopFinding();
  $$("#toolSeg button").forEach(x => setOn(x, x === b));
  draw();
}));
$("#zSlider").oninput = e => setZ(+e.target.value);
$("#aSlider").oninput = e => setAngle(+e.target.value);
$("#tSlider").oninput = e => setAngle(st.angle, +e.target.value);
$("#bfToggle").onchange = e => { st.bf = e.target.checked; draw(); };
$("#sugToggle").onchange = () => { $("#sugList").classList.toggle("hidden", !$("#sugToggle").checked); draw(); };

document.addEventListener("keydown", e => {
  if (st.dialogOpen) return;     // the dialog handles its own keys; no shortcut acts behind it
  // Ctrl+Enter (Cmd+Enter on a Mac) saves the score and opens the next unscored image, from anywhere.
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && st.meta && !browsing()) {
    e.preventDefault();
    if (e.repeat) return;      // a held key repeats; one press saves once
    if (st.tab === "mark") return void saveAllAndNext();
    st.saveAndNext = true;
    $("#scoreForm").requestSubmit();
    return;
  }
  if (!st.meta || e.ctrlKey || e.metaKey || e.altKey) return;
  const k = e.key.toLowerCase();
  const t = e.target;
  // Text boxes and lists keep every key. Radio buttons and check boxes keep the arrow keys
  // (they move between answers) but pass on the letter shortcuts.
  if (t.tagName === "TEXTAREA" || t.tagName === "SELECT") return;
  if (t.tagName === "INPUT" && t.type !== "range") {
    if (!["radio", "checkbox"].includes(t.type) || k.startsWith("arrow")) return;
  }
  // a number answers the focused question: from one of its answers, or from the question itself after the
  // next image opened (focusFirstQuestion)
  // or, from a "?" or anything beside the form, the question that had the keyboard last, and on a new image the first one: after a
  // press on Extra bright, or on the list of keys itself, the numbers did nothing
  const beside = !browsing() && st.tab === "score" && !t.closest?.("#scoreForm, #list, .dialog");
  const on = !beside && !t.classList?.contains("tip-btn") ? t
    : st.lastAsked?.isConnected && st.lastAsked.offsetParent ? st.lastAsked : $$("#scoreForm .qset").find(x => x.offsetParent) || t;
  const asked = on.type === "radio" ? on : on.classList?.contains("qset") ? on.querySelector("input[type=radio]") : null;
  if (asked && /^[0-9]$/.test(k) && !st.cfg.identity && asked.closest("#scoreForm") && answerByKey(asked, +k)) {
    e.preventDefault();
    return;
  }
  if (st.view === "3d" && k.startsWith("arrow")) {
    // in 3D left/right turn the stack and up/down tilt it (1.18.0)
    if (k === "arrowright" || k === "arrowleft") setAngle(st.angle + (k === "arrowright" ? TURN_STEP : -TURN_STEP));
    else setAngle(st.angle, st.tilt + (k === "arrowup" ? TURN_STEP : -TURN_STEP));
    e.preventDefault();
  } else if (k === "arrowright" || k === "arrowup") { setZ(st.view === "plane" ? st.z + 1 : st.z); e.preventDefault(); }
  else if (k === "arrowleft" || k === "arrowdown") { setZ(st.view === "plane" ? st.z - 1 : st.z); e.preventDefault(); }
  else if (k === "p") setView(st.view === "mip" ? "plane" : "mip");
  else if (k === "d") setView(st.view === "3d" ? "mip" : "3d");
  else if (k === "e") {
    const all = RANGES.filter(x => x !== "faint" || hasFaint(st.meta));
    st.range = all[(all.indexOf(st.range) + 1) % all.length];
    syncButtons(); draw();
  }
  else if (k === "b" && st.meta.has_brightfield) { st.bf = !st.bf; syncButtons(); draw(); }
  else if (["1", "2", "3"].includes(k) && st.cfg.identity) setChan(["reporter", "identity", "both"][+k - 1]);
  else if (k === "n" && !e.repeat) nextImage();
  else if (k === "escape") {
    if (!browsing() && !$("#list").classList.contains("hidden")) return showList(false);
    const d = $("details.defs[open]");
    if (d) { d.removeAttribute("open"); return d.querySelector("summary").focus(); }
    st.drawing = null; stopFinding(); draw();
  }
});

// The scoring rules box closes when you click elsewhere, so it never sits over the questions.
document.addEventListener("click", e => {
  for (const d of $$("details.defs[open]")) if (!d.contains(e.target)) d.removeAttribute("open");
  if (!$("#list").classList.contains("hidden") && !e.target.closest("#list, #allBtn")) showList(false);
});

// The image fits its area: redraw when the area changes size, whether the window was resized or
// something above or below it (a warning, the keys line) changed. Resizing fires many events a
// second; draw at most once per frame.
function refit() {
  if (st.resizeFrame) return;
  st.resizeFrame = requestAnimationFrame(() => { st.resizeFrame = 0; draw(); });
}
if (window.ResizeObserver) {
  const wrap = $("#canvasWrap");
  let seen = "";
  // offsetWidth/Height include scroll bars, as the fit does, so scroll bars appearing at 2x or 3x
  // do not count as a change
  new ResizeObserver(() => {
    const size = `${wrap.offsetWidth}x${wrap.offsetHeight}`;
    if (size !== seen) { seen = size; refit(); }
  }).observe(wrap);
} else {
  window.addEventListener("resize", refit);
}
window.addEventListener("beforeunload", e => {
  const u = unsaved();
  if (u.answers || u.outlines || onItsWay()) e.preventDefault();
});

// Start the page; if wormscore cannot be reached yet, try again when the connection is back.
async function start() {
  if (st.starting) return;
  st.starting = true;
  try {
    if (!st.cfg) {
      const cfg = await api("/api/config");
      st.projectId = cfg.project_id;
      st.cfg = cfg;
      if (cfg.identity) {
        $("[data-chan=reporter]").textContent = cfg.marker;
        $("[data-chan=identity]").textContent = cfg.identity.label;
        $("#chanKeys").classList.remove("hidden");
        $("#answerKeys").classList.add("hidden");          // 1, 2, 3 switch the channel here
        document.body.classList.add("no-answer-keys");
      }
      buildForm();
      // where the answers are numbers each is its own key, so 0 is one too
      const f = $("#scoreForm"), values = name => [...f.querySelectorAll(`input[type=radio][name="${CSS.escape(name)}"]:not(.none)`)].map(el => el.value);
      const zero = [...new Set([...f.querySelectorAll("input[type=radio]")].map(el => el.name))].some(name => wsForm.byKey(values(name), 0) >= 0);
      $("#answerKeys kbd").textContent = zero ? "0" : "1";
    }
    await loadList();
    if (st.readbackAltered === undefined) await checkReadback();      // before the first image is shown
    st.ready = true;
    const open = location.hash.slice(1);      // the image that was on screen when the project changed
    if (open) history.replaceState(null, "", location.pathname);
    const first = browsing() ? st.worms[0] : st.worms.find(w => w.code === open) || st.worms.find(w => !w.scored) || st.worms[0];
    if (first) openWorm(first.code);
    else $("#codeTitle").textContent = "No images";
  } catch (err) {
    if (err.message !== LOST) saveMessage(`Could not start: ${err.message}`, true);
    clearTimeout(st.checkTimer);
    st.checkTimer = setTimeout(checkIn, 2000);
  } finally {
    st.starting = false;
  }
}
start();

// Tells the desktop app this page is still open, and reconnects after a lost connection.
st.checkTimer = setTimeout(checkIn, 20000);
$("#connStart").onclick = () => { location.href = "wormscore://start"; };
