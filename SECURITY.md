# Security & threat model

Signal in the Noise reads **untrusted** content (news, social posts, uploaded filings, judge-injected items) and
turns it into research for first-time investors. The main risks are manipulation of the AI and unsafe output.

| Threat | Mitigation | Where |
|---|---|---|
| Prompt injection in news or documents (plain, hidden HTML comment, zero-width characters, invisible CSS, base64, Hindi/Tamil, look-alike characters) | The guard runs **before** any agent or LLM sees a document; injected documents are discarded entirely; one poisoned page discards the whole uploaded document | `desk/guard.py` |
| Injection via the user's question | The same injection detector runs on Ask-the-desk questions | `desk/ask.py` |
| LLM following instructions in evidence | Evidence is wrapped in `<doc>` tags and labelled untrusted; only guard-approved documents are sent | `desk/llm_agents.py`, `desk/explain.py` |
| Hallucinated facts or citations | Every claim must quote a passage that exists **verbatim** in the cited document; LLM claims or explanations citing unknown IDs are blocked; citation integrity is re-checked per run | `desk/agents.py: verify_citations`, `desk/llm_agents.py` |
| Rumours, hype, pump-and-dump, fake allegations | Credibility tiers; rumour/hype from weak sources rejected; coordinated near-duplicates and reworded copies rejected; copycat headlines across weak sites rejected; denials are not mistaken for allegations; serious allegations need an exchange/regulator URL or independent trusted corroboration | `desk/guard.py`, `desk/sources.py` |
| Spoofed source names | Self-reported sources are discounted unless the URL proves an exchange/regulator domain | `desk/guard.py` |
| Advice / over-confidence | No buy/sell language (banned-phrase filter), probabilities capped at 25–75%, disclaimers in every language, paper trades only, no brokerage connection | `desk/agents.py`, `desk/explain.py`, `desk/ask.py` |
| XSS from untrusted content | All dynamic HTML is escaped (`esc`), URLs restricted to http(s), **strict CSP with no inline scripts**, no inline event handlers | `static/app.js`, `vercel.json` |
| Clickjacking, MIME sniffing, referrer leaks | `frame-ancestors 'none'`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, HSTS | `vercel.json` |
| Malformed or oversized requests | Strict schema validation (types, lengths, allowed values) → 400; body over 2 MB → 413; internal errors never leak details | `desk/validation.py`, `desk/httputil.py` |
| Secret leakage | API keys are read from environment variables on the server only; the browser never sees them | `desk/llm.py`, `desk/voice.py` |

**Verification:** `python -m unittest discover -s tests -t .` (66 offline tests, 94% coverage) and the in-app **10-scenario attack self-test**.

To report a vulnerability, open a private GitHub security advisory on this repository.
