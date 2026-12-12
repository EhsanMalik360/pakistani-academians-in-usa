// The universities pages (/universities/pakistan and /universities/abroad): the theme switch, and a box that
// narrows the list as you type.
import { $, $$, initTheme } from "./utils.js";

function initFind() {
  const box = $(".unis-find");
  if (!box) return;
  const items = $$(".unis-list li");
  const blocks = $$("[data-block]"); // countries, and the letters within a long one
  const jump = $(".unis-jump");
  const count = $(".unis-count");
  const none = $(".unis-none");
  const total = Number(box.dataset.total);
  const fold = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const keys = items.map((li) => fold(li.dataset.find || li.textContent));
  const word = count.innerHTML.replace(/<b>[^<]*<\/b>\s*/, "");
  box.hidden = false;

  const run = () => {
    const words = fold(box.value).split(/\s+/).filter(Boolean);
    let shown = 0;
    items.forEach((li, i) => {
      const on = words.every((w) => keys[i].includes(w));
      li.hidden = !on;
      if (on) shown++;
    });
    for (const b of blocks) b.hidden = !$$("li", b).some((li) => !li.hidden);
    if (jump) jump.hidden = words.length > 0;
    none.hidden = shown > 0;
    count.innerHTML = words.length ? `<b>${shown.toLocaleString("en-US")}</b> of ${total.toLocaleString("en-US")} ${word}` : `<b>${total.toLocaleString("en-US")}</b> ${word}`;
  };
  box.addEventListener("input", run);
  // "/" jumps to the box, as on the home page.
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || "")) {
      e.preventDefault();
      box.focus();
    }
  });
  if (box.value) run(); // the browser kept what was typed (back button)
}

initTheme();
initFind();
