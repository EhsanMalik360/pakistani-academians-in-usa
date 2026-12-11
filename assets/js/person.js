// A person's own page (/people/<id>): the theme switch, "Copy link", and a way back to the search they came from.
import { $, store, toast, copyText } from "./utils.js";

function initTheme() {
  const btn = $("#theme-toggle");
  if (!btn) return;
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

function initActions() {
  document.addEventListener("click", async (e) => {
    const copy = e.target.closest('[data-act="link"]');
    if (copy) {
      toast((await copyText(copy.dataset.url || location.href)) ? "Link to this professor copied" : "Couldn’t copy the link");
      return;
    }
    // Came here from the directory: go back to it, with the search and the place in the list as they were.
    const back = e.target.closest("[data-back]");
    if (back && document.referrer && new URL(document.referrer).origin === location.origin && history.length > 1) {
      e.preventDefault();
      history.back();
    }
  });
}

// An old link (/?p=<id>) is redirected here with its query; show the page's own address.
if (location.search) history.replaceState(history.state, "", location.pathname + location.hash);

initTheme();
initActions();
