"""Index quotes via Yahoo Finance's public chart endpoint (no key needed).

Finnhub's free tier can't quote raw indices (^GSPC, ^VIX, ...), so the
Market Overview uses Yahoo for true index levels and falls back to the
Finnhub ETF proxy when Yahoo is unreachable.
"""

from __future__ import annotations

import requests
import streamlit as st

import finnhub_client as fh

# (display name, yahoo index symbol, finnhub ETF proxy)
INDICES = [
    ("S&P 500", "^GSPC", "SPY"),
    ("NASDAQ", "^IXIC", "QQQ"),
    ("DOW 30", "^DJI", "DIA"),
    ("Russell 2000", "^RUT", "IWM"),
    ("VIX", "^VIX", "VIXY"),
    ("10Y Yield", "^TNX", "IEF"),
]


@st.cache_data(ttl=60, show_spinner=False)
def yahoo_quote(symbol: str):
    try:
        resp = requests.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
            params={"range": "1d", "interval": "1d"},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=8,
        )
        meta = resp.json()["chart"]["result"][0]["meta"]
        price = meta["regularMarketPrice"]
        prev = meta.get("chartPreviousClose") or meta.get("previousClose")
        if price is None or not prev:
            return None
        return {"c": price, "d": price - prev, "dp": (price / prev - 1) * 100}
    except Exception:
        return None


def index_quote(yahoo_symbol: str, proxy_symbol: str):
    """Returns (quote_dict, symbol_shown) preferring the true index."""
    q = yahoo_quote(yahoo_symbol)
    if q:
        return q, yahoo_symbol
    q = fh.quote(proxy_symbol)
    if q:
        return q, proxy_symbol
    return None, yahoo_symbol
