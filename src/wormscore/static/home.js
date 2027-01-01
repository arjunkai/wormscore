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

// Small line drawings (a 16 x 16 grid, drawn with currentColor), so they match the words beside them in both themes.
const ICONS = {
  check: '<path d="m3.5 8.5 3 3 6-7"/>',
  copy: '<rect x="5.5" y="5.5" width="8" height="8" rx="1.5"/><path d="M3.5 10.5a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1"/>',
  close: '<path d="m4 4 8 8M12 4l-8 8"/>',
  plus: '<path d="M8 3v10M3 8h10"/>',
  folder: '<path d="M2 12V4.3A1.3 1.3 0 0 1 3.3 3h2.9l1.6 1.8h4.9A1.3 1.3 0 0 1 14 6.1V12a1.3 1.3 0 0 1-1.3 1.3H3.3A1.3 1.3 0 0 1 2 12Z"/>',
  image: '<rect x="2" y="2.5" width="12" height="11" rx="1.5"/><circle cx="5.7" cy="6" r="1.1"/><path d="m2.5 12 3.7-3.5 2.3 2 2.3-2.5 3 3"/>',
  demo: '<circle cx="8" cy="8" r="6"/><path d="M6.7 5.7v4.6L10.4 8Z"/>',
  book: '<path d="M8 4.3C6.7 3.3 4.7 3 2.3 3v9.3c2.4 0 4.4.3 5.7 1.3 1.3-1 3.3-1.3 5.7-1.3V3C11.3 3 9.3 3.3 8 4.3Zm0 0v9.3"/>',
  pref: '<path d="M2 5h6.5M12.5 5H14M2 11h1.5M7.5 11H14"/><circle cx="10.5" cy="5" r="1.9"/><circle cx="5.5" cy="11" r="1.9"/>',
  lock: '<rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2"/>',
  again: '<path d="M13 8a5 5 0 1 1-1.5-3.6M13 2.5v2.7h-2.7"/>',
  totals: '<path d="M2.5 13.5h11M4.5 11V8M8 11V3.5M11.5 11V6"/>',
  warn: '<path d="M8 2.4 14.2 13H1.8L8 2.4ZM8 6.5v3M8 11.2v.1"/>',
  up: '<path d="M8 12.5v-9M4.5 7 8 3.5 11.5 7"/>',
  down: '<path d="M8 3.5v9M4.5 9 8 12.5 11.5 9"/>',
  grip: '<g fill="currentColor" stroke="none"><circle cx="5.75" cy="3.5" r="1.15"/><circle cx="10.25" cy="3.5" r="1.15"/><circle cx="5.75" cy="8" r="1.15"/><circle cx="10.25" cy="8" r="1.15"/><circle cx="5.75" cy="12.5" r="1.15"/><circle cx="10.25" cy="12.5" r="1.15"/></g>',
};
// One look for every warning (1.21.2): beside what it is about, an icon (not colour alone) with "Warning:"
// for screen readers, at most two lines, and what to do next (Carbon, GOV.UK warning text, NN/g).
function warnNote(text, extra = {}) {
  return h("p", { class: "warn-note", ...extra }, icon("warn", 16), h("span", { class: "sr" }, "Warning: "), h("span", {}, text));
}

// What stands at the top of a page: the same warning, across its width.
const topNote = text => warnNote(text, { class: "warn-note banner" });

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
  s.setAttribute("viewBox", "0 0 16 16");
  s.setAttribute("width", size);
  s.setAttribute("height", size);
  s.setAttribute("fill", "none");
  s.setAttribute("stroke", "currentColor");
  s.setAttribute("stroke-width", "1.4");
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

// ---------------------------------------------------------------- a short list whose order can be changed
// Six dots in front of a row, as in the editors people know: drag them. Or press them for "Move up" and "Move down", so that nobody has to drag
// (WCAG 2.5.7); with the keyboard the arrow keys move the row. move(from, to) changes the list and draws it again. The rows are the
// children [data-row] of an element with data-list, by which the row that moved is found on the new page.
// The second half of a double click on an X: the next row has just moved under the mouse, and nobody meant that one.
let removedAt = -1e9;
const halfOfDouble = e => e.detail > 1 && performance.now() - removedAt < 700;
const moveIn = (arr, from, to) => { arr.splice(to, 0, ...arr.splice(from, 1)); };

function grip(list, j, n, what, move) {
  if (n < 2) return null;
  const go = to => {
    if (to < 0 || to >= n || to === j) return;
    move(j, to);
    const rows = [...$(`[data-list="${CSS.escape(list)}"]`)?.children || []].filter(x => x.matches("[data-row]")), row = rows[to];
    row?.querySelector(".grip")?.focus({ preventScroll: true });
    row?.scrollIntoView({ block: "nearest" });
    row?.classList.add("moved");
    setTimeout(() => row?.classList.remove("moved"), 700);
    say(`Now ${to + 1} of ${n}.`);
  };
  let dragged = false;
  return h("button", { type: "button", class: "grip", title: "Drag to move, or click", "aria-label": `Move ${what}`, "aria-haspopup": "menu",
    onpointerdown: e => { dragged = false; dragRow(e, j, go, () => { dragged = true; }); },
    onclick: e => { if (!dragged) moveMenu(e.currentTarget, j, n, go); },
    onkeydown: e => {
      if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
      e.preventDefault();
      go(j + (e.key === "ArrowUp" ? -1 : 1));
    } }, icon("grip", 16));
}

// The row follows the pointer and the others make room; Escape puts it back.
function dragRow(e, j, go, begun) {
  if (e.button !== 0) return;
  const dots = e.currentTarget, row = dots.closest("[data-row]"), box = row.parentElement;
  const rows = [...box.children].filter(x => x.matches("[data-row]")), at = rows.map(x => x.getBoundingClientRect());
  let y0 = e.clientY, pointer = e.clientY, rolling = 0, sc = document.scrollingElement;
  for (let p = box; p && p !== document.body; p = p.parentElement) if (/(auto|scroll)/.test(getComputedStyle(p).overflowY) && p.scrollHeight > p.clientHeight) { sc = p; break; }
  const foot = () => $(".ps-foot")?.getBoundingClientRect().top || innerHeight;          // Cancel and Save lie over the page's lower edge
  const room = at[j].height + (rows[1] ? Math.max(0, at[1].top - at[0].bottom) : 0), low = at[0].top - at[j].top, high = at.at(-1).bottom - at[j].bottom;
  let to = j, on = false;
  const roll = () => {
    const by = pointer < 56 ? -7 : pointer > foot() - 56 ? 7 : 0, was = sc.scrollTop;
    if (by) { sc.scrollTop += by; y0 -= sc.scrollTop - was; if (sc.scrollTop !== was) follow({ clientY: pointer }); }
    rolling = requestAnimationFrame(roll);
  };
  const follow = ev => {
    pointer = ev.clientY;
    const d = Math.min(high, Math.max(low, pointer - y0));
    if (!on && Math.abs(pointer - y0) < 4) return;
    if (!on) { on = true; begun(); row.classList.add("held"); box.classList.add("moving"); document.body.classList.add("dragging"); rolling = requestAnimationFrame(roll); }
    const middle = at[j].top + d + at[j].height / 2;
    to = rows.reduce((k, _, i) => i !== j && middle > at[i].top + at[i].height / 2 + (i > j ? -room / 2 : room / 2) * .5 ? k + 1 : k, 0);
    row.style.transform = `translateY(${d}px)`;
    rows.forEach((x, i) => { if (i !== j) x.style.transform = i > j && i <= to ? `translateY(${-room}px)` : i < j && i >= to ? `translateY(${room}px)` : ""; });
  };
  const end = keep => {
    dots.removeEventListener("pointermove", follow);
    dots.removeEventListener("pointerup", drop);
    dots.removeEventListener("pointercancel", back);
    removeEventListener("keydown", esc, true);
    cancelAnimationFrame(rolling);
    document.body.classList.remove("dragging");
    box.classList.remove("moving");
    row.classList.remove("held");
    rows.forEach(x => { x.style.transform = ""; });
    if (on && keep) go(to);
  };
  const drop = () => end(true), back = () => end(false);
  const esc = ev => { if (ev.key === "Escape" && on) { ev.preventDefault(); ev.stopPropagation(); end(false); } };
  dots.setPointerCapture(e.pointerId);
  dots.addEventListener("pointermove", follow);
  dots.addEventListener("pointerup", drop);
  dots.addEventListener("pointercancel", back);
  addEventListener("keydown", esc, true);
}

function moveMenu(dots, j, n, go) {
  const at = dots.getBoundingClientRect(), what = dots.getAttribute("aria-label");
  // the page may have been drawn anew under the open menu (a name was typed just before): the same dots on it
  const now = () => dots.isConnected ? dots : document.querySelector(`.grip[aria-label="${CSS.escape(what)}"]`);
  const shut = back => {
    menu.remove();
    removeEventListener("pointerdown", beside, true);
    removeEventListener("scroll", gone, true);
    now()?.setAttribute("aria-expanded", "false");
    if (back) now()?.focus({ preventScroll: true });
  };
  // when its row is scrolled away; the last bit of a scroll that began before the menu opened does not count
  const gone = () => { const r = now()?.getBoundingClientRect(); if (!r || Math.abs(r.top - at.top) > 6) shut(false); }, beside = e => { if (!menu.contains(e.target)) shut(false); };
  const item = (text, sign, to) => h("button", { type: "button", role: "menuitem", tabindex: -1, disabled: to < 0 || to >= n, onclick: () => { shut(true); go(to); } }, icon(sign, 14), text);
  const menu = h("div", { class: "move-menu", role: "menu", "aria-label": what, onkeydown: e => {
    const all = [...menu.querySelectorAll("button:not(:disabled)")], k = all.indexOf(document.activeElement);
    if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); e.stopPropagation(); shut(true); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); all[(k + (e.key === "ArrowDown" ? 1 : all.length - 1)) % all.length].focus(); }
  } }, item("Move up", "up", j - 1), item("Move down", "down", j + 1));
  document.body.append(menu);
  const m = menu.getBoundingClientRect();
  Object.assign(menu.style, { left: `${Math.max(8, at.left)}px`, top: `${at.bottom + 4 + m.height > innerHeight - 8 ? at.top - m.height - 4 : at.bottom + 4}px` });
  dots.setAttribute("aria-expanded", "true");
  menu.querySelector("button:not(:disabled)")?.focus({ preventScroll: true });
  addEventListener("pointerdown", beside, true);
  addEventListener("scroll", gone, true);
}

// A short word for screen readers.
function say(text) {
  let box = $("#said");
  if (!box) document.body.append(box = h("div", { id: "said", class: "sr", role: "status" }));
  box.textContent = "";
  setTimeout(() => { box.textContent = text; }, 60);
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
// Safari's engine gives a pressed button no keyboard, so after "Add genotype rule" the page did not know which list to go on in
addEventListener("click", e => {
  const b = e.target.closest?.("button");
  if (b && document.activeElement !== b) b.focus({ preventScroll: true });
}, true);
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
      : had.closest(".sf-q-head") ? ".sf-q" : had.closest(".src-head") ? ".src" : had.closest(".it") ? ".it" : null;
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
    if (moved && !(add && removed)) sc.scrollTop += moved;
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
    if (opts.wide) $("#modal .m-foot").prepend($("#mErr")); else $("#modal .m-foot").before($("#mErr"));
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
  if (p.unblinded && !p.blind_again) return "Unblinded";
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

// How far along a project is, as a ring: empty, the share that is scored, or a tick once the key was opened.
function ring(p) {
  const total = p.practice_set?.total ?? p.coded ?? 0, scored = p.practice_set?.scored ?? p.scored ?? 0;
  const open = p.unblinded && !p.blind_again, part = open ? 100 : total ? Math.min(100, 100 * scored / total) : 0;
  const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 16 16", width: 16, height: 16, class: "ring", "aria-hidden": "true" })) s.setAttribute(k, v);
  s.innerHTML = '<circle class="r0" cx="8" cy="8" r="6"/>' + (part ? `<circle class="r1" cx="8" cy="8" r="6" pathLength="100" stroke-dasharray="${part} 100" transform="rotate(-90 8 8)"/>` : "")
    + (open ? '<path class="r1 r2" d="m5.600 8.200 1.700 1.700 3.100-3.500"/>' : "");
  return s;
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
      // a row like a recent-projects list (JetBrains, VS Code, GitHub Desktop): how far along it is, name,
      // status; the full path is the tooltip and sits under the project's name on the right
      h("button", { class: "pick", "data-k": `pick:${p.path}`, "aria-current": p.path === cur ? "true" : null, title: p.path,
        onclick: async () => p.path !== cur && await canLeaveSettings() && act("/api/select", { path: p.path }) },
        ring(p),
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

function stepCard(n, state, title, desc, fact, actions, extra, more) {
  // the check already says done; a waiting step says so by being quiet
  const chip = { running: ["running", "Running"], changed: ["changed", "Changed"] }[state];
  // done: how it stands. Next: what it is for, and anything that has to be done first. Waiting: what it will be for
  const said = state === "done" || state === "open" || state === "changed" || state === "running" ? [fact || desc] : [desc, state === "next" ? fact : null];
  const acts = [actions].flat().filter(Boolean), links = [more].flat().filter(Boolean);
  return h("li", { class: `step ${state}` },
    // the step's state as text for screen readers (an aria-label on a plain div is not read)
    h("div", { class: "num" }, state === "done" ? icon("check", 16) : h("span", { "aria-hidden": "true" }, String(n)),
      h("span", { class: "sr" }, state === "done" ? `Step ${n}, done` : state === "wait" ? `Step ${n}, waiting` : `Step ${n}`)),
    h("div", { class: "s-title" }, title, chip ? h("span", { class: `chip ${chip[0]}` }, chip[1]) : null),
    h("div", { class: "s-body" }, said.filter(Boolean).map(x => h("div", { class: "s-fact" }, x)), links.length ? h("div", { class: "s-more" }, links) : null),
    h("div", { class: "s-act" }, acts),
    extra ? h("div", { class: "s-note" }, extra) : null);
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
  // animals scored with a call that was renamed or removed since: neither affected nor not affected
  const left = r.penetrance.reduce((n, x) => n + (x.again ? 0 : x.left || 0), 0);
  // the second definition of affected (Analysis settings) gives every genotype a second row, and a second test
  const two = r.penetrance.some(x => x.definition);
  const words = [...new Set(r.penetrance.flatMap(x => (x.which || "").split("; ").map(w => w.replace(/ \d+$/, "")).filter(Boolean)))];
  const notes = [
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
    r.regrouped?.length ? warnNote(`The genotype of ${plural(r.regrouped.length, "image")} was changed after scoring began: ${r.regrouped.slice(0, 5).join(", ")}`
      + `${r.regrouped.length > 5 ? ` and ${r.regrouped.length - 5} more` : ""}. summary.txt says when and why.`) : null,
    r.outlined_late ? warnNote(`Cells of ${plural(r.outlined_late, "image")} were outlined, or their outlines changed, after the genotypes were revealed, so not blind.`) : null,
  ].filter(Boolean);
  const calls = r.calls && r.calls.rows.length ? callsPart(r) : null, bright = r.brightness ? brightnessPart(r) : null, methods = r.methods ? methodsPart(r.methods) : null;
  return h("section", { class: "results-card", "aria-labelledby": "resHead" },
    notes.length ? h("div", { class: "r-notes" }, notes) : null,
    h("div", { class: "r-cols" + (calls || methods ? "" : " one") },
      h("div", { class: "r-pen" },
        h("h3", { id: "resHead" }, "Penetrance"),
        h("p", { class: "r-sub" }, "The share of animals with at least one affected neuron"
          + (two ? ". The second definition of affected is the one under Analysis in Project settings." : "")),
        penetrance(r), tests(r), (r.questions || []).map(questionPart)),
      calls || methods ? h("div", { class: "r-side" }, calls, bright, methods) : null));
}

// The share of each genotype's animals, with how sure it is: up to four genotypes of one microscope stand beside each other as
// columns; more of them, several microscopes or two definitions of affected are rows under each other.
const FULL = x => x.pct !== null && x.pct !== undefined && x.low !== null && x.high !== null && x.share;
function penetrance(r, word = "Penetrance") {
  const rows = r.penetrance, systems = [...new Set(rows.map(x => x.system))], many = systems.length > 1, two = rows.some(x => x.definition);
  const short = v => String(Math.round(v * 10) / 10);
  const [low, high] = [x => x.share.split(", 95% CI ")[1], x => x.share.split(", ")[0]];
  if (word === "Penetrance" && !many && !two && rows.length <= 4 && rows.every(FULL)) {
    const at = v => `${v}%`;
    // the words stand beside the point, never over the interval's end, and never outside the figure
    const words = x => Math.min(74, Math.max(3, x.pct - 13));
    // with three or four columns, or in a narrow window, there is no room beside a point: the same words stand under the name
    const say = x => [h("b", {}, high(x)), `${x.affected} of ${x.animals} affected`, h("br"), "95% CI ", h("span", {}, low(x))];
    return h("div", { class: `r-plot n${rows.length}`, role: "img", "aria-label": rows.map(x => `${x.genotype}: ${x.affected} of ${x.animals} affected, ${x.share}`).join(". ") },
      h("div", { class: "r-area" },
        [0, 50, 100].map(v => h("div", { class: "r-line", style: `bottom:${v}%` }, h("span", {}, `${v}%`))),
        rows.map((x, i) => h("div", { class: "r-gt", style: `left:${100 * i / rows.length}%;width:${100 / rows.length}%` },
          h("i", { class: "r-bar", style: `height:${at(x.pct)}` }),
          h("i", { class: "r-ci", style: `bottom:${at(x.low)};height:${at(x.high - x.low)}` }),
          h("i", { class: "r-pt", style: `bottom:${at(x.pct)}` }),
          h("div", { class: "r-say", style: `bottom:${words(x)}%` }, say(x))))),
      h("div", { class: "r-names" }, rows.map(x => h("div", {}, wsGeno.nodes(h, x.genotype), h("div", { class: "r-under" }, say(x))))));
  }
  const nth = x => x.definition === "second" ? "Second" : "First";
  // one number to a column, so genotypes compare down the page; share is "90%, 95% CI 60 to 98.2"
  const cells = x => x.left ? ["", "", "not counted"] : [`${x.affected} of ${x.animals}`, ...(x.share ? x.share.split(", 95% CI ") : ["", ""])];
  const drawn = rows.some(FULL), row = x => { const [n, pct, ci] = cells(x);
    const which = [many ? x.system : "", two ? `${nth(x)} definition` : ""].filter(Boolean).join(", ");
    return h("tr", {}, h("th", { scope: "row" }, wsGeno.nodes(h, x.genotype), which ? h("small", {}, which) : null),
      !drawn ? null : h("td", { class: "r-span" }, FULL(x) ? h("div", { class: "r-track", title: `${short(x.low)} to ${short(x.high)}%`, "aria-hidden": "true" },
        h("i", { class: "r-ci2", style: `left:${x.low}%;width:${x.high - x.low}%` }), h("i", { class: "r-pt2", style: `left:${x.pct}%` })) : null),
      h("td", { class: "n strong" }, pct), h("td", { class: "n" }, ci), h("td", { class: "n" }, n)); };
  return h("table", { class: "r-table" },
    h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Genotype"),
      !drawn ? null : h("th", { scope: "col", class: "r-span" }, h("span", { class: "r-scale", "aria-hidden": "true" }, h("span", {}, "0%"), h("span", {}, "50%"), h("span", {}, "100%")), h("span", { class: "sr" }, "Interval")),
      [word, "95% CI", word === "Penetrance" ? "Affected" : "Animals"].map(t => h("th", { scope: "col", class: "n" }, t)))),
    h("tbody", {}, rows.map(row)));
}

// "1.2e-04" as it is written in a paper: 1.2 × 10⁻⁴
function sci(p) {
  const m = /^(\d+(?:\.\d+)?)e([+-])0*(\d+)$/.exec(p);
  return m ? [`${m[1]} \u00d7 10`, h("sup", {}, `${m[2] === "-" ? "\u2212" : ""}${m[3]}`)] : [p];
}

function tests(r) {
  if (!r.tests.length) return null;
  const many = new Set(r.penetrance.map(x => x.system)).size > 1, two = r.penetrance.some(x => x.definition), nth = x => x.definition === "second" ? "Second" : "First";
  const name = x => x.replace(/ \d+\/\d+$/, "");           // "control 0/10": the counts stand in the figure
  return h("ul", { class: "r-tests" }, r.tests.map(t => h("li", {},
    h("span", { class: "r-vs" }, wsGeno.nodes(h, name(t.a)), " vs ", wsGeno.nodes(h, name(t.b))),
    h("span", { class: "r-how" }, [two ? `${nth(t)} definition` : "", many ? t.system : "", `${t.kind || "Fisher's exact test"}${t.cut ? ` at ${t.cut}` : ""}${t.role ? ` (${t.role})` : ""}`].filter(Boolean).join(", ")),
    h("span", { class: "r-p" }, h("i", {}, "p"), " = ", sci(t.p), t.n > 1 ? h("small", {}, "corrected ", h("i", {}, "p"), " = ", sci(t.p_corr), ` (${t.n} tests)`) : null))));
}

// A question that was ticked "Test this question at unblinding": the share of animals with the answers that count as a defect, or, for a
// scale or a count, the median animal. The same numbers as question_outcomes.csv and rank_outcomes.csv.
function questionPart(q) {
  const or = xs => xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} or ${xs[xs.length - 1]}`, asked = or(q.questions.map(x => `“${x}”`));
  const many = new Set(q.rows.map(x => x.system)).size > 1, r = { penetrance: q.rows, tests: q.tests.map(t => ({ ...t, cut: q.kind === "median" && /^Fisher/.test(t.kind) ? q.cutoff : "" })) };
  const each = { neuron: "at least one neuron", side: "at least one side" }[q.asked];
  const what = q.kind === "share" ? `The share of animals where ${asked} was answered ${or(q.answers)}${each ? ` for ${each}` : ""}.`
    : `One value for each animal from ${asked}.${q.levels ? ` ${q.levels.replace(/ = /g, " is ").replace(/; /g, ", ")}.` : ""}`;
  return h("section", { class: "r-ask" }, h("h3", {}, q.name), h("p", { class: "r-sub" }, what),
    q.kind === "share" ? penetrance(r, "Share") : h("table", { class: "r-table" },
      h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Genotype"),
        ["Median", "IQR", ...(q.cutoff ? [`At ${q.cutoff}`] : []), "Animals"].map(t => h("th", { scope: "col", class: "n" }, t)))),
      h("tbody", {}, q.rows.map(x => h("tr", {}, h("th", { scope: "row" }, wsGeno.nodes(h, x.genotype), many ? h("small", {}, x.system) : null),
        h("td", { class: "n strong" }, x.left ? "" : x.median), h("td", { class: "n" }, x.left ? "" : x.q1 === "" ? "" : `${x.q1} to ${x.q3}`),
        q.cutoff ? h("td", { class: "n" }, x.left || x.past === "" ? "" : `${Number(x.past)}%`) : null, h("td", { class: "n" }, x.left ? "not counted" : String(x.animals)))))),
    q.left_out ? h("p", { class: "r-sub" }, `${plural(q.left_out, "animal")} left out: no answer, or one that can't be counted.`) : null,
    tests(r));
}

// How often each call was given: a square for each neuron while there are few, a bar of shares when there are many.
function callsPart(r) {
  const { names, rows } = r.calls, many = new Set(rows.map(x => x.system)).size > 1, most = Math.max(...rows.map(x => x.counts.reduce((a, b) => a + b, 0)));
  const kind = k => k === 0 ? "k0" : k === names.length - 1 ? "kz" : `k${Math.min(k, 3)}`, few = most <= 60;
  return h("section", { class: "r-calls" }, h("h3", {}, "Calls"),
    h("p", { class: "r-sub" }, few ? "One square is one neuron" : "The share of all neurons that were scored"),
    h("table", {},
      h("thead", {}, h("tr", {}, h("th", {}, h("span", { class: "sr" }, "Genotype")), names.map((n, k) => h("th", { scope: "col" }, h("i", { class: `sq ${kind(k)}` }), n)))),
      h("tbody", {}, rows.flatMap(x => [
        h("tr", { class: "r-n" }, h("th", { scope: "row" }, wsGeno.nodes(h, x.genotype), many ? h("small", {}, x.system) : null), x.counts.map(n => h("td", { class: n ? null : "zero" }, String(n)))),
        h("tr", { "aria-hidden": "true" }, h("td", { colspan: names.length + 1 }, h("div", { class: few ? "sqs" : "sqs share" },
          few ? x.counts.flatMap((n, k) => Array.from({ length: n }, () => h("i", { class: kind(k) })))
            : x.counts.map((n, k) => n ? h("i", { class: kind(k), style: `flex-grow:${n}` }) : null))))]))));
}

// How bright the outlined cells are: a dot for each, in the colour of its call, and the median. Every cell is shown, not a bar with an error
// (Weissgerber et al. 2015), and no test is made of it: the cells of one animal are not independent (Lord et al. 2020).
function brightnessPart(r) {
  const b = r.brightness, kind = k => k < 0 ? "k3" : k === 0 ? "k0" : k === b.calls - 1 ? "kz" : `k${Math.min(k, 3)}`, say = v => Math.round(v).toLocaleString();
  const high = b.groups.reduce((n, g) => n + g.rows.reduce((m, x) => m + x.cells.filter(c => c[3]).length, 0), 0);
  return h("section", { class: "r-bri" }, h("h3", {}, "Brightness", wsHelp(h, "brightness", "brightness")),
    h("p", { class: "r-sub" }, "One dot is one outlined cell, the line their median. Not tested."),
    b.groups.map(g => {
      const all = g.rows.flatMap(x => x.cells.map(c => c[0])), low = Math.min(0, ...all), top = Math.max(...all, low + 1), at = v => 100 * (v - low) / (top - low);
      return h("div", { class: "b-group" }, b.groups.length > 1 ? h("p", { class: "b-name" }, `Settings group ${g.group}, ${g.system}`) : null,
        g.rows.map(x => {
          const lanes = [];          // dots that would lie on each other stand above and below the line
          const dots = x.cells.map(([v, call, who, clipped]) => {
            const left = at(v); let k = lanes.findIndex(last => left - last >= 2.5); if (k < 0) k = lanes.length < 7 ? lanes.length : lanes.indexOf(Math.min(...lanes));
            lanes[k] = left;
            return h("i", { class: kind(call), style: `left:${left}%;top:calc(50% + ${(k % 2 ? 1 : -1) * Math.ceil(k / 2) * 9}px)`, title: `${who}: ${say(v)}${clipped ? ", at the detector's maximum" : ""}` });
          });
          return h("div", { class: "b-row", role: "img", "aria-label": x.cells.length ? `${x.genotype}: ${x.cells.length} of ${x.all} cells outlined, median ${say(x.median)}` : `${x.genotype}: no cell outlined` },
            h("div", { class: "b-head" }, h("span", {}, wsGeno.nodes(h, x.genotype)), h("small", {}, `${x.cells.length} of ${x.all} outlined`), x.cells.length ? h("b", {}, h("small", {}, "median"), say(x.median)) : null),
            x.cells.length ? h("div", { class: "b-dots", style: `height:${22 + 9 * (lanes.length - 1 + (lanes.length + 1) % 2)}px` }, h("b", { style: `left:${at(x.median)}%` }), dots) : null);
        }),
        h("div", { class: "b-scale", "aria-hidden": "true" }, h("span", {}, say(low)), h("span", {}, say(top))));
    }),
    high ? h("p", { class: "r-sub" }, `${plural(high, "cell")} reached the detector's maximum and ${high === 1 ? "is" : "are"} brighter than shown.`) : null);
}

// The draft Methods text, to read and to copy. What stands in [brackets] is for the author to fill in.
function methodsPart(text) {
  // methods_text.md has **bold** and _italic_ (gene names, p). Shown and copied without the signs; a file name like rank_outcomes.csv keeps its own
  const ITALIC = /(^|\W)_(\S(?:.*?\S)??)_(?!\w)/g, plain = text.replace(/\*\*/g, "").replace(ITALIC, "$1$2");
  const italic = x => {
    const out = [];
    let last = 0;
    for (const m of x.matchAll(ITALIC)) { out.push(x.slice(last, m.index) + m[1], h("i", {}, m[2])); last = m.index + m[0].length; }
    return [...out, x.slice(last)];
  };
  const paragraph = p => h("p", {}, p.split(/(\*\*[^*]+\*\*|\[[^\]]+\](?!\())/).filter(Boolean).flatMap(x => x.startsWith("**") ? h("b", {}, italic(x.slice(2, -2))) : x.startsWith("[") ? h("mark", {}, italic(x)) : italic(x)));
  const box = h("div", { class: "r-text" + (st.allMethods ? " all" : "") }, text.split(/\n\s*\n/).map(x => paragraph(x.replace(/\n/g, " "))));
  const more = h("button", { class: "linkish", "data-k": "methods-more", "aria-expanded": String(!!st.allMethods), onclick: () => {
    st.allMethods = !st.allMethods;
    box.classList.toggle("all", st.allMethods);
    more.textContent = st.allMethods ? "Show less" : "Show more";
    more.setAttribute("aria-expanded", String(st.allMethods));
  } }, st.allMethods ? "Show less" : "Show more");
  return h("section", { class: "r-meth" },
    h("div", { class: "r-top" }, h("h3", {}, "Methods draft"),
      h("button", { class: "btn sm", "data-k": "methods-copy", onclick: () => copyText(plain, "Methods draft copied. Fill in the [brackets].", `Could not copy. Select the text and press ${MOD}+C.`) }, icon("copy", 15), "Copy")),
    box, more);
}

// The scoring criteria card: what the scorer answers, then whether they are recorded or locked.
function formFact(f) {
  const parts = [`a call (${f.calls} choices)`];
  if (f.neuron_questions) parts.push(plural(f.neuron_questions, "question"));
  const ask = `Each neuron: ${parts.join(" and ")}` + (f.side_questions ? `. Each side: ${plural(f.side_questions, "question")}` : "")
    + (f.animal_questions ? `. Each animal: ${plural(f.animal_questions, "question")}` : "") + ".";
  const status = f.changed_after_lock ? " Changed after scoring began: no planned test runs until they are changed back."
    : f.locked ? " Locked."
    : f.recorded ? "" : " Check them, then click Save.";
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
  // images were added after Unblind, or the blind set was built again: the project is scored blind once more, and Browse is off. The
  // results, which are by genotype, wait for the next Unblind
  const again = !!p.blind_again;
  const s1 = stepRunning("scan") ? "running" : msScan || fsScan ? "next" : scanned ? "done" : "next";
  const sF = f?.changed_after_lock ? "changed" : formDone ? "done" : scanned ? "next" : "wait";
  const s2 = building ? "running" : msBuild || fsBuild ? "next" : built ? "done" : scanned && formDone && !msScan && !fsScan ? "next" : "wait";
  // after Unblind scoring stays possible, but it is not the next step: those scores are not blind (Holman 2015)
  // criteria nobody has looked at come first: they lock at the first score (a set built by an early version, or by the command line)
  const s3 = building ? "wait" : built ? (allScored ? "done" : ms || fs || sF === "next" ? "wait" : p.unblinded && !again ? "open" : "next") : "wait";
  const s4 = stepRunning("unblind") ? "running" : p.unblinded && !again ? "done" : allScored ? "next" : "wait";

  // one button for each step, in one column; what else can be done there stands under its words
  const firstFolders = needFolders && !p.scoring_started;
  const step = [
    stepCard(1, s1, ["Scan data", wsHelp(h, "scan", "Scan data")], "Find every image in your folders.",
      needFolders && !missing.length ? "First say where your images are and how their names show the genotype."
        : scanned ? scanFact(p, built) : null,
      [firstFolders ? h("button", { class: "primary", "data-k": "folders", disabled: busy, onclick: () => openProjectSettings("folders") }, "Set image folders")
        : h("button", { class: s1 === "next" && !needFolders ? "primary" : "btn", "data-k": "step1", disabled: busy || !ok || needFolders, onclick: scan },
          scanned ? "Scan again" : "Scan data")],
      missing.length && s1 !== "running" ? warnNote(missingText(missing))
        : msScan && scanned && s1 !== "running" ? warnNote("The markers changed. Scan again to find their channels.")
        : fsScan && scanned && s1 !== "running" ? warnNote("The image folders or rules changed. Scan again to use them.")
        : p.rule_warnings?.length && s1 !== "running" ? h("div", {}, firstFour(p.rule_warnings, w => warnNote(w))) : null,
      // for a new microscope, before the blind set exists; the command works at any time
      built ? null : h("button", { class: "linkish", "data-k": "checkReading", title: "What wormscore reads from one file, to compare with the microscope software",
        onclick: checkReading }, "Check the reading")),
    stepCard(2, sF, ["Set scoring criteria", wsHelp(h, "criteria", "scoring criteria")], "Choose the calls and questions, and what counts as a defect.",
      f ? formFact(f) : null,
      [h("button", { class: sF === "next" ? "primary" : "btn", "data-k": "form", disabled: busy || !ok, onclick: () => openProjectSettings("form") },
        f?.locked ? "View criteria" : formDone ? "Edit criteria" : "Set criteria")]),
    stepCard(3, s2, ["Build blind set", wsHelp(h, "blind_set", "a blind set")], "Give every image a random code.",
      building ? "Building..." : built ? `${plural(p.coded, "image")} coded${p.repeats ? `, ${p.repeats} of them ${p.repeats === 1 ? "a hidden repeat" : "hidden repeats"}` : ""}.`
          + (p.uncoded ? ` New images were found: ${p.scoring_started ? "Add or rebuild" : "Rebuild"} gives them a code.` : "") : null,
      [h("button", { class: s2 === "next" ? "primary" : "btn", "data-k": "step2", disabled: busy || !ok || !scanned, onclick: build,
         title: !scanned ? "Scan data first." : null },
        !built ? "Build blind set" : p.scoring_started ? "Add or rebuild" : "Rebuild")],
      msBuild && built && !building ? warnNote("The markers changed. Rebuild, keeping the current codes, to use them.")
        : fsBuild && built && !building ? warnNote("The image folders or rules changed. Rebuild to use them.")
        : sc.length && built && !building ? scanNote(sc) : null),
    stepCard(4, s3, ["Score", wsHelp(h, "score", "Score")], p.unblinded
        ? "The genotypes have been revealed. Scores you save from now on are marked as not blind; report them separately."
        : "Score each coded image. File names and genotypes stay hidden.",
      building ? "Available when the blind set is built." : p.unsaved?.length || p.begun?.length
        ? [p.unsaved?.length ? `${plural(p.unsaved.length, "image")} with changes that were never saved.` : "",
           p.begun?.length ? `${plural(p.begun.length, "image")} with answers that were never saved.` : ""].filter(Boolean).join(" ")
        : allScored && !p.unblinded ? `Every image is scored.` : null,
      [h("button", { class: s3 === "next" ? "primary" : "btn", "data-k": "step3", disabled: busy || !built, onclick: score,
         title: !built && !building ? "Build the blind set first."
           : p.unblinded ? "Scores saved now are marked as not blind" : null },
        allScored ? "Open scoring" : p.scored ? "Continue scoring" : "Start scoring")],
      p.answers_left?.length && (!p.unblinded || again) ? warnNote(`Images were scored with ${listed(p.answers_left)}, which the criteria no longer have. `
        + "Score them again, or change the criteria back.") : null),
    stepCard(5, s4, ["Unblind", wsHelp(h, "unblind", "Unblind")], again ? "The results so far are in outputs\\unblinded. They stand here again after the next Unblind."
        : p.unblinded || s4 === "next" ? "Reveal the genotypes and write the results. Do this when scoring is finished."
        : built ? null : "Reveal the genotypes and write the results.",
      p.unblinded && !again ? "Results are in outputs\\unblinded." : null,
      again ? [h("button", { class: s4 === "next" ? "primary" : "btn", "data-k": "step4", disabled: busy || !p.scored, title: AGAIN, onclick: () => unblind(true) }, "Unblind again")]
        : p.unblinded
        ? [p.results && !busy ? null : h("button", { class: p.results ? "btn" : "primary", "data-k": "results", onclick: () => act("/api/open", { what: "results" }) }, "Open results folder"),     // else at the top
           p.results ? null : h("button", { class: "btn", "data-k": "step4", disabled: busy || !built || !p.scored, title: AGAIN, onclick: () => unblind(true) }, "Unblind again")]
        : [h("button", { class: s4 === "next" && st.finished ? "primary" : "btn", "data-k": "step4", disabled: busy || !built || !p.scored || !st.finished,
             title: !built ? "Build the blind set first." : !p.scored ? "Score at least one image first."
               : !st.finished ? "Tick I have finished scoring first." : null,
             onclick: () => unblind() }, "Unblind")], null,
      p.unblinded || !built ? null : h("label", { class: "check" },
        h("input", { type: "checkbox", "data-k": "finished", checked: st.finished && !!p.scored, disabled: !p.scored, title: p.scored ? null : "Score at least one image first.", onchange: e => { st.finished = e.target.checked; render(); } }),
        "I have finished scoring"))];
  const steps = h("ol", { class: "steps" }, step);
  // a finished study: its results are the page, and the five steps one line that opens
  const done = p.unblinded && p.results && !busy && !again, quietSteps = done && [s1, sF, s2, s4].every(s => s === "done") && !step.some(x => x.querySelector(".warn-note"));

  const quiet = (k, name, words, more) => h("button", { class: `ghost${more?.cls || ""}`, "data-k": k, ...more?.attrs, onclick: more.onclick }, icon(name, 16), words);
  const tools = [
    quiet("folder", "folder", "Open folder", { attrs: { disabled: !p.exists }, onclick: () => act("/api/open", { what: "folder" }) }),
    p.browse && p.browse !== "none" ? quiet("browse", p.browse === "locked" ? "lock" : "image", "Browse images", { cls: p.browse === "locked" ? " locked" : "", onclick: browse,
      attrs: { disabled: busy || !ok, title: p.browse === "locked" ? "Off while this project is being scored blind. It opens again after Unblind."
        : p.browse === "after" ? "Look up a code with its genotype and file" : "See each image with its file name and genotype, without scoring" } }) : null,
    quiet("settings", "pref", "Project settings", { attrs: { disabled: !p.has_config || busy }, onclick: () => openProjectSettings() })];

  main.replaceChildren(h("div", { class: "wrap" },
    h("header", { class: "p-head" },
      h("div", { class: "p-name" }, h("h2", { title: p.name || null }, p.name || "Project"), h("div", { class: "p-path", title: p.path }, shortPath(p.path))),
      h("div", { class: "p-tools" }, tools)),
    !p.has_config && !busy ? topNote("This folder has no config.json. Open another project or make a new one.") : null,
    p.config_error ? topNote("config.json needs a fix before the next step:\n" + p.config_error) : null,
    busy && !runningHere ? h("div", { class: "note" }, `"${job.title}" is running for another project.`) : null,
    activity(job),
    done ? h("div", { class: "stat done" }, h("div", { class: "stat-top" },
        h("p", {}, `${p.results.scored} of ${p.results.coded} images were scored`
          + (p.results.repeats ? `, ${p.results.repeats} of them ${p.results.repeats === 1 ? "a hidden repeat" : "hidden repeats"}` : "")
          + (p.unusable ? `; ${p.unusable} ${p.unusable === 1 ? "was" : "were"} marked not usable and left out.` : ".")),
        h("div", { class: "stat-act" },
          h("button", { class: "ghost", "data-k": "step4", disabled: busy || !built || !p.scored, title: AGAIN, onclick: () => unblind(true) }, icon("again", 16), "Unblind again"),
          h("button", { class: "primary", "data-k": "results-top", title: "The folder with the full tables and the draft Methods text", onclick: () => act("/api/open", { what: "results" }) }, "Open results folder"))))
      : built && !building && p.coded ? h("div", { class: "stat" }, h("div", { class: "stat-top" },
          h("p", {}, h("span", {}, "Scored "), `${p.scored} of ${p.coded}`),
          p.scored && !p.unblinded ? h("button", { class: "ghost", "data-k": "interim", disabled: busy,
            title: "Totals of your answers so far, all images together. log.md records that you looked.", onclick: interimReport }, icon("totals", 16), "Interim totals") : null),
        h("div", { class: "mini" }, h("div", { style: `width:${Math.min(100, 100 * p.scored / p.coded)}%` }))) : null,
    quietSteps ? h("details", { class: "five", open: st.showSteps ? true : null, ontoggle: e => { st.showSteps = e.target.open; } },
      h("summary", {}, h("span", { class: "f5" }, ["Scan data", "Set scoring criteria", "Build blind set", "Score", "Unblind"].map(x => h("span", {}, x === "Score" && s3 !== "done" ? null : icon("check", 14), x))),      // no tick while images are left to score
        h("span", { class: "f-more" }, "Steps")), steps) : done ? null : steps,
    done ? resultsCard(p) : null,
    done && !quietSteps ? steps : null,
    optional(p, busy, built && !building)));
}
const AGAIN = "Run the results again, for example after more images were scored";

// What a study can also have. Quieter than the steps, one row each; a row that has something to show opens by itself.
function optional(p, busy, built) {
  const rows = [built ? secondScorerCard(p, busy) : null, built && p.practice ? practiceCard(p, busy) : null, p.autofluor ? autofluorCard(p, busy) : null,
    p.flat_field && p.scanned !== null && (p.flat_field.on || !p.flat_field.locked) ? flatFieldCard(p, busy) : null,
    p.bleed && p.scanned !== null ? bleedCard(p, busy) : null].filter(Boolean);
  return rows.length ? h("section", { class: "opt", "aria-label": "Optional" }, h("h3", {}, "Optional"), rows) : null;
}
// One of them: its name, what it is for, what can be pressed, and under it what it has given so far.
function optRow(title, help, desc, acts, ...under) {
  return h("div", { class: "extra" }, h("div", { class: "s-title" }, title, help), h("div", { class: "s-desc" }, desc), h("div", { class: "x-act" }, acts),
    under.some(Boolean) ? h("div", { class: "x-under" }, under) : null);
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
  // the build's own last line, in the page's words: "10 images in blind/ (OME-TIFF (instrument not named): 10); 0 excluded."
  // the last line of Unblind is one of the many of summary.txt ("OME-TIFF (instrument not named) | mutant: sure 10")
  const last = done && job.title === "Unblind" && job.outcome === "done" ? "Results are in outputs\\unblinded." : ([...st.log].reverse().find(l => l.trim() && !l.startsWith("---") && !shown.includes(l) && !over(l)) || "")
    .replace(/^(\d+) images in blind\/.*; (\d+) excluded\.$/, (all, a, b) => { const r = +(/ plus (\d+) hidden repeats/.exec(all)?.[1] || 0);
      return `${plural(+a, "image")}${r ? ` and ${plural(r, "hidden repeat")}` : ""} coded, ${b} left out.`; });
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
    h("div", { class: "a-head" }, h("span", { class: "a-title" }, `Last step: ${job.title}`), h("div", { class: "a-last", title: last }, wsGeno.nodes(h, last)),
      h("span", { class: "a-meta" }, meta), logBtn), logBox);
  return h("section", { class: "activity" + cls },
    h("div", { class: "a-head" }, h("span", { class: "a-title" }, job.running ? job.title : `Last step: ${job.title}`),
      h("span", { class: "a-meta" }, meta)),
    h("div", { class: "bar" + (indet ? " indet" : "") }, h("div", { style: `transform:scaleX(${width / 100})` })),
    warns.length ? null : h("div", { class: "a-last", title: last }, wsGeno.nodes(h, last)),
    warns.length ? h("ul", { class: "warn-list" }, warns.slice(0, 3).map(w => h("li", {}, warnNote(wsGeno.nodes(h, w)))),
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
  const lastEl = sec.querySelector(".a-last");
  if (lastEl && lastEl.textContent !== last) { lastEl.replaceChildren(...wsGeno.nodes(h, last)); lastEl.title = last; }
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
    !s.imported && s.folder_found ? h("button", { class: "linkish", "data-k": `pk:${s.id}`,
      title: "Zip this folder and send it to the second scorer",
      onclick: () => act("/api/open", { what: "package", id: s.id }) }, "Open package folder") : null));
  return optRow("Second scorer", wsHelp(h, "second_scorer", "a second scorer"), "Someone else scores a share of the images on their own.",
    [list.length ? h("button", { class: "ghost", "data-k": "pk-import", disabled: busy, onclick: importScores }, "Import scores") : null,
      h("button", { class: "ghost", "data-k": "pk-make", disabled: busy, onclick: makePackage }, "Create package")],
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
  const asked = ask("Create a package for a second scorer", body, [{ value: true, label: "Choose folder" }], "Cancel", {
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
    [{ value: true, label: "Choose folder" }]);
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
      ...(r.judged ? row("Defect call in", `${r.affected} of ${r.judged} images (${r.affected_pct}%)`) : []),
      ...(r.usable ? row("Confidence", list(r.confidence)) : []),
      ...(d ? row("First half, second half", `${d.first}% and ${d.second}% with a defect call`) : []),
      ...(r.minutes_per_image !== null ? row("Pace", `${r.minutes_per_image < 1 && r.seconds_per_image ? `${r.seconds_per_image} s` : `${r.minutes_per_image} min`} per image`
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
  return optRow("Bleed-through check", wsHelp(h, "bleed", "bleed-through"), `Image animals with one marker only, at this project's settings, and choose their folder. `
      + `${p.identity_label}-only controls matter most: their light would add to the measured ${p.marker_label}.`,
    kinds.map(([k, label]) => h("button", { class: "ghost", "data-k": `bleed-${k}`, disabled: busy,
      onclick: () => { st.log = []; st.since = 0; st.showLog = false; act("/api/bleed", { kind: k }); } }, `${label} controls`)),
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
  return optRow("Flat-field correction", wsHelp(h, "flat_field", "flat-field correction"), on ? "On. Build corrects the reporter in every image before it is shown or measured."
      : "Image a uniform fluorescent slide in each imaging session, at this project's settings. "
        + "The light is then evened out across the field and between sessions before you score.",
    [on ? h("button", { class: "ghost", "data-k": "ff-sessions", disabled: busy, onclick: () => flatFieldSessions(p) }, "Sessions")
      : h("button", { class: "ghost", "data-k": "ff-set", disabled: busy || !!ff.locked, title: ff.locked || null, onclick: () => flatFieldDialog(p) }, "Add slide images")],
    row, warn ? warnNote(warn, { title: "Listed in key.csv, column flat_field" }) : null);
}

// With the correction on: add slide images for later days (allowed after scoring began: nothing
// already coded changes); start again or turn off only before scoring (either would change scored images).
async function flatFieldSessions(p) {
  const ff = p.flat_field;
  const choices = [{ value: "add", label: "Add slide images",
    desc: ff.locked ? "For images you add later. Coded images stay as they were scored."
      : "For days imaged since. Sessions already in use do not change." }];
  if (!ff.locked) choices.push(
    { value: "change", label: "Start over with new slide images", desc: "Replaces every session. The blind set is rebuilt with the same codes." },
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
  const go = await ask("Flat-field correction", body, [{ value: true, label: "Choose folder" }], "Cancel", {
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
  return optRow("Gut autofluorescence", wsHelp(h, "autofluor", "the gut autofluorescence check"), `Gut granules glow in every channel; the reporter does not. Each outline is also measured `
      + `in the ${af.channel} channel, which the project does not use. It should carry no label.`,
    [h("button", { class: "ghost", "data-k": "af-check", disabled: busy,
      onclick: () => { st.log = []; st.since = 0; st.showLog = false; act("/api/autofluor", {}); } }, r ? "Check again" : "Check outlines")],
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
  return optRow("Practice set", wsHelp(h, "practice", "a practice set"), p.unblinded
      ? "Train a new scorer with some of these images, using your saved answers as the key."
      : "Scored a practice set before this project? Record it, and the Methods draft says so.",
    [p.unblinded ? h("button", { class: "ghost", "data-k": "pr-make", disabled: busy, onclick: makePracticeSet }, "Create practice set")
      : h("button", { class: "ghost", "data-k": "pr-add", disabled: busy, onclick: addPracticeResult }, "Add a practice result")],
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
  const go = await ask("Create a practice set", body, [{ value: true, label: "Choose folder" }], "Cancel", {
    check: () => { const v = Number(n.value); return Number.isInteger(v) && v >= 1 && v <= 500 ? null : "Choose 1 to 500 images."; } });
  if (!go) return;
  st.log = []; st.since = 0; st.showLog = false;
  act("/api/practice", { action: "make", n: Number(n.value), sure_only: sure.checked });
}

async function addPracticeResult() {
  const go = await ask("Add a practice result",
    "Choose the practice set folder you scored. wormscore compares your answers with its answer key again and "
    + "writes the result to log.md; the Methods draft then says you practised.",
    [{ value: true, label: "Choose folder" }]);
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
    h("header", { class: "p-head" },
      h("div", { class: "p-name" }, h("h2", { title: p.name || null }, p.name || "Practice set"), h("div", { class: "p-path" }, breakable(p.path))),
      h("div", { class: "p-tools" },
        h("button", { class: "ghost", "data-k": "folder", disabled: !p.exists, onclick: () => act("/api/open", { what: "folder" }) }, icon("folder", 16), "Open folder"))),
    all ? null : h("div", { class: "note" }, h("b", {}, "Practice set"),
      h("span", {}, "Score every image on your own. When all are scored, your answers are compared with the answer key here.")),
    r.error ? topNote(r.error) : null,
    p.config_error ? topNote("config.json needs a fix:\n" + p.config_error) : null,
    activity(job),
    total ? countOf(scored, total) : null,
    compare,
    h("ol", { class: "steps" },
      stepCard(1, all ? "done" : "next", "Score", "Score each coded image.",
        all ? `All ${total} scored.` : null,
        [h("button", { class: all ? "btn" : "primary", "data-k": "step3", disabled: busy || !total, onclick: score },
          all ? "Open scoring" : scored ? "Continue scoring" : "Start scoring")])));
}

// A second scorer's own view of a package: only Score, and how to send it back.
const countOf = (n, of) => h("div", { class: "stat" }, h("div", { class: "stat-top" }, h("p", {}, h("span", {}, "Scored "), `${n} of ${of}`)),
  h("div", { class: "mini" }, h("div", { style: `width:${Math.min(100, 100 * n / of)}%` })));
function packageView(p, job) {
  if (p.package?.practice) return practiceView(p, job);
  const busy = job.running;
  const all = p.coded > 0 && p.scored >= p.coded;
  return h("div", { class: "wrap" },
    h("header", { class: "p-head" },
      h("div", { class: "p-name" }, h("h2", { title: p.name || null }, p.name || "Package"), h("div", { class: "p-path" }, breakable(p.path))),
      h("div", { class: "p-tools" },
        h("button", { class: "ghost", "data-k": "folder", disabled: !p.exists, onclick: () => act("/api/open", { what: "folder" }) }, icon("folder", 16), "Open folder"))),
    h("div", { class: "note" }, h("b", {}, `Second-scorer package for ${p.package.scorer}`),
      h("span", {}, "Score every image on your own, without asking how anyone else scored it. When you have finished, "
        + "zip this whole folder and send it back to the person who gave it to you. Do not rename or change its files.")),
    p.config_error ? topNote("config.json needs a fix:\n" + p.config_error) : null,
    activity(job),
    p.coded ? countOf(p.scored, p.coded) : null,
    h("ol", { class: "steps" },
      stepCard(1, all ? "done" : "next", "Score", "Score each coded image in the scoring window. This package has no file names or genotypes.",
        all ? `All ${p.coded} scored. Zip this folder and send it back.` : null,
        [h("button", { class: all ? "btn" : "primary", "data-k": "step3", disabled: busy || !p.coded, onclick: score },
          p.scored ? "Continue scoring" : "Start scoring")])));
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

  const move = arr => (from, to) => {
    for (const xs of arr === m.neurons && m.neurons_from ? [arr, m.neurons_from] : [arr]) moveIn(xs, from, to);
    drawAll();
  };
  // confirm(j): a question to ask before removing row j (a filled-in question), or null to remove at once.
  const dots = (list, arr, j, what) => off ? null : grip(list, j, arr.length, what, move(arr));
  const remove = (arr, j, what, min = 0, confirm = null) => off ? null :
    h("button", { type: "button", class: "ghost icon sm it-x", title: arr.length <= min ? `At least ${min === 1 ? "one" : "two"}` : "Remove", "aria-label": `Remove ${what}`, disabled: arr.length <= min,
      onclick: async e => {
        if (halfOfDouble(e)) return;
        const q = confirm?.(j);
        if (q && !(await ask(q.title, q.body, [{ value: true, label: "Remove", plain: true }]))) return;
        arr.splice(j, 1);
        if (arr === m.neurons) m.neurons_from?.splice(j, 1);
        removedRow = true;
        removedAt = performance.now();
        drawAll();
      } }, icon("close", 14));
  const confirmQuestion = j => m.questions[j].label.trim() ? {
    title: `Remove question ${j + 1}?`,
    body: `“${m.questions[j].label.trim()}” and its answers and analysis settings are removed from the criteria. `
      + "Nothing is saved until you click Save; Cancel at the bottom keeps the criteria as they were.",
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
  const imageButton = tok => [...edit.querySelectorAll(".it-pic, .sf-add-img")].find(b => b.wsTok === tok);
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
  // the picture of an answer, large, in the middle of the window
  const picture = async (name, tok, get, put) => {
    const d = get();
    const go = await ask(name, h("div", { class: "pic-big" }, h("img", { src: "/" + d.image, alt: `Reference image: ${name}` }), d.text ? h("p", {}, d.text) : null,
      h("p", { class: "f-help" }, "The scorer compares its shape and place. Its brightness depends on how the file was saved.")),
      off ? [] : [{ value: "gone", label: "Remove", plain: true }, { value: "other", label: "Choose another", plain: true }], "Close", { wide: true });
    if (go === "other") addImage(tok, put);
    if (go !== "gone") return;
    put({ image: "" });
    drawAll();
    imageButton(tok)?.focus();
  };
  // what an answer looks like, beside its name, and at its end a small picture. A row is one line high whatever stands in it: a long text ends in "...",
  // and while it is written its box opens over the rows below. The preview has all of it, as the scorer sees it.
  const close = el => { el.parentElement.classList.remove("open"); el.style.height = ""; el.scrollTop = 0; };
  const open = el => {
    el.parentElement.classList.add("open");
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight + 2}px`;
  };
  const looks = (what, name, tok, get, put) => {
    const d = get();
    if (off && !d.text && !d.image) return h("div", { class: "it-def" });
    const line = h("span", { class: "it-line", "aria-hidden": "true" }, d.text || "");
    return h("div", { class: "it-def" },
      h("textarea", { class: "f-input grow", rows: 1, disabled: off, placeholder: "Optional", "aria-label": `${what}: definition`, maxlength: 300, title: d.text || null,
        onkeydown: e => { if (e.key === "Enter") e.preventDefault(); },
        onfocus: e => { const box = e.target; open(box); if (!box.selectionEnd) box.setSelectionRange(box.value.length, box.value.length); },
        onblur: e => close(e.target),
        oninput: e => {
          const box = e.target;
          if (box.value.includes("\n")) box.value = box.value.replace(/\s*\n\s*/g, " ");
          put({ text: box.value });
          line.textContent = box.title = box.value;
          if (box === document.activeElement) open(box);
          drawPreview();
        } }, d.text || ""), line,
      d.image ? Object.assign(h("button", { type: "button", class: "it-pic", title: "Show the picture", "aria-label": `Show the reference image for ${what}`,
          onclick: () => picture(name() || what, tok, get, put) }, h("img", { src: "/" + d.image, alt: "" })), { wsTok: tok })
        : off ? null : Object.assign(h("button", { type: "button", class: "ghost icon sm sf-add-img", title: adding.has(tok) ? "Adding..." : "Add a picture of it: a PNG or JPEG from outside this blind set",
          "aria-label": `Add a reference image for ${what}`, disabled: adding.has(tok), onclick: () => addImage(tok, put) }, icon("image", 16)), { wsTok: tok }));
  };
  const callLooks = (c, j) => looks(`Call ${j + 1}`, () => c.text, token(c), () => ({ text: c.def || "", image: c.image || "" }),
    p => { if ("text" in p) c.def = p.text; if ("image" in p) c.image = p.image; });
  // called by its place, not by its name: a name that is being changed can't be found again when the page is drawn anew
  const answerLooks = (q, j, a, i) => looks(`Question ${j + 1}, answer ${i + 1}`, () => a, token(q, a), () => (q.defs ||= {})[a] || { text: "", image: "" },
    p => { q.defs ||= {}; q.defs[a] = { text: "", image: "", ...q.defs[a], ...p }; });
  // a renamed answer keeps its definition
  const renameDef = (q, from, to) => {
    if (!q.defs || from === to || !q.defs[from] || q.defs[to]) return;
    q.defs[to] = q.defs[from];
    delete q.defs[from];
  };

  const howToTell = () => m.neurons.length === 2 && m.neurons.every(n => n.trim())
    ? `How to tell ${m.neurons[0].trim()} from ${m.neurons[1].trim()} (optional)` : "How to tell the neurons apart (optional)";
  const neuronsCard = () => h("div", { class: "s-card sf-card" },
    h("div", { class: "f-label" }, "Neurons in each image"),
    h("div", { class: "f-help" }, "Each one gets its own call and questions, in this order."),
    h("div", { class: "its its-names", "data-list": "neurons" }, m.neurons.map((n, j) => h("div", { class: "it", "data-row": "" },
      dots("neurons", m.neurons, j, `neuron ${j + 1}`),
      text(n, v => { m.neurons[j] = v; const l = edit.querySelector("label[for=sfOrder]"); if (l) l.textContent = howToTell(); }, { class: "f-input it-name", "aria-label": `Neuron ${j + 1} name` }),
      remove(m.neurons, j, `neuron ${j + 1}`, 1)))),
    off || m.neurons.length >= 8 ? null : h("button", { class: "btn subtle add",
      onclick: () => { m.neurons.push(`Neuron ${m.neurons.length + 1}`); m.neurons_from?.push(null); drawAll(); } }, "Add neuron"),
    m.neurons.length > 1 ? [
      h("label", { class: "f-label", for: "sfOrder" }, howToTell()),
      h("div", { class: "f-help" }, "Shown while scoring. Go by position, not by brightness, and say which one it is when only one can be seen. Left empty, the results say that the "
        + "scorer chose the order."),
      text(m.order || "", v => { m.order = v; }, { id: "sfOrder", maxlength: 300, placeholder: "For example: Neuron 1 is the one nearer the nose" }),
    ] : null,
    check(m.sides, "Also ask which side each neuron is on (left / right)", v => { m.sides = v; }));

  const callsCard = () => h("div", { class: "s-card sf-card" },
    h("div", { class: "f-label" }, "Call for each neuron"),
    h("div", { class: "f-help" }, "The scorer chooses one of these for each neuron."),
    h("div", { class: "it-heads" }, h("span", {}, "Call"), h("span", {}, "Description"), h("span", {}, "Defect", wsHelp(h, "defect", "a defect"))),
    h("div", { class: "its its-calls", "data-list": "calls" }, m.calls.map((c, j) => h("div", { class: "it", "data-row": "" },
      dots("calls", m.calls, j, `call ${j + 1}`),
      text(c.text, v => {
        c.text = v;
        syncSkips();
      }, { class: "f-input it-name", "aria-label": `Call ${j + 1}`, placeholder: "Name", onchange: drawAllSoon }),
      callLooks(c, j),
      h("label", { class: "it-tick", title: "Counts as a defect in the results" }, h("input", { type: "checkbox", checked: c.defect, disabled: off, "aria-label": `Call ${j + 1} counts as a defect`,
        onchange: e => { c.defect = e.target.checked; drawAll(); } })),
      remove(m.calls, j, `call ${j + 1}`, 2)))),
    off ? null : h("button", { class: "btn subtle add", onclick: () => {
      m.calls.push({ text: "", defect: false, def: "", image: "" });
      drawAll();
      edit.querySelector(`[aria-label="Call ${m.calls.length}"]`)?.focus();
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
    return h("div", { class: "s-card sf-card sf-q", "data-row": "" },
      h("div", { class: "sf-row sf-q-head" }, dots("questions", m.questions, j, `question ${j + 1}`), h("span", { class: "sf-num" }, `${j + 1}`),
        text(q.label, v => { q.label = v; }, { placeholder: "The question, e.g. Axon reaches the nerve ring?", "aria-label": `Question ${j + 1}` }),
        remove(m.questions, j, `question ${j + 1}`, 0, confirmQuestion)),
      h("div", { class: "sf-grid" },
        ...row("Asked", radioRow(j, "Ask", "asked", ASK_NAMES, q.ask || "neuron",
          v => {
            q.ask = v;
            if (v !== "neuron") { q.skip_when = []; skipsOf(q).clear(); }      // only a neuron has a call to skip on
            if (v === "animal") q.rollup = "";
            else if (ranked && !q.rollup) q.rollup = ROLLUPS[q.type][0];
          })),
        ...row(["Answers", wsHelp(h, "answer_types", "the kind of answer")],
          radioRow(j, "Type", "answer type", Object.entries(TYPE_NAMES), q.type, t => setType(q, t)),
          q.type === "choice" ? text(q.options.join(", "), v => {
            const old = q.options, nu = splitList(v);
            nu.forEach((a, k) => { if (old[k] !== undefined && !nu.includes(old[k])) renameDef(q, old[k], a); });
            q.options = nu;
          },
            { placeholder: "Answers, separated by commas", "aria-label": `Question ${j + 1}: answers`,
              onchange: () => { q.defect = q.defect.filter(d => q.options.includes(d)); drawAllSoon(); } }) : null,
          q.type === "choice" && q.options.length && (!off || q.options.some(a => q.defs?.[a]?.text || q.defs?.[a]?.image)) ? h("div", { class: "sf-answers", role: "group", "aria-label": `Question ${j + 1}: definitions` },
            h("div", { class: "it-heads", "aria-hidden": "true" }, h("span", {}, "Answer"), h("span", {}, "Description")),
            h("div", { class: "its" }, q.options.map((a, i) => h("div", { class: "it" }, h("span", { class: "it-term" }, a), answerLooks(q, j, a, i))))) : null,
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
    h("div", { class: "it-heads", "aria-hidden": "true" }, h("span", {}), h("span", {}, "Level"), h("span", {}, "Description")),
    h("div", { class: "its its-levels", "data-list": `levels${j}` }, q.options.map((lv, k) => h("div", { class: "it", "data-row": "" },
      dots(`levels${j}`, q.options, k, `level ${k + 1}`),
      h("span", { class: "sf-end" }, k === 0 ? "best" : k === q.options.length - 1 ? "worst" : ""),
      text(lv, v => { renameDef(q, q.options[k], v.trim()); q.options[k] = v.trim(); },
        { class: "f-input it-name", "aria-label": `Question ${j + 1}: level ${k + 1}`, placeholder: "Name", onchange: drawAllSoon }),
      looks(`Question ${j + 1}, level ${k + 1}`, () => q.options[k], token(q, lv), () => (q.defs ||= {})[q.options[k]] || { text: "", image: "" },
        p => { q.defs ||= {}; q.defs[q.options[k]] = { text: "", image: "", ...q.defs[q.options[k]], ...p }; }),
      remove(q.options, k, `level ${k + 1}`, 2)))),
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
      m.questions.length ? h("div", { class: "sf-qs", "data-list": "questions" }, m.questions.map(questionCard)) : h("div", { class: "f-help sf-none" }, "None. The call is the only answer for each neuron."),
      nNeuron > info.warn_questions ? h("div", { class: "pv warn" },
        `${nNeuron} questions per neuron. More than ${info.warn_questions} makes scoring slower and less consistent.`) : null,
      off || [nNeuron, nSide, nAnimal].every(n => n >= info.max_questions) ? null : h("button", { class: "btn subtle add", onclick: () => {
        // nothing to ask about a neuron that is not there; a word that does not say so is not guessed at
        const gone = m.calls.filter(c => wsForm.nothingThere(c.text));
        const ask = nNeuron < info.max_questions ? "neuron" : nSide < info.max_questions ? "side" : "animal";
        m.questions.push({ id: null, label: "", type: "yesno", ask,
          options: [], count: null, cant_tell: "can't tell", defect: ["no"], required: true, defs: {},
          skip_when: ask === "neuron" ? gone.map(c => c.text) : [], outcome: "", rollup: "", cutoff: "" });
        skips.set(m.questions.at(-1), new Set(ask === "neuron" ? gone : []));
        drawAll();
        $$(".sf-q").at(-1)?.querySelector("input")?.focus();
      } }, "Add question"));
  };

  const resultsCard = () => {
    const names = outcomes();
    if (m.primary && m.primary !== "calls" && !names.includes(m.primary)) m.primary = "";
    return h("div", { class: "s-card sf-card" },
      h("div", { class: "f-label" }, h("label", { for: "sfPrimary" }, "Primary outcome"), wsHelp(h, "primary_outcome", "the primary outcome")),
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
    const go = await ask("Export the scoring criteria", body, [{ value: true, label: "Choose folder" }], "Cancel",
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
            "This replaces the criteria below. Nothing is saved until you click Save."].filter(Boolean).join("\n"),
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
    const id = await ask("Start from a template", "This replaces the criteria below. Nothing is saved until you click Save.",
      info.presets.map(p => ({ value: p.id, label: p.title, desc: p.desc + (p.source ? ` After ${p.source}.` : "") })));
    if (!id) return;
    try { Object.assign(m, (await api("/api/project-settings", { action: "preset", preset: id })).model, { neurons_from: null }); drawAll(); }
    catch (e) { toast(e.message); }
  };
  const start = () => h("div", { class: "sf-start" },
    off ? null : h("button", { class: "btn", onclick: template }, "Start from a template"),
    h("span", { class: "sf-share" },
      off ? null : h("button", { class: "btn subtle", title: "Use criteria exported from another project or lab", onclick: importCriteria }, "Import criteria"),
      h("button", { class: "btn subtle", title: "Save these criteria as one file to share", onclick: exportCriteria }, "Export criteria")),
    m.source ? h("div", { class: "f-help sf-source" }, `From “${m.source.name}”${m.source.version ? ` version ${m.source.version}` : ""}`
      + (m.source.citation ? ` (${m.source.citation})` : "") + ". Changes are fine; the Methods draft then says they were adapted.") : null);

  const more = () => prev.classList.toggle("more", prev.scrollHeight - prev.scrollTop - prev.clientHeight > 12);
  prev.addEventListener("scroll", more, { passive: true });
  new ResizeObserver(more).observe(prev);
  const drawPreview = () => {
    const sc = formForPreview(m);
    const f = h("form", { class: "sf-form qs", "aria-label": "Preview of the scoring panel", onsubmit: e => e.preventDefault(),
      onchange: e => { if (/^n\d+_call$/.test(e.target.name)) wsForm.syncSkips(f, sc); } },
      sc.rules.length ? h("ul", { class: "sf-rules" }, sc.rules.map(r => h("li", {}, wsGeno.nodes(h, r)))) : null,
      sc.count_question.options.length ? h("div", { class: `qset radio-set${wsForm.fits(sc.count_question.options)}`, role: "radiogroup", "aria-label": sc.count_question.label },
        h("div", { class: "qname" }, sc.count_question.label),
        h("div", { class: "opts" }, wsForm.radios(h, "cells_seen", sc.count_question.options))) : null,
      ...wsForm.meanings(h, sc, { open: true }), ...wsForm.order(h, sc), ...wsForm.neurons(h, sc), ...wsForm.sides(h, sc), ...wsForm.animal(h, sc));
    wsForm.takeBack(f);          // as on the scoring page: an answer pressed again is taken back
    wsForm.syncSkips(f, sc);
    requestAnimationFrame(more);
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
      h("span", {}, `${info.locked} ${st.data.project?.form?.changed_after_lock ? "They were changed after scoring began, so no planned test runs until they are changed back."
        : "They were recorded in log.md and are what unblinding checks."} To change them, start a new blind set`
        + (info.can_unlock ? ", or " : "."),
        info.can_unlock ? h("button", { class: "linkish", "data-k": "sfUnlock", onclick: unlock }, "change them anyway") : null)) : null,
    info.locked && !off ? topNote(`Unlocked for this save (reason: \u201c${reason}\u201d). Saving writes the change and the reason to log.md; a change beyond wording stops the planned tests.`) : null,
    info.readonly && !info.locked ? topNote(`These criteria use a setting the builder cannot show (${info.readonly}). `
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

// Beside each image folder: what its rules make of the images. The numbers of the last scan, or before a scan the files' names.
const NO_FOLDER = "The number of images per genotype appears here once you choose the folder.";
const HIDDEN = "How many images this folder holds and how the rules sort them is hidden while you score blind.";
const HALF_FILLED = "Fill in every name, folder and rule to see the counts.";

function previewText(pv, scanned, src) {
  const said = (...xs) => h("p", {}, ...xs), head = h("h5", {}, "Images per genotype");
  if (src && !String(src.path || "").trim()) return ["", [head, said(NO_FOLDER)]];
  // the box stands there from the start: it came in beside the rules up to a second after the page had opened
  if (!pv) return ["", [head, said(st.data?.project?.browse === "locked" ? HIDDEN : "Loading...")]];
  if (!pv.folder_found) return ["warn", [head, said("Folder not found. Check the path or choose it with Browse.")]];
  // another project scores these images blind: their names would tell what it hides
  if (pv.blind_in) return ["", [head, said(`These images are being scored blind in \u201c${pv.blind_in}\u201d, so their names are not counted here.`)]];
  // between Build blind set and Unblind a count would tell the genotype of images added since
  if (pv.blind) return ["", [head, said(HIDDEN)]];
  const byName = pv.images === null && pv.files !== undefined, total = byName ? pv.files : pv.images;
  if (!byName && (!scanned || pv.images === null)) return ["", [head, said("Not scanned with these settings yet. Save, then run Scan data to see how the rules sort the images.")]];
  // every genotype a rule names, also one that no image fits, then what no rule fits
  const rest = String(src?.default_genotype || "UNKNOWN").trim() || "UNKNOWN", all = new Map();
  for (const r of src?.genotypes || []) if (String(r.genotype || "").trim()) all.set(r.genotype.trim(), 0);
  all.delete(rest);
  for (const [g, n] of Object.entries(pv.genotypes).sort((a, b) => a[0].localeCompare(b[0]))) if (g !== rest) all.set(g, n);
  all.set(rest, pv.genotypes[rest] || 0);
  const unknown = pv.genotypes.UNKNOWN, wrong = (pv.warnings || []).filter(w => /^The genotype rule/.test(w));
  return [unknown || wrong.length ? "warn" : "ok", [head,
    said(byName ? `${pv.more ? "At least " : ""}${plural(total, "file")}, by their names. Not scanned with these settings yet.` : `${plural(total, "scanned image")}`),
    h("dl", { class: "cnt" }, [...all].map(([g, n]) => h("div", { class: !n ? "zero" : g === "UNKNOWN" ? "bad" : null },
      h("dt", {}, ...wsGeno.nodes(h, g)), " ", h("dd", {}, String(n)), h("div", { class: "cnt-bar" }, h("i", { style: `width:${total ? 100 * n / total : 0}%` }))))),
    pv.left_out ? said(`${pv.left_out} left out.`) : null, unknown ? said(`${unknown} match no rule.`) : null,
    ...wrong.map(w => said(w.replace(" in Project settings", "")))].filter(Boolean)];
}

// One line of the page: its words on the left, what is typed or chosen on the right, and a word of help under that.
const psLine = (label, id, ...body) => h("div", { class: "line" }, h(id ? "label" : "div", { class: "f-label", for: id || null }, label), h("div", { class: "v" }, body));
const psHelp = text => h("div", { class: "f-help" }, text);
// A part of the page: its name, and beside it that it is locked and the way to change it all the same.
const psPart = (id, name, lock, ...lines) => h("section", { class: "ps-part" },
  h("div", { class: "ps-h" }, h("h4", { id }, name), lock), lines);

// "Change" beside an image's genotype in Browse images: Project settings open with a rule for that file, the first of its folder's.
async function takeAsk(wish) {
  st.askTaken = wish.id;
  api("/api/asked", {}).catch(() => {});
  if (await canLeaveSettings()) openProjectSettings("folders", wish);
}

async function openProjectSettings(section, wish) {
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

  const showCounts = (all, wasScanned) => $$(".ps .pv").forEach((el, i) => {
    const [cls, nodes] = previewText(all[i], wasScanned, model.sources[i]);
    el.className = `pv ${cls}`;
    el.replaceChildren(...nodes);
  });
  const preview = (wait = 300) => {
    clearTimeout(pvTimer);
    err.hidden = true;           // the message was about the answers before this change
    pvTimer = setTimeout(async () => {
      // no folder anywhere yet: nothing to count, so do not ask the server
      if (model.sources.every(s => !String(s.path || "").trim())) {
        showCounts([], false);
        return;
      }
      try {
        const r = await api("/api/project-settings", { action: "preview", ...payload() });
        previews = r.sources;
        showCounts(previews, r.scanned);
      } catch {     // a half-filled row: old counts would mislead, so say why there are none
        $$(".ps .pv").forEach((el, i) => {
          const empty = !String(model.sources[i]?.path || "").trim();
          el.className = "pv";
          el.replaceChildren(h("h5", {}, "Images per genotype"), h("p", {}, empty ? NO_FOLDER : HALF_FILLED));
        });
      }
    }, wait);
  };
  const field = (obj, k, attrs = {}) => h("input", { type: "text", class: "f-input", value: obj[k] ?? "", autocomplete: "off",
    spellcheck: "false", ...attrs, oninput: e => { obj[k] = e.target.value; preview(); } });
  const removeBtn = (label, fn) => h("button", { class: "ghost icon rm", title: label, "aria-label": label,
    onclick: e => { if (halfOfDouble(e)) return; removedRow = true; removedAt = performance.now(); fn(); } }, icon("close", 14));

  const rules = (src, list, a, b, labels, off, last) => h("div", { class: "rules" + (last ? " ordered" : ""), "data-list": `rules${model.sources.indexOf(src)}${list}` },
    src[list].map((r, j) => h("div", { class: "rule", "data-row": "" },
      off || !last ? null : grip(`rules${model.sources.indexOf(src)}${list}`, j, src[list].length, `rule ${j + 1}`, (from, to) => { moveIn(src[list], from, to); draw(); preview(); }),
      field(r, a, { placeholder: labels[0], "aria-label": `${labels[0]}, rule ${j + 1}`, disabled: off }),
      h("span", { class: "arrow", "aria-hidden": "true" }, last ? "means" : "why"),
      field(r, b, { placeholder: labels[1], "aria-label": `${labels[1]}, rule ${j + 1}`, disabled: off }),
      off ? null : removeBtn(`Remove rule ${j + 1}`, () => { src[list].splice(j, 1); draw(); preview(); }))),
    last,
    off ? null : h("button", { class: "btn subtle add", onclick: () => { src[list].push({ [a]: "", [b]: "" }); draw(`${list}`); } }, labels[2]));

  // The analysis plan: who is compared with whom, hidden repeats, and the other planned tests
  // (1.15.0, 1.16.0). Recorded in log.md at each save, Build and the first score; locked from the first score.
  // Folders and rules after scoring began (1.21.2): a moved drive, a wrong genotype rule or a late exclusion
  // is allowed with a reason; each is recorded, and the results and Methods say so.
  const unlockFolders = async example => {
    const box = h("textarea", { id: "srcReason", class: "f-input", rows: 3, maxlength: 500,
      placeholder: typeof example === "string" ? example : "For example: the images moved to a new drive." });
    const one = typeof example === "string";
    const go = await ask(one ? "Give a file another genotype after scoring began?" : "Change the image folders after scoring began?", h("div", { class: "sf-unlock" },
      one ? null : h("p", {}, h("b", {}, "Moved or renamed folder"), ": the coded images follow. Scores do not change."),
      h("p", {}, h("b", {}, "Genotype rules"), ": each coded image's genotype is worked out again; the changes are listed in key\\changes_after_scoring.csv. "
        + "If you only give a genotype another name, the planned tests go with it."),
      one ? null : h("p", {}, h("b", {}, "Exclusion rules"), ": matching images keep their scores but are left out at unblinding, "
        + "and the summary and Methods draft say so."),
      h("label", { class: "f-label", for: "srcReason" }, "Reason (written to log.md with the change)"), box),
      [{ value: true, label: one ? "Continue" : "Unlock the image folders", danger: true }], "Cancel",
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
    return psPart("psMarkers", "Markers", off ? lockOf(mk.packages, mk.packages ? null : h("button", { class: "linkish", "data-k": "mkUnlock", onclick: unlockMarkers }, "Change anyway")) : null,
      mk.locked && !off ? warnNote(`Unlocked for this save (reason: “${mkReason}”). `
        + "Run Scan data, then rebuild keeping the codes, to use the change.", { class: "warn-note first" }) : null,
      psLine("Reporter", "psReporter", select("psReporter", [...custom(mk.reporter), ...presets], m.reporter, v => { m.reporter = v; }),
        psHelp("The fluorescent protein you score and measure.")),
      psLine("Identity channel", "psIdentity", select("psIdentity", [["", "None"], ...custom(mk.identity), ...presets, ["NeuroPAL", "NeuroPAL (4 channels)"]], m.identity,
        v => { m.identity = v; }),
        psHelp("A second marker that shows which cells to score, such as a pan-neuronal marker. It is shown with the reporter and never measured."),
        clash && !off ? warnNote(`${m.reporter} and ${clash} emit at similar wavelengths, so their channels may be confused. `
          + "After Scan data, check the flags in outputs\\inventory.csv.") : null),
      m.identity && m.identity !== CUSTOM ? psLine("Suggest cells from", "psSpots",
        select("psSpots", [["identity", "The identity channel"], ["reporter", "The reporter"]], m.spots_from, v => { m.spots_from = v; })) : null);
  };
  const lockOf = (packages, change) => [h("span", { class: "chip wait" }, packages ? "Locked: a second-scorer package exists" : "Locked: scoring has started"), change];
  const analysisCard = () => {
    const a = model.analysis, off = !!an.locked && !anReason;
    const share = f => `${Math.round(f * 100)}%`;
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
    return psPart("psAnalysis", "Analysis", off ? lockOf(an.packages, h("button", { class: "linkish", "data-k": "anUnlock", onclick: unlockAnalysis }, "Change anyway")) : null,
      an.locked && !off ? warnNote(`Unlocked for this save (reason: \u201c${anReason}\u201d). The tests will run on the new settings and be reported as exploratory.`,
        { class: "warn-note first" }) : null,
      psLine("Compare each genotype with", "psRef",
        select({ id: "psRef" }, [["", "Every other genotype (each pair)"], ...genos, ...(an.genotypes.length > 1 ? [[PAIRS, "Only the pairs I list"]] : [])],
          mode, v => {
            if (v === PAIRS) { if (!a.comparisons.length) a.comparisons = [[...an.genotypes.slice(0, 2)]]; return; }
            a.comparisons = []; a.alternative = "two-sided"; a.reference_genotype = v;
          }),
        mode === PAIRS ? null : psHelp("Choose the control to test each genotype against it, or test every pair (Fisher's exact test)."
          + (an.genotypes.length ? "" : " You can choose it after Scan data.")),
        ...(mode === PAIRS ? pairRows() : [])),
      mode === PAIRS ? psLine("Direction", "psDir", select({ id: "psDir" }, [["two-sided", "Either direction (two-sided)"], ["greater", "First genotype more often affected"],
        ["less", "First genotype less often affected"]], a.alternative, v => { a.alternative = v; }),
        psHelp("Only these pairs are tested, and the Bonferroni correction counts only them.")) : null,
      psLine("Hidden repeats", null,
        h("div", { class: "segs", id: "psRepeats", role: "radiogroup", "aria-label": "Hidden repeats" }, an.repeat_choices.map(f => h("label", {},
          h("input", { type: "radio", name: "psRepeats", value: String(f), checked: a.repeat_fraction === f, disabled: !!an.locked,
            onchange: () => { a.repeat_fraction = f; draw(); } }), f ? share(f) : "Off"))),
        psHelp((a.repeat_fraction ? `${share(a.repeat_fraction)} of each genotype's images are shown a second time under a new code, to measure how steady your scoring is. They never count in the results.`
          : "No image is shown a second time.") + (built && !off ? " Changing this rebuilds the blind set with new codes." : ""))),
      h("details", { class: "lo an-more", open: extras || moreOpen ? true : null, ontoggle: e => { moreOpen = e.target.open; } },
        h("summary", {}, "More planned tests"),
        h("div", { class: "f-label" }, "Second definition of affected"),
        h("div", { class: "f-help" }, "Also report animals with a neuron called one of these."),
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
      const [cls, nodes] = previewText(previews[i], scanned, s), many = model.sources.length > 1;
      return h("div", { class: "src" + (off ? " locked" : "") },
        i === 0 && locked && srcReason ? warnNote(`Unlocked for this save (reason: \u201c${srcReason}\u201d). Coded images follow a moved folder; `
          + "changed genotypes and exclusions are recorded and used at unblinding.", { class: "warn-note first" }) : null,
        many ? h("div", { class: "src-head" }, h("b", {}, s.name || `Folder ${i + 1}`), i > 0 && off ? lockOf(false) : null,
          i < locked ? null : removeBtn("Remove this image folder", () => { model.sources.splice(i, 1); draw(); preview(); })) : null,
        h("div", { class: "src-lines" },
          psLine("Image folder", `srcPath${i}`, h("div", { class: "f-row" }, field(s, "path", { id: `srcPath${i}`, placeholder: "C:\\data\\my images (ideally a read-only copy)", disabled: off }),
            off ? null : h("button", { class: "btn", onclick: async () => {
              const r = await api("/api/project-settings", { action: "browse" }).catch(e => (toast(e.message), null));
              if (r?.path) { s.path = r.path; if (!s.name) s.name = r.path.split(/[\\/]/).filter(Boolean).pop(); draw(); preview(); }
            } }, "Browse"))),
          psLine("Name in the results", `srcName${i}`, field(s, "name", { id: `srcName${i}`, placeholder: "For example: confocal 2026", disabled: off })),
          psLine("Genotype rules", null,
            rules(s, "genotypes", "match", "genotype", ["Pattern, e.g. *ctrl*", "Genotype", "Add genotype rule"], off,
              h("div", { class: "rule dflt" }, h("label", { class: "f-label", for: `srcDef${i}` }, "Files that match no rule"), h("span", { class: "arrow", "aria-hidden": "true" }, "means"),
                field(s, "default_genotype", { id: `srcDef${i}`, disabled: off }))),
            psHelp("They sort the images by their file names and folders. * stands for any text, so *ctrl* matches every file with ctrl in it. The first rule that matches is used."),
            h("details", { class: "lo", open: s.exclude.length ? true : null },
              h("summary", {}, `Leave out images${s.exclude.length ? ` (${s.exclude.length})` : ""}`),
              psHelp("Matching images are not coded or scored. They are listed in outputs/excluded.csv with the reason."),
              rules(s, "exclude", "match", "reason", ["Pattern, e.g. *test*", "Reason", "Add a rule"], off)))),
        h("div", { class: `pv ${cls}`, "aria-live": "polite" }, nodes));
    });
    if (criteria) return box.replaceChildren(form.el);
    const back = keepPlace(box);
    box.replaceChildren(
      h("section", { class: "ps-part" }, psLine("Project name", "psName", field(model, "project_name", { id: "psName", maxlength: "80" }))),
      psPart("psFolders", model.sources.length > 1 ? "Image folders" : "Images", locked && !srcReason ? lockOf(false, h("button", { class: "linkish", "data-k": "srcUnlock0", onclick: unlockFolders }, "Change anyway")) : null,
        ...cards,
        h("button", { class: "btn subtle add add-src", onclick: () => { model.sources.push(blankSource()); draw("src"); } }, "Add image folder")),
      markersCard(),
      analysisCard(),
      h("div", { class: "f-help sf-config" }, "The other statistics settings and the rest are in config.json: ",
        h("button", { class: "linkish", onclick: () => tryLeave("config") }, "edit config.json"), "."));
    back();
    // a long path shows its end, where the folder's name is, until somebody types in it
    for (const el of box.querySelectorAll("[id^=srcPath]")) {
      const end = () => { el.title = el.value; if (document.activeElement !== el) el.scrollLeft = el.scrollWidth; };
      el.addEventListener("blur", () => setTimeout(end));
      setTimeout(end);
    }
    if (focusLast === "src") $$(".ps .src").at(-1)?.querySelector("input")?.focus();
    else if (focusLast) $$(".ps .rules").filter(r => r.contains(document.activeElement)).flatMap(r => [...r.querySelectorAll(":scope > .rule:not(.dflt)")]).at(-1)?.querySelector("input")?.focus();
  };
  draw();
  if (!criteria) preview(0);
  // A page in the main area, not an overlay: the form is long, and the project list stays in view.
  const leave = what => {
    clearTimeout(pvTimer);
    st.leaveGuard = null;
    st.settingsDirty = null;
    setTimeout(reportDirty);
    st.settingsOpen = null;
    st.pageKey = "";
    if (what === "config") {
      act("/api/open", { what: "config" });
      toast("config.json is open in your editor. The page follows once you save it there.", "ok");
    }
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
      $("#toast").hidden = true;      // the "Saved" of a moment ago lay over it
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
      h("div", {}, h("h2", { id: "psTitle", tabindex: "-1" }, criteria ? "Scoring criteria" : section === "new" ? "New project" : "Project settings"),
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
  } else if (wish) {
    const at = model.sources.findIndex(s => s.name === wish.source);
    if (at < 0) return;
    if (at < locked && !srcReason) await unlockFolders(`For example: ${wish.file} was in the wrong tube.`);
    if (at < locked && !srcReason) return;            // no reason, no change
    model.sources[at].genotypes.unshift({ match: wish.match, genotype: "" });
    draw();
    preview();
    if (wish.images > 1) toast(`${wish.file} holds ${wish.images} images. The rule is for all of them.`, "ok");
    const to = $$(".ps .src")[at]?.querySelector("[aria-label='Genotype, rule 1']");
    to?.focus();
    to?.scrollIntoView({ block: "center" });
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
    toast(`wormscore is now ${d.version}.` + (u.previous ? ` Preferences can go back to ${u.previous}.` : ""), "ok");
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
    kids = [head("Update failed", null), h("p", { class: "ud-msg" }, u.phase === "error" ? u.message : u.result.message),
      h("div", { class: "ud-foot" }, h("span", { class: "grow" }),
        h("button", { class: "btn", onclick: () => act("/api/update", { action: "releases" }) }, "Open download page"),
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
  const statusText = x => x.checking ? "Checking..." : x.error ? [x.error, " ", h("button", { type: "button", class: "linkish",
      onclick: () => act("/api/update", { action: "releases" }) }, "Open download page")]
    : x.newer ? `${x.latest} is available.` : x.latest ? "You have the latest version." : "Not checked yet.";
  // Buttons sit next to what they act on; picking one closes Settings and acts on it below.
  let pick = null;
  const choose = c => () => { pick = c; $("#mCancel").click(); };
  // Check now works inside Settings. If it finds a newer version, Settings closes and the update
  // dialog opens by itself; otherwise the status line just changes.
  const status = h("span", { role: "status" }, statusText(u));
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
    status.replaceChildren(...[statusText(st.data.update)].flat());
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
      sRow("Check for updates on startup", "Asks GitHub for the latest version. Nothing about you or your projects is sent.",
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
  await ask("Preferences", box, [], "Close", { wide: true });      // wide: rows and the citation wrap less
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
  $("#ver").textContent = `version ${d.version}`;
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
    const real = await ask("Try a demo", "Choose a demo, then an empty folder for it.", [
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
      // built from the scan before the change, it would have to be scanned and built again
      p.markers_stale?.scan ? h("p", { class: "m-warn" }, "The markers changed. Scan again to find their channels.")
        : p.folders_stale?.scan ? h("p", { class: "m-warn" }, "The image folders or rules changed. Scan again to use them.") : null,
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
          { value: "add", label: "Add new images", desc: `${p.uncoded ? "" : "Run Scan data first. "}Existing codes and images stay the same; new images get codes after the last one. They form a later batch, which the Methods text reports. Check their names against the genotype rules first: whether they fit is only said after Unblind.` },
          { value: "keep", label: "Rebuild, keeping the current codes", desc: "Only if settings changed. Takes a while." },
        ]);
    } else if (p.second_scorers?.length) {
      mode = await ask("A second scorer has a package of this blind set",
        "Their scores can only come back to the codes there are, so those stay. Do not score while this runs.", [
          { value: "add", label: "Add new images", desc: `${p.uncoded ? "" : "Run Scan data first. "}Existing codes and images stay the same; new images get codes after the last one. They are not in the package. Check their names against the genotype rules first: whether they fit is only said after Unblind.` },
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
  const told = [begun.length ? h("p", { class: "m-warn" }, `${plural(begun.length, "image")} ${single ? "was" : "were"} answered and never saved (${some(begun)}), so ${single ? "it is" : "they are"} left out. `
    + `To use the answers, open ${single ? "it" : "each"} and click Save score first.`) : null,
    p.answers_left?.length ? h("p", { class: "m-warn" }, `Images were scored with ${listed(p.answers_left)}, which the criteria no longer have. `
      + "Their genotypes get no percentage and no test until they are scored again or the criteria are changed back.") : null,
    ...(p.listed_otherwise || []).map(x => h("p", { class: "m-warn" }, x))].filter(Boolean);
  let anyway = false;
  if (p.scored < p.min_scored && left > 0) {
    anyway = await ask("Fewer images scored than the minimum",
      h("div", { class: "m-list" }, h("p", {}, counts), unsaved, ...told,
        h("p", {}, (p.min_set ? `Your plan set a minimum of ${p.min_scored}${p.coded < p.min_scored ? `, so here all ${p.coded}` : ""}.`
          : `wormscore asks for at least ${Math.min(p.min_scored, p.coded)} scored images before Unblind.`)
          + " If you unblind anyway, log.md notes that you did.")),
      [{ value: true, label: "Unblind anyway", danger: true }]);
    if (!anyway) return;
  } else {
    const go = await ask(again ? "Unblind again?" : "Unblind now?",
      h("div", { class: "m-list" },
        h("p", {}, counts + (left ? ` The ${plural(left, "unscored image")} ${left === 1 ? "is" : "are"} left out of the results.` : "")),
        unsaved, ...told,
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
    if (d.ask && d.ask.id !== st.askTaken) takeAsk(d.ask);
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
  const els = [...m.querySelectorAll("button, input, select, textarea, a[href], [tabindex]")].filter(x => !x.disabled && x.offsetParent !== null);
  const i = els.indexOf(document.activeElement);
  if (!els.length) e.preventDefault();
  else if (e.shiftKey && i <= 0) { els.at(-1).focus(); e.preventDefault(); }
  else if (!e.shiftKey && (i === -1 || i === els.length - 1)) { els[0].focus(); e.preventDefault(); }
  // A Mac passes over buttons, so its last stop is not the last of these, and Tab went on to the page behind the dialog.
  else setTimeout(() => { if (!m.hidden && !m.contains(document.activeElement)) els.at(e.shiftKey ? -1 : 0).focus(); });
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
for (const b of $$(".mi[data-icon]")) b.prepend(icon(b.dataset.icon, 16));
$("#settingsBtn").onclick = () => st.data && openSettings();
refresh();
