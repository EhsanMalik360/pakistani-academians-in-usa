import { $, $$, esc, store, reducedMotion } from "./utils.js";
import { people, META, readUrl, syncLens, update, byId, openProfessor, REMOTE, profileUrl } from "./store.js";
import { initSky, initLegend, initStats, initLens, initBridge, initMap, goToDirectory } from "./viz.js";
import { initDirectory, currentList } from "./directory.js";
import { initPanel } from "./panel.js";
import { initForms, openForm } from "./forms.js";
import { initEmbed } from "./embed.js";

function initTheme() {
  const btn = $("#theme-toggle");
  const isDark = () => {
    const t = document.documentElement.dataset.theme;
    return t ? t === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  };
  const label = () => btn.setAttribute("aria-label", isDark() ? "Switch to light theme" : "Switch to dark theme");
  btn.addEventListener("click", () => {
    const next = isDark() ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    store("humwatan.theme", next);
    label();
  });
  label();
}

function initNav() {
  const nav = $("#nav");
  const hero = $("#hero");
  new IntersectionObserver(([e]) => { nav.dataset.over = e.isIntersecting ? "hero" : "page"; }, { rootMargin: `-${64}px 0px 0px 0px` }).observe(hero);
  // Over the dark hero, the bar gets its own backdrop once the page moves under it.
  const scrolled = () => nav.classList.toggle("scrolled", window.scrollY > 8);
  window.addEventListener("scroll", scrolled, { passive: true });
  scrolled();

  const links = $$(".nav-links a");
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
    "Listed here? " + btn("correct", "Ask for a change or removal") + " at any time.";
  $("#suggest-line").innerHTML =
    "Know someone who should be here? " + btn("suggest", "Suggest a professor") +
    ". Listed and want a change? " + btn("correct", "Request a correction or removal") + ".";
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
  // From a profile page's "Suggest a correction": open the form for that person.
  const fix = new URLSearchParams(location.search).get("fix");
  if (fix) openForm("correct", byId.has(fix) ? fix : null);

  window.addEventListener("popstate", () => {
    readUrl();
    update({});
  });
}

boot();
