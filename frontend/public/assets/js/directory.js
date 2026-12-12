import { $, $$, esc, fmt, plural, debounce, highlight, initials, shortSchool, ICONS } from "./utils.js";
import {
  people, state, FIELDS, FIELD_SHORT, FIELD_TAG, LINKS, STATUS, ROLES, ROLE_HINT, FACETS, COUNTRY_KEYS,
  on, update, toggle, reset, results, facetCounts, totals, words, corrections, filterCount,
  openProfessor, fieldColor, countryName, countryShort, regionName, regionShort, lens,
  loadCards, hasCard, searching, startSearch, profileUrl, REMOTE,
} from "./store.js";

const PHONE = window.matchMedia("(max-width: 600px)").matches;
const BATCH = PHONE ? 10 : 18;

/** Cards to add at a time: about BATCH, rounded down to whole rows of the card grid, so no row is left half full
 * (16 with four columns, 18 with three, 15 with five). */
function batch() {
  if (PHONE || state.view !== "cards") return BATCH;
  const tracks = getComputedStyle($("#grid")).gridTemplateColumns;
  const cols = tracks.includes("repeat") ? 0 : tracks.split(" ").filter(Boolean).length;
  return cols > 1 ? Math.floor(BATCH / cols) * cols : BATCH;
}

let list = [];
let shown = 0;

export const currentList = () => list;

/* ------------------------------------------------------------------ cards */

export function card(p, i = 0, ws = words()) {
  const ties = p.a.length
    ? p.a.slice(0, 3).map((s) => `<li><button type="button" class="tie" data-school="${esc(s)}" title="Show everyone who studied at ${esc(s)}">${esc(shortSchool(s))}</button></li>`).join("")
    : p.w.length
      ? p.w.slice(0, 2).map((s) => `<li><span class="tie plain" title="Worked at ${esc(s)}">Worked at ${esc(shortSchool(s))}</span></li>`).join("")
      : `<li><span class="tie plain">${esc(LINKS[p.l] || "Connection to Pakistan")}</span></li>`;
  return `<article class="card" style="--fc:${fieldColor(p)};--i:${i % BATCH}" data-id="${esc(p.id)}">
    ${REMOTE
      ? `<a class="card-hit" href="${esc(profileUrl(p.id))}" aria-label="Open details for ${esc(p.n)}"></a>`
      : `<button type="button" class="card-hit" aria-label="Open details for ${esc(p.n)}"></button>`}
    <div class="card-top">
      <span class="avatar" aria-hidden="true">${esc(initials(p.n))}</span>
      <div><h3>${highlight(p.n, ws)}</h3><p class="ptitle">${esc(p.t)}</p>${p.sv ? `<p class="phd-pill" title="Their university profile says they are accepting PhD students">Accepting PhD students</p>` : ""}${p.gr.length ? `<p class="phd-pill grant-pill" title="Public grant records show they lead an active research grant">Active research grant</p>` : ""}</div>
    </div>
    ${p.u ? `<p class="where"><span>${highlight(p.u, ws)}</span><span class="st" title="${esc([regionName(p.st), countryName(p.co)].filter(Boolean).join(", "))}">${esc([regionShort(p.st), countryShort(p.co)].filter(Boolean).join(" · "))}</span></p>` : ""}
    ${p.hd ? "" : `<ul class="ties" aria-label="Studied in Pakistan at">${ties}</ul>`}
    <div class="card-foot">
      ${p.c ? `<span class="ftag" title="${esc(p.c)}">${esc(FIELD_TAG[p.c] || p.c)}</span>` : "<span></span>"}
      <span class="card-links">${cardLinks(p)}</span>
    </div>
  </article>`;
}

/** The corner of a card: their status or the email sign, and the link to their faculty profile. Until the link has
 * arrived, a stand-in of the same size keeps its place, so nothing moves when it does. */
function cardLinks(p) {
  const badge = p.s && p.s !== "active" ? `<span class="badge">${esc(STATUS[p.s] || p.s)}</span>` : p.m ? `<span class="mail-dot" role="img" title="Email address on their faculty profile" aria-label="Email address on their faculty profile">${ICONS.mail}</span>` : "";
  const link = !hasCard(p)
    ? `<span class="link-wait" aria-hidden="true"><span class="link-word">Profile</span> ${ICONS.external}</span>`
    : p.p ? `<a href="${esc(p.p)}" target="_blank" rel="noopener" aria-label="Faculty profile (opens their university page)"><span class="link-word">Profile</span> ${ICONS.external}</a>` : "";
  return badge + link;
}

/** Fill in the profile links of cards already showing, once they've arrived. */
function fillLinks(grid, shownPeople) {
  if (shownPeople.every(hasCard)) return;
  loadCards(shownPeople).then(() => {
    for (const p of shownPeople) {
      const corner = hasCard(p) && grid.querySelector(`.card[data-id="${CSS.escape(p.id)}"] .card-links`);
      if (corner && corner.querySelector(".link-wait")) corner.innerHTML = cardLinks(p);
    }
  });
}

/* ---------------------------------------------------------------- facets */

const FACET_DEFS = [
  { key: "countries", title: "Country", tag: "Country", limit: 6, label: countryName },
  { key: "fields", title: "Field", tag: "Field", limit: 9, label: (v) => FIELD_SHORT[v] || v, swatch: (v) => `var(--f${FIELDS.indexOf(v) % 9})` },
  { key: "schools", title: "Studied in Pakistan at", tag: "Studied", limit: 7, searchable: "Find a Pakistani university", label: shortSchool, full: (v) => v },
  { key: "states", title: "State or region", tag: "Region", limit: 6, searchable: "Find a state or region", label: regionName, full: (v) => `${regionName(v)} (${countryName(people.find((p) => p.st === v)?.co)})` },
  { key: "unis", title: "University", tag: "University", limit: 6, searchable: "Find where they teach", label: (v) => v, full: (v) => `${v} (${countryName(people.find((p) => p.u === v)?.co)})` },
  { key: "roles", title: "Role", tag: "Role", limit: 3, label: (v) => ROLES[v] || v, hint: (v) => ROLE_HINT[v] },
  { key: "links", title: "Connection to Pakistan", tag: "Connection", limit: 5, label: (v) => LINKS[v] || v },
];
const facetUi = {};

function buildFilters() {
  const body = $("#filters-body");
  body.innerHTML =
    FACET_DEFS.map((d) => `<section class="facet" data-facet="${d.key}">
      <h4><span>${esc(d.title)}</span></h4>
      ${d.searchable ? `<input type="search" class="facet-search" placeholder="${esc(d.searchable)}" aria-label="${esc(d.searchable)}">` : ""}
      <ul></ul>
      <button type="button" class="link-btn more" hidden></button>
    </section>`).join("") +
    `<section class="facet">
      <h4><span>Availability</span></h4>
      ${people.some((p) => p.sv) ? `<label class="switch"><span>Accepting PhD students<small>Their university profile says so</small></span><input type="checkbox" id="f-phd"><span class="track"></span></label>` : ""}
      ${people.some((p) => p.gr.length) ? `<label class="switch"><span>Active research grant<small>From public grant records</small></span><input type="checkbox" id="f-grant"><span class="track"></span></label>` : ""}
      <label class="switch"><span>Active faculty only<small>Hide emeritus, adjunct and visiting</small></span><input type="checkbox" id="f-active"><span class="track"></span></label>
      <label class="switch"><span>Email on their profile<small>The faculty page lists an address</small></span><input type="checkbox" id="f-email"><span class="track"></span></label>
    </section>`;

  const all = {
    countries: COUNTRY_KEYS,
    roles: Object.keys(ROLES),
    fields: FIELDS.filter((f) => people.some((p) => p.c === f)),
    schools: totals("schools").map(([s]) => s),
    states: totals("states").map(([s]) => s),
    unis: totals("unis").map(([s]) => s),
    links: Object.keys(LINKS),
  };

  for (const d of FACET_DEFS) {
    const el = $(`[data-facet="${d.key}"]`, body);
    facetUi[d.key] = { el, values: all[d.key], expanded: false, query: "" };
    const search = $(".facet-search", el);
    if (search) search.addEventListener("input", () => { facetUi[d.key].query = search.value.toLowerCase(); renderFacet(d); });
    $(".more", el).addEventListener("click", () => { facetUi[d.key].expanded = !facetUi[d.key].expanded; renderFacet(d); });
    $("ul", el).addEventListener("click", (e) => {
      const b = e.target.closest(".opt");
      if (b) toggle(d.key, b.dataset.v);
    });
  }
  $("#f-active").addEventListener("change", (e) => update({ active: e.target.checked }));
  $("#f-email").addEventListener("change", (e) => update({ email: e.target.checked }));
  $("#f-phd")?.addEventListener("change", (e) => update({ phd: e.target.checked }));
  $("#f-grant")?.addEventListener("change", (e) => update({ grant: e.target.checked }));
}

function renderFacet(d) {
  const ui = facetUi[d.key];
  const counts = facetCounts(d.key);
  const selected = state[d.key];
  let values = ui.values;
  if (ui.query) values = values.filter((v) => (d.full ? d.full(v) : d.label(v)).toLowerCase().includes(ui.query) || v.toLowerCase().includes(ui.query));
  if ((d.key === "states" || d.key === "unis") && lens()) {
    // Only the regions and universities of the country in focus.
    const co = lens();
    const key = d.key === "states" ? "st" : "u";
    values = values.filter((v) => selected.has(v) || people.some((p) => p[key] === v && p.co === co));
  }
  if (d.key === "schools" || d.key === "states" || d.key === "unis") {
    values = [...values].sort((a, b) => (selected.has(b) - selected.has(a)) || (counts.get(b) || 0) - (counts.get(a) || 0));
  }
  const limit = ui.expanded || ui.query ? 60 : d.limit;
  const visible = values.slice(0, Math.max(limit, [...selected].length));
  $("ul", ui.el).innerHTML = visible.length
    ? visible.map((v) => {
        const n = counts.get(v) || 0;
        const on = selected.has(v);
        return `<li><button type="button" class="opt${n || on ? "" : " zero"}" data-v="${esc(v)}" aria-pressed="${on}" title="${esc(d.hint ? d.hint(v) : d.full ? d.full(v) : d.label(v))}">
          <span class="box">${ICONS.check}</span>
          <span class="label">${d.swatch ? `<i class="swatch" style="--c:${d.swatch(v)}"></i>` : ""}<span>${esc(d.label(v))}</span></span>
          <span class="n">${fmt(n)}</span></button></li>`;
      }).join("")
    : `<li class="opt zero">No match</li>`;
  const more = $(".more", ui.el);
  const hiddenCount = values.length - visible.length;
  more.hidden = ui.query ? true : !(hiddenCount > 0 || ui.expanded);
  more.textContent = ui.expanded ? "Show fewer" : `Show ${hiddenCount} more`;
}

/* ---------------------------------------------------------------- render */

function renderActive() {
  const tags = [];
  if (state.q) tags.push({ label: `“${state.q}”`, kind: "Search", clear: () => { $("#q").value = ""; update({ q: "" }); } });
  for (const d of FACET_DEFS) for (const v of state[d.key]) tags.push({ label: d.label(v), kind: d.tag, clear: () => toggle(d.key, v, false) });
  if (state.active) tags.push({ label: "Active faculty only", clear: () => update({ active: false }) });
  if (state.email) tags.push({ label: "Email on profile", clear: () => update({ email: false }) });
  if (state.phd) tags.push({ label: "Accepting PhD students", clear: () => update({ phd: false }) });
  if (state.grant) tags.push({ label: "Active research grant", clear: () => update({ grant: false }) });
  const root = $("#active-filters");
  root.innerHTML = tags.map((t, i) => `<button type="button" class="tag" data-i="${i}" aria-label="Remove filter ${esc(t.label)}">${t.kind ? `<em>${esc(t.kind)}</em>` : ""}${esc(t.label)}${ICONS.x}</button>`).join("") +
    (tags.length > 1 ? `<button type="button" class="link-btn" data-reset>Clear all</button>` : "");
  root.onclick = (e) => {
    const b = e.target.closest(".tag");
    if (b) tags[+b.dataset.i].clear();
    if (e.target.closest("[data-reset]")) { $("#q").value = ""; reset(); }
  };
  const n = filterCount();
  const badge = $("#filters-count");
  badge.hidden = !n;
  badge.textContent = n;
}

function renderCount() {
  const total = people.length;
  $("#results-count").innerHTML = list.length === total
    ? `<b>${fmt(total)}</b> people`
    : `<b>${fmt(list.length)}</b> ${list.length === 1 ? "person" : "people"} <small>of ${fmt(total)}</small>`;
  // The filter sheet's button says what it will show.
  $("#filters-apply").textContent = list.length
    ? `Show ${fmt(list.length)} ${list.length === 1 ? "person" : "people"}`
    : "No one matches these filters";
  const fixed = corrections();
  if (fixed.length) {
    $("#results-count").insertAdjacentHTML("beforeend", ` <small class="search-fix">Showing results for ${fixed.map(([, w]) => `“${esc(w)}”`).join(", ")}</small>`);
  }
  // Filtered to one Pakistani institution: offer its alumni widget.
  if (state.schools.size === 1) {
    const [s] = state.schools;
    $("#results-count").insertAdjacentHTML("beforeend", ` <button type="button" class="embed-chip" data-embed="${esc(s)}" title="Show these alumni on your university’s website"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m8 8-4 4 4 4M16 8l4 4-4 4"/></svg>Add to your website</button>`);
  }
}

function emptyState() {
  return `<div class="empty-state">
    <h3>No one matches that yet</h3>
    <p>Try a broader word, remove a filter, or search for the city instead of the university’s full name.</p>
    <div class="btns">
      ${state.q ? `<button type="button" class="btn" data-empty="q">Clear the search</button>` : ""}
      ${filterCount() ? `<button type="button" class="btn" data-empty="filters">Remove filters</button>` : ""}
      <button type="button" class="btn" data-empty="all">Start over</button>
    </div>
    <div class="empty-add">
      <p>Looking for someone who isn’t listed? Tell us about them and we’ll add them.</p>
      <button type="button" class="btn primary" data-form="suggest">${ICONS.plus} Suggest a professor</button>
    </div>
  </div>`;
}

// Back from a profile page: the same search, with as many cards as were showing and at the same place.
const RETURN_KEY = "humwatan.return";
const RETURN_MAX = 90; // cards brought back at once; one /cards call fetches up to 100
let returning = null;
function readReturn() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(RETURN_KEY) || "null");
    sessionStorage.removeItem(RETURN_KEY);
    const back = performance.getEntriesByType?.("navigation")[0]?.type === "back_forward";
    if (saved && back && saved.url === location.search) {
      returning = saved;
      if ("scrollRestoration" in history) history.scrollRestoration = "manual";
    }
  } catch {}
}
function saveReturn() {
  try {
    sessionStorage.setItem(RETURN_KEY, JSON.stringify({ url: location.search, shown, y: Math.round(scrollY) }));
  } catch {}
}

function renderResults() {
  if (searching()) {
    // A shared link with a search: wait for the server's answer rather than show a half-matched list.
    $("#results-count").innerHTML = `<span class="muted">Searching…</span>`;
    return;
  }
  list = results();
  shown = 0;
  const grid = $("#grid");
  grid.dataset.view = state.view;
  grid.innerHTML = list.length ? "" : emptyState();
  more();
  renderCount();
}

/** Add the next batch of cards. They show at once, with what people.js has; their profile links follow, and the
 * batch after them is fetched now, before it's asked for. */
function more() {
  if (shown >= list.length) return updateMore();
  const ws = words();
  const back = returning;
  returning = null;
  const next = list.slice(shown, shown + Math.max(batch(), Math.min(back?.shown || 0, RETURN_MAX)));
  shown += next.length;
  const grid = $("#grid");
  grid.insertAdjacentHTML("beforeend", next.map((p, i) => card(p, i, ws)).join(""));
  updateMore();
  if (back) requestAnimationFrame(() => window.scrollTo({ top: back.y, behavior: "instant" }));
  fillLinks(grid, next);
  loadCards(list.slice(shown, shown + batch()));
}

function updateMore() {
  const btn = $("#load-more");
  const left = list.length - shown;
  btn.hidden = left <= 0 || shown < batch();
  btn.textContent = `Show ${Math.min(batch(), left)} more · ${fmt(left)} to go`;
}

function renderAll() {
  FACET_DEFS.forEach(renderFacet);
  $("#f-active").checked = state.active;
  $("#f-email").checked = state.email;
  if ($("#f-phd")) $("#f-phd").checked = state.phd;
  if ($("#f-grant")) $("#f-grant").checked = state.grant;
  $("#sort").value = state.sort;
  $$(".seg [data-view]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === state.view)));
  if ($("#q") !== document.activeElement) $("#q").value = state.q;
  renderActive();
  renderResults();
}

/* ---------------------------------------------------------------- events */

function bindEvents() {
  const q = $("#q");
  q.addEventListener("input", debounce(() => update({ q: q.value.trim() }), 160));
  q.addEventListener("keydown", (e) => { if (e.key === "Escape" && q.value) { q.value = ""; update({ q: "" }); } });

  $("#sort").addEventListener("change", (e) => update({ sort: e.target.value }));
  $$(".seg [data-view]").forEach((b) => b.addEventListener("click", () => update({ view: b.dataset.view })));
  $("#filters-reset").addEventListener("click", () => { $("#q").value = ""; reset(); });

  $("#grid").addEventListener("click", (e) => {
    const tie = e.target.closest("[data-school]");
    if (tie) {
      toggle("schools", tie.dataset.school, true);
      $("#directory").scrollIntoView({ block: "start" });
      return;
    }
    const empty = e.target.closest("[data-empty]");
    if (empty) {
      const what = empty.dataset.empty;
      if (what === "q" || what === "all") $("#q").value = "";
      if (what === "q") update({ q: "" });
      else if (what === "filters") { FACETS.forEach((f) => state[f].clear()); update({ active: false, email: false, phd: false, grant: false }); }
      else reset();
      return;
    }
    if (e.target.closest("a.card-hit")) return saveReturn();
    if (e.target.closest("a")) return;
    const c = e.target.closest(".card");
    if (c) openProfessor(c.dataset.id, list);
  });

  $("#load-more").addEventListener("click", more);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver((entries) => {
      if (entries[0].isIntersecting && shown < list.length && shown < batch()) more();
    }, { rootMargin: "600px 0px" }).observe($("#sentinel"));
  }

  // Mobile filter sheet
  const filters = $("#filters");
  let backdrop;
  const openSheet = (on) => {
    filters.classList.toggle("open", on);
    document.body.classList.toggle("locked", on);
    $("#filters-open").setAttribute("aria-expanded", String(on));
    if (on) {
      backdrop = document.createElement("div");
      backdrop.className = "panel-backdrop";
      backdrop.style.zIndex = 61;
      backdrop.addEventListener("click", () => openSheet(false));
      document.body.appendChild(backdrop);
      $("#filters-close").focus();
    } else if (backdrop) {
      backdrop.remove();
      backdrop = null;
      $("#filters-open").focus();
    }
  };
  $("#filters-open").addEventListener("click", () => openSheet(true));
  $("#filters-close").addEventListener("click", () => openSheet(false));
  $("#filters-apply").addEventListener("click", () => openSheet(false));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && filters.classList.contains("open")) openSheet(false);
  });

  // "/" focuses search
  document.addEventListener("keydown", (e) => {
    if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
    const t = e.target;
    if (t.closest("input, textarea, select, [contenteditable]")) return;
    e.preventDefault();
    $("#directory").scrollIntoView({ block: "start" });
    q.focus({ preventScroll: true });
  });

  on("filters", renderAll);
}

/* ------------------------------------------------- a few people, on the home page */

const PICKS = 10; // two rows of five at most; trimmed to whole rows of the grid

const shuffle = (a) => {
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
};

/** A different few on each visit, one from each field in turn: people still in post, with a university abroad
 * and a Pakistani university they studied at, so each card shows the whole bridge. */
function choosePicks() {
  const pools = new Map();
  for (const p of people) {
    if (p.hd || !p.u || !p.a.length || (p.s && p.s !== "active")) continue;
    if (!pools.has(p.fi)) pools.set(p.fi, []);
    pools.get(p.fi).push(p);
  }
  const fields = shuffle([...pools.values()]).map(shuffle);
  const out = [];
  for (let k = 0; out.length < PICKS && fields.some((f) => f.length > k); k++)
    for (const f of fields) if (f[k] && out.length < PICKS) out.push(f[k]);
  return out;
}

/** Show whole rows only: two of them (four cards, one under another, on a narrow screen). */
function fitPicks(grid) {
  const cols = getComputedStyle(grid).gridTemplateColumns.split(" ").filter(Boolean).length || 1;
  const keep = cols < 2 ? 4 : Math.min(cols * 2, Math.floor(PICKS / cols) * cols);
  $$(".card", grid).forEach((c, i) => { c.hidden = i >= keep; });
}

export function initPicks() {
  const grid = $("#picks");
  const picks = choosePicks();
  grid.innerHTML = picks.map((p, i) => card(p, i, [])).join("");
  fitPicks(grid);
  fillLinks(grid, picks);
  window.addEventListener("resize", debounce(() => fitPicks(grid), 150));
  // A Pakistani university on a card: everyone who studied there, in the directory.
  grid.addEventListener("click", (e) => {
    const tie = e.target.closest("[data-school]");
    if (tie) location.assign("/directory?school=" + encodeURIComponent(tie.dataset.school));
  });
}

export function initDirectory() {
  if (REMOTE) readReturn();
  buildFilters();
  bindEvents();
  startSearch();
  renderAll();
}
