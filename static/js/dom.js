/**
 * DOM and formatting helpers. Every piece of user- or API-supplied text goes through `esc` before it
 * is inserted as HTML, and only http(s) URLs are ever rendered as links.
 */

export const LANG = { en: "en", ta: "ta", hi: "hi", te: "te", kn: "kn", ml: "ml", bn: "bn", mr: "mr" };

/** @param {string} id */
export const $ = (id) => document.getElementById(id);

const ENTITIES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

/** Escape any value for safe insertion into HTML. */
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ENTITIES[c]);

/** Return an escaped http(s) URL, or "#" for anything else (e.g. javascript: URLs). */
export const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? esc(u) : "#");

/** A clickable citation chip that jumps to the evidence row. */
export const cite = (id) =>
  id ? `<a class="cite" href="#doc-${esc(id)}" aria-label="Source ${esc(id)}">${esc(id)}</a>` : "";

/** Escape text, then turn every [DOC-ID] into a citation chip. */
export const linkCites = (s) =>
  esc(s).replace(/\[([A-Za-z0-9&;\-]+)\]/g, (_, id) => `<a class="cite" href="#doc-${id}" aria-label="Source ${id}">${id}</a>`);

/** Mark the results region busy/idle for assistive technology. */
export function busy(on) {
  $("out").setAttribute("aria-busy", on ? "true" : "false");
}

/** Move focus to the first heading of the results so screen readers announce them. */
export function focusResults() {
  const out = $("out");
  const target = out.querySelector("h2") || out;
  target.setAttribute("tabindex", "-1");
  target.focus({ preventScroll: false });
}

/** Render an accessible error card in the results region. */
export function showError(message) {
  $("out").innerHTML = `<div class="card err" role="alert"><h2>Something went wrong</h2>Error: ${esc(message)}</div>`;
}

/** Trigger a client-side download of in-memory content. */
export function downloadBlob(content, type, filename) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type }));
  a.download = filename;
  a.click();
}
