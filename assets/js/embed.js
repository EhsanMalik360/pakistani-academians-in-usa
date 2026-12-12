/* Hum Watan: "Show your alumni on your website", the embed-code view for widget.html. */
import { $, $$, esc, copyText, toast, shortSchool, ICONS } from "./utils.js";
import { openView } from "./panel.js";

let schools = null; // [{ school, slug, total }], from widget/data/index.json
let loading = null;

function loadSchools() {
  if (schools) return Promise.resolve(schools);
  loading ||= fetch("widget/data/index.json")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((list) => (schools = list))
    .finally(() => { loading = null; });
  return loading;
}

const TITLE = "Show your alumni on your website";
const INTRO = "A small card with how many of your graduates teach abroad and a few of their names. It stays up to date on its own.";

const widgetUrl = () => new URL("widget.html", location.origin + location.pathname).href;

function html(list, chosen) {
  const first = list.find((s) => s.school === chosen) || list[0];
  return `
    <div class="form-head">
      <h2 id="panel-title">${TITLE}</h2>
      <p>${INTRO}</p>
    </div>
    <div class="embed-form">
      <div class="ff"><label class="ff-label" for="embed-school">University</label>
        <div class="combo" data-slug="${esc(first.slug)}">
          <input id="embed-school" type="text" role="combobox" aria-expanded="false" aria-controls="embed-list" aria-autocomplete="list" autocomplete="off" spellcheck="false" value="${esc(shortSchool(first.school))}">
          <svg class="combo-caret" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>
          <ul class="combo-list" id="embed-list" role="listbox" aria-label="Universities" hidden></ul>
        </div>
      </div>
      <div class="ff"><span class="ff-label">Preview</span>
        <div class="embed-stage"><iframe id="embed-preview" title="Preview of the alumni card"></iframe></div>
      </div>
      <div class="ff"><span class="ff-label">Code to paste into your page</span>
        <pre class="code-block"><code id="embed-code"></code></pre>
      </div>
      <button type="button" class="btn primary" id="embed-copy">${ICONS.copy} Copy code</button>
    </div>`;
}

function mount(body) {
  const combo = $(".combo", body), frame = $("#embed-preview", body), code = $("#embed-code", body);
  const school = { get value() { return combo.dataset.slug; } };
  let height = 480;

  const src = () => {
    const u = new URL(widgetUrl());
    u.searchParams.set("school", school.value);
    return u.href;
  };
  const snippet = () => {
    const s = schools.find((x) => x.slug === school.value);
    const title = `${s ? shortSchool(s.school) : "Our"} alumni teaching abroad`;
    return `<iframe src="${src()}"
  title="${esc(title)}"
  width="100%" height="${height}" loading="lazy"
  style="border:0; max-width:420px"></iframe>`;
  };
  const writeCode = () => { code.textContent = snippet(); };
  const refresh = () => { frame.src = src(); writeCode(); };

  // Size the preview, and the height in the code, to the card's content.
  frame.addEventListener("load", () => {
    const measure = (n) => {
      const doc = frame.contentDocument;
      const card = doc?.getElementById("card");
      if ((card && !card.querySelector(".empty")) || n > 20) {
        // Measure once the card's web fonts are in, or the height comes out too tall.
        (doc?.fonts?.ready || Promise.resolve()).then(() => {
          frame.style.height = "10px";
          height = Math.max(200, Math.ceil(doc?.documentElement.scrollHeight || 480));
          frame.style.height = height + "px";
          writeCode();
        });
      } else setTimeout(() => measure(n + 1), 100);
    };
    measure(0);
  });

  picker(combo, refresh);
  $("#embed-copy", body).addEventListener("click", async () => {
    if (await copyText(snippet())) toast("Code copied");
  });
  refresh();
}

/** A type-to-filter university picker that stays inside the panel, instead of the browser's long native list. */
function picker(combo, onPick) {
  const input = $("input", combo), list = $(".combo-list", combo);
  const name = (s) => shortSchool(s.school);
  let shown = [], active = -1;

  const current = () => schools.find((s) => s.slug === combo.dataset.slug);
  const render = (q) => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    shown = schools.filter((s) => words.every((w) => `${s.school} ${name(s)}`.toLowerCase().includes(w)));
    active = shown.indexOf(current());
    list.innerHTML = shown.length
      ? shown.map((s, i) => `<li role="option" id="embed-opt-${i}" data-i="${i}" aria-selected="${s === current()}"><span>${esc(name(s))}</span><span class="combo-n">${s.total}</span></li>`).join("")
      : `<li class="combo-empty">No university matches “${esc(q)}”</li>`;
    highlight();
  };
  const highlight = () => {
    $$("[role=option]", list).forEach((li, i) => li.classList.toggle("active", i === active));
    const li = $(`#embed-opt-${active}`, list);
    if (li) { input.setAttribute("aria-activedescendant", li.id); li.scrollIntoView({ block: "nearest" }); }
    else input.removeAttribute("aria-activedescendant");
  };
  const open = () => { if (list.hidden) { list.hidden = false; input.setAttribute("aria-expanded", "true"); render(""); } };
  const shut = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.value = name(current()); };
  const choose = (s) => {
    if (!s) return;
    const changed = s.slug !== combo.dataset.slug;
    combo.dataset.slug = s.slug;
    shut();
    if (changed) onPick();
  };

  input.addEventListener("focus", () => { open(); input.select(); });
  input.addEventListener("click", open);
  input.addEventListener("input", () => { open(); render(input.value); });
  input.addEventListener("blur", () => setTimeout(shut, 0));
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      open();
      if (shown.length) active = (active + (e.key === "ArrowDown" ? 1 : -1) + shown.length) % shown.length;
      highlight();
    } else if (e.key === "Enter") {
      e.preventDefault();
      choose(shown[active] || shown[0]);
      input.blur();
    } else if (e.key === "Escape" && !list.hidden) {
      e.preventDefault();
      e.stopPropagation(); // close the list, not the panel
      shut();
      input.select();
    }
  });
  // mousedown, so the input keeps focus until the choice is made.
  list.addEventListener("mousedown", (e) => {
    e.preventDefault();
    const li = e.target.closest("[role=option]");
    if (li) { choose(shown[+li.dataset.i]); input.blur(); }
  });
}

export async function openEmbed(chosen = "") {
  // Open at once, so a tap always answers; the university list fills in when it arrives (usually it already has).
  const waited = !schools;
  if (waited) {
    openView({ label: TITLE, html: `<div class="form-head"><h2 id="panel-title">${TITLE}</h2><p>${INTRO}</p></div><p class="embed-wait" data-embed-wait>Loading the universities…</p>` });
  }
  const note = () => {
    const el = $("#panel-body [data-embed-wait]");
    return el && !$("#panel").hidden ? el : null;
  };
  let list;
  try {
    list = await loadSchools();
  } catch {
    if (waited && note()) note().textContent = "Couldn’t load the university list. Please try again.";
    else if (!waited) toast("Couldn’t load the university list");
    return;
  }
  // Fill in the view, unless it was closed, something else opened, or an earlier tap already filled it.
  if (waited && !note()) return;
  openView({ label: TITLE, html: html(list, chosen), mount });
}

export function initEmbed() {
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-embed]");
    if (!t) return;
    e.preventDefault();
    openEmbed(t.dataset.embed || "");
  });
  // Fetch the short university list ahead of time: when the page is idle, or as soon as a finger lands on the button.
  const warm = () => loadSchools().catch(() => {});
  document.addEventListener("pointerdown", (e) => { if (e.target.closest("[data-embed]")) warm(); }, { passive: true });
  (window.requestIdleCallback || ((f) => setTimeout(f, 1500)))(warm);
}
