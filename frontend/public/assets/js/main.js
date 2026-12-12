import { $, $$, esc, reducedMotion, initTheme } from "./utils.js";
import { people, META, readUrl, syncLens, update, byId, openProfessor, REMOTE, profileUrl } from "./store.js";
import { initSky, initLegend, initStats, initLens, initBridge, initMap, goToDirectory } from "./viz.js";
import { initDirectory, currentList } from "./directory.js";
import { initPanel } from "./panel.js";
import { initForms, openForm } from "./forms.js";
import { initEmbed } from "./embed.js";

function initNav() {
  const nav = $("#nav");
  const hero = $("#hero");
  new IntersectionObserver(([e]) => { nav.dataset.over = e.isIntersecting ? "hero" : "page"; }, { rootMargin: `-${64}px 0px 0px 0px` }).observe(hero);
  // Over the dark hero, the bar gets its own backdrop once the page moves under it.
  const scrolled = () => nav.classList.toggle("scrolled", window.scrollY > 8);
  window.addEventListener("scroll", scrolled, { passive: true });
  scrolled();

  const links = $$('.nav-links a[href^="#"]'); // the page's own sections, not links to other pages
  const sections = links.map((a) => $(a.getAttribute("href"))).filter(Boolean);
  const spy = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      links.forEach((a) => a.setAttribute("aria-current", String(a.getAttribute("href") === "#" + e.target.id)));
    });
  }, { rootMargin: "-45% 0px -50% 0px" });
  sections.forEach((s) => spy.observe(s));
}

function initReveal() {
  const els = $$(".reveal");
  if (reducedMotion() || !("IntersectionObserver" in window)) {
    els.forEach((el) => el.classList.add("in"));
    return;
  }
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (e.isIntersecting) {
        e.target.classList.add("in");
        io.unobserve(e.target);
      }
    });
  }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
  els.forEach((el) => io.observe(el));
}

function initHeroSearch() {
  const form = $("#hero-search");
  const input = $("#hero-q");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = input.value.trim();
    $("#q").value = q;
    update({ q });
    goToDirectory();
  });
}

function initFooter() {
  const btn = (type, text) => `<button type="button" class="link-btn" data-form="${type}">${esc(text)}</button>`;
  $("#correction-line").innerHTML =
    "Listed here? " + btn("correct", "Update your listing") + ".";
  $("#suggest-line").innerHTML =
    "Know someone who should be here? " + btn("suggest", "Suggest a professor") + ".";
  $("#updated").textContent = META.updated || window.DIRECTORY_UPDATED
    ? `Information last checked ${META.updated || window.DIRECTORY_UPDATED}. Titles change, so confirm details on the faculty profile.`
    : "";
}

function boot() {
  const openId = readUrl();
  // An old link to a profile (?p=...): on the live site, each person has their own page now.
  if (REMOTE && openId) return location.replace(profileUrl(META.aliases?.[openId] || openId));
  if (!people.length) {
    $("#grid").innerHTML = `<div class="empty-state"><h3>The directory couldn’t load</h3><p>Please refresh the page. If it keeps happening, the data file may be missing.</p></div>`;
    return;
  }
  syncLens();
  initTheme();
  initNav();
  initReveal();
  initStats();
  const sky = initSky();
  initLegend(sky);
  initLens();
  initBridge();
  initMap();
  initDirectory();
  initPanel();
  initForms();
  initEmbed();
  initHeroSearch();
  initFooter();
  if (openId && byId.has(openId)) openProfessor(openId, currentList());
  // An old "/?fix=<id>" link: open "Update your listing" for that person.
  const fix = new URLSearchParams(location.search).get("fix");
  if (fix) openForm("correct", byId.has(fix) ? fix : null);
  // A link straight to the directory (/?school=…#directory, from a profile or a universities page): the browser
  // went there while the sections above it were still empty, so it's further down now: go there again (unless the
  // visitor has started scrolling themselves).
  else if (location.hash === "#directory" && !openId) {
    let moved = false;
    const mine = () => { moved = true; };
    ["wheel", "touchstart", "keydown"].forEach((t) => window.addEventListener(t, mine, { once: true, passive: true }));
    const go = () => { if (!moved) $("#directory").scrollIntoView({ block: "start" }); };
    requestAnimationFrame(go);
    document.fonts?.ready.then(go); // the headings' font can still change their height
  }

  window.addEventListener("popstate", () => {
    readUrl();
    update({});
  });
}

boot();
