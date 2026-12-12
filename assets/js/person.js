// A person's own page (/people/<id>): the theme switch, a way back to the search they came from, and the
// "Update your listing" form in a side panel, so they stay on the page.
import { $, $$, initTheme } from "./utils.js";
import { formHtml, successHtml, bindForm, UPDATE } from "./listing-form.js";

function initActions() {
  document.addEventListener("click", (e) => {
    // Came here from the directory: go back to it, with the search and the place in the list as they were.
    const back = e.target.closest("[data-back]");
    // Straight from the directory: go back to it as it was (the same search, the same place in the list).
    const from = document.referrer ? new URL(document.referrer) : null;
    if (back && from && from.origin === location.origin && from.pathname === "/directory" && history.length > 1) {
      e.preventDefault();
      history.back();
    }
  });
}

function initUpdate() {
  const panel = $("#panel");
  if (!panel) return;
  const backdrop = $("#panel-backdrop");
  const body = $("#panel-body");
  const { submitTo = "", listing = "" } = panel.dataset;
  let lastFocus = null;

  const open = () => {
    lastFocus = document.activeElement;
    body.innerHTML = formHtml("correct", { listing, fixed: true, submitTo });
    bindForm(body, "correct", {
      submitTo,
      done: () => { body.innerHTML = successHtml("correct", { again: false, closeLabel: "Close" }); body.scrollTop = 0; },
    });
    body.scrollTop = 0;
    panel.setAttribute("aria-label", UPDATE);
    panel.classList.remove("closing");
    backdrop.classList.remove("closing");
    panel.hidden = false;
    backdrop.hidden = false;
    document.body.classList.add("locked");
    requestAnimationFrame(() => panel.focus());
  };
  const close = () => {
    if (panel.hidden) return;
    panel.classList.add("closing");
    backdrop.classList.add("closing");
    const done = () => {
      panel.hidden = true;
      backdrop.hidden = true;
      panel.classList.remove("closing");
      backdrop.classList.remove("closing");
    };
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) done();
    else setTimeout(done, 280);
    document.body.classList.remove("locked");
    if (lastFocus && document.contains(lastFocus)) lastFocus.focus({ preventScroll: true });
  };

  document.addEventListener("click", (e) => {
    if (e.target.closest("[data-update]")) {
      e.preventDefault();
      open();
    } else if (e.target.closest("#panel-close, [data-close]") || e.target === backdrop) {
      close();
    }
  });
  panel.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if (e.key === "Tab") { // keep focus inside the panel while it's open
      const f = $$('a[href], button:not([disabled]), input:not([readonly]), textarea, [tabindex]:not([tabindex="-1"])', panel)
        .filter((el) => el.offsetParent !== null);
      if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && (document.activeElement === first || document.activeElement === panel)) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });
}

// An old link (/?p=<id>) is redirected here with its query; show the page's own address.
if (location.search) history.replaceState(history.state, "", location.pathname + location.hash);

initTheme();
initActions();
initUpdate();
