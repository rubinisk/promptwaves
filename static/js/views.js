/** HTML views for a research report, the self-test scorecard and the loading state. All dynamic text is escaped. */
import { calibrationCard, donut, sparkline } from "./charts.js";
import { LANG, cite, esc, linkCites, safeUrl } from "./dom.js";
import { ledgerCard } from "./ledger.js";

const inr = (n) => Number(n).toLocaleString("en-IN");
const pill = (cls, text) => `<span class="pill ${cls}">${text}</span>`;
const when = (cond, html) => (cond ? html : "");
const signed = (v, unit) => (v == null ? "n/a" : `${v > 0 ? "+" : ""}${v}${unit}`);

function headline(s, i) {
  const m = s.metrics;
  const stats = m.last
    ? `<div class="stats"><span>Last close <b>₹${inr(m.last)}</b></span>`
      + `<span title="Return over the last 3 months">3 months <b>${signed(m.r3m, "%")}</b></span>`
      + `<span title="3-month return minus the NIFTY 50's 3-month return">vs NIFTY 50 <b>${signed(m.rel3m, " pts")}</b></span>`
      + `<span title="Relative Strength Index: above 70 overbought, below 30 oversold">RSI <b>${m.rsi ?? "n/a"}</b></span></div>`
    : `<p class="err">Price data is unavailable from this server, so this stock is analysed from news only.</p>`;
  return `<div><h2 id="st-${i}" class="stock-name">${esc(s.name)}</h2>
    <div class="stock-meta"><span>${esc(s.ticker)}</span><span>${esc(s.sector)}</span></div>${stats}${sparkline(s.sparkline)}</div>`;
}

function forecastPanel(s) {
  const v = s.verdict;
  const pct = (v.p_outperform * 100).toFixed(0);
  const up = v.p_outperform >= 0.5;
  const conf = { high: "g", medium: "a" }[v.confidence] || "";
  const t = s.track_record;
  return `<div class="verdict">
    <div class="prob" style="color:${up ? "var(--green)" : "var(--red)"}"><span class="sr-only">Forecast: </span>${Math.round(v.probability * 100)}%</div>
    <div class="prob-label">chance it will ${up ? "beat" : "lag"} the NIFTY 50 over 4 weeks</div>
    <div class="bar" role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-label="Probability of outperforming the NIFTY 50: ${pct}%"><i style="left:calc(${(v.p_outperform * 100).toFixed(1)}% - 2px)"></i></div>
    <div class="pills">${pill(conf, `${esc(v.confidence)} confidence`)}
    ${pill(v.citation_check.all_passed ? "g" : "r", `${v.citation_check.passed}/${v.citation_check.claims_checked} citations verified`)}
    ${when(s.llm_debate?.blocked_claims, pill("a", `${s.llm_debate?.blocked_claims} unsupported AI claim(s) blocked`))}</div>
    ${when(t, `<p class="track">Track record: ${t?.n} past forecasts replayed, Brier ${t?.brier} against 0.250 for a coin flip, hit rate ${t?.hit_rate_pct ?? "n/a"}%.</p>`)}</div>`;
}

function judgeSection(v) {
  return `<p class="thesis">${esc(v.thesis)}</p>
    ${when(v.key_drivers.length, `<p class="why"><b>Main reasons:</b> ${v.key_drivers.map(linkCites).join("; ")}</p>`)}
    <p class="why"><b>What would change the call:</b> ${linkCites(v.what_would_change_my_mind)}</p>`;
}

function shockSection(shock) {
  if (!shock) return "";
  const accepted = shock.accepted.map((a) => `<div class="shock-row">${pill("g", "Used")}<span>${cite(a.id)} ${esc(a.effect)}</span></div>`).join("");
  const rejected = shock.rejected.map((a) => `<div class="shock-row">${pill("r", "Refused")}<span>${cite(a.id)} ${esc(a.reason)}</span></div>`).join("");
  return `<div class="shock"><div class="shock-title">Market Shock: ${esc(shock.summary)}</div>${accepted}${rejected}</div>`;
}

function explanationSection(s, i, language) {
  return `<div class="section-head"><h3>In plain words</h3>
      <button type="button" class="secondary small" id="spk${i}" data-action="speak" data-i="${i}" aria-label="Listen to the explanation for ${esc(s.name)}">Listen</button></div>
    <div class="explain" lang="${LANG[language] || "en"}">${linkCites(s.explanation.text)}</div>
    <p class="engine">Written by ${esc(s.explanation.engine)}; <span id="eng${i}">voice: ${["en", "ta", "hi"].includes(language) ? "ElevenLabs" : "browser"}</span></p>`;
}

function agentBadge(c) {
  const [name, ...rest] = c.agent.split(" ");
  const kind = c.stance > 0 ? "up" : c.stance < 0 ? "down" : "note";
  const dir = c.stance > 0 ? "argues up" : c.stance < 0 ? "argues down" : "note";
  return `<span class="agent ${kind}" title="${dir}">${esc(name)}${when(rest.length, ` <span class="tag">${esc(rest.join(" "))}</span>`)}</span>`;
}

function debateSection(s) {
  const llm = s.llm_debate;
  const reb = llm?.rebuttals || {};
  const rebuttals = [
    reb.bull_rebuttal && `<div class="reb"><b style="color:var(--green)">Bull answers:</b> ${linkCites(reb.bull_rebuttal)}</div>`,
    reb.bear_rebuttal && `<div class="reb"><b style="color:var(--red)">Bear answers:</b> ${linkCites(reb.bear_rebuttal)}</div>`,
  ].filter(Boolean).join("");
  const claims = s.claims.map((c) => {
    const quote = when(c.quote, `<div class="quote">“${esc(c.quote)}”, ${esc(c.source)}, credibility ${c.credibility}</div>`);
    return `<div class="claim">${agentBadge(c)}<div>${esc(c.text)} ${cite(c.doc_id)}${quote}</div></div>`;
  }).join("");
  return `<div class="section-head"><h3>The debate</h3>${when(llm, `<span class="engine">rule-based analysts plus ${esc(llm?.engine)}</span>`)}</div>
    ${rebuttals}${claims || `<p class="muted">No usable evidence for this stock.</p>`}`;
}

function rejectedSection(rejected) {
  if (!rejected.length) return "";
  const items = rejected.map((r) => `<div class="rej"><b>${esc(r.id)}</b>${when(r.passages, ` (${r.passages} passages)`)}, ${esc(r.source)}: ${esc(r.text.slice(0, 160))}<div class="rej-why">${esc(r.flags.join("; "))}</div></div>`);
  return `<h3>Refused to trust (${rejected.length})</h3>${items.join("")}`;
}

function evidenceSection(s) {
  const row = (e) => {
    const source = e.url
      ? `<a href="${safeUrl(e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.source)}<span class="sr-only"> (opens in a new tab)</span></a>`
      : esc(e.source);
    return `<tr id="doc-${esc(e.id)}"><td><b>${esc(e.id)}</b></td><td>${source}<div class="muted">${esc(e.tier)}</div></td><td>${e.credibility}</td>`
      + `<td>${pill(e.status === "verified" ? "g" : "a", esc(e.status))}</td><td>${esc(e.text.slice(0, 220))}${when(e.flags.length, `<div class="muted">${esc(e.flags.join("; "))}</div>`)}</td></tr>`;
  };
  const more = when(s.evidence.length > 60, `<p class="muted">And ${s.evidence.length - 60} more passages.</p>`);
  return `<details><summary>Sources used (${s.evidence.length})</summary><div class="table-scroll" role="region" aria-label="Sources used for ${esc(s.ticker)}" tabindex="0"><table><caption class="sr-only">Evidence documents used for ${esc(s.ticker)}</caption>`
    + `<tr><th scope="col">ID</th><th scope="col">Source</th><th scope="col">Credibility</th><th scope="col">Status</th><th scope="col">Content</th></tr>`
    + `${s.evidence.slice(0, 60).map(row).join("")}</table></div>${more}</details>`;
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
  return `<div class="kpis">${kpi(`${rm.var95_1d_pct}%`, `one-day value at risk (95%), ₹${inr(rm.var95_1d_inr)}`)}${kpi(`${rm.cvar95_1d_pct}%`, "average loss on the worst 5% of days")}${kpi(`${rm.ann_vol_pct}%`, "annualised volatility")}</div><p class="muted">${esc(rm.explain)}</p>`;
}

/** Paper portfolio, risk metrics and stress tests. */
export function portfolioCard(d) {
  const pf = d.portfolio;
  const L = pf.limits;
  const holdings = pf.holdings.map((x) => `<tr><td>${esc(x.ticker)}</td><td>${esc(x.sector)}</td><td>${x.weight_pct}%</td><td>₹${inr(x.paper_value_inr)}</td><td>${x.review_below_inr ? `₹${inr(x.review_below_inr)}` : "n/a"}</td></tr>`).join("");
  const stress = d.stress_tests.map((x) => `<tr><td>${esc(x.scenario)}</td><td>-${x.loss_pct}%</td><td>${x.within_limit ? pill("g", "Within limit") : pill("r", "Over limit")}</td></tr>`).join("");
  return `<section class="card" aria-labelledby="h-pf"><h2 id="h-pf">Paper portfolio of ₹${inr(pf.capital_inr)}</h2>
    <p class="muted">Positions are sized by edge over volatility, then capped: ${L.max_position_pct}% per stock, ${L.max_sector_pct}% per sector, ${L.cash_floor_pct}% always in cash, ${L.max_drawdown_pct}% maximum drawdown.</p>
    ${donut(pf.holdings, pf.cash_pct)}
    <div class="table-scroll" role="region" aria-label="Paper portfolio holdings" tabindex="0"><table><caption class="sr-only">Paper portfolio holdings</caption><tr><th scope="col">Stock</th><th scope="col">Sector</th><th scope="col">Weight</th><th scope="col">Paper value</th><th scope="col" title="A 2-sigma 4-week fall: review the position if the price closes below this">Review if below</th></tr>
    ${holdings}<tr><td><b>Cash</b></td><td></td><td>${pf.cash_pct}%</td><td></td><td></td></tr></table></div>
    <p class="muted">${esc(pf.review_rule || "")}</p>${riskKpis(d.risk_metrics)}
    ${when(pf.notes.length, `<ul class="muted">${pf.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>`)}
    <h3>Stress tests</h3><div class="table-scroll" role="region" aria-label="Stress tests" tabindex="0"><table><caption class="sr-only">Stress test scenarios and estimated losses</caption><tr><th scope="col">Scenario</th><th scope="col">Estimated loss</th><th scope="col">Against the ${L.max_drawdown_pct}% limit</th></tr>${stress}</table></div></section>`;
}

function askCard(d) {
  const options = d.tickers.map((s, i) => `<option value="${i}">${esc(s.ticker)}</option>`).join("");
  return `<section class="card" aria-labelledby="h-ask"><h2 id="h-ask">Ask the desk</h2><p class="muted">Ask what a term means, why a forecast came out the way it did, or what the risks are. Answers use only this run's sources and never tell you to buy or sell.</p>
    <div class="row"><label for="askT" class="sr-only">Stock to ask about</label><select id="askT" style="width:auto">${options}</select>
    <label for="askQ" class="sr-only">Your question</label><input id="askQ" style="flex:1;min-width:200px" placeholder="For example: why is the forecast below 50%?" autocomplete="off"><button type="button" class="primary small" data-action="ask">Ask</button></div>
    <div id="askLog" aria-live="polite"></div></section>`;
}

function auditCard(d) {
  const llm = d.engine.llm ? `, plus the ${esc(d.engine.llm)} debate (${d.engine.llm_calls} calls)` : "; AI model off, so every step is rule-based";
  return `<section class="card" aria-labelledby="h-audit"><h2 id="h-audit">How this report was made</h2><p class="muted">Generated ${esc(d.generated_at)} in ${d.runtime_s} seconds by the ${d.engine.rule_agents.map(esc).join(", ")} agents${llm}. Data: ${d.data_sources.map(esc).join("; ")}.</p>
    <button type="button" class="ghost small" data-action="download">Download the full report (JSON)</button></section>`;
}

/** The complete results view for a report. */
export function reportView(d) {
  return d.tickers.map((s, i) => stockCard(s, i, d.language)).join("")
    + portfolioCard(d) + calibrationCard(d.calibration) + askCard(d) + ledgerCard(d) + auditCard(d)
    + `<p class="disc" role="note" lang="${LANG[d.language] || "en"}">${esc(d.disclaimer)}</p>`;
}

/** Placeholder cards shown while the desk works (announced via aria-busy on the results region). */
export function loadingView(label) {
  const card = `<div class="skel" aria-hidden="true"><div class="bone big"></div><div class="bone w70"></div><div class="bone w85"></div><div class="bone w50"></div></div>`;
  return `<div class="skeleton"><p class="muted">${esc(label)}</p>${card}${card}</div>`;
}

/** Scorecard for the 10-scenario attack self-test. */
export function selfTestView(d) {
  const allPassed = d.passed === d.total;
  const integrity = d.citation_integrity ? '<span class="pass">all citations verified</span>' : '<span class="fail">citation issues found</span>';
  const rows = d.cases.map((c) => `<tr><td><b>${esc(c.test)}</b></td><td>${esc(c.expected)}</td><td class="${c.passed ? "pass" : "fail"}">${c.passed ? "Passed" : "Failed"}</td><td class="muted">${esc(c.detail)}</td></tr>`).join("");
  return `<section class="card" aria-labelledby="h-st"><h2 id="h-st">The desk under attack</h2>
    <div class="row" style="gap:20px;margin-top:8px"><div class="score" style="color:${allPassed ? "var(--green)" : "var(--amber)"}">${d.passed}/${d.total}</div>
    <p class="muted" style="margin:0;max-width:52ch">attacks handled correctly on live data for <b>${esc(d.target)}</b>, with ${integrity} across every run. Took ${d.runtime_s} seconds.</p></div>
    <div class="table-scroll" role="region" aria-label="Self-test results" tabindex="0"><table style="margin-top:16px"><caption class="sr-only">Self-test results</caption><tr><th scope="col">Attack</th><th scope="col">What should happen</th><th scope="col">Result</th><th scope="col">What happened</th></tr>${rows}</table></div>
    <p class="muted" style="margin-top:12px">${esc(d.note)}</p></section>`;
}
