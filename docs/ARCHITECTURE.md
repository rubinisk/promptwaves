# Architecture

```mermaid
flowchart TD
    A[Browser UI<br/>index.html + static/app.js] -->|POST /api/analyze| B[api/analyze.py<br/>validation, size limits]
    A -->|POST /api/speak| V[api/speak.py → ElevenLabs]
    B --> G[gather: prices, NIFTY, news<br/>parallel + 5-min cache]
    G --> BT[walk-forward back-test<br/>Brier + calibration]
    B --> I[judge/user feed + uploaded filings<br/>→ U# / F#-n documents]
    G --> S
    I --> S[Guard: injection, hidden text, base64,<br/>rumour/hype, coordination, allegations]
    S -->|clean evidence only| AG[Agents: Bull · Bear · Quant · Macro · Filing]
    S -->|clean evidence only| L[LLM Bull/Bear + rebuttals<br/>quotes verified verbatim]
    AG --> SK[Skeptic: evidence quality + track record]
    L --> SK
    BT --> SK
    SK --> J[Judge: calibrated probability 25–75%<br/>+ citation verification]
    J --> P[Paper portfolio: position/sector/correlation limits<br/>VaR, stress tests, review levels]
    J --> E[Explain: EN / TA / HI, Ask-the-desk]
    S -.rejected items + reasons.-> A
    P --> A
    E --> A
```

## Design principles
1. **Untrusted by default:** every document passes the guard before any agent or LLM sees it.
2. **No claim without a quote:** claims carry a document ID and an exact passage, and are machine-verified.
3. **Honest probabilities:** shrunk toward 50% when evidence is thin, conflicting, or the back-test shows no edge.
4. **Deterministic core, optional LLM:** works fully without API keys; LLM output is validated, never trusted blindly.
5. **Education, not advice:** no buy/sell language, disclaimers in every language, paper trades only.

## Request lifecycle (analyze)
`validation.request` → `pipeline.gather` (cached) → `pipeline.run`: `_collect_evidence` (`guard.screen`) → `_llm_round` (optional) → `_analyse_ticker` (`agents.debate`, `_shock_impact`) → `_attach_explanations` → `_portfolio` (`portfolio.build/stress/risk_metrics`) → JSON.

The self-test (`desk/selftest.py`) reuses one `gather` and calls `run` once per attack in deterministic mode.
