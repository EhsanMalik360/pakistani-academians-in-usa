import { STATE_NAMES } from "./utils.js";

export const META = window.DIRECTORY_META || {};
export const CONFIG = window.HUMWATAN_CONFIG || {};
/** Set when the page loaded people.js, everyone in brief, instead of data.js: typed searches then run on the
 * server, card text is fetched as cards are shown, and each person has their own page (/people/<id>). The static copy loads data.js and runs
 * everything in the browser, as it always has. */
export const REMOTE = window.DIRECTORY_SEARCH || "";
const API = REMOTE.replace(/\/search$/, "");
/** Who their own university profile says is accepting PhD students; see scripts/build_supervision.py. */
export const SUPERVISION = Object.assign({ checked: "", people: {}, links: {} }, window.SUPERVISION);
export const GRANTS = Object.assign({ checked: "", people: {} }, window.GRANTS);
/** Latest publications, from OpenAlex; see scripts/build_publications.py. Loaded after the page, so it can arrive late. */
export const PUBLICATIONS = { checked: "", people: {} };

export const FIELDS = [
  "Medicine and public health",
  "Computer science",
  "Engineering",
  "Natural sciences and mathematics",
  "Economics and finance",
  "Business and management",
  "Humanities and social sciences",
  "Education",
  "Law",
];
export const FIELD_SHORT = {
  "Medicine and public health": "Medicine & health",
  "Computer science": "Computer science",
  Engineering: "Engineering",
  "Natural sciences and mathematics": "Sciences & maths",
  "Economics and finance": "Economics & finance",
  "Business and management": "Business",
  "Humanities and social sciences": "Humanities & social sci.",
  Education: "Education",
  Law: "Law",
};
/** Shorter still, for the foot of a card, where the field shares a line with the email mark and the profile link. */
export const FIELD_TAG = {
  "Medicine and public health": "Medicine",
  "Computer science": "Computing",
  Engineering: "Engineering",
  "Natural sciences and mathematics": "Sci/Maths",
  "Economics and finance": "Econ/Finance",
  "Business and management": "Business",
  "Humanities and social sciences": "Hum/Soc Sci",
  Education: "Education",
  Law: "Law",
};
export const LINKS = {
  born: "Born in Pakistan",
  origin: "Pakistani heritage",
  educated: "Studied in Pakistan",
  multiple: "Several ties",
  worked: "Worked in Pakistan",
};
export const STATUS = { active: "Active faculty", emeritus: "Emeritus", adjunct: "Adjunct", visiting: "Visiting" };
export const ROLES = { professor: "Professor", lecturer: "Lecturer", researcher: "Researcher" };
export const ROLE_HINT = {
  professor: "Assistant, associate or full professor, or equivalent",
  lecturer: "Lecturers, instructors and teaching staff",
  researcher: "Postdocs, research fellows and research associates",
};

/** Countries in the order the sheet adds them. `short` is for tight spaces. */
export const COUNTRIES = {
  US: { name: "United States", short: "USA", region: "state" },
  GB: { name: "United Kingdom", short: "UK", region: "nation" },
  CA: { name: "Canada", short: "Canada", region: "province" },
  DE: { name: "Germany", short: "Germany", region: "state" },
  AU: { name: "Australia", short: "Australia", region: "state" },
  KR: { name: "South Korea", short: "Korea", region: "province" },
};
export const countryName = (co) => COUNTRIES[co]?.name || co;
export const countryShort = (co) => COUNTRIES[co]?.short || co;
/** For use mid-sentence: "the United States", "the United Kingdom", "Canada". */
export const countryThe = (co) => (co === "US" || co === "GB" ? "the " : "") + countryName(co);

const REGION_NAMES = { ...STATE_NAMES, ...(META.regions || {}) };
export const regionName = (code) => REGION_NAMES[code] || code || "";
/** Compact label for a card: "TX" for US states, the name or code for other regions. */
export const regionShort = (code) => {
  if (!code) return "";
  if (!code.includes("-")) return code;
  const name = REGION_NAMES[code] || "";
  return name && name.length <= 11 ? name : code.split("-")[1];
};
/** "Texas, USA", "Ontario, Canada", or just the country. */
export const placeOf = (p) => [p.st ? regionName(p.st) : "", countryShort(p.co)].filter(Boolean).join(", ");

/** Other names students use for Pakistani institutions, so "AKU" or "KEMU" finds their alumni. */
const SCHOOL_ALIASES = [
  [/^Aga Khan University/, "aku"],
  [/^University of the Punjab/, "pu punjab university"],
  [/^University of Karachi/, "ku karachi university"],
  [/^Dow Medical/, "dmc dow duhs dow university of health sciences"],
  [/^King Edward Medical/, "kemu kemc king edward medical college"],
  [/^NUST/, "national university of sciences and technology"],
  [/^UET/, "university of engineering and technology engineering university"],
  [/^COMSATS/, "ciit cui comsats institute of information technology"],
  [/^LUMS/, "lahore university of management sciences"],
  [/^Quaid-i-Azam University/, "qau quaid e azam quaid-e-azam quaid i azam university"],
  [/^NED University/, "ned uet nedu"],
  [/^University of Agriculture, Faisalabad/, "uaf"],
  [/^Rawalpindi Medical College/, "rmc rmu rawalpindi medical university"],
  [/^Government College, Lahore/, "gcu gc lahore government college university"],
  [/^University of Health Sciences/, "uhs"],
  [/^FAST-NUCES/, "fast nuces national university of computer and emerging sciences"],
  [/^Allama Iqbal Medical College/, "aimc"],
  [/^International Islamic University/, "iiu iiui"],
  [/^GIK Institute/, "giki ghulam ishaq khan institute"],
  [/^Bahauddin Zakariya/, "bzu"],
  [/^Khyber Medical College/, "kmc"],
  [/^Shifa College/, "shifa"],
  [/^Nishtar/, "nmu nishtar medical college"],
  [/^Sindh Medical College/, "smc"],
  [/^Forman Christian/, "fccu fcc forman"],
  [/^UMT/, "university of management and technology"],
  [/^Mehran UET/, "muet mehran university"],
  [/^Fatima Jinnah Medical/, "fjmu fjmc fatima jinnah medical college"],
  [/^Islamia University of Bahawalpur/, "iub"],
  [/^SZABIST/, "shaheed zulfikar ali bhutto institute"],
  [/^IBA Karachi/, "institute of business administration"],
  [/^PMAS Arid/, "uaar arid agriculture university"],
  [/^Liaquat University of Medical/, "lumhs liaquat medical"],
  [/^Capital University of Science/, "cust"],
  [/^PIEAS/, "pakistan institute of engineering and applied sciences"],
  [/^Allama Iqbal Open University/, "aiou"],
  [/^Government College University, Faisalabad/, "gcuf"],
  [/^Army Medical College/, "amc"],
  [/^Information Technology University/, "itu"],
  [/^National College of Arts/, "nca"],
  [/^Punjab Medical College/, "pmc"],
  [/^University of Central Punjab/, "ucp"],
  [/^Mohammad Ali Jinnah University/, "maju"],
  [/^Institute of Management Sciences/, "imsciences"],
  [/^University of Azad Jammu/, "ajku"],
  [/^PIDE/, "pakistan institute of development economics"],
  [/^Lahore College for Women/, "lcwu"],
  [/^NUML/, "national university of modern languages"],
  [/^Jinnah Medical and Dental/, "jmdc"],
];
const schoolAliases = (a) => a.flatMap((s) => SCHOOL_ALIASES.filter(([rx]) => rx.test(s)).map(([, x]) => x)).join(" ");

// The surname to sort by: the last word of the name, leaving out anything in brackets and degrees after a comma
// ("Aamir Cheema, MD" is under C).
const lastName = (n) => n.replace(/\(.*?\)/g, "").split(",")[0].trim().split(/\s+/).pop().toLowerCase();

export const people = (window.PROFESSORS || []).map((p, i) => {
  const hidden = Boolean(p.hd); // they chose to show only their name and faculty profile link
  let fi = hidden ? -1 : FIELDS.indexOf(p.c);
  if (fi === -1 && !hidden) {
    FIELDS.push(p.c);
    fi = FIELDS.length - 1;
  }
  const a = p.a || [];
  const w = p.w || [];
  const co = hidden ? "" : p.co || "US";
  return {
    ...p,
    a,
    w,
    i,
    fi: hidden ? -1 : fi % 9,
    co,
    st: p.st || "",
    ro: hidden ? "" : p.ro || "professor",
    l: hidden ? "" : p.l || "educated",
    sv: SUPERVISION.people[p.id] || "",
    // The page that says it: their research-portal page when that differs from the listed profile.
    svUrl: SUPERVISION.links[p.id] || p.p,
    gr: GRANTS.people[p.id] || [],
    pb: null,
    last: lastName(p.n),
    hay: [p.n, p.u, p.d, p.t, p.r, p.f, p.k, a.join(" "), w.join(" "), REGION_NAMES[p.st] || "", COUNTRIES[co]?.name || "", co === "GB" ? "uk britain england" : "", schoolAliases(a)].join(" ").toLowerCase(),
  };
});
people.sort((x, y) => x.last.localeCompare(y.last) || x.n.localeCompare(y.n));
export const byId = new Map(people.map((p) => [p.id, p]));

// Search caches (see words() below), reset when paper titles arrive.
let vocab = null, lastQ = null, lastWords = [];

// publications.js is large, so it loads with async after the page is up. Attach it whenever it arrives, and
// make paper titles searchable from then on.
function attachPublications() {
  const data = window.PUBLICATIONS;
  if (!data || PUBLICATIONS.checked) return;
  Object.assign(PUBLICATIONS, data);
  for (const [id, pb] of Object.entries(data.people)) {
    const p = byId.get(id);
    if (!p) continue;
    p.pb = pb;
    p.hay += " " + pb.w.map((w) => w.t).join(" ").toLowerCase();
  }
  vocab = null;
  lastQ = null;
}
attachPublications();
window.addEventListener("humwatan:publications", attachPublications);
// Older share links to a duplicate spelling that has since been merged still open the right person.
for (const [old, id] of Object.entries(META.aliases || {})) if (!byId.has(old) && byId.has(id)) byId.set(old, byId.get(id));

export const fieldColor = (p) => (p.fi < 0 ? "var(--muted)" : `var(--f${p.fi})`);

/* ------------------------------------------------------- loaded on demand */

const getJson = (url) => fetch(url, { headers: { Accept: "application/json" } })
  .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status} for ${url}`))));

const asked = new Map(); // id -> the request bringing their card text, while it's on its way

/** Card text people.js leaves out (profile link, research), for anyone in the list who hasn't got it: one request
 * for all of them, and never twice for the same person at once. Resolves when it has arrived (or failed: the cards
 * still show everything else, and it is asked for again next time they're shown). */
export const hasCard = (p) => !REMOTE || p.p !== undefined;
export async function loadCards(list) {
  if (!REMOTE) return;
  const need = list.filter((p) => !hasCard(p) && !asked.has(p.id));
  if (need.length) {
    const req = getJson(`${API}/cards?` + need.map((p) => "id=" + encodeURIComponent(p.id)).join("&"))
      .then((rows) => addCards(rows))
      .catch(() => {})
      .finally(() => need.forEach((p) => asked.delete(p.id)));
    need.forEach((p) => asked.set(p.id, req));
  }
  await Promise.all(list.map((p) => asked.get(p.id)).filter(Boolean));
}
function addCards(rows) {
  for (const [id, row] of Object.entries(rows || {})) {
    const p = byId.get(id);
    if (p && !hasCard(p)) Object.assign(p, row);
  }
}


/* ------------------------------------------------------------------ state */

export const state = {
  q: "",
  countries: new Set(),
  roles: new Set(),
  fields: new Set(),
  schools: new Set(),
  states: new Set(),
  unis: new Set(),
  links: new Set(),
  active: false,
  email: false,
  phd: false,
  grant: false,
  sort: "relevance",
  view: "cards",
};
export const FACETS = ["countries", "fields", "schools", "states", "unis", "roles", "links"];
/** Countries that actually have people, largest first. */
export const COUNTRY_KEYS = Object.keys(COUNTRIES).filter((co) => people.some((p) => p.co === co))
  .sort((a, b) => people.filter((p) => p.co === b).length - people.filter((p) => p.co === a).length);

export const bus = new EventTarget();
const emit = (type, detail) => bus.dispatchEvent(new CustomEvent(type, { detail }));
export const on = (type, fn) => bus.addEventListener(type, (e) => fn(e.detail));

export function update(patch, { silent = false } = {}) {
  Object.assign(state, patch);
  if (!silent) changed();
}

export function toggle(facet, value, force) {
  const set = state[facet];
  const want = force ?? !set.has(value);
  if (want) set.add(value);
  else set.delete(value);
  changed();
}

/** Show just one value of a facet. Keeps the country lens unless the facet is the country itself. */
export function only(facet, value) {
  FACETS.forEach((f) => f !== "countries" && state[f].clear());
  if (facet === "countries") state.countries.clear();
  state.q = "";
  state.active = false;
  state.email = false;
  state.phd = false;
  state.grant = false;
  state[facet].add(value);
  changed();
}

export function reset() {
  FACETS.forEach((f) => state[f].clear());
  Object.assign(state, { q: "", active: false, email: false, phd: false, grant: false });
  changed();
}

/** The single country the page is focused on, or null for all countries. */
export const lens = () => (state.countries.size === 1 ? [...state.countries][0] : null);

/** Focus the whole page on one country (or all, with null). Drops regions and universities outside it; "all" drops
 *  every one. */
export function setLens(co) {
  state.countries = co ? new Set([co]) : new Set();
  for (const st of [...state.states]) {
    const p = people.find((x) => x.st === st);
    if (!co || (p && p.co !== co)) state.states.delete(st);
  }
  for (const u of [...state.unis]) {
    const p = people.find((x) => x.u === u);
    if (!co || (p && p.co !== co)) state.unis.delete(u);
  }
  changed();
}

let lastLens;
function changed() {
  writeUrl();
  // A new search on the server: show its results once they arrive, not a half-matched list in between.
  if (needsSearch()) return void startSearch();
  announce();
}

function announce() {
  emit("filters");
  const now = lens();
  if (now !== lastLens) {
    lastLens = now;
    emit("lens", now);
  }
}
export const syncLens = () => { lastLens = lens(); };

export const filterCount = () =>
  FACETS.reduce((n, f) => n + state[f].size, 0) + (state.active ? 1 : 0) + (state.email ? 1 : 0) + (state.phd ? 1 : 0) + (state.grant ? 1 : 0);
export const hasFilters = () => filterCount() > 0 || Boolean(state.q);
/* ---------------------------------------------------------------- search */

// A search word matches the start of a word ("cardio" finds "cardiology"), never the middle ("ai" must not find
// "Hasnain"). Words of three letters or fewer must match a whole word, so "AI", "ML" and "UET" mean themselves.
const rxCache = new Map();
export function termRx(w) {
  let rx = rxCache.get(w);
  if (!rx) {
    const body = w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    rx = new RegExp("(?<![\\p{L}\\p{N}])" + body + (w.length <= 3 ? "(?![\\p{L}\\p{N}])" : ""), "u");
    rxCache.set(w, rx);
  }
  return rx;
}

// Typo fallback: a word that matches nobody is swapped for the closest word in the directory ("cardiolgy").
function vocabulary() {
  if (!vocab) {
    vocab = new Map();
    for (const p of people) for (const t of p.hay.split(/[^\p{L}\p{N}]+/u)) if (t.length >= 4) vocab.set(t, (vocab.get(t) || 0) + 1);
  }
  return vocab;
}
function editDistance(a, b, max) {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    let best = i;
    for (let j = 1; j <= b.length; j++) {
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      best = Math.min(best, cur[j]);
    }
    if (best > max) return max + 1;
    prev = cur;
  }
  return prev[b.length];
}
function correct(w) {
  if (w.length < 4 || /\d/.test(w) || people.some((p) => termRx(w).test(p.hay))) return w;
  const max = w.length >= 8 ? 2 : 1;
  let best = null, bestD = max + 1, bestN = 0;
  for (const [t, n] of vocabulary()) {
    const d = editDistance(w, t, max);
    if (d < bestD || (d === bestD && d <= max && n > bestN)) { best = t; bestD = d; bestN = n; }
  }
  return best || w;
}

/* Searching on the server (REMOTE): the answer for the search box's words, best first. Until it arrives, or if
   it can't be had, the page falls back to matching what it has of everyone (names, universities, places). */
let hits = null;      // { q, rank: Map(id -> position), words, corrected } for the last answer
let asking = null;    // the search on its way
const answers = new Map();

const needsSearch = () => Boolean(REMOTE && state.q && hits?.q !== state.q);
/** True while the search box's words are being searched on the server. */
export const searching = () => needsSearch() && asking === state.q;
const remoteHits = () => (REMOTE && state.q && hits?.q === state.q && hits.rank ? hits : null);

function runSearch(q) {
  const key = q.toLowerCase().replace(/\s+/g, " ").trim();
  const settle = (answer) => {
    if (state.q !== q) return; // the box has changed since; its own search is under way
    asking = null;
    hits = answer
      ? { q, rank: new Map(answer.ids.map((id, i) => [byId.get(id)?.id || id, i])), words: answer.words, corrected: answer.corrected }
      : { q, rank: null }; // couldn't reach the server: match locally
    announce();
  };
  if (answers.has(key)) return settle(answers.get(key));
  asking = q;
  getJson(`${REMOTE}?q=${encodeURIComponent(q)}`)
    .then((answer) => { addCards(answer.cards); answers.set(key, answer); settle(answer); })
    .catch(() => settle(null));
}

/** Start the search for the page's first address (a shared link with ?q=); its results replace the first render. */
export function startSearch() {
  if (needsSearch() && asking !== state.q) runSearch(state.q);
}

/** The search box, split into words, with obvious typos corrected. */
export function words() {
  const h = remoteHits();
  if (h) return h.words;
  if (state.q !== lastQ) {
    lastQ = state.q;
    const typed = [...new Set(state.q.toLowerCase().split(/\s+/).filter(Boolean))];
    // Without everyone's full text here, a "correction" could only make things worse.
    lastWords = REMOTE ? typed : typed.map(correct);
  }
  return lastWords;
}
/** Words that were corrected, as [typed, used], to tell the reader. */
export function corrections() {
  const h = remoteHits();
  if (h) return h.corrected || [];
  const typed = [...new Set(state.q.toLowerCase().split(/\s+/).filter(Boolean))];
  return typed.map((w, i) => [w, words()[i]]).filter(([a, b]) => a !== b);
}

function matches(p, skip, ws) {
  if (skip !== "countries" && state.countries.size && !state.countries.has(p.co)) return false;
  if (skip !== "roles" && state.roles.size && !state.roles.has(p.ro)) return false;
  if (skip !== "fields" && state.fields.size && !state.fields.has(p.c)) return false;
  if (skip !== "schools" && state.schools.size && !p.a.some((s) => state.schools.has(s))) return false;
  if (skip !== "states" && state.states.size && !state.states.has(p.st)) return false;
  if (skip !== "unis" && state.unis.size && !state.unis.has(p.u)) return false;
  if (skip !== "links" && state.links.size && !state.links.has(p.l)) return false;
  if (state.active && p.s !== "active") return false;
  if (state.email && !p.m) return false;
  if (state.phd && !p.sv) return false;
  if (state.grant && !p.gr.length) return false;
  const h = remoteHits();
  if (h) return h.rank.has(p.id);
  if (ws.length && !ws.every((w) => termRx(w).test(p.hay))) return false;
  return true;
}

/* How well someone matches the search words: the same as the server's search (backend/app/site_search.py), for
   the copy of the site that runs without it. A match in the name counts most, then the job title or department,
   then research, then the university and the Pakistani universities attended, and paper titles; all the words
   together as a phrase count extra. */
function score(p, ws) {
  let s = 0;
  const lower = (x) => (x || "").toLowerCase();
  const name = lower(p.n), job = lower(`${p.t || ""} ${p.d || ""}`), research = lower(p.r), listed = lower(p.f);
  const uni = lower(p.u), schools = lower(p.a.join(" ") + " " + schoolAliases(p.a));
  const papers = (p.pb?.w || []).map((w) => lower(w.t));
  for (const w of ws) {
    const rx = termRx(w);
    if (rx.test(name)) s += 12;
    if (rx.test(job)) s += 7; // "Professor of Cardiology", "Department of Economics"
    const at = research.search(rx);
    if (at >= 0) s += 6 + (at < 60 ? 1 : 0); // named first: their main subject
    else if (rx.test(listed)) s += 4;
    if (rx.test(uni)) s += 3;
    if (rx.test(schools)) s += 3;
    s += Math.min(papers.filter((t) => rx.test(t)).length, 3);
  }
  if (ws.length > 1) {
    const phrase = new RegExp("(?<![\\p{L}\\p{N}])" + ws.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("[^\\p{L}\\p{N}]+"), "u");
    if ([name, job, research, listed, uni, schools].some((x) => phrase.test(x))) s += 6;
  }
  return s;
}

/** How much there is to read about someone: among equal matches, the fuller listing comes first. */
const rich = (p) => (p.s === "active" ? 2 : 0) + (p.r ? 1 : 0) + (p.pb?.w?.length ? 1 : 0) + (p.t ? 1 : 0)
  + (p.sv ? 1 : 0) + (p.gr.length ? 1 : 0);

export function results() {
  const ws = words();
  const list = people.filter((p) => matches(p, null, ws));
  const by = state.sort;
  const h = remoteHits();
  if (by === "relevance" && h) {
    list.sort((a, b) => h.rank.get(a.id) - h.rank.get(b.id));
  } else if (by === "relevance" && ws.length) {
    const scores = new Map(list.map((p) => [p, score(p, ws)]));
    list.sort((a, b) => scores.get(b) - scores.get(a) || rich(b) - rich(a) || a.last.localeCompare(b.last));
  } else if (by === "university") {
    list.sort((a, b) => nameOnly(a) - nameOnly(b) || a.u.localeCompare(b.u) || a.last.localeCompare(b.last));
  } else if (by === "country") {
    list.sort((a, b) => nameOnly(a) - nameOnly(b) || COUNTRY_KEYS.indexOf(a.co) - COUNTRY_KEYS.indexOf(b.co) || regionName(a.st).localeCompare(regionName(b.st)) || a.u.localeCompare(b.u) || a.last.localeCompare(b.last));
  } else if (by === "field") {
    list.sort((a, b) => nameOnly(a) - nameOnly(b) || a.fi - b.fi || a.last.localeCompare(b.last));
  }
  return list;
}

/** 1 for someone who shows only their name: no university, country or field to sort them by. */
const nameOnly = (p) => (p.hd ? 1 : 0);

/** Counts for each value of a facet, given every other active filter. */
export function facetCounts(facet) {
  const ws = words();
  const counts = new Map();
  for (const p of people) {
    if (!matches(p, facet, ws)) continue;
    const values = VALUES[facet](p);
    for (const v of values) if (v) counts.set(v, (counts.get(v) || 0) + 1);
  }
  return counts;
}

const VALUES = {
  countries: (p) => [p.co],
  roles: (p) => [p.ro],
  fields: (p) => [p.c],
  schools: (p) => p.a,
  states: (p) => [p.st],
  unis: (p) => [p.u],
  links: (p) => [p.l],
};

/** Totals for the visualisations, across everyone or a given group. */
export function totals(key, group = people) {
  const counts = new Map();
  const get = VALUES[key] || ((p) => [p[key]]);
  for (const p of group) for (const v of get(p)) if (v) counts.set(v, (counts.get(v) || 0) + 1);
  return [...counts.entries()].sort((a, b) => b[1] - a[1]);
}

/** Everyone in the current country lens. */
export const inLens = () => {
  const co = lens();
  return co ? people.filter((p) => p.co === co) : people;
};

/* -------------------------------------------------------------------- url */

const PARAMS = { q: "q", countries: "country", roles: "role", fields: "field", schools: "school", states: "state", unis: "uni", links: "link" };

export function readUrl() {
  const u = new URLSearchParams(location.search);
  state.q = u.get("q") || "";
  for (const f of FACETS) {
    state[f] = new Set(u.getAll(PARAMS[f]).filter(Boolean));
  }
  state.active = u.get("active") === "1";
  state.email = u.get("email") === "1";
  state.phd = u.get("phd") === "1";
  state.grant = u.get("grant") === "1";
  state.sort = ["relevance", "name", "university", "country", "field"].includes(u.get("sort")) ? u.get("sort") : "relevance";
  state.view = u.get("view") === "list" ? "list" : "cards";
  return u.get("p");
}

/** The search and filters as a query string ("?q=…&school=…"), or "" for none. */
function queryFor({ open } = {}) {
  const u = new URLSearchParams();
  if (state.q) u.set("q", state.q);
  for (const f of FACETS) for (const v of state[f]) u.append(PARAMS[f], v);
  if (state.active) u.set("active", "1");
  if (state.email) u.set("email", "1");
  if (state.phd) u.set("phd", "1");
  if (state.grant) u.set("grant", "1");
  if (state.sort !== "relevance") u.set("sort", state.sort);
  if (state.view !== "cards") u.set("view", state.view);
  if (open) u.set("p", open);
  const qs = u.toString();
  return qs ? "?" + qs : "";
}

export const urlFor = ({ open } = {}) => location.pathname + queryFor({ open }) + location.hash;

/** The directory's own page, with the current search and filters: where the home page's searches and clicks lead. */
export const directoryUrl = () => "/directory" + queryFor();

let openId = null;
export function writeUrl(open = openId) {
  openId = open;
  // Only the directory keeps its search and filters in the address. (The static copy has it on the home page.)
  if (!document.getElementById("grid")) return;
  history.replaceState(null, "", urlFor({ open }));
}
export const absoluteUrl = (open) => new URL(urlFor({ open }), location.href).href;

/* -------------------------------------------------------------- selection */

/** A person's own page on the live site; the static copy opens people in the side panel instead. */
export const profileUrl = (id) => (REMOTE ? `/people/${encodeURIComponent(id)}` : `?p=${encodeURIComponent(id)}`);
export const openProfessor = (id, list) => (REMOTE ? location.assign(profileUrl(id)) : emit("open", { id, list }));
