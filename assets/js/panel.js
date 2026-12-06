import { $, $$, esc, fmt, initials, shortSchool, toast, copyText, ICONS } from "./utils.js";
import {
  people, byId, FIELD_SHORT, LINKS, STATUS, ROLES, SUPERVISION, GRANTS, PUBLICATIONS, on, only, toggle,
  writeUrl, absoluteUrl, fieldColor, countryName, regionName, placeOf,
} from "./store.js";
import { goToDirectory } from "./viz.js";

const panel = () => $("#panel");
const backdrop = () => $("#panel-backdrop");
let mode = null;
let current = null;
let list = people;
let lastFocus = null;

/* ----------------------------------------------------------------- shell */

function show() {
  const p = panel();
  if (!p.hidden) return;
  lastFocus = document.activeElement;
  p.hidden = false;
  backdrop().hidden = false;
  p.classList.remove("closing");
  backdrop().classList.remove("closing");
  document.body.classList.add("locked");
  requestAnimationFrame(() => p.focus());
}

export function close() {
  const p = panel();
  if (p.hidden) return;
  p.classList.add("closing");
  backdrop().classList.add("closing");
  const done = () => {
    p.hidden = true;
    backdrop().hidden = true;
    p.classList.remove("closing");
    backdrop().classList.remove("closing");
  };
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) done();
  else setTimeout(done, 280);
  document.body.classList.remove("locked");
  mode = null;
  current = null;
  writeUrl(null);
  if (lastFocus && document.contains(lastFocus)) lastFocus.focus({ preventScroll: true });
}

/* ------------------------------------------------------------ professor */

function similar(p) {
  const rw = new Set((p.r || "").toLowerCase().match(/[a-z]{5,}/g) || []);
  return people
    .filter((x) => x.id !== p.id)
    .map((x) => {
      let s = 0;
      if (x.a.some((a) => p.a.includes(a))) s += 3;
      if (x.c === p.c) s += 2;
      if (x.st && x.st === p.st) s += 1;
      if (x.co === p.co) s += 1;
      const xw = (x.r || "").toLowerCase().match(/[a-z]{5,}/g) || [];
      s += Math.min(3, xw.filter((w) => rw.has(w)).length);
      return [x, s];
    })
    .filter(([, s]) => s >= 4)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 4)
    .map(([x]) => x);
}

function professorHtml(p) {
  const badges = [
    `<span class="badge">${esc(STATUS[p.s] || p.s)}</span>`,
    `<span class="badge">${esc(ROLES[p.ro] || p.ro)}</span>`,
    `<span class="badge">${esc(LINKS[p.l] || "Connection to Pakistan")}</span>`,
    p.m ? `<span class="badge badge-mail">Email on profile</span>` : "",
    p.sv ? `<span class="badge badge-phd">Accepting PhD students</span>` : "",
    p.gr.length ? `<span class="badge badge-grant">Active research grant</span>` : "",
  ].join("");
  const ties = p.a.length
    ? `<ul class="ties" style="margin-top:0.9rem">${p.a.map((s) => `<li><button type="button" class="tie" data-school="${esc(s)}">${esc(s)} · see all alumni</button></li>`).join("")}</ul>`
    : "";
  const sourceUrl = p.e || p.p;
  const quote = p.q
    ? `<blockquote class="p-quote">${esc(p.q)}<cite>From <a href="${esc(sourceUrl)}" target="_blank" rel="noopener">the public source</a></cite></blockquote>`
    : p.e ? `<p style="margin-top:0.75rem"><a href="${esc(p.e)}" target="_blank" rel="noopener">See the public source ${ICONS.external.replace("<svg", '<svg style="display:inline;width:14px;height:14px;vertical-align:-2px"')}</a></p>` : "";
  const sims = similar(p);
  return `
    <div class="p-head" style="--fc:${fieldColor(p)}">
      <span class="avatar" aria-hidden="true">${esc(initials(p.n))}</span>
      <div>
        <p class="eyebrow" style="color:${fieldColor(p)}">${esc(FIELD_SHORT[p.c] || p.c)}</p>
        <h2 id="panel-title">${esc(p.n)}</h2>
      </div>
    </div>
    <div>
      <p class="p-title">${esc(p.t)}</p>
      <p class="p-where">${p.d ? esc(p.d) + "<br>" : ""}<strong>${esc(p.u)}</strong> · ${esc(placeOf(p))}</p>
      <div class="p-badges">${badges}</div>
      <div class="p-actions">
        <a class="btn primary" href="${esc(p.p)}" target="_blank" rel="noopener">Open faculty profile ${ICONS.external}</a>
        <button type="button" class="btn ghost" data-act="link">${ICONS.link} Copy link</button>
      </div>
    </div>
    <section class="p-section"><h3>Research</h3><p>${esc(p.r)}</p></section>
    <section class="p-section">
      <h3>Connection to Pakistan</h3>
      <p class="p-connection">${esc(p.k)}</p>
      ${ties}
      ${quote}
    </section>
    <section class="p-section">
      <h3>At a glance</h3>
      <dl class="p-dl">
        <dt>University</dt><dd>${esc(p.u)}</dd>
        ${p.d ? `<dt>Department</dt><dd>${esc(p.d)}</dd>` : ""}
        ${p.f ? `<dt>Field as listed</dt><dd>${esc(p.f)}</dd>` : ""}
        <dt>Country</dt><dd>${esc(countryName(p.co))}</dd>
        ${p.st ? `<dt>${p.co === "US" ? "State" : "Region"}</dt><dd>${esc(regionName(p.st))}</dd>` : ""}
        <dt>Role</dt><dd>${esc(ROLES[p.ro] || p.ro)}${p.ro === "researcher" ? ". Often a friendly first contact, though they usually can’t admit students on their own." : ""}</dd>
        ${p.sv ? `<dt>PhD students</dt><dd>Their <a href="${esc(p.svUrl)}" target="_blank" rel="noopener">${p.svUrl === p.p ? "university profile" : "university research profile"}</a> says “${esc(p.sv)}”${checkedOn()}. That usually means they are open to supervising; ask whether funding is available.</dd>` : ""}
        ${p.gr.length ? `<dt>Research funding</dt><dd>${grantLine(p.gr)}</dd>` : ""}
        ${p.pb?.w?.length ? `<dt>Recent papers</dt><dd>${paperLine(p.pb)}</dd>` : ""}
        <dt>Status</dt><dd>${esc(STATUS[p.s] || p.s)}${p.s !== "active" ? ". Less likely to take new students." : ""}</dd>
        <dt>Contact</dt><dd>${p.m ? "Their faculty profile publishes an email address." : "Use the contact details on their faculty profile."} We don’t copy emails here.</dd>
      </dl>
      <p class="p-fix">Something out of date? <button type="button" class="link-btn" data-form="correct" data-id="${esc(p.id)}">Suggest a correction</button>. If this is you, you can also ask to be removed.</p>
    </section>
    ${sims.length ? `<section class="p-section"><h3>You might also look at</h3><div class="similar">${sims.map((x) => `
      <button type="button" data-open="${esc(x.id)}" style="--fc:${fieldColor(x)}"><span class="avatar" aria-hidden="true">${esc(initials(x.n))}</span>
      <span><strong>${esc(x.n)}</strong><span>${esc(x.u)}${x.a[0] ? " · " + esc(shortSchool(x.a[0])) : ""}</span></span></button>`).join("")}</div></section>` : ""}
  `;
}

/** "December 2026", from an ISO date. */
function monthYear(iso) {
  const d = iso ? new Date(iso + "T00:00:00") : null;
  return d && !isNaN(d) ? d.toLocaleDateString("en-GB", { month: "long", year: "numeric" }) : "";
}

/** " (checked December 2026)", from the date the supervision data was built. */
function checkedOn(when = SUPERVISION.checked) {
  const m = monthYear(when);
  return m ? ` (checked ${m})` : "";
}

const FUNDERS = { NIH: "NIH", NSF: "NSF", UKRI: "UKRI", ARC: "the Australian Research Council" };

/** The person's active grants, newest-ending first, each linking to its public record. */
function grantLine(grants) {
  const items = grants.map((g) => `<li><a href="${esc(g.u)}" target="_blank" rel="noopener">${esc(g.t)}</a> <span class="muted">${esc(FUNDERS[g.s] || g.s)}, until ${esc(monthYear(g.e))}</span></li>`).join("");
  const lead = grants.length > 1 ? `Leads ${grants.length === 3 ? "at least 3" : grants.length} active research grants` : "Leads an active research grant";
  return `${lead}, according to public grant records${checkedOn(GRANTS.checked)}:<ul class="grant-list">${items}</ul>Grants often pay for PhD students and research assistants, but this doesn’t mean a funded place is open; ask them.`;
}

/** Their latest papers at this university, newest first, each linking to the paper (its DOI where there is one). */
function paperLine(pb) {
  const link = (u, text) => /^https:\/\//.test(u || "") ? `<a href="${esc(u)}" target="_blank" rel="noopener">${text}</a>` : text;
  const items = pb.w.map((w) => `<li>${link(w.u, esc(w.t))} <span class="muted">${[w.v, w.y].filter(Boolean).map(esc).join(", ")}</span></li>`).join("");
  return `<ul class="grant-list">${items}</ul>From ${link(`https://openalex.org/authors/${encodeURIComponent(pb.a)}`, "OpenAlex")}, the open catalogue of research, matched by name, university and research area${checkedOn(PUBLICATIONS.checked)}. Reading one or two before you write to them makes for a much better first email.`;
}

/* ------------------------------------------------------------ open views */

export function openProfessor(id, fromList) {
  const p = byId.get(id);
  if (!p) return;
  if (fromList && fromList.length) list = fromList.some((x) => x.id === id) ? fromList : people;
  mode = "prof";
  current = p;
  show();
  panel().classList.remove("narrow");
  $("#panel-nav").hidden = false;
  const body = $("#panel-body");
  body.innerHTML = professorHtml(p);
  body.scrollTop = 0;
  const idx = list.findIndex((x) => x.id === id);
  $("#panel-prev").disabled = idx <= 0;
  $("#panel-next").disabled = idx < 0 || idx >= list.length - 1;
  $("#panel-pos").textContent = idx >= 0 ? `${fmt(idx + 1)} of ${fmt(list.length)}` : "";
  panel().setAttribute("aria-label", p.n);
  writeUrl(p.id);
}

export function openView({ label, html, mount }) {
  mode = "view";
  current = null;
  show();
  panel().classList.add("narrow");
  $("#panel-nav").hidden = true;
  const body = $("#panel-body");
  body.innerHTML = html;
  body.scrollTop = 0;
  panel().setAttribute("aria-label", label);
  writeUrl(null);
  if (mount) mount(body);
}

function step(dir) {
  if (mode !== "prof" || !current) return;
  const idx = list.findIndex((x) => x.id === current.id);
  const next = list[idx + dir];
  if (next) openProfessor(next.id, list);
}

/* ---------------------------------------------------------------- events */

export function initPanel() {
  // Papers load after the page; if someone's panel is already open when they arrive, show them.
  window.addEventListener("humwatan:publications", () => {
    if (mode === "prof" && current?.pb) {
      const top = $("#panel-body").scrollTop;
      openProfessor(current.id, list);
      $("#panel-body").scrollTop = top;
    }
  });
  $("#panel-close").addEventListener("click", close);
  $("#panel-backdrop").addEventListener("click", close);
  $("#panel-prev").addEventListener("click", () => step(-1));
  $("#panel-next").addEventListener("click", () => step(1));

  panel().addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    const typing = e.target.closest("input, textarea, select");
    if (!typing && e.key === "ArrowRight") step(1);
    if (!typing && e.key === "ArrowLeft") step(-1);
    if (e.key === "Tab") {
      const f = $$('a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])', panel()).filter((el) => el.offsetParent !== null);
      if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && (document.activeElement === first || document.activeElement === panel())) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });

  $("#panel-body").addEventListener("click", async (e) => {
    const t = e.target.closest("[data-act], [data-open], [data-school]");
    if (!t) return;
    if (t.dataset.open) return openProfessor(t.dataset.open, list);
    if (t.dataset.school) {
      only("schools", t.dataset.school);
      close();
      goToDirectory();
      return;
    }
    const act = t.dataset.act;
    if (act === "link" && current) {
      toast((await copyText(absoluteUrl(current.id))) ? "Link to this professor copied" : "Couldn’t copy the link");
    }
  });

  on("open", ({ id, list: l }) => openProfessor(id, l));
}
