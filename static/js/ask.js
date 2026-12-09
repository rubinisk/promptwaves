/** "Ask the desk" Q&A, grounded in the current report's evidence. */
import { postJson } from "./api.js";
import { $, LANG, esc, linkCites } from "./dom.js";
import { state } from "./state.js";

let seq = 0;

function contextFor(s) {
  return {
    ticker: s.ticker,
    name: s.name,
    verdict: s.verdict,
    claims: s.claims.slice(0, 25),
    evidence: s.evidence.slice(0, 25).map((e) => ({ id: e.id, source: e.source, text: e.text })),
  };
}

export async function askDesk() {
  const question = $("askQ").value.trim();
  if (!question || !state.last) return;
  const stock = state.last.tickers[Number($("askT").value)];
  const id = `ans${++seq}`;
  $("askLog").insertAdjacentHTML("beforeend", `<div class="q">You (${esc(stock.ticker)}): ${esc(question)}</div><div class="chat" id="${id}">Thinking…</div>`);
  $("askQ").value = "";
  const put = (html) => {
    const el = $(id);
    if (el) el.outerHTML = html; // results may have re-rendered while we waited
  };
  try {
    const language = state.last.language;
    const d = await postJson("/api/analyze", { mode: "ask", question, context: contextFor(stock), language });
    const meta = [esc(d.engine), d.guard ? `🛡️ ${esc(d.guard)}` : "", d.advice_guardrail ? "advice guardrail applied" : ""].filter(Boolean).join(" · ");
    put(`<div class="chat" lang="${LANG[language] || "en"}">${linkCites(d.answer)}<div class="muted" style="margin-top:6px">${meta}</div></div>`);
  } catch (e) {
    put(`<div class="chat err" role="alert">${esc(e.message)}</div>`);
  }
}
