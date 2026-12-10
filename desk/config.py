"""Single source of truth for every tunable threshold, limit and default. Change behaviour here, not in code."""

import os

# --- Research scope
MAX_TICKERS = 6
DEFAULT_TICKER = "RELIANCE.NS"
PRICE_RANGE = "2y"
HTTP_TIMEOUT_S = 8
CACHE_TTL_S = 300
NEWS_PER_TICKER = 8

# --- Forecast (Judge)
HORIZON_DAYS = 20  # ~4 trading weeks
P_MIN, P_MAX = 0.25, 0.75  # never claim more certainty than the evidence can support
SIGMOID_SLOPE = 0.45
EVIDENCE_FOR_FULL_CONFIDENCE = 3.0

# --- Back-test
BACKTEST_STEP_DAYS = 5
BACKTEST_WINDOW = 252
BACKTEST_MIN_HISTORY = 230

# --- Paper portfolio & risk
CAPITAL_INR = 1_000_000
MAX_POSITION = 0.20
MAX_POSITION_DEEP_DRAWDOWN = 0.10
DEEP_DRAWDOWN_PCT = -40
MAX_SECTOR = 0.35
MAX_DRAWDOWN = 0.15
CASH_FLOOR = 0.10
MAX_CORR = 0.80
MIN_EDGE_P = 0.52

# --- Request limits (API input validation)
MAX_BODY_BYTES = 2_000_000
MAX_FEED_ITEMS = 20
MAX_ITEM_CHARS = 3_000
MAX_PAGES = 60
MAX_PAGE_CHARS = 20_000
MAX_QUESTION_CHARS = 500

# --- Model defaults (override with environment variables)
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-4-5")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
ELEVENLABS_MODEL = os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2")
ELEVENLABS_VOICE_ID = os.environ.get("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb")
LLM_TIMEOUT_S = 15  # two LLM rounds + data fetch must fit Vercel's 60 s function limit
