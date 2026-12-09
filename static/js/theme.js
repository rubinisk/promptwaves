/** Light/dark theme toggle. Follows the system setting until the user chooses; the choice is remembered. */
import { $ } from "./dom.js";
import { store } from "./store.js";

const KEY = "sitn-theme";

function apply(theme) {
  const root = document.documentElement;
  if (theme) root.setAttribute("data-theme", theme);
  else root.removeAttribute("data-theme");
  const light = theme ? theme === "light" : window.matchMedia("(prefers-color-scheme: light)").matches;
  const btn = $("themeBtn");
  btn.setAttribute("aria-pressed", String(light));
  btn.textContent = light ? "Dark theme" : "Light theme";
}

export function initTheme() {
  apply(store.get(KEY, null));
}

export function toggleTheme() {
  const next = $("themeBtn").getAttribute("aria-pressed") === "true" ? "dark" : "light";
  store.set(KEY, next);
  apply(next);
}
