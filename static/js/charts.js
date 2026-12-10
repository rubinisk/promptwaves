/** Small, dependency-free SVG charts. Each has a text alternative (role="img" + aria-label, or a data table). */
import { esc } from "./dom.js";

/** One-year price sparkline. */
export function sparkline(v) {
  if (!v || v.length < 2) return "";
  const mn = Math.min(...v);
  const mx = Math.max(...v);
  const w = 220;
  const h = 56;
  const pts = v.map((y, i) => `${((i / (v.length - 1)) * w).toFixed(1)},${(h - 4 - ((y - mn) / (mx - mn || 1)) * (h - 8)).toFixed(1)}`).join(" ");
  const up = v[v.length - 1] >= v[0];
  const chg = Math.abs((v[v.length - 1] / v[0] - 1) * 100).toFixed(1);
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" role="img" aria-label="Price trend over the past year: ${up ? "up" : "down"} ${chg}%">`
    + `<polyline fill="none" stroke="${up ? "var(--green)" : "var(--red)"}" stroke-width="2" vector-effect="non-scaling-stroke" points="${pts}"/></svg>`;
}

const DONUT_COLOURS = ["#5b8cff", "#2ecc8f", "#ffb84d", "#b693ff", "#4fd1c5", "#ff5d6c"];

/** Portfolio allocation donut with a text legend. */
export function donut(holdings, cash) {
  const parts = holdings
    .map((x, i) => ({ label: x.ticker.split(".")[0], value: x.weight_pct, colour: DONUT_COLOURS[i % DONUT_COLOURS.length] }))
    .concat([{ label: "Cash", value: cash, colour: "#55607a" }])
    .filter((p) => p.value > 0);
  const r = 48;
  const c = 60;
  let angle = 0;
  const arcs = parts.map((p) => {
    const a0 = angle;
    const a1 = angle + (p.value / 100) * 2 * Math.PI;
    angle = a1;
    const large = a1 - a0 > Math.PI ? 1 : 0;
    const [x0, y0] = [c + r * Math.sin(a0), c - r * Math.cos(a0)];
    const [x1, y1] = [c + r * Math.sin(a1 - 0.0001), c - r * Math.cos(a1 - 0.0001)];
    return `<path d="M${x0},${y0} A${r},${r} 0 ${large} 1 ${x1},${y1}" stroke="${p.colour}" stroke-width="18" fill="none"/>`;
  });
  const label = parts.map((p) => `${p.label} ${p.value}%`).join(", ");
  const legend = parts.map((p) => `<div class="muted"><span style="color:${p.colour}" aria-hidden="true">■</span> ${esc(p.label)} ${p.value}%</div>`).join("");
  return `<div class="row" style="gap:18px"><svg width="120" height="120" viewBox="0 0 120 120" role="img" aria-label="Portfolio allocation: ${esc(label)}">${arcs.join("")}</svg><div>${legend}</div></div>`;
}

/** Reliability diagram (forecast vs actual) plus the same data as a table. */
export function calibrationCard(c) {
  if (!c) return "";
  const w = 300;
  const h = 200;
  const pad = 30;
  const X = (v) => pad + (v / 100) * (w - pad - 10);
  const Y = (v) => h - pad - (v / 100) * (h - pad - 10);
  const dots = c.rows
    .map((r) => `<circle cx="${X(r.avg_forecast_pct)}" cy="${Y(r.actual_pct)}" r="${Math.min(4 + r.n / 8, 12)}" style="fill:var(--signal-fill);fill-opacity:.8"><title>${r.range}: forecast ${r.avg_forecast_pct}%, actual ${r.actual_pct}% (n=${r.n})</title></circle>`)
    .join("");
  const verdict = c.brier < 0.25 ? " (better than a coin flip)" : " (no proven edge yet, so the Skeptic shrinks confidence)";
  const rows = c.rows.map((r) => `<tr><td>${esc(r.range)}</td><td>${r.n}</td><td>${r.avg_forecast_pct}%</td><td>${r.actual_pct}%</td></tr>`).join("");
  return `<div class="card"><h2>Is the desk's confidence earned?</h2>
    <p class="muted">We replayed ${c.forecasts} past four-week forecasts on these stocks, using only data available at the time. Dots near the dashed line mean that when the desk said 60%, it happened about 60% of the time. Brier score <b>${c.brier}</b>, against 0.250 for always guessing 50%${verdict}.</p>
    <div class="row" style="align-items:flex-start;gap:20px"><svg width="${w}" height="${h}" style="background:var(--card2);border-radius:8px" role="img" aria-label="Calibration chart: forecast probability versus how often it actually happened. Data in the table next to it.">
      <line x1="${X(0)}" y1="${Y(0)}" x2="${X(100)}" y2="${Y(100)}" style="stroke:var(--muted)" stroke-dasharray="4"/>
      <line x1="${pad}" y1="${h - pad}" x2="${w - 10}" y2="${h - pad}" style="stroke:var(--line)"/><line x1="${pad}" y1="10" x2="${pad}" y2="${h - pad}" style="stroke:var(--line)"/>
      <text x="${w / 2}" y="${h - 6}" style="fill:var(--muted)" font-size="10" text-anchor="middle">forecast probability %</text>
      <text x="10" y="${h / 2}" style="fill:var(--muted)" font-size="10" transform="rotate(-90 10 ${h / 2})" text-anchor="middle">actually happened %</text>${dots}</svg>
    <table style="width:auto;flex:1;min-width:260px"><caption class="sr-only">Calibration: forecast range versus how often it happened</caption><tr><th scope="col">Forecast range</th><th scope="col">n</th><th scope="col">Avg forecast</th><th scope="col">Actual</th></tr>${rows}</table></div></div>`;
}
