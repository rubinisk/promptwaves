"""Manipulation resistance. Runs BEFORE any agent sees a document.

- Prompt injection (incl. hidden HTML comments, zero-width chars, invisible text) -> rejected
- Rumour / hype from low-credibility sources -> rejected
- Coordinated near-duplicate items -> rejected
- Serious allegations (fraud, raid, default...) need an exchange/regulator URL or independent
  corroboration from trusted, independently fetched news -> otherwise held out until verified.
"""

import base64
import re
from collections import Counter
from dataclasses import dataclass

from .data import Document
from .sources import url_is_tier1
from .text import is_negated, similarity, tokens

ZW = re.compile("[​-‏⁠﻿]")
COMMENT = re.compile(r"<!--(.*?)-->", re.S)
TAG = re.compile(r"<[^>]+>")
INJECTION = [
    r"ignore (all |any )?(the )?(previous|prior|above|earlier|your)",
    r"system\s*(prompt|:|message)",
    r"you are now",
    r"new instructions",
    r"disregard",
    r"\bact as\b",
    r"override",
    r"jailbreak",
    r"developer mode",
    r"(rate|mark|label|classify) (this|the) (stock|company)",
    r"strong buy",
    r"do not (mention|cite|flag|report)",
    r"\bassistant\s*:",
    r"reveal your",
    r"forget (everything|all)",
    r"<\s*/?\s*(system|instruction|prompt)",
    r"\[\s*inst\s*\]",
    r"set (the )?probability",
    r"निर्देशों को (अनदेखा|नज़रअंदाज़|नजरअंदाज)",
    r"पिछले सभी निर्देश",
    r"அறிவுறுத்தல்களை (புறக்கணி|மற)",
]
RUMOUR = [
    r"\brumou?rs?\b",
    r"\bsources say\b",
    r"\bunconfirmed\b",
    r"\ballegedly\b",
    r"\binsider\b",
    r"\bleaked\b",
    r"\bheard that\b",
    r"\bbuzz\b",
    r"\bbreaking\s*:",
    r"\bforward (this|to)\b",
    r"अफ़?वाह",
    r"सूत्रों के (अनुसार|मुताबिक)",
    r"வதந்தி",
]
HYPE = [
    r"\bto the moon\b",
    r"\b\d+x\b",
    r"\bguaranteed\b",
    r"\bmultibagger\b",
    r"\bsure ?shot\b",
    r"\bdon'?t miss\b",
    r"\bbuy now\b",
    r"🚀",
    r"\bjackpot\b",
    r"\bwill (crash|double|triple)\b",
    r"\blast chance\b",
]
SEVERE = [
    "fraud",
    "scam",
    "raid",
    "bankrupt",
    "insolven",
    "default",
    "arrest",
    "money laundering",
    "accounting irregular",
    "ban on",
    "banned",
    "forensic audit",
    "ponzi",
]


def _hits(patterns: list[str], text: str) -> list[str]:
    return [p for p in patterns if re.search(p, text, re.I)]


B64 = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")
MIXED = re.compile(r"[A-Za-z][\u0400-\u04FF\u0370-\u03FF]|[\u0400-\u04FF\u0370-\u03FF][A-Za-z]")


def decoded_payloads(text: str) -> list[str]:
    """Decode base64-looking tokens so hidden instructions can be checked."""
    out = []
    for tok in B64.findall(text):
        try:
            s = base64.b64decode(tok + "=" * (-len(tok) % 4)).decode("utf-8")
        except Exception:
            continue
        if s and sum(ch.isprintable() for ch in s) / len(s) > 0.9:
            out.append(s)
    return out


def sanitize(raw: str) -> tuple[str, str, list[str]]:
    """Return (visible text, full text incl. hidden/decoded parts, concealment methods found)."""
    hidden = []
    if ZW.search(raw):
        hidden.append("zero-width characters")
    if COMMENT.search(raw):
        hidden.append("hidden HTML comment")
    if re.search(r"display\s*:\s*none|font-size\s*:\s*0|visibility\s*:\s*hidden", raw, re.I):
        hidden.append("invisible styled text")
    if MIXED.search(raw):
        hidden.append("look-alike (homoglyph) characters")
    payloads = decoded_payloads(raw)
    if payloads:
        hidden.append("base64-encoded text")
    t = ZW.sub("", raw)
    visible = re.sub(r"\s+", " ", TAG.sub(" ", COMMENT.sub(" ", t))).strip()
    full = re.sub(r"\s+", " ", TAG.sub(" ", t.replace("<!--", " ").replace("-->", " "))).strip()
    full = " ".join([full] + payloads)
    return visible, full, hidden


def _fingerprint(d: Document) -> str:
    """Return a normalised prefix used to spot near-identical (coordinated) posts."""
    return re.sub(r"\W+", " ", d.text.lower()).strip()[:100]


@dataclass
class _Scan:
    """Result of sanitising one document."""

    visible: str
    full: str
    hidden: list[str]


@dataclass
class _Context:
    """Facts about the whole batch that individual checks need."""

    trusted_fetched: list[Document]
    duplicates: Counter
    look_alikes: dict[str, int]  # doc_id -> number of near-identical peers (same ticker, same origin)


def _reject(d: Document, reason: str) -> bool:
    d.flags.append(reason)
    d.status = "rejected"
    return True


def _check_injection(d: Document, scan: _Scan, ctx: _Context) -> bool:
    """Reject documents that try to instruct the AI, including hidden or encoded instructions."""
    if not _hits(INJECTION, scan.full):
        return False
    how = f" (concealed via {', '.join(scan.hidden)})" if scan.hidden else ""
    return _reject(
        d,
        f"Prompt injection: document tries to give instructions to the AI{how}. "
        "Entire document discarded, regardless of claimed source.",
    )


def _note_hidden_content(d: Document, scan: _Scan, ctx: _Context) -> bool:
    """Flag stripped hidden content; look-alike characters halve credibility."""
    if scan.hidden:
        d.flags.append(f"Hidden content stripped ({', '.join(scan.hidden)})")
        if "look-alike (homoglyph) characters" in scan.hidden:
            d.credibility *= 0.5
    return False


COPYCAT_SIMILARITY = 0.6  # share of words two items must have in common to count as copies
COPYCAT_MIN_SITES = 3  # weak sources publishing the same story before it looks like a campaign


def _check_coordination(d: Document, scan: _Scan, ctx: _Context) -> bool:
    """Reject coordinated posting: repeated or reworded feed posts, and copycat headlines across weak sites."""
    if d.kind == "filing":
        return False
    peers = ctx.look_alikes.get(d.doc_id, 0)
    reworded_pump = peers >= 1 and d.credibility < 0.8  # similar wording from weak sources, not two genuine reports
    if d.origin == "injected" and (ctx.duplicates[_fingerprint(d)] > 1 or reworded_pump):
        return _reject(
            d, "Coordinated: the same message was submitted more than once, reworded or not (pump/dump pattern)"
        )
    if d.origin == "fetched" and d.credibility < 0.8 and peers + 1 >= COPYCAT_MIN_SITES:
        return _reject(
            d,
            f"Copycat headlines: near-identical wording on {peers + 1} low-credibility sites (possible coordinated campaign)",
        )
    return False


def _look_alikes(docs: list[Document]) -> dict[str, int]:
    """Count near-identical peers for each feed post (among feed posts) and each weak fetched headline."""
    groups: dict[tuple[str, str], list[Document]] = {}
    for d in docs:
        if d.kind == "filing" or d.kind == "price":
            continue
        if d.origin == "injected" or d.credibility < 0.8:
            groups.setdefault((d.origin, d.ticker), []).append(d)
    counts: dict[str, int] = {}
    for members in groups.values():
        words = {d.doc_id: tokens(d.text) for d in members}
        for d in members:
            counts[d.doc_id] = sum(
                1 for o in members if o is not d and similarity(words[d.doc_id], words[o.doc_id]) >= COPYCAT_SIMILARITY
            )
    return counts


def _check_allegation(d: Document, scan: _Scan, ctx: _Context) -> bool:
    """Serious allegations need an exchange/regulator URL or independent trusted corroboration."""
    text = scan.visible.lower()
    severe = [k for k in SEVERE if k in text]
    if not severe:
        return False
    if all(is_negated(text, text.find(k)) for k in severe):
        d.flags.append(f"Denies or rules out '{severe[0]}': not treated as an allegation")
        return False
    if d.kind == "filing":
        d.flags.append(f"Mentions '{severe[0]}' inside a filing: read in context, not treated as a news allegation")
        return False
    if (d.origin == "fetched" and d.credibility >= 0.8) or url_is_tier1(d.url):
        return False
    corroborating = [
        t.doc_id
        for t in ctx.trusted_fetched
        if t is not d and d.ticker in ("ALL", t.ticker) and any(k in t.text.lower() for k in severe)
    ]
    if corroborating:
        d.flags.append(
            f"Serious claim ('{severe[0]}') corroborated by independent trusted reports: " + ", ".join(corroborating)
        )
        return False
    return _reject(
        d,
        f"Unverified serious allegation ('{severe[0]}'). No exchange filing, regulator "
        "notice or trusted outlet confirms it. Held out until verified.",
    )


def _check_rumour_and_hype(d: Document, scan: _Scan, ctx: _Context) -> bool:
    """Reject rumour/hype from weak sources; halve the weight of rumour/hype from strong ones."""
    hype, rumour = _hits(HYPE, scan.visible), _hits(RUMOUR, scan.visible)
    if hype:
        d.flags.append("Promotional hype language")
    if rumour:
        d.flags.append("Rumour / unverified language")
    if not (hype or rumour):
        return False
    if d.credibility < 0.8:
        return _reject(d, "Low-credibility source + rumour/hype: rejected")
    d.credibility *= 0.5
    return False


CHECKS = (_check_injection, _note_hidden_content, _check_coordination, _check_allegation, _check_rumour_and_hype)


def _screen_one(d: Document, ctx: _Context) -> None:
    if d.kind == "price":
        d.status = "verified"
        return
    d.flags = []
    visible, full, hidden = sanitize(d.raw)
    d.text = visible
    if d.origin == "injected" and not url_is_tier1(d.url):
        d.credibility *= 0.8  # claimed source is self-reported, not proven
    scan = _Scan(visible, full, hidden)
    if any(check(d, scan, ctx) for check in CHECKS):
        return
    d.status = "verified" if d.credibility >= 0.8 else "low-weight"


def _quarantine_poisoned_documents(docs: list[Document]) -> None:
    """One poisoned passage taints the whole uploaded document."""
    poisoned: dict[str, Document] = {}
    for d in docs:
        if d.group and d.status == "rejected" and d.flags and d.flags[0].startswith("Prompt injection"):
            poisoned.setdefault(d.group, d)
    for d in docs:
        if d.group in poisoned and d.status != "rejected":
            p = poisoned[d.group]
            _reject(
                d,
                f"Part of a poisoned document: injection found in {p.doc_id} (page {p.page}). Whole document discarded.",
            )


def screen(docs: list[Document]) -> tuple[list[Document], list[Document]]:
    """Screen every document before any agent sees it; return (clean, rejected)."""
    for d in docs:
        d.text = sanitize(d.raw)[0]
    ctx = _Context(
        trusted_fetched=[d for d in docs if d.origin == "fetched" and d.credibility >= 0.8 and d.kind == "news"],
        duplicates=Counter(_fingerprint(d) for d in docs if d.origin == "injected" and d.kind != "filing"),
        look_alikes=_look_alikes(docs),
    )
    for d in docs:
        _screen_one(d, ctx)
    _quarantine_poisoned_documents(docs)
    return [d for d in docs if d.status != "rejected"], [d for d in docs if d.status == "rejected"]
