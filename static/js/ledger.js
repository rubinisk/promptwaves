/** Forecast ledger: every forecast is stored in this browser so it can be checked after its 4-week horizon. */
import { downloadBlob, esc } from "./dom.js";
import { store } from "./store.js";

const KEY = "sitn-ledger";
const HORIZON_DAYS = 28;
const MAX_ROWS = 200;

/** Record the forecasts of a report (one row per stock per day). */
export function recordForecasts(report) {
  const today = new Date().toISOString().slice(0, 10);
  const tickers = new Set(report.tickers.map((s) => s.ticker));
  const rows = store.get(KEY, []).filter((r) => !(r.date === today && tickers.has(r.ticker)));
  for (const s of report.tickers) {
    rows.push({
      date: today,
      ticker: s.ticker,
      p_outperform: s.verdict.p_outperform,
      confidence: s.verdict.confidence,
      price: s.metrics.last ?? null,
      shock_items: report.market_shock_items.length,
    });
  }
  store.set(KEY, rows.slice(-MAX_ROWS));
}

function ledgerRow(r, latestPrice, now) {
  const due = new Date(r.date);
  due.setDate(due.getDate() + HORIZON_DAYS);
  const change = r.price && latestPrice ? `${((latestPrice / r.price - 1) * 100).toFixed(1)}%` : "n/a";
  const status = now >= due ? "Due: compare with NIFTY 50" : `Open until ${due.toISOString().slice(0, 10)}`;
  return `<tr><td>${esc(r.date)}</td><td>${esc(r.ticker)}</td><td>${Math.round(r.p_outperform * 100)}%</td><td>${esc(r.confidence)}</td><td>${change}</td><td>${esc(status)}</td></tr>`;
}

/** The ledger card shown under the results. */
export function ledgerCard(report) {
  const latest = Object.fromEntries(report.tickers.map((s) => [s.ticker, s.metrics.last]));
  const now = new Date();
  const body = store.get(KEY, []).slice(-15).reverse().map((r) => ledgerRow(r, latest[r.ticker], now)).join("");
  return `<div class="card"><h2>Forecast ledger</h2>
    <p class="muted">Every forecast is saved in this browser, so you can check it once its four weeks are up. Nothing is sent anywhere.</p>
    <div class="table-scroll" role="region" aria-label="Saved forecasts" tabindex="0"><table class="ledger"><caption class="sr-only">Saved forecasts</caption><tr><th scope="col">Date</th><th scope="col">Stock</th><th scope="col">P(outperform)</th><th scope="col">Confidence</th><th scope="col">Price change since</th><th scope="col">Status</th></tr>${body}</table></div>
    <div class="row" style="margin-top:8px"><button type="button" class="ghost small" data-action="ledger-csv">Download ledger (CSV)</button><button type="button" class="ghost small" data-action="ledger-clear">Clear ledger</button></div></div>`;
}

export function downloadLedger() {
  const header = "date,ticker,p_outperform,confidence,price,shock_items";
  const lines = store.get(KEY, []).map((r) => [r.date, r.ticker, r.p_outperform, r.confidence, r.price ?? "", r.shock_items].join(","));
  downloadBlob([header, ...lines].join("\n"), "text/csv", "forecast-ledger.csv");
}

export function clearLedger() {
  store.set(KEY, []);
}
