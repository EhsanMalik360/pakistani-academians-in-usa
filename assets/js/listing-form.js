// The two forms ("Suggest a professor" and "Update your listing"): their fields, checks and sending. Shared by the
// home page (forms.js, in the directory's side panel) and a person's own page (person.js), so it imports nothing
// that needs the directory's data.
import { $, $$, esc, store, ICONS, toast } from "./utils.js";

const ENDPOINT = "https://formsubmit.co/ajax/";
const COOLDOWN_MS = 30000;
const URL_RX = /^https?:\/\/[^\s.]+\.[^\s]{2,}$/i;
const EMAIL_RX = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
// Personal addresses: an update has to come from the address on their faculty profile, which never is one of these.
const PERSONAL_MAIL = /@(gmail|googlemail|yahoo|ymail|hotmail|outlook|live|msn|aol|icloud|me|mac|proton|protonmail|gmx|mail|yandex|zoho)\.[a-z.]+$/i;

export const UPDATE = "Update your listing";
const HIDE_LABEL = "Hide my details: show only my name, university, field and the “Open faculty profile” link";

const field = ({ name, label, type = "text", required = false, hint = "", placeholder = "", value = "", wide = false, list = "", autocomplete = "", readonly = false }) => `
  <label class="ff${wide ? " wide" : ""}">
    <span class="ff-label">${esc(label)}${required ? ' <i aria-hidden="true">*</i>' : ' <em>optional</em>'}</span>
    ${type === "textarea"
      ? `<textarea name="${name}" rows="4" placeholder="${esc(placeholder)}"${required ? " required" : ""} aria-describedby="${name}-err${hint ? ` ${name}-hint` : ""}">${esc(value)}</textarea>`
      : `<input name="${name}" type="${type}" value="${esc(value)}" placeholder="${esc(placeholder)}"${required ? " required" : ""}${readonly ? " readonly" : ""}${list ? ` list="${list}"` : ""}${autocomplete ? ` autocomplete="${autocomplete}"` : ""} aria-describedby="${name}-err${hint ? ` ${name}-hint` : ""}">`}
    ${hint ? `<small class="ff-hint" id="${name}-hint">${esc(hint)}</small>` : ""}
    <small class="ff-err" id="${name}-err" aria-live="polite"></small>
  </label>`;

const check = (name, label, required = false) => `
  <label class="ff wide ff-check"><input type="checkbox" name="${name}" value="yes"${required ? " required" : ""} aria-describedby="${name}-err"> ${esc(label)}</label>
  <small class="ff-err wide" id="${name}-err" aria-live="polite"></small>`;

// Just enough to find and check them: the faculty profile names the university and field.
function suggestFields(prefs) {
  return `
    ${field({ name: "professor", label: "Professor’s name", required: true, wide: true, placeholder: "e.g. Dr. Sana Ahmed" })}
    ${field({ name: "profile", label: "Faculty profile link", type: "url", required: true, wide: true, placeholder: "https://…" })}
    ${field({ name: "email", label: "Your email", type: "email", wide: true, value: prefs.email || "", autocomplete: "email", hint: "Only if you’d like to hear back." })}`;
}

// Only the person listed can ask: we reply to the address on their faculty profile before changing anything.
function updateFields(listing, fixed) {
  return `
    ${field({ name: "listing", label: "Which listing?", required: true, wide: true, list: fixed ? "" : "humwatan-names", value: listing, readonly: fixed, placeholder: "Start typing your name" })}
    ${field({ name: "details", label: "What should change?", type: "textarea", wide: true, placeholder: "e.g. a new title, department or university. A link to where it’s stated helps.", hint: "Leave this empty if you only want to hide your details." })}
    ${check("hide_details", HIDE_LABEL)}
    ${field({ name: "email", label: "Your university email", type: "email", required: true, wide: true, autocomplete: "email", hint: "The address on your faculty profile. We’ll reply there to confirm before changing anything." })}
    ${check("is_person", "I am the person in this listing", true)}`;
}

/** The form. type: "suggest" or "correct". listing: "Name (University)" when it's for one person; fixed: they can't
 *  pick another (on their own page). names: everyone's "Name (University)", for picking one. */
export function formHtml(type, { listing = "", fixed = false, names = [], submitTo = "" } = {}) {
  const prefs = store("humwatan.contact") || {};
  const update = type === "correct";
  return `
    <div class="form-head">
      <p class="eyebrow">${update ? "Is this you?" : "Help the directory grow"}</p>
      <h2 id="panel-title">${update ? UPDATE : "Suggest a professor"}</h2>
      <p>${update
        ? "Tell us what to correct, or choose to show less. Only the person listed can ask."
        : "Send their name and profile link. We’ll check it and add them."}</p>
    </div>
    ${submitTo ? "" : `<p class="form-note">Submissions aren’t switched on yet. The site owner needs to add an email address in <code>HUMWATAN_CONFIG.submitTo</code>.</p>`}
    <form class="rform" novalidate data-type="${type}">
      <div class="rform-grid">
        ${update ? updateFields(listing, fixed) : suggestFields(prefs)}
      </div>
      <input type="text" name="_honey" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">
      <p class="form-status" role="status" aria-live="polite"></p>
      <div class="rform-bar">
        <p class="form-fine">We never publish your details.</p>
        <button type="submit" class="btn primary"${submitTo ? "" : " disabled"}>
          <span>${update ? "Send request" : "Send suggestion"}</span>
        </button>
      </div>
    </form>
    ${update && !fixed ? `<datalist id="humwatan-names">${names.map((n) => `<option value="${esc(n)}"></option>`).join("")}</datalist>` : ""}`;
}

/** After sending. again: offer "Send another"; closeLabel: the button that closes the panel. */
export function successHtml(type, { again = true, closeLabel = "Back to the directory" } = {}) {
  return `<div class="form-done">
    <span class="form-done-mark" aria-hidden="true">${ICONS.check}</span>
    <h2 id="panel-title">Thank you</h2>
    <p>${type === "correct"
      ? "Your request has been sent. We’ll reply to your university email to confirm, then update your listing."
      : "Your suggestion has been sent. We’ll check it and add them if everything lines up."}</p>
    <div class="p-actions" style="justify-content:center">
      ${again ? `<button type="button" class="btn" data-again="${type}">Send another</button>` : ""}
      <button type="button" class="btn primary" data-close>${esc(closeLabel)}</button>
    </div>
  </div>`;
}

function setError(form, name, msg) {
  const err = $(`#${name}-err`, form);
  if (err) err.textContent = msg;
  const el = $(`[name="${name}"]`, form);
  if (el) el.setAttribute("aria-invalid", msg ? "true" : "false");
  return msg ? el : null;
}

function validate(form, names) {
  let first = null;
  const hide = $("input[name=hide_details]", form)?.checked;
  $$("input[name], textarea[name]", form).forEach((el) => {
    if (el.type === "radio" || el.name === "_honey" || el.name === "hide_details") return;
    const v = el.value.trim();
    let msg = "";
    if (el.type === "checkbox") msg = el.required && !el.checked ? "Only the person listed can ask for an update." : "";
    else if (el.required && !v) msg = "Please fill this in.";
    else if (el.name === "details" && !v && !hide) msg = "Tell us what should change, or tick the box to hide your details.";
    else if (v && el.type === "url" && !URL_RX.test(v)) msg = "Please enter a full link starting with https://";
    else if (v && el.type === "email" && !EMAIL_RX.test(v)) msg = "Please check this email address.";
    else if (v && el.type === "email" && form.dataset.type === "correct" && PERSONAL_MAIL.test(v)) msg = "Please use your university email, the one on your faculty profile.";
    else if (el.name === "listing" && v && names.length && !names.some((n) => n === v || n.toLowerCase().startsWith(v.toLowerCase() + " ("))) msg = "Pick a name from the list so we know exactly which listing you mean.";
    const bad = setError(form, el.name, msg);
    if (bad && !first) first = bad;
  });
  return first;
}

const LABELS = {
  professor: "Professor", profile: "Faculty profile", listing: "Listing", details: "What should change",
  hide_details: "Hide details (show only name, university, field and profile link)",
  is_person: "Is the person listed", email: "Email (reply here to confirm)",
};

async function submit(form, submitTo) {
  const type = form.dataset.type;
  const status = $(".form-status", form);
  const button = $("button[type=submit]", form);
  if ($("input[name=_honey]", form).value) return { ok: true };

  const last = store("humwatan.lastSubmit") || 0;
  if (Date.now() - last < COOLDOWN_MS) {
    status.textContent = "Please wait a few seconds before sending another message.";
    return { ok: false };
  }

  const data = Object.fromEntries(new FormData(form).entries());
  delete data._honey;
  const payload = {
    _subject: type === "correct"
      ? `Hum Watan listing update${data.hide_details ? " (hide details)" : ""}: ${data.listing || ""}`
      : `Hum Watan suggestion: ${data.professor || ""}`,
    _template: "table",
    _captcha: "false",
    "Request type": type === "correct" ? "Listing update" : "Suggest a professor",
    ...Object.fromEntries(Object.entries(data).filter(([, v]) => String(v).trim()).map(([k, v]) => [LABELS[k] || k, String(v).trim()])),
    "Sent from": location.href,
  };
  if (data.email) payload._replyto = data.email;

  button.disabled = true;
  button.classList.add("loading");
  status.textContent = "Sending…";
  try {
    const res = await fetch(ENDPOINT + encodeURIComponent(submitTo), {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok || String(body.success) === "false") throw new Error(body.message || `Status ${res.status}`);
    store("humwatan.lastSubmit", Date.now());
    if (data.email && type !== "correct") store("humwatan.contact", { email: data.email });
    return { ok: true };
  } catch (err) {
    status.textContent = /activat/i.test(err.message)
      ? "The form is being set up and isn’t accepting messages yet. Please try again a little later."
      : "We couldn’t send that just now. Please check your connection and try again.";
    console.error("Form submission failed:", err);
    return { ok: false };
  } finally {
    button.disabled = false;
    button.classList.remove("loading");
  }
}

/** Wire up the form inside body. done(): shows what comes after sending. */
export function bindForm(body, type, { names = [], submitTo = "", done }) {
  const form = $(".rform", body);
  if (!form) return;
  form.addEventListener("input", (e) => {
    if (e.target.getAttribute("aria-invalid") === "true") setError(form, e.target.name, "");
    if (e.target.name === "hide_details") setError(form, "details", "");
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const bad = validate(form, names);
    if (bad) {
      bad.focus();
      $(".form-status", form).textContent = "Please fix the highlighted fields.";
      return;
    }
    const { ok } = await submit(form, submitTo);
    if (ok) {
      done();
      toast(type === "correct" ? "Request sent" : "Suggestion sent");
    }
  });
}
