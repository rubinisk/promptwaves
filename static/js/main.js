/**
 * Signal in the Noise: front-end entry point.
 * Wires delegated events (no inline handlers, CSP-safe) to the research, self-test, Q&A, voice and ledger features.
 */
import { postJson } from "./api.js";
import { askDesk } from "./ask.js";
import { $, busy, downloadBlob, focusResults, showError } from "./dom.js";
import { addItem, applyPreset, clearFeed, removeItem, uploadFile } from "./feed.js";
import { clearLedger, downloadLedger, recordForecasts } from "./ledger.js";
import { state } from "./state.js";
import { initTheme, toggleTheme } from "./theme.js";
import { loadingView, reportView, selfTestView } from "./views.js";
import { speak } from "./voice.js";

const tickers = () => $("tickers").value.split(",");

/** Run an async task with the button disabled and the results region marked busy. */
async function withBusy(button, busyLabel, task) {
  const original = button.innerHTML;
  button.disabled = true;
  if (busyLabel) button.textContent = busyLabel;
  document.body.classList.add("loading");
  busy(true);
  try {
    await task();
  } catch (e) {
    showError(e.message);
  } finally {
    button.disabled = false;
    button.innerHTML = original;
    document.body.classList.remove("loading");
    busy(false);
    focusResults();
  }
}

function render() {
  if (state.last) $("out").innerHTML = reportView(state.last);
}

async function runAnalysis() {
  await withBusy($("run"), null, async () => {
    $("out").innerHTML = loadingView("The analysts are reading prices, headlines and your feed…");
    state.last = await postJson("/api/analyze", { tickers: tickers(), injected: state.feed, language: $("lang").value });
    recordForecasts(state.last);
    render();
  });
}

async function runSelfTest() {
  await withBusy($("stBtn"), "Attacking the desk…", async () => {
    $("out").innerHTML = loadingView("Firing ten attacks at the desk on live data…");
    $("out").innerHTML = selfTestView(await postJson("/api/analyze", { mode: "selftest", tickers: tickers() }));
  });
}

const ACTIONS = {
  run: runAnalysis,
  selftest: runSelfTest,
  preset: (el) => applyPreset(el.dataset.kind),
  add: addItem,
  clear: clearFeed,
  remove: (el) => removeItem(Number(el.dataset.i)),
  speak: (el) => speak(Number(el.dataset.i)),
  ask: askDesk,
  download: () => downloadBlob(JSON.stringify(state.last, null, 2), "application/json", "research-report.json"),
  theme: toggleTheme,
  "ledger-csv": downloadLedger,
  "ledger-clear": () => {
    clearLedger();
    render();
  },
};

document.addEventListener("click", (ev) => {
  const el = ev.target.closest("[data-action]");
  const action = el && ACTIONS[el.dataset.action];
  if (action) action(el);
});
document.addEventListener("keydown", (ev) => {
  if (ev.key === "Enter" && ev.target.id === "askQ") askDesk();
});
$("fileIn").addEventListener("change", (ev) => uploadFile(ev.target));
initTheme();
