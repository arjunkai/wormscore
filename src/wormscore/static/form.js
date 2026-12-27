// The per-neuron and per-animal questions of the score form. Shared by the scoring page (app.js) and the live preview
// in Project settings (home.js), so the preview shows exactly what the scorer will see.
// h is the page's element helper: h(tag, attrs, ...children).
"use strict";

const wsForm = (() => {
  // defs (optional): {answer: {text, image}}; an answer's definition is also its tooltip. signs: {answer: a sign's name}.
  const radios = (h, name, options, defs = {}, signs = {}) =>
    options.map((o, i) => h("label", { title: defs?.[o]?.text || null }, h("input", { type: "radio", name, value: o }),
      signs[o] ? h("i", { class: `lit ${signs[o]}`, "aria-hidden": "true" }) : null, ` ${o}`,
      i < 9 && !counted(options) ? h("span", { class: "opt-k", "aria-hidden": "true" }, String(i + 1)) : null));

  // Which answer a number key gives: the one at that place, or where the answers are numbers, that number ("3+" for 3 and more).
  // There too it was the place: 2 gave the second answer, which is "1", and the next question had the keyboard already.
  const counted = options => { const n = options.filter(o => o !== "can't tell"); return n.length > 1 && n.every(o => /^\d/.test(o)); };
  function byKey(options, k) {
    if (!counted(options)) return k - 1;
    const same = options.findIndex(o => parseInt(o, 10) === k), more = options.findIndex(o => /^\d+\+$/.test(o));
    return same >= 0 ? same : more >= 0 && k > parseInt(options[more], 10) ? more : -1;
  }
  const MAX_BUTTONS = 7;       // more answers than this stay a list

  // A small sign beside each call (lit, faint, gone), as long as every call's own word says which it is: a made-up
  // sign beside "ectopic" would say something the criteria do not.
  const SIGNS = { normal: "full", bright: "full", present: "full", on: "full", dim: "half", faint: "half", weak: "half",
    missing: "none", absent: "none", off: "none", gone: "none" };
  const signsOf = calls => calls.every(c => SIGNS[c.toLowerCase()]) ? Object.fromEntries(calls.map(c => [c, SIGNS[c.toLowerCase()]])) : {};

  // Where the answers stand: beside their question, all of one width ("") or each as wide as its words ("auto"), or
  // under it when they are too long for that ("long"). 240 px beside it (form.css), about 7 px a letter.
  function fits(options, sign = false) {
    const px = o => o.length * 6.9 + (sign ? 17 : 0) + 8, room = 240 - 4 * (options.length - 1);
    return Math.max(...options.map(px)) <= room / options.length ? "" : options.reduce((n, o) => n + px(o) + 6, 0) <= room ? " auto" : " long";
  }

  // One extra question: its text, then its answers as buttons, like the call (wormscore 1.11.0), so
  // it is answered with one click or one number key. A long list (a count to 20, a long scale)
  // stays a list, where "choose" stays until it is answered.
  const question = (h, name, q) => {
    const text = h("span", { class: "nq-text", id: `${name}_t` }, q.label,
      q.required ? h("span", { class: "nq-req", title: "Required" }, " *") : null);
    if (q.options.length <= MAX_BUTTONS)
      return h("div", { class: `nq${fits(q.options)}`, "data-q": q.id, role: "radiogroup", "aria-labelledby": `${name}_t` },
        text, h("div", { class: "nq-opts opts" }, radios(h, name, q.options, q.definitions)));
    // review of 1.26.31: each option has its value, so an answer with two spaces is sent as spelled, not collapsed
    return h("label", { class: "nq", "data-q": q.id }, text,
      h("select", { name, ...(q.type === "scale" ? { title: "Levels from best (top) to worst (bottom)" } : {}) },
        h("option", { value: "" }, "choose"), q.options.map(o => h("option", { value: o, title: q.definitions?.[o]?.text || null }, o))));
  };

  // How to tell Neuron 1 from Neuron 2, in the criteria's own words, above the neurons. [] if not said.
  const order = (h, sc) => sc.neuron_order && sc.neurons.length > 1
    ? [h("p", { class: "n-order" }, h("b", {}, "Which is which: "), sc.neuron_order)] : [];

  // A neuron's side: two buttons, and none pressed means "unknown", which is what is saved then, as before. A side that
  // is pressed again is taken back (takeBack).
  const side = (h, name, label, sides) => h("div", { class: "nq", "data-q": "side", role: "radiogroup", "aria-label": `${label}: side` },
    h("span", { class: "nq-text", "aria-hidden": "true", title: "The animal's own left or right" }, "Side (optional)"),
    h("div", { class: "opts" }, h("input", { type: "radio", name, value: "unknown", checked: true, class: "none", "aria-label": "not said" }), radios(h, name, sides)));

  const neurons = (h, sc) => {
    const signs = signsOf(sc.calls);
    return sc.neurons.map((name, i) => {
      const n = i + 1;
      return h("fieldset", { class: `neuron n${n}${fits(sc.calls, !!Object.keys(signs).length)}` },
        h("legend", {}, name),
        h("div", { class: "calls opts" }, radios(h, `n${n}_call`, sc.calls, sc.call_definitions, signs)),
        sc.sides.length ? side(h, `n${n}_side`, name, sc.sides) : null,
        sc.neuron_questions.map(q => question(h, `n${n}_${q.id}`, q)));
    });
  };

  // An answer pressed a second time, with the mouse or the space bar, is taken back. A radio button alone can't do that, and for
  // one that is chosen the space bar sends no click. For a side nothing pressed is "unknown", which has a button of its own that is not shown.
  function takeBack(form) {
    let was = null;
    const chosen = e => { const r = e.target.closest?.("label")?.querySelector("input[type=radio]"); return r && r.checked ? r : null; };
    const back = r => {
      const none = form.querySelector(`input.none[name="${CSS.escape(r.name)}"]`);
      if (none) none.checked = true; else r.checked = false;
      for (const kind of ["input", "change"]) (none || r).dispatchEvent(new Event(kind, { bubbles: true }));
    };
    form.addEventListener("pointerdown", e => { was = chosen(e); }, true);
    form.addEventListener("click", e => { if (was && e.target === was) back(was); was = null; });
    form.addEventListener("keydown", e => {
      const r = e.key === " " && !e.repeat && chosen(e);
      if (r) { e.preventDefault(); back(r); }
    });
  }

  // Questions asked for each side (wormscore 1.14.0), after the neurons: the question once, then a
  // Left and a Right row of answers, saved as left_<id> and right_<id>. [] if there are none.
  const SIDES = [["left", "Left"], ["right", "Right"]];
  const sideQuestion = (h, q) => {
    const tid = `side_${q.id}_t`;
    return h("div", { class: "nq nq-side", "data-q": q.id },
      h("span", { class: "nq-text", id: tid }, q.label, q.required ? h("span", { class: "nq-req", title: "Required" }, " *") : null),
      SIDES.map(([s, label]) => {
        const name = `${s}_${q.id}`, sid = `${name}_s`;
        const tag = h("span", { class: "nq-sidek", id: sid }, label);
        return q.options.length <= MAX_BUTTONS
          ? h("div", { class: `nq-row${fits(q.options)}`, role: "radiogroup", "aria-labelledby": `${tid} ${sid}` },
            tag, h("div", { class: "nq-opts opts" }, radios(h, name, q.options, q.definitions)))
          : h("label", { class: "nq-row" }, tag, h("select", { name, "aria-labelledby": `${tid} ${sid}` },
            h("option", { value: "" }, "choose"), q.options.map(o => h("option", { value: o, title: q.definitions?.[o]?.text || null }, o))));
      }));
  };
  const sides = (h, sc) => (sc.side_questions || []).length
    ? [h("fieldset", { class: "side-qs" }, h("legend", {}, "Left and right"), sc.side_questions.map(q => sideQuestion(h, q)))]
    : [];

  // Questions asked once per image (wormscore 1.4.0), after the neurons. [] if there are none.
  const animal = (h, sc) => (sc.animal_questions || []).length
    ? [h("fieldset", { class: "animal-qs" }, h("legend", {}, "This animal"),
        sc.animal_questions.map(q => question(h, `a_${q.id}`, q)))]
    : [];

  // What each answer means (wormscore 1.9.0): the definition and reference image of each call and
  // each Choice or Scale answer, in one box above the neurons. [] if no answer has one. On the
  // scoring page it starts closed, so the questions fit without scrolling (each answer's
  // definition is also its tooltip); opening it is remembered. The criteria preview shows it open.
  const OPEN_KEY = "wormscore.meaningsOpen";
  const has = d => d && (d.text || d.image);
  function meanings(h, sc, opts = {}) {
    const groups = [];
    let n = 0;
    const group = (title, answers, defs) => {
      const rows = answers.filter(a => has(defs?.[a])).map(a => {
        const d = defs[a];
        return h("div", { class: "m-row" },
          h("span", { class: "m-term" }, a),
          h("span", { class: "m-text" }, d.text || ""),
          d.image ? reference(h, a, d.image) : null);
      });
      n += rows.length;
      if (rows.length) groups.push(h("div", { class: "m-group" }, h("div", { class: "m-head" }, title), ...rows));
    };
    group("Call", sc.calls, sc.call_definitions);
    for (const q of [...(sc.neuron_questions || []), ...(sc.side_questions || []), ...(sc.animal_questions || [])])
      group(q.label, q.options, q.definitions);
    if (!groups.length) return [];
    let open = !!opts.open;
    if (!opts.open) try { open = localStorage.getItem(OPEN_KEY) === "1"; } catch { /* storage blocked: closed */ }
    return [h("details", { class: "meanings", open, ontoggle: e => {
      if (!opts.open) try { localStorage.setItem(OPEN_KEY, e.target.open ? "1" : "0"); } catch { /* not remembered */ }
    } }, h("summary", {}, `What each answer means (${n})`), ...groups)];
  }

  // A reference image beside its words, small; a click makes it as wide as the list, and another one small again. It opened in the
  // corner of the window, where the image that is being scored is now: nothing may lie in front of that.
  function reference(h, answer, image) {
    const show = on => { row().classList.toggle("open", on); (on ? big : small).focus(); };
    const row = () => small.closest(".m-row");
    const small = h("button", { type: "button", class: "m-thumb", title: `Reference image: ${answer}`, "aria-label": `Show the reference image for ${answer}`,
      onclick: () => show(true) }, h("img", { src: "/" + image, alt: "", loading: "lazy" }));
    const big = h("button", { type: "button", class: "m-big", title: "Make it small again", "aria-label": `Reference image: ${answer}. Make it small again`,
      onclick: () => show(false) }, h("img", { src: "/" + image, alt: "", loading: "lazy" }),
      h("span", {}, "Compare shape and position. Its brightness depends on how it was saved, not on this project's display range."));
    return [small, big];
  }

  // An X that closes, drawn as a line icon so it matches the text colour in both themes.
  function closeX(h, onclick) {
    const b = h("button", { type: "button", class: "m-close", title: "Close (Esc)", "aria-label": "Close", onclick });
    b.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" '
      + 'stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>';
    return b;
  }

  // The same picture on the page where the criteria are written, larger, in a panel in the bottom-left corner. One at a time:
  // opening another replaces it. Escape or the X closes it.
  function zoom(h, image, title, text) {
    document.querySelector("dialog.m-zoom")?.close();
    const opener = document.activeElement;
    const onKey = e => { if (e.key === "Escape") { e.preventDefault(); dlg.close(); } };
    const dlg = h("dialog", { class: "m-zoom", "aria-label": `Reference image: ${title}` },
      h("div", { class: "m-zoom-head" }, h("b", {}, title), closeX(h, () => dlg.close())),
      h("img", { src: "/" + image, alt: `Reference image: ${title}` }),
      text ? h("p", {}, text) : null,
      h("p", { class: "m-zoom-note" }, "Compare shape and position. Its brightness depends on how it was saved, "
        + "not on this project's display range."));
    dlg.addEventListener("close", () => {
      document.removeEventListener("keydown", onKey, true);
      dlg.remove();
      if (dlg.contains(document.activeElement) || document.activeElement === document.body) opener?.focus?.();
    });
    document.addEventListener("keydown", onKey, true);
    document.body.append(dlg);
    dlg.show();
    dlg.querySelector(".m-close").focus();
  }

  const callOf = (form, n) => form.querySelector(`input[name="n${n}_call"]:checked`)?.value;
  const skipped = (q, call) => !!call && (q.skip_when_calls || []).includes(call);

  // A question skipped for this neuron's call is hidden and its answer cleared (saved empty).
  function syncSkips(form, sc) {
    sc.neurons.forEach((_, i) => {
      const call = callOf(form, i + 1);
      for (const q of sc.neuron_questions) {
        const els = [...form.querySelectorAll(`[name="n${i + 1}_${q.id}"]`)];
        if (!els.length) continue;
        const skip = skipped(q, call);
        els[0].closest(".nq").hidden = skip;
        if (skip) for (const el of els) { if (el.type === "radio") el.checked = false; else el.value = ""; }
      }
    });
  }

  // Neuron numbers with a required question left unanswered (skipped questions do not count).
  function missingRequired(values, sc) {
    const out = [];
    sc.neurons.forEach((_, i) => {
      const n = i + 1, call = values[`n${n}_call`];
      if (sc.neuron_questions.some(q => q.required && !skipped(q, call) && !values[`n${n}_${q.id}`])) out.push(n);
    });
    return out;
  }

  // True if a required question about the whole animal is unanswered.
  const missingAnimal = (values, sc) => (sc.animal_questions || []).some(q => q.required && !values[`a_${q.id}`]);

  // True if a required question asked for each side is unanswered for either side.
  const missingSide = (values, sc) => (sc.side_questions || []).some(q => q.required && SIDES.some(([s]) => !values[`${s}_${q.id}`]));

  // How many answers a save still needs (the rules of Save itself: missingRequired and the others). A question that a call
  // may still skip counts until the call is given; an image nobody has called usable or not counts as a usable one.
  function toGo(v, sc, noCount) {
    if (v.usable === "no") return v.unusable_reason ? 0 : 1;
    const asked = (qs, name) => (qs || []).filter(q => q.required && !v[name(q)]).length;
    return (v.usable ? 0 : 1) + (noCount || v.cells_seen ? 0 : 1) + (v.confidence ? 0 : 1)
      + sc.neurons.reduce((n, _, i) => { const k = `n${i + 1}`, call = v[`${k}_call`];
        return n + (call ? 0 : 1) + asked(sc.neuron_questions.filter(q => !skipped(q, call)), q => `${k}_${q.id}`); }, 0)
      + SIDES.reduce((n, [s]) => n + asked(sc.side_questions, q => `${s}_${q.id}`), 0) + asked(sc.animal_questions, q => `a_${q.id}`);
  }

  return { radios, byKey, order, neurons, sides, animal, meanings, zoom, fits, takeBack, syncSkips, toGo, missingRequired, missingSide, missingAnimal };
})();
