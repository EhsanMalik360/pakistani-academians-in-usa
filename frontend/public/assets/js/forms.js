// The forms on the home page, in the directory's side panel. The forms themselves are in listing-form.js.
import { people, byId, CONFIG, on } from "./store.js";
import { openView, close } from "./panel.js";
import { formHtml, successHtml, bindForm, UPDATE } from "./listing-form.js";

const listingOf = (p) => (p.u ? `${p.n} (${p.u})` : p.n);

export function openForm(type = "suggest", id = null) {
  const p = id ? byId.get(id) : null;
  const names = type === "correct" ? people.map(listingOf) : [];
  const submitTo = CONFIG.submitTo || "";
  openView({
    label: type === "correct" ? UPDATE : "Suggest a professor",
    html: formHtml(type, { listing: p ? listingOf(p) : "", names, submitTo }),
    mount: (body) => bindForm(body, type, {
      names, submitTo,
      done: () => { body.innerHTML = successHtml(type); body.scrollTop = 0; },
    }),
  });
}

export function initForms() {
  on("open-form", ({ type, id } = {}) => openForm(type, id));
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-form], [data-again], [data-close]");
    if (!t) return;
    e.preventDefault();
    if (t.dataset.close !== undefined) return close();
    if (t.dataset.again) return openForm(t.dataset.again, null);
    openForm(t.dataset.form, t.dataset.id || null);
  });
}
