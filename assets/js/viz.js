import { $, $$, esc, fmt, plural, cssVar, onVisible, animateNumber, reducedMotion, shortSchool } from "./utils.js";
import {
  people, FIELDS, FIELD_SHORT, META, COUNTRIES, COUNTRY_KEYS, ROLES, totals, only, openProfessor, on,
  lens, setLens, inLens, countryName, countryShort, countryThe, regionName, placeOf,
  directoryUrl,
} from "./store.js";
import { WORLD } from "./world.js";

export function goToDirectory() {
  // The directory has its own page; the static copy has it further down this one.
  if (!$("#directory")) return void location.assign(directoryUrl());
  $("#directory").scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" });
}
const scrollTo = (el) => el.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" });

/* ==========================================================================
   Night sky: one point of light per person, clustered by field or by country
   ========================================================================== */
export function initSky() {
  const canvas = $("#sky-canvas");
  const tip = $("#sky-tip");
  const wrap = $("#sky");
  const ctx = canvas.getContext("2d");
  const motion = !reducedMotion();
  const glow = FIELDS.map((_, i) => cssVar(`--g${i % 9}`) || "#9fd");
  const muted = cssVar("--night-muted") || "#93A89C";

  let W = 0, H = 0, dpr = 1;
  let dots = [];
  let clusters = [];
  let hover = null;
  let focusField = null;
  let lensCo = lens();
  let groupBy = "field";
  const LABEL_FONT = '500 10.5px "IBM Plex Mono", monospace';
  let started = 0;
  let running = false;
  let visible = true;

  const groups = () => groupBy === "country"
    ? COUNTRY_KEYS.map((co) => ({ key: co, label: countryName(co), short: countryShort(co), list: people.filter((p) => p.co === co) }))
    : FIELDS.map((f) => ({ key: f, label: FIELD_SHORT[f] || f, list: people.filter((p) => p.c === f) })).filter((g) => g.list.length);
  const dimmed = (p) => (focusField && p.c !== focusField) || (lensCo && p.co !== lensCo);

  function layout() {
    const rect = wrap.getBoundingClientRect();
    W = Math.max(280, rect.width);
    H = Math.max(260, rect.height);
    dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const radius = (n, s) => s * Math.sqrt(n) * 0.56 + 8;
    const gs = groups();
    let spacing = Math.max(4.6, Math.min(8.5, Math.sqrt((W * H * 0.34) / people.length)));
    // On small canvases, tighten the dots until every cluster (and the gap around it) fits.
    const fill = (s) => gs.reduce((a, g) => a + Math.PI * (radius(g.list.length, s) + 13) ** 2, 0) / (W * H);
    while (spacing > 2.4 && fill(spacing) > 0.62) spacing *= 0.96;
    const dotScale = Math.min(1, spacing / 4.6);
    clusters = gs.map((g, gi) => {
      const r = radius(g.list.length, spacing);
      const angle = gi * 2.399963;
      const d = gi === 0 ? 0 : Math.min(W, H) * 0.18 * Math.sqrt(gi);
      return { ...g, gi, r, x: W * 0.5 + Math.cos(angle) * d, y: H * 0.47 + Math.sin(angle) * d * 0.8 };
    });
    // Relax overlapping clusters and keep them inside the canvas.
    for (let k = 0; k < 400; k++) {
      for (let a = 0; a < clusters.length; a++) {
        const A = clusters[a];
        for (let b = a + 1; b < clusters.length; b++) {
          const B = clusters[b];
          const dx = B.x - A.x, dy = B.y - A.y;
          const dist = Math.hypot(dx, dy) || 0.01;
          const min = A.r + B.r + 26;
          if (dist < min) {
            const push = (min - dist) / 2;
            const ux = dx / dist, uy = dy / dist;
            const wa = B.r / (A.r + B.r), wb = A.r / (A.r + B.r);
            A.x -= ux * push * wa * 2; A.y -= uy * push * wa * 2;
            B.x += ux * push * wb * 2; B.y += uy * push * wb * 2;
          }
        }
        A.x += (W * 0.5 - A.x) * 0.004;
        A.y += (H * 0.48 - A.y) * 0.004;
        A.x = Math.min(W - A.r - 8, Math.max(A.r + 8, A.x));
        A.y = Math.min(H - A.r - 28, Math.max(A.r + 22, A.y));
      }
    }

    placeLabels();

    const prev = new Map(dots.map((d) => [d.p.id, d]));
    dots = [];
    clusters.forEach((c) => {
      // Within a country, keep each field together so the colours read as bands.
      const list = groupBy === "country" ? [...c.list].sort((a, b) => a.fi - b.fi) : c.list;
      const n = list.length;
      list.forEach((p, j) => {
        const rr = c.r * Math.sqrt((j + 0.5) / n) * 0.94;
        const th = j * 2.399963 + c.gi;
        const old = prev.get(p.id);
        const tx = c.x + Math.cos(th) * rr;
        const ty = c.y + Math.sin(th) * rr;
        dots.push({
          p, tx, ty,
          sx: old ? old.x : W * 0.5 + (Math.random() - 0.5) * W * 1.1,
          sy: old ? old.y : H * 0.5 + (Math.random() - 0.5) * H * 1.1,
          x: tx, y: ty,
          r: (p.s === "active" ? 1.8 : 1.35) * Math.max(0.7, dotScale),
          phase: old ? old.phase : Math.random() * Math.PI * 2,
          speed: old ? old.speed : 0.6 + Math.random() * 1.4,
          delay: old ? (j / n) * 250 : Math.random() * 600 + (j / n) * 500,
          color: glow[p.fi],
        });
      });
    });
    started = performance.now();
    draw(started);
  }

  // Put each cluster's name above it, or below when that would run into another name,
  // and keep it inside the canvas. Narrow canvases use the short country names.
  function placeLabels() {
    ctx.font = LABEL_FONT;
    const placed = [];
    const overCluster = (b) => clusters.some((o) =>
      Math.hypot(Math.max(b.x0, Math.min(o.x, b.x1)) - o.x, Math.max(b.y0, Math.min(o.y, b.y1)) - o.y) < o.r * 0.94 + 3); // dots fill 94% of r
    const overLabel = (b) => placed.some((o) => b.x0 < o.x1 + 6 && b.x1 > o.x0 - 6 && b.y0 < o.y1 + 6 && b.y1 > o.y0 - 6);
    for (const c of [...clusters].sort((a, b) => b.r - a.r)) {
      const name = (W < 520 && c.short) || c.label;
      c.text = name.toUpperCase() + (groupBy === "country" ? "  " + fmt(c.list.length) : "");
      const w = ctx.measureText(c.text).width;
      const box = (cx, y) => {
        const x = Math.min(W - w / 2 - 4, Math.max(w / 2 + 4, cx));
        return { x0: x - w / 2, x1: x + w / 2, y0: y - 10, y1: y + 2, x, y };
      };
      const above = c.y - c.r - 9, below = c.y + c.r + 17, shift = c.r * 0.7;
      const options = [
        { ...box(c.x, above), plain: true }, { ...box(c.x, below), plain: true },
        box(c.x + c.r + 8 + w / 2, c.y + 4), box(c.x - c.r - 8 - w / 2, c.y + 4),
        box(c.x + shift, above + shift * 0.3), box(c.x - shift, above + shift * 0.3),
        box(c.x + shift, below - shift * 0.3), box(c.x - shift, below - shift * 0.3),
      ].filter((b) => b.y0 >= 0 && b.y1 <= H - 30); // the bottom strip holds the toggle
      // Best a spot clear of everything; then one that only crosses other dots (the name gets a
      // dark outline); with neither, leave the name out: the legend and the hover card still give it.
      const pick = options.find((b) => !overCluster(b) && !overLabel(b)) || options.find((b) => b.plain && !overLabel(b));
      c.lx = pick ? pick.x : null;
      if (!pick) continue;
      placed.push(pick);
      c.ly = pick.y;
    }
  }

  function draw(now) {
    const t = now - started;
    ctx.clearRect(0, 0, W, H);
    ctx.globalCompositeOperation = "lighter";
    for (const d of dots) {
      const k = motion ? Math.min(1, Math.max(0, (t - d.delay) / 1400)) : 1;
      const e = 1 - Math.pow(1 - k, 3);
      const drift = motion ? Math.sin(now / 1800 + d.phase) * 0.8 : 0;
      d.x = d.sx + (d.tx - d.sx) * e + drift;
      d.y = d.sy + (d.ty - d.sy) * e + (motion ? Math.cos(now / 2100 + d.phase) * 0.8 : 0);
      const tw = motion ? 0.62 + 0.38 * Math.sin(now / 1000 * d.speed + d.phase) : 0.9;
      const dim = dimmed(d.p) ? 0.14 : 1;
      ctx.globalAlpha = tw * dim * (0.25 + 0.75 * e);
      ctx.fillStyle = d.color;
      ctx.beginPath();
      ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
      ctx.fill();
      if (dim === 1 && d.p.s === "active") {
        ctx.globalAlpha *= 0.18;
        ctx.beginPath();
        ctx.arc(d.x, d.y, d.r * 3.2, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.globalCompositeOperation = "source-over";

    // Cluster labels
    const labelAlpha = motion ? Math.min(1, Math.max(0, (t - 900) / 700)) : 1;
    ctx.font = LABEL_FONT;
    ctx.textAlign = "center";
    ctx.lineJoin = "round";
    ctx.lineWidth = 3;
    ctx.strokeStyle = "rgba(8, 19, 14, 0.85)";
    for (const c of clusters) {
      const off = groupBy === "country" ? lensCo && c.key !== lensCo : focusField && c.key !== focusField;
      ctx.globalAlpha = labelAlpha * (off ? 0.25 : 1);
      ctx.fillStyle = muted;
      if (c.lx == null) continue;
      ctx.strokeText(c.text, c.lx, c.ly);
      ctx.fillText(c.text, c.lx, c.ly);
    }
    ctx.globalAlpha = 1;

    if (hover) {
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.arc(hover.x, hover.y, 7, 0, Math.PI * 2);
      ctx.stroke();
      ctx.globalAlpha = 0.35;
      ctx.beginPath();
      ctx.arc(hover.x, hover.y, 12, 0, Math.PI * 2);
      ctx.stroke();
      ctx.globalAlpha = 1;
    }
  }

  // Thousands of dots a frame is a lot for a phone. Once they have settled, the slow twinkle looks the same at
  // 30 frames a second, which leaves the phone free to answer taps; and nothing is drawn while a panel covers it.
  const touch = window.matchMedia("(pointer: coarse)").matches;
  let lastDraw = 0;
  function loop(now) {
    if (!visible) { running = false; return; }
    const covered = document.body.classList.contains("locked");
    const settled = now - started > 2600;
    if (!motion || (!covered && !(touch && settled && now - lastDraw < 28))) {
      draw(now);
      lastDraw = now;
    }
    if (motion) requestAnimationFrame(loop);
    else running = false;
  }
  function start() {
    if (running) return;
    running = true;
    requestAnimationFrame(loop);
  }

  function nearest(mx, my) {
    let best = null, bd = 196;
    for (const d of dots) {
      if (dimmed(d.p)) continue;
      const dd = (d.x - mx) ** 2 + (d.y - my) ** 2;
      if (dd < bd) { bd = dd; best = d; }
    }
    return best;
  }

  function showTip(d) {
    if (!d) { tip.hidden = true; return; }
    const p = d.p;
    tip.innerHTML =
      `<strong>${esc(p.n)}</strong><span>${esc(p.u)}</span><span>${esc(placeOf(p))}</span>` +
      (p.a.length ? `<span>Studied at ${esc(p.a.map(shortSchool).join(", "))}</span>` : "") +
      `<em style="color:${d.color}">${esc(FIELD_SHORT[p.c] || p.c)}${p.ro !== "professor" ? " · " + esc(ROLES[p.ro]) : ""}</em>`;
    tip.hidden = false;
    const x = Math.min(Math.max(d.x, 110), W - 110);
    tip.style.left = x + "px";
    tip.style.top = d.y + "px";
    if (d.y < 120) tip.style.transform = "translate(-50%, 18px)";
    else tip.style.transform = "";
  }

  let lastTouch = null;
  canvas.addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch") return;
    const r = canvas.getBoundingClientRect();
    hover = nearest(e.clientX - r.left, e.clientY - r.top);
    canvas.style.cursor = hover ? "pointer" : "crosshair";
    showTip(hover);
    if (!motion) draw(performance.now());
  });
  canvas.addEventListener("pointerleave", () => {
    hover = null;
    showTip(null);
    if (!motion) draw(performance.now());
  });
  canvas.addEventListener("click", (e) => {
    const r = canvas.getBoundingClientRect();
    const d = nearest(e.clientX - r.left, e.clientY - r.top);
    if (!d) return;
    if (e.pointerType === "touch" || lastTouch === "touch") {
      if (hover !== d) {
        hover = d;
        showTip(d);
        return;
      }
    }
    openProfessor(d.p.id, lensCo ? people.filter((p) => p.co === lensCo) : people);
  });
  canvas.addEventListener("pointerdown", (e) => { lastTouch = e.pointerType; });

  // Group by field or by country
  const toggle = $("#sky-group");
  const caption = $(".sky-caption");
  const setGroup = (g) => {
    groupBy = g;
    $$("button", toggle).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.group === g)));
    caption.textContent = g === "country"
      ? "Each point of light is one person, grouped by country and coloured by field."
      : "Each point of light is one person, grouped by field. Hover to meet them.";
    canvas.setAttribute("aria-label", g === "country"
      ? "Each dot is one person, grouped by country. Hover to see who they are; click to open their details."
      : "Each dot is one person, grouped by field. Hover to see who they are; click to open their details.");
    layout();
    start();
  };
  toggle.addEventListener("click", (e) => {
    const b = e.target.closest("[data-group]");
    if (b && b.dataset.group !== groupBy) setGroup(b.dataset.group);
  });

  let lastW = 0, lastH = 0;
  const ro = new ResizeObserver(() => {
    const r = wrap.getBoundingClientRect();
    if (Math.abs(r.width - lastW) < 1 && Math.abs(r.height - lastH) < 1) return;
    lastW = r.width; lastH = r.height;
    layout();
  });
  ro.observe(wrap);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible) start();
    }).observe(wrap);
  }
  layout();
  start();
  // Label widths are measured, so measure again once the mono font has arrived.
  document.fonts?.ready.then(() => { placeLabels(); if (!motion) draw(performance.now()); });

  on("lens", (co) => {
    lensCo = co;
    if (!motion) draw(performance.now());
  });

  return {
    focus(field) {
      focusField = field;
      if (!motion) draw(performance.now());
    },
  };
}

export function initLegend(sky) {
  const ul = $("#sky-legend");
  const counts = new Map(totals("fields"));
  ul.innerHTML = FIELDS.filter((f) => counts.get(f))
    .map((f) => `<li><button type="button" data-field="${esc(f)}" style="color:var(--g${FIELDS.indexOf(f) % 9})"><i></i><span style="color:var(--night-ink)">${esc(FIELD_SHORT[f] || f)}</span><small>${fmt(counts.get(f))}</small></button></li>`)
    .join("");
  ul.addEventListener("mouseover", (e) => {
    const b = e.target.closest("button");
    if (b) sky.focus(b.dataset.field);
  });
  ul.addEventListener("mouseleave", () => sky.focus(null));
  ul.addEventListener("focusin", (e) => {
    const b = e.target.closest("button");
    if (b) sky.focus(b.dataset.field);
  });
  ul.addEventListener("focusout", () => sky.focus(null));
  ul.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    only("fields", b.dataset.field);
    goToDirectory();
  });
}

/* ==========================================================================
   Numbers
   ========================================================================== */
export function initStats() {
  const unis = new Set(people.filter((p) => p.u).map((p) => p.co + "|" + p.u)).size;
  const schools = new Set(people.flatMap((p) => p.a)).size;
  const items = [
    [people.length, "professors, lecturers and researchers, each with a public source"],
    [COUNTRY_KEYS.length, "countries, from the United States to South Korea"],
    [unis, "universities and medical schools abroad"],
    [schools, "Pakistani institutions they studied at"],
    [META.universitiesChecked || 0, "universities checked, department by department"],
  ].filter(([n]) => n > 0);
  const root = $("#stats");
  root.innerHTML = items.map(([n, label]) => `<div class="stat"><div class="stat-num" data-to="${n}">0</div><p class="stat-label">${esc(label)}</p></div>`).join("");
  onVisible(root, () => $$(".stat-num", root).forEach((el, i) => setTimeout(() => animateNumber(el, +el.dataset.to), i * 90)));
  $("#hero-lede").textContent = `${fmt(people.length)} academics in ${COUNTRY_KEYS.length} countries who were born, raised, educated or worked in Pakistan. Search by the Pakistani university they attended, their field, or where they teach now.`;
}

/* ==========================================================================
   Country lens: one control that focuses the bridge and the map on a country
   ========================================================================== */
// The Bridge and the Map each have a row of country chips. They share one choice, so
// picking a country in either focuses both (and the night sky and the directory).
export function initLens() {
  const rows = $$(".lens");
  const count = (co) => (co ? people.filter((p) => p.co === co).length : people.length);
  const chips = `<div class="lens-chips">` +
    [null, ...COUNTRY_KEYS].map((co) => `<button type="button" class="lens-chip" data-co="${co || ""}" aria-pressed="false">
      <span>${esc(co ? countryName(co) : "All countries")}</span><small>${fmt(count(co))}</small></button>`).join("") + `</div>`;
  const sync = () => {
    const now = lens() || "";
    $$(".lens-chip").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.co === now)));
  };
  rows.forEach((row) => {
    row.innerHTML = chips;
    row.addEventListener("click", (e) => {
      const b = e.target.closest(".lens-chip");
      if (!b) return;
      // The section may change height; keep the clicked chip where it was on screen.
      const before = b.getBoundingClientRect().top;
      setLens(b.dataset.co || null);
      window.scrollBy(0, b.getBoundingClientRect().top - before);
      b.scrollIntoView({ block: "nearest", inline: "center", behavior: reducedMotion() ? "auto" : "smooth" });
    });
  });
  on("filters", sync);
  sync();
}

/* ==========================================================================
   Bridge: Pakistani institutions -> countries (or -> regions of one country)
   ========================================================================== */
const OTHER = "__other";

export function initBridge() {
  const root = $("#bridge-chart");
  let model = null;
  let mode = "";
  let shown = false;

  function build() {
    const co = lens();
    const group = inLens();
    const schoolTotals = totals("schools", group);
    const leftKeys = schoolTotals.slice(0, 10).map(([s]) => s);
    const target = (p) => (co ? p.st : p.co);
    const label = (t) => (t === OTHER ? (co ? `Other ${COUNTRIES[co].region}s` : "Other countries") : co ? regionName(t) : countryName(t));

    // Bands are the alumni of the ten largest institutions. The number by each country or region
    // is its full headcount (everyone there, whatever they studied), so it matches the rest of the page.
    const flows = new Map();
    const sums = new Map();
    for (const p of group) {
      const t = target(p);
      if (!t) continue;
      sums.set(t, (sums.get(t) || 0) + 1);
      for (const s of p.a) {
        if (!leftKeys.includes(s)) continue;
        flows.set(s + "|" + t, (flows.get(s + "|" + t) || 0) + 1);
      }
    }
    const ranked = [...sums.entries()].sort((a, b) => b[1] - a[1]).map(([t]) => t);
    const rightKeys = co ? ranked.slice(0, ranked.length > 10 ? 9 : 10) : ranked;
    const rightOf = (t) => (rightKeys.includes(t) ? t : OTHER);
    const links = new Map();
    for (const [key, n] of flows) {
      const [s, t] = key.split("|");
      const k = s + "|" + rightOf(t);
      links.set(k, (links.get(k) || 0) + n);
    }
    const rights = ranked.length > rightKeys.length ? [...rightKeys, OTHER] : rightKeys;
    const headcount = (t) => (t === OTHER ? ranked.filter((k) => !rightKeys.includes(k)).reduce((a, k) => a + sums.get(k), 0) : sums.get(t) || 0);
    const where = (school) => {
      const m = new Map();
      group.forEach((p) => { const t = target(p); if (p.a.includes(school) && t) m.set(t, (m.get(t) || 0) + 1); });
      return [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([t]) => (co ? regionName(t) : countryShort(t)));
    };
    return { co, schoolTotals, leftKeys, rights, links, label, where, headcount };
  }

  function svg() {
    const { co, leftKeys, rights, links, label, headcount } = model;
    const W = 1000, H = 560, padT = 36, padB = 8, gap = 10;
    // Fewer, smaller targets (countries) need more room between them for their labels.
    const gapR = rights.length <= 8 ? 24 : gap;
    const total = [...links.values()].reduce((a, b) => a + b, 0) || 1;
    const scaleL = (H - padT - padB - gap * (leftKeys.length - 1)) / total;
    const scaleR = (H - padT - padB - gapR * (rights.length - 1)) / total;
    const scale = Math.min(scaleL, scaleR);
    const lx = 300, rx = 700, nw = 10;

    const sumBy = (side, key) => [...links.entries()].filter(([k]) => k.split("|")[side] === key).reduce((a, [, n]) => a + n, 0);
    const stack = (keys, side) => {
      const g = side ? gapR : gap;
      const sizes = keys.map((k) => sumBy(side, k) * scale);
      const used = sizes.reduce((a, b) => a + b, 0) + g * (keys.length - 1);
      let y = padT + (H - padT - padB - used) / 2;
      return keys.map((k, i) => {
        const node = { key: k, y, h: sizes[i], n: side ? headcount(k) : sumBy(side, k), off: 0 };
        y += sizes[i] + g;
        return node;
      });
    };
    const L = stack(leftKeys, 0);
    const R = stack(rights, 1);
    const Lm = new Map(L.map((n) => [n.key, n]));
    const Rm = new Map(R.map((n) => [n.key, n]));

    const ordered = [...links.entries()]
      .map(([k, n]) => ({ s: k.split("|")[0], t: k.split("|")[1], n }))
      .sort((a, b) => leftKeys.indexOf(a.s) - leftKeys.indexOf(b.s) || rights.indexOf(a.t) - rights.indexOf(b.t));
    const byTarget = [...ordered].sort((a, b) => rights.indexOf(a.t) - rights.indexOf(b.t) || leftKeys.indexOf(a.s) - leftKeys.indexOf(b.s));
    byTarget.forEach((l) => {
      const t = Rm.get(l.t);
      l.ty = t.y + t.off;
      t.off += l.n * scale;
    });
    let bands = "";
    ordered.forEach((l, i) => {
      const s = Lm.get(l.s);
      const h = l.n * scale;
      const y0 = s.y + s.off;
      s.off += h;
      const y1 = l.ty;
      const x0 = lx + nw, x1 = rx, mx = (x0 + x1) / 2;
      bands += `<path class="band" data-s="${esc(l.s)}" data-t="${esc(l.t)}" style="animation-delay:${i * 12}ms" d="M${x0},${y0} C${mx},${y0} ${mx},${y1} ${x1},${y1} L${x1},${y1 + h} C${mx},${y1 + h} ${mx},${y0 + h} ${x0},${y0 + h} Z"><title>${esc(shortSchool(l.s))} → ${esc(label(l.t))}: ${l.n}</title></path>`;
    });
    const nodeL = L.map((n) => `<g class="node left" tabindex="0" role="button" data-s="${esc(n.key)}" aria-label="${esc(n.key)}: ${n.n} people. Show them">
        <rect x="${lx}" y="${n.y}" width="${nw}" height="${Math.max(2, n.h)}" rx="2"/>
        <text x="${lx - 14}" y="${n.y + n.h / 2}" text-anchor="end" dominant-baseline="middle">${esc(shortSchool(n.key))}<tspan class="count" dx="8">${n.n}</tspan></text>
      </g>`).join("");
    const nodeR = R.map((n) => {
      const action = n.key === OTHER ? "" : co ? "Show the people there" : "Focus the page on this country";
      return `<g class="node right${n.key === OTHER ? " other" : ""}" tabindex="${n.key === OTHER ? -1 : 0}" role="button" data-t="${esc(n.key)}" aria-label="${esc(label(n.key))}: ${n.n} people. ${action}">
        <rect x="${rx}" y="${n.y}" width="${nw}" height="${Math.max(2, n.h)}" rx="2"/>
        <text x="${rx + nw + 14}" y="${n.y + n.h / 2}" dominant-baseline="middle">${esc(label(n.key))}<tspan class="count" dx="8">${n.n}</tspan></text>
      </g>`;
    }).join("");
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Flow from the ten largest Pakistani institutions to the ${co ? "regions of " + esc(countryName(co)) : "countries"} where their graduates teach">
      <text class="col-title" x="${lx + nw}" y="14" text-anchor="end">Studied in Pakistan at</text>
      <text class="col-title" x="${rx}" y="14">Teaching today in${co ? " " + esc(countryName(co)).toUpperCase() : ""}</text>
      <g class="bands">${bands}</g>${nodeL}${nodeR}</svg>`;
  }

  function bars() {
    const { schoolTotals, where } = model;
    const max = schoolTotals[0]?.[1] || 1;
    return `<ul class="bars">${schoolTotals.slice(0, 8).map(([s, n]) => `<li><button type="button" data-s="${esc(s)}"><span class="bar-name">${esc(shortSchool(s))}</span><span class="bar-count">${n}</span>
        <span class="bar-track"><i style="width:${(n / max) * 100}%"></i></span>
        <span class="bar-where">Mostly in ${esc(where(s).join(" · "))}</span></button></li>`).join("")}</ul>`;
  }

  function render(force = false) {
    const want = root.clientWidth < 700 ? "bars" : "svg";
    if (want === mode && !force) return;
    mode = want;
    root.innerHTML = want === "svg" ? svg() : bars();
    if (shown) $$(".band", root).forEach((b) => b.classList.add("draw"));
  }
  function refresh() {
    model = build();
    const co = model.co;
    $("#bridge-lede").textContent = co
      ? `Alumni are the warmest first contact. Follow a Pakistani university to the ${COUNTRIES[co].region}s of ${countryThe(co)} where its graduates teach today, then pick it to see every one of them.`
      : "Alumni are the warmest first contact. Follow a Pakistani university to the countries where its graduates teach today. Pick a country to see its states and regions, or a university to see every graduate.";
    $("#bridge-hint").textContent = co
      ? `Hover a university or ${COUNTRIES[co].region} to trace its links. Click to open the matching people.`
      : "Hover a university or country to trace its links. Click a country to look inside it.";
    render(true);
  }
  refresh();
  new ResizeObserver(() => render()).observe(root);
  onVisible(root, () => {
    shown = true;
    $$(".band", root).forEach((b) => b.classList.add("draw"));
  }, { threshold: 0.25 });
  on("lens", refresh);

  const focus = (g) => {
    if (!g || mode !== "svg") return;
    root.dataset.focus = "1";
    const s = g.dataset.s, t = g.dataset.t;
    const hotS = new Set(), hotT = new Set();
    $$(".band", root).forEach((b) => {
      const hot = Boolean((s && b.dataset.s === s) || (t && b.dataset.t === t));
      b.classList.toggle("hot", hot);
      if (hot) { hotS.add(b.dataset.s); hotT.add(b.dataset.t); }
    });
    $$(".node", root).forEach((n) => n.classList.toggle("hot", Boolean(hotS.has(n.dataset.s) || hotT.has(n.dataset.t))));
  };
  const blur = () => {
    delete root.dataset.focus;
    $$(".hot", root).forEach((n) => n.classList.remove("hot"));
  };
  root.addEventListener("mouseover", (e) => focus(e.target.closest(".node")));
  root.addEventListener("mouseleave", blur);
  root.addEventListener("focusin", (e) => focus(e.target.closest(".node")));
  root.addEventListener("focusout", blur);
  const activate = (el) => {
    if (!el) return;
    if (el.dataset.s) {
      only("schools", el.dataset.s);
      goToDirectory();
    } else if (el.dataset.t && el.dataset.t !== OTHER) {
      if (model.co) {
        only("states", el.dataset.t);
        goToDirectory();
      } else {
        blur();
        setLens(el.dataset.t);
      }
    }
  };
  root.addEventListener("click", (e) => activate(e.target.closest(".node, .bars button")));
  root.addEventListener("keydown", (e) => {
    if ((e.key === "Enter" || e.key === " ") && e.target.closest(".node")) {
      e.preventDefault();
      activate(e.target.closest(".node"));
    }
  });

  initCombo();
}

function initCombo() {
  const input = $("#school-input");
  const list = $("#school-options");
  let options = [];
  let active = -1;

  const norm = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, " ");
  function renderList() {
    const q = norm(input.value).trim();
    options = totals("schools", inLens()).filter(([s]) => !q || norm(s).includes(q)).slice(0, 40);
    active = options.length ? 0 : -1;
    list.innerHTML = options.length
      ? options.map(([s, n], i) => `<li role="option" id="school-opt-${i}" data-i="${i}" aria-selected="${i === active}">${esc(s)}<small>${n}</small></li>`).join("")
      : `<li class="none" role="option" aria-disabled="true">No match yet. Try the city or a shorter name.</li>`;
    open(true);
  }
  function open(on) {
    list.hidden = !on;
    input.setAttribute("aria-expanded", String(on));
  }
  function setActive(i) {
    active = Math.max(0, Math.min(options.length - 1, i));
    $$("li", list).forEach((li, j) => li.setAttribute("aria-selected", String(j === active)));
    const el = $(`#school-opt-${active}`);
    if (el) {
      el.scrollIntoView({ block: "nearest" });
      input.setAttribute("aria-activedescendant", el.id);
    }
  }
  function choose(i) {
    const opt = options[i];
    if (!opt) return;
    input.value = opt[0];
    open(false);
    only("schools", opt[0]);
    goToDirectory();
  }
  input.addEventListener("input", renderList);
  input.addEventListener("focus", renderList);
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); list.hidden ? renderList() : setActive(active + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive(active - 1); }
    else if (e.key === "Enter") { e.preventDefault(); choose(active); }
    else if (e.key === "Escape") open(false);
  });
  list.addEventListener("mousedown", (e) => {
    const li = e.target.closest("li[data-i]");
    if (li) { e.preventDefault(); choose(+li.dataset.i); }
  });
  input.addEventListener("blur", () => setTimeout(() => open(false), 120));
}

/* ==========================================================================
   Map: a world map of every country, or a heatmap of one country's regions
   ========================================================================== */
// The regions drawn for each country; their outlines are in assets/js/regions/, made by
// scripts/build_regions.py with the same codes.
const REGION_CODES = {
  US: "AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split(" "),
  GB: ["GB-ENG", "GB-SCT", "GB-WLS", "GB-NIR"],
  CA: ["CA-BC", "CA-AB", "CA-SK", "CA-MB", "CA-ON", "CA-QC", "CA-NB", "CA-NS", "CA-PE", "CA-NL", "CA-YT", "CA-NT", "CA-NU"],
  DE: ["DE-BW", "DE-BY", "DE-BE", "DE-BB", "DE-HB", "DE-HH", "DE-HE", "DE-MV", "DE-NI", "DE-NW", "DE-RP", "DE-SL", "DE-SN", "DE-ST", "DE-SH", "DE-TH"],
  AU: ["AU-WA", "AU-NT", "AU-SA", "AU-QLD", "AU-NSW", "AU-ACT", "AU-VIC", "AU-TAS"],
  KR: ["KR-SEL", "KR-BSN", "KR-DGU", "KR-ICN", "KR-GWJ", "KR-DJN", "KR-USN", "KR-SJ", "KR-GG", "KR-GW", "KR-CB", "KR-CN", "KR-JB", "KR-JN", "KR-GB", "KR-GN", "KR-JJ"],
};
const MIX = [0, 14, 30, 48, 70, 92];
const WORDS = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"];
const tileCode = (st) => (st.includes("-") ? st.split("-")[1] : st);

/* ---- the world map: country outlines, arcs from Pakistan to each country */
const millerY = (lat) => 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * (lat * Math.PI) / 180));
const WORLD_W = WORLD.width;
const WORLD_H = WORLD.height;
const project = ([lon, lat]) => [
  ((lon - WORLD.lon0) / (WORLD.lon1 - WORLD.lon0)) * WORLD_W,
  ((WORLD.top - millerY(lat)) / (WORLD.top - WORLD.bottom)) * WORLD_H,
];
/** One outline per country with a shape of its own, keyed by country code, plus "land" for the rest. */
const SHAPES = WORLD.paths;
const PAKISTAN = [69.5, 30.2];
/** Where each country's line lands, and where its name goes. */
const PLACES = {
  US: { at: [-92, 40], label: [-100, 33], anchor: "middle" },
  CA: { at: [-97, 54], label: [-99, 61], anchor: "middle" },
  GB: { at: [-1.8, 52.8], label: [-6.5, 47.5], anchor: "end" },
  DE: { at: [10, 51], label: [15, 44], anchor: "start" },
  AU: { at: [142, -22], label: [133, -27], anchor: "middle" },
  KR: { at: [127.8, 36.5], label: [128, 42.5], anchor: "middle" },
};

export function initMap() {
  const root = $("#regionmap");
  const panel = $("#map-panel");
  const layoutEl = $("#map-layout");
  const atlas = $("#world-layout");
  const world = $("#world");
  let pinned = null;
  let co = null;
  let stats = [];
  let hovered = null;
  let drawn = false;

  function share(list) {
    const fields = new Map();
    list.forEach((p) => fields.set(p.fi, (fields.get(p.fi) || 0) + 1));
    return [...fields.entries()].sort((a, b) => b[1] - a[1]);
  }
  const fieldBar = (mix) => `<div class="fields" aria-hidden="true">${mix.map(([fi, n]) => `<i style="flex:${n};background:var(--f${fi})"></i>`).join("")}</div>`;

  /* ---- all countries: the world map */
  function renderAtlas() {
    stats = COUNTRY_KEYS.map((c) => ({ c, list: people.filter((p) => p.co === c) }));
    renderWorld();
  }

  function renderWorld() {
    const width = world.clientWidth || 800;
    const k = WORLD_W / width;              // user units per screen pixel
    const narrow = width < 560;
    const font = (narrow ? 11 : 13) * k;
    const max = Math.max(...stats.map((x) => x.list.length));
    const [px, py] = project(PAKISTAN);
    const f1 = (v) => v.toFixed(1);
    const nodes = stats.filter((x) => PLACES[x.c] && SHAPES[x.c]).map((x) => {
      const place = PLACES[x.c];
      const [ex, ey] = project(place.at);
      const [lx, ly] = project(place.label);
      const share = Math.sqrt(x.list.length / max);
      // A gentle arc that bows north, like a flight path.
      const dist = Math.hypot(ex - px, ey - py);
      const qx = (px + ex) / 2, qy = (py + ey) / 2 - dist * 0.32;
      return {
        ...x, ex, ey, lx, ly, share, anchor: place.anchor, w: 1.2 + 5 * share,
        arc: `M${f1(px)} ${f1(py)} Q${f1(qx)} ${f1(qy)} ${f1(ex)} ${f1(ey)}`,
        name: narrow ? countryShort(x.c) : countryName(x.c),
      };
    });
    const s = Math.min(k, 1.6);
    world.style.setProperty("--k", k);
    // Each country is its own outline: a button that opens the country's map. A wider,
    // invisible copy of the outline makes small countries easier to hit.
    world.innerHTML = `<svg viewBox="0 0 ${WORLD_W} ${f1(WORLD_H)}" role="group" aria-label="World map of the six countries where these academics teach, with a line from Pakistan to each">
      <defs><clipPath id="world-clip"><rect width="${WORLD_W}" height="${f1(WORLD_H)}"/></clipPath></defs>
      <g clip-path="url(#world-clip)">
        <path class="land" d="${SHAPES.land}"/>
        <path class="home-land" d="${SHAPES.PK || ""}" aria-hidden="true"/>
      </g>
      <g class="arcs" aria-hidden="true">${nodes.map((n, i) => `<path class="arc${drawn ? " drawn" : ""}" data-co="${n.c}" d="${n.arc}" stroke-width="${n.w.toFixed(2)}" pathLength="1" style="--d:${i}"/>`).join("")}</g>
      <g clip-path="url(#world-clip)">${nodes.map((n) => `<g class="country" data-co="${n.c}" tabindex="0" role="button" style="--share:${Math.round(45 + 55 * n.share)}%" aria-label="${esc(countryName(n.c))}: ${plural(n.list.length, "person", "people")}. Open its map">
        <path class="hit" d="${SHAPES[n.c]}"/>
        <path class="shape" d="${SHAPES[n.c]}"/>
      </g>`).join("")}</g>
      <g class="home" aria-hidden="true">
        <circle class="home-pulse" cx="${f1(px)}" cy="${f1(py)}" r="${f1(9 * s)}"/>
        <circle class="home-dot" cx="${f1(px)}" cy="${f1(py)}" r="${f1(4.5 * s)}"/>
        <text x="${f1(px)}" y="${f1(py + 14 * s + font * 0.8)}" text-anchor="middle" style="font-size:${f1(font)}px">Pakistan</text>
      </g>
      <g class="labels" aria-hidden="true">${nodes.map((n) => `<text class="label" data-co="${n.c}" x="${f1(n.lx)}" y="${f1(n.ly)}" text-anchor="${n.anchor}" style="font-size:${f1(font)}px">${esc(n.name)}<tspan class="n" dx="${f1(5 * k)}">${fmt(n.list.length)}</tspan></text>`).join("")}</g>
    </svg>`;
    markWorld();
  }

  // The country under the pointer or in focus lights up, with its line from Pakistan.
  function markWorld() {
    $$(".country, .arc", world).forEach((el) => el.classList.toggle("on", el.dataset.co === hovered));
  }

  /* ---- one country: its states or provinces as a heatmap, and a side panel */
  const regionMaps = {};
  const loadRegions = (c) => (regionMaps[c] ||= import(`./regions/${c.toLowerCase()}.js`).then((m) => m.default));

  async function renderRegions() {
    const c = co;
    const shapes = await loadRegions(c);
    if (c !== co) return;                    // another country was picked meanwhile
    const list = people.filter((p) => p.co === co);
    const counts = new Map(totals("states", list));
    const max = Math.max(1, ...counts.values());
    const level = (n) => (n ? Math.min(5, 1 + Math.floor(4.999 * Math.sqrt(n / max))) : 0);
    const codes = (REGION_CODES[co] || []).filter((st) => shapes.regions[st]);
    root.dataset.country = co;
    root.innerHTML = `<svg viewBox="0 0 ${shapes.width} ${shapes.height}" role="group" aria-label="${esc(countryName(co))}: people by ${esc(COUNTRIES[co]?.region || "region")}">
      <g class="regions">${codes.map((st, i) => {
        const n = counts.get(st) || 0;
        const lv = level(n);
        const fill = lv ? `color-mix(in srgb, var(--accent) ${MIX[lv]}%, var(--surface))` : "var(--surface)";
        return `<g class="region${n ? "" : " empty"}" data-st="${st}" style="--fill:${fill};--d:${i}"${n ? ` tabindex="0" role="button" aria-label="${esc(regionName(st))}: ${plural(n, "person", "people")}"` : ` aria-hidden="true"`}>
          <path d="${shapes.regions[st].d}"/>
          <title>${esc(regionName(st))}: ${plural(n, "person", "people")}</title>
        </g>`;
      }).join("")}</g>
      <path class="sel" d=""/>
      <g class="dots"></g>
      <g class="names" aria-hidden="true"></g>
    </svg>`;
    root.__shapes = { shapes, codes, counts, level };
    placeNames();
    $("#map-scale").innerHTML = "Fewer " + MIX.slice(1).map((m) => `<i style="background:color-mix(in srgb, var(--accent) ${m}%, var(--surface))"></i>`).join("") + " More";
    pinned = [...counts.entries()].sort((a, b) => b[1] - a[1])[0]?.[0];
    if (pinned) show(pinned);
    const unplaced = list.filter((p) => !p.st).length;
    $("#map-note").textContent = !unplaced ? "" : unplaced === 1
      ? "One person at a multi-campus university isn’t on the map, but is in the directory."
      : `${fmt(unplaced)} people at multi-campus universities aren’t on the map, but are in the directory.`;
  }

  // Names and counts go inside regions with room for them; regions too small to see or
  // hit (Washington DC, Berlin, Seoul…) get a dot instead. Both depend on the drawn size,
  // so this runs again when the map is resized.
  function placeNames() {
    const svg = $("svg", root);
    const data = root.__shapes;
    if (!svg || !data) return;
    const { shapes, codes, counts, level } = data;
    const box = svg.getBoundingClientRect();
    if (!box.width) return;
    const k = 1 / Math.min(box.width / shapes.width, box.height / shapes.height);   // units per pixel
    const f1 = (v) => v.toFixed(1);
    const font = 11 * k;
    let dots = "", names = "";
    codes.forEach((st) => {
      const { at: [x, y], r } = shapes.regions[st];
      const n = counts.get(st) || 0;
      const room = r / k;                       // pixels from the label point to the edge
      const ink = level(n) >= 4 ? "var(--accent-ink)" : "var(--ink)";
      if (room >= 15) {
        names += `<text x="${f1(x)}" y="${f1(y - font * 0.15)}" style="font-size:${f1(font)}px;fill:${ink}">${tileCode(st)}${n ? `<tspan x="${f1(x)}" dy="${f1(font * 1.1)}" class="n">${n}</tspan>` : ""}</text>`;
      } else if (room < 2.5 && n) {
        dots += `<circle class="region-dot" data-st="${st}" cx="${f1(x)}" cy="${f1(y)}" r="${f1(4 * k)}" style="--fill:${`color-mix(in srgb, var(--accent) ${MIX[level(n)]}%, var(--surface))`}"><title>${esc(regionName(st))}: ${plural(n, "person", "people")}</title></circle>`;
      }
    });
    root.style.setProperty("--k", k);
    $(".dots", svg).innerHTML = dots;
    $(".names", svg).innerHTML = names;
    markRegion();
  }

  function markRegion() {
    $$(".region, .region-dot", root).forEach((el) => el.classList.toggle("on", el.dataset.st === pinned));
  }

  function show(st) {
    const list = people.filter((p) => p.st === st);
    if (!list.length) return;
    const unis = new Map();
    list.forEach((p) => unis.set(p.u, (unis.get(p.u) || 0) + 1));
    const top = [...unis.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5);
    const fieldList = share(list);
    const kind = COUNTRIES[co]?.region || "region";
    panel.innerHTML = `
      <p class="eyebrow">${st === pinned ? `Selected ${kind}` : kind[0].toUpperCase() + kind.slice(1)}</p>
      <h3>${esc(regionName(st))}</h3>
      <p class="big">${plural(list.length, "person", "people")} at ${plural(unis.size, "institution")}</p>
      ${fieldBar(fieldList)}
      <div class="fields-key">${fieldList.slice(0, 4).map(([fi, n]) => `<span style="--c:var(--f${fi})">${esc(FIELD_SHORT[FIELDS[fi]] || FIELDS[fi])} ${n}</span>`).join("")}</div>
      <ol>${top.map(([u, n]) => `<li><span>${esc(u)}</span><small>${n}</small></li>`).join("")}</ol>
      <button type="button" class="btn primary" data-go="${st}">See all ${fmt(list.length)} in ${esc(regionName(st))} →</button>`;
    // Outline the region the panel is showing, on top of its neighbours.
    $(".sel", root)?.setAttribute("d", root.__shapes?.shapes.regions[st]?.d || "");
    markRegion();
  }

  function refresh() {
    co = lens();
    const total = co ? people.filter((p) => p.co === co).length : people.length;
    $("#map-title").textContent = co
      ? `Where they teach in ${countryThe(co)}`
      : `${WORDS[COUNTRY_KEYS.length] || COUNTRY_KEYS.length} countries, ${fmt(Math.floor(total / 100) * 100)}+ open doors`;
    $("#map-lede").textContent = co
      ? `Pick a ${COUNTRIES[co].region} to see its universities.`
      : "Pick a country to see where in it they teach.";
    atlas.hidden = Boolean(co);
    layoutEl.hidden = !co;
    $("#map-scale").hidden = !co;
    $("#map-note").hidden = !co;
    if (co) renderRegions();
    else renderAtlas();
  }

  const regionAt = (e) => e.target.closest(".region:not(.empty), .region-dot");
  root.addEventListener("mouseover", (e) => {
    const t = regionAt(e);
    if (t) show(t.dataset.st);
  });
  root.addEventListener("mouseleave", () => pinned && show(pinned));
  root.addEventListener("focusin", (e) => {
    const t = regionAt(e);
    if (t) show(t.dataset.st);
  });
  const pinRegion = (st) => {
    pinned = st;
    show(pinned);
    if (window.matchMedia("(max-width: 1060px)").matches) panel.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "nearest" });
  };
  root.addEventListener("click", (e) => {
    const t = regionAt(e);
    if (t) pinRegion(t.dataset.st);
  });
  root.addEventListener("keydown", (e) => {
    const t = regionAt(e);
    if (t && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pinRegion(t.dataset.st); }
  });
  panel.addEventListener("click", (e) => {
    const b = e.target.closest("[data-go]");
    if (!b) return;
    only("states", b.dataset.go);
    goToDirectory();
  });
  // Hovering or focusing a country (or its name) lights it up; clicking opens its map.
  const countryAt = (e) => e.target.closest(".country, .label");
  const hover = (c) => { hovered = c; markWorld(); };
  world.addEventListener("mouseover", (e) => hover(countryAt(e)?.dataset.co || null));
  world.addEventListener("focusin", (e) => hover(countryAt(e)?.dataset.co || null));
  world.addEventListener("mouseleave", () => hover(null));
  world.addEventListener("focusout", () => hover(null));
  const explore = (c) => {
    hovered = null;
    setLens(c);
    scrollTo($("#map"));
  };
  world.addEventListener("click", (e) => { const g = countryAt(e); if (g) explore(g.dataset.co); });
  world.addEventListener("keydown", (e) => {
    const g = countryAt(e);
    if (g && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); explore(g.dataset.co); }
  });
  // Labels keep a steady on-screen size, so redraw when a map changes width.
  let lastW = 0;
  new ResizeObserver(() => {
    const w = world.clientWidth;
    if (!co && w && Math.abs(w - lastW) > 4) { lastW = w; renderWorld(); }
  }).observe(world);
  let lastRegionW = 0;
  new ResizeObserver(() => {
    const w = root.clientWidth;
    if (co && w && Math.abs(w - lastRegionW) > 4) { lastRegionW = w; placeNames(); }
  }).observe(root);
  onVisible(world, () => { drawn = true; $$(".arc", world).forEach((a) => a.classList.add("drawn")); }, { threshold: 0.3 });

  refresh();
  on("lens", refresh);
  onVisible($("#map .wrap"), () => $("#map .wrap").classList.add("in"), { threshold: 0.15 });
}
