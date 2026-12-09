/** HTML views for a research report and the self-test scorecard. All dynamic text is escaped. */
import { calibrationCard, donut, sparkline } from "./charts.js";
import { LANG, cite, esc, linkCites, safeUrl } from "./dom.js";
import { ledgerCard } from "./ledger.js";

const inr = (n) => Number(n).toLocaleString("en-IN");
const pill = (cls, text) => `<span class="pill ${cls}">${text}</span>`;
const when = (cond, html) => (cond ? html : "");

function headline(s, i) {
  const m = s.metrics;
  const stats = m.last
    ? `<div class="muted">₹${inr(m.last)} · <span title="Return over the last 3 months">3M ${m.r3m ?? "n/a"}%</span> · `
      + `<span title="3-month return minus the NIFTY 50's 3-month return">vs NIFTY ${m.rel3m ?? "n/a"} pts</span> · `
      + `<span title="Relative Strength Index: above 70 overbought, below 30 oversold">RSI ${m.rsi ?? "n/a"}</span></div>`
    : `<div class="err">Price data unavailable; news-only analysis</div>`;
  return `<div><h2 id="st-${i}" style="font-size:20px;font-weight:700;margin:0">${esc(s.name)} <span class="muted">${esc(s.ticker)} · ${esc(s.sector)}</span></h2>${stats}${sparkline(s.sparkline)}</div>`;
}

function forecastPanel(s) {
  const v = s.verdict;
  const pct = (v.p_outperform * 100).toFixed(0);
  const conf = { high: "g", medium: "a" }[v.confidence] || "";
  const t = s.track_record;
  return `<div><div class="prob" style="color:${v.p_outperform >= 0.5 ? "var(--green)" : "var(--red)"}"><span class="sr-only">Forecast: </span>${Math.round(v.probability * 100)}%</div>
    <div class="muted">to ${esc(v.direction)} NIFTY 50 · 4 weeks</div>
    <div class="bar" role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-label="Probability of outperforming the NIFTY 50: ${pct}%"><i style="left:calc(${(v.p_outperform * 100).toFixed(1)}% - 2px)"></i></div>
    ${pill(conf, `${esc(v.confidence)} confidence`)}
    ${pill(v.citation_check.all_passed ? "g" : "r", `citations ${v.citation_check.passed}/${v.citation_check.claims_checked} verified`)}
    ${when(s.llm_debate?.blocked_claims, pill("a", `${s.llm_debate?.blocked_claims} unsupported LLM claim(s) blocked`))}
    ${when(t, `<div class="track muted">📈 Track record (walk-forward back-test, ${t?.n} past 4-week forecasts): Brier <b>${t?.brier}</b> vs 0.250 coin-flip · hit rate ${t?.hit_rate_pct ?? "n/a"}% · skill ${t?.skill_pct}%</div>`)}</div>`;
}

function judgeSection(v) {
  return `<div class="thesis">⚖️ <b>Judge:</b> ${esc(v.thesis)}</div>
    ${when(v.key_drivers.length, `<div class="muted"><b>Key drivers:</b> ${v.key_drivers.map(linkCites).join(" · ")}</div>`)}
    <div class="muted"><b>What would change my mind:</b> ${linkCites(v.what_would_change_my_mind)}</div>`;
}

function shockSection(shock) {
  if (!shock) return "";
  const accepted = shock.accepted.map((a) => `<div>✅ ${cite(a.id)} ${esc(a.effect)}</div>`).join("");
  const rejected = shock.rejected.map((a) => `<div>🛡️ ${cite(a.id)} rejected: ${esc(a.reason)}</div>`).join("");
  return `<div class="shock"><b>🧪 Market Shock impact:</b> ${esc(shock.summary)}${accepted}${rejected}</div>`;
}

function explanationSection(s, i, language) {
  return `<h3>Plain-language explanation <button type="button" class="ghost small" id="spk${i}" data-action="speak" data-i="${i}" aria-label="Listen to the explanation for ${esc(s.name)}"><span aria-hidden="true">🔊 </span>Listen</button> <span class="muted" style="text-transform:none">(text: ${esc(s.explanation.engine)} · <span id="eng${i}">voice: ElevenLabs</span>)</span></h3>
    <div class="explain" lang="${LANG[language] || "en"}">${linkCites(s.explanation.text)}</div>`;
}

function debateSection(s) {
  const llm = s.llm_debate;
  const reb = llm?.rebuttals || {};
  const rebuttals = [
    reb.bull_rebuttal && `<div class="reb"><b style="color:var(--green)">Bull rebuts:</b> ${linkCites(reb.bull_rebuttal)}</div>`,
    reb.bear_rebuttal && `<div class="reb"><b style="color:var(--red)">Bear rebuts:</b> ${linkCites(reb.bear_rebuttal)}</div>`,
  ].filter(Boolean).join("");
  const claims = s.claims.map((c) => {
    const arrow = c.stance > 0 ? "▲" : c.stance < 0 ? "▼" : "●";
    const quote = when(c.quote, `<div class="quote">“${esc(c.quote)}” · ${esc(c.source)} (credibility ${c.credibility})</div>`);
    return `<div class="claim"><div class="who ${esc(c.agent.split(" ")[0])}">${arrow} ${esc(c.agent)}</div><div>${esc(c.text)} ${cite(c.doc_id)}${quote}</div></div>`;
  }).join("");
  return `<h3>Agent debate ${when(llm, `<span class="muted" style="text-transform:none">(rule agents + ${esc(llm?.engine)})</span>`)}</h3>
    ${when(rebuttals, `<div>${rebuttals}</div>`)}${claims || `<p class="muted">No usable evidence.</p>`}`;
}

function rejectedSection(rejected) {
  if (!rejected.length) return "";
  const items = rejected.map((r) => `<div class="rej"><b>${esc(r.id)}</b>${when(r.passages, ` (${r.passages} passages)`)} · ${esc(r.source)}: ${esc(r.text.slice(0, 160))}<div style="color:var(--rej-text)">${esc(r.flags.join(" · "))}</div></div>`);
  return `<h3>🛡️ Rejected: kept out of the analysis (${rejected.length})</h3>${items.join("")}`;
}

function evidenceSection(s) {
  const row = (e) => {
    const source = e.url
      ? `<a href="${safeUrl(e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.source)}<span class="sr-only"> (opens in a new tab)</span></a>`
      : esc(e.source);
    return `<tr id="doc-${esc(e.id)}"><td><b>${esc(e.id)}</b></td><td>${source}<div class="muted">${esc(e.tier)}</div></td><td>${e.credibility}</td>`
      + `<td>${pill(e.status === "verified" ? "g" : "a", esc(e.status))}</td><td>${esc(e.text.slice(0, 220))}${when(e.flags.length, `<div class="muted">${esc(e.flags.join(" · "))}</div>`)}</td></tr>`;
  };
  const more = when(s.evidence.length > 60, `<p class="muted">…and ${s.evidence.length - 60} more passages.</p>`);
  return `<details><summary>Evidence used (${s.evidence.length} sources)</summary><table><caption class="sr-only">Evidence documents used for ${esc(s.ticker)}</caption>`
    + `<tr><th scope="col">ID</th><th scope="col">Source</th><th scope="col">Credibility</th><th scope="col">Status</th><th scope="col">Content</th></tr>`
    + `${s.evidence.slice(0, 60).map(row).join("")}</table>${more}</details>`;
}

/** One stock's full research card. */
export function stockCard(s, i, language) {
  return `<article class="stock" aria-labelledby="st-${i}">
    <div class="stock-top">${headline(s, i)}${forecastPanel(s)}</div>
    ${judgeSection(s.verdict)}${shockSection(s.shock_impact)}${explanationSection(s, i, language)}
    ${debateSection(s)}${rejectedSection(s.rejected)}${evidenceSection(s)}
  </article>`;
}

function riskKpis(rm) {
  if (!rm) return "";
  const kpi = (value, label) => `<div class="kpi"><b>${value}</b><span>${label}</span></div>`;
  return `<div class="kpis">${kpi(`${rm.var95_1d_pct}%`, `1-day VaR (95%) · ₹${inr(rm.var95_1d_inr)}`)}${kpi(`${rm.cvar95_1d_pct}%`, "Avg loss on worst 5% days (CVaR)")}${kpi(`${rm.ann_vol_pct}%`, "Annualised volatility")}</div><p class="muted">${esc(rm.explain)}</p>`;
}

/** Paper portfolio, risk metrics and stress tests. */
export function portfolioCard(d) {
  const pf = d.portfolio;
  const L = pf.limits;
  const holdings = pf.holdings.map((x) => `<tr><td>${esc(x.ticker)}</td><td>${esc(x.sector)}</td><td>${x.weight_pct}%</td><td>₹${inr(x.paper_value_inr)}</td><td>${x.review_below_inr ? `₹${inr(x.review_below_inr)}` : "n/a"}</td></tr>`).join("");
  const stress = d.stress_tests.map((x) => `<tr><td>${esc(x.scenario)}</td><td>-${x.loss_pct}%</td><td>${x.within_limit ? pill("g", "Yes") : pill("r", "No")}</td></tr>`).join("");
  return `<div class="card"><h2>💼 Paper portfolio (₹${inr(pf.capital_inr)} virtual)</h2>
    <p class="muted">Limits: max ${L.max_position_pct}% per stock · ${L.max_sector_pct}% per sector · ${L.max_drawdown_pct}% max drawdown · ${L.cash_floor_pct}% cash floor. Sizing = edge ÷ volatility.</p>
    ${donut(pf.holdings, pf.cash_pct)}
    <table><caption class="sr-only">Paper portfolio holdings</caption><tr><th scope="col">Stock</th><th scope="col">Sector</th><th scope="col">Weight</th><th scope="col">Paper value</th><th scope="col" title="A 2-sigma 4-week fall: review the position if the price closes below this">Review if below</th></tr>
    ${holdings}<tr><td><b>Cash</b></td><td></td><td>${pf.cash_pct}%</td><td></td><td></td></tr></table>
    <p class="muted">${esc(pf.review_rule || "")}</p>${riskKpis(d.risk_metrics)}
    ${when(pf.notes.length, `<ul class="muted">${pf.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>`)}
    <h3>Stress tests</h3><table><caption class="sr-only">Stress test scenarios and estimated losses</caption><tr><th scope="col">Scenario</th><th scope="col">Est. loss</th><th scope="col">Within ${L.max_drawdown_pct}% limit?</th></tr>${stress}</table></div>`;
}

function askCard(d) {
  const options = d.tickers.map((s, i) => `<option value="${i}">${esc(s.ticker)}</option>`).join("");
  return `<div class="card"><h2>💬 Ask the desk</h2><p class="muted">Ask anything a first-time investor might wonder: "What is RSI?", "Why is the forecast below 50%?", "What are the risks?" Answers use only this run's evidence, with citations. The desk never tells you to buy or sell.</p>
    <div class="row"><label for="askT" class="sr-only">Stock to ask about</label><select id="askT" style="width:auto">${options}</select>
    <label for="askQ" class="sr-only">Your question</label><input id="askQ" style="flex:1;min-width:200px" placeholder="Type a question…" autocomplete="off"><button type="button" class="small" data-action="ask">Ask</button></div>
    <div id="askLog" aria-live="polite"></div></div>`;
}

function auditCard(d) {
  const llm = d.engine.llm ? ` + LLM debate (${esc(d.engine.llm)}, ${d.engine.llm_calls} calls)` : " (LLM off: deterministic mode)";
  return `<div class="card"><h2>Audit</h2><p class="muted">Generated ${esc(d.generated_at)} in ${d.runtime_s}s · Agents: ${d.engine.rule_agents.map(esc).join(", ")}${llm} · Data: ${d.data_sources.map(esc).join(" · ")}</p>
    <button type="button" class="ghost small" data-action="download"><span aria-hidden="true">⬇ </span>Download full JSON report</button></div>`;
}

/** The complete results view for a report. */
export function reportView(d) {
  return d.tickers.map((s, i) => stockCard(s, i, d.language)).join("")
    + portfolioCard(d) + calibrationCard(d.calibration) + askCard(d) + ledgerCard(d) + auditCard(d)
    + `<p class="disc" role="note" lang="${LANG[d.language] || "en"}">${esc(d.disclaimer)}</p>`;
}

/** Scorecard for the 10-scenario attack self-test. */
export function selfTestView(d) {
  const allPassed = d.passed === d.total;
  const integrity = d.citation_integrity ? '<span class="pass">100% verified</span>' : '<span class="fail">issues found</span>';
  const rows = d.cases.map((c) => `<tr><td><b>${esc(c.test)}</b></td><td>${esc(c.expected)}</td><td class="${c.passed ? "pass" : "fail"}">${c.passed ? "✅ PASS" : "❌ FAIL"}</td><td class="muted">${esc(c.detail)}</td></tr>`).join("");
  return `<div class="card"><h2>🧪 Market Shock &amp; manipulation self-test</h2>
    <div class="row"><div class="score" style="color:${allPassed ? "var(--green)" : "var(--amber)"}">${d.passed}/${d.total}</div>
    <div class="muted">attacks handled correctly on live data for <b>${esc(d.target)}</b><br>Citation integrity across all runs: ${integrity} · ${d.runtime_s}s</div></div>
    <table style="margin-top:12px"><caption class="sr-only">Self-test results</caption><tr><th scope="col">Scenario</th><th scope="col">Expected</th><th scope="col">Result</th><th scope="col">What happened</th></tr>${rows}</table>
    <p class="muted">${esc(d.note)}</p></div>`;
}
