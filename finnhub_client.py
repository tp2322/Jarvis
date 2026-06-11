"""Thin Finnhub REST client with Streamlit caching.

All functions return plain dicts/lists and never raise on HTTP errors —
they return None / [] so the UI can degrade gracefully (free-tier rate
limit is 60 calls/min).
"""

from __future__ import annotations

import datetime as dt
import os

import requests
import streamlit as st

BASE_URL = "https://finnhub.io/api/v1"


def get_api_key() -> str:
    """Resolve the API key: env var, then Streamlit secrets, then session."""
    key = os.environ.get("FINNHUB_API_KEY", "")
    if not key:
        try:
            key = st.secrets.get("FINNHUB_API_KEY", "")
        except Exception:
            key = ""
    if not key:
        key = st.session_state.get("finnhub_api_key", "")
    return key


def _get(path: str, params: dict | None = None):
    key = get_api_key()
    if not key:
        return None
    params = dict(params or {})
    params["token"] = key
    try:
        resp = requests.get(f"{BASE_URL}/{path}", params=params, timeout=10)
        if resp.status_code != 200:
            return None
        return resp.json()
    except requests.RequestException:
        return None


@st.cache_data(ttl=60, show_spinner=False)
def quote(symbol: str):
    """Real-time quote: c=current, d=change, dp=%change, h, l, o, pc=prev close."""
    data = _get("quote", {"symbol": symbol})
    if not data or data.get("c") in (0, None):
        return None
    return data


@st.cache_data(ttl=3600, show_spinner=False)
def company_profile(symbol: str):
    return _get("stock/profile2", {"symbol": symbol}) or {}


@st.cache_data(ttl=3600, show_spinner=False)
def stock_beta(symbol: str):
    """Beta from the basic-financials endpoint (free tier)."""
    data = _get("stock/metric", {"symbol": symbol, "metric": "all"})
    if not data:
        return None
    return (data.get("metric") or {}).get("beta")


@st.cache_data(ttl=300, show_spinner=False)
def general_news(category: str = "general", limit: int = 30):
    data = _get("news", {"category": category})
    return (data or [])[:limit]


@st.cache_data(ttl=300, show_spinner=False)
def company_news(symbol: str, days_back: int = 7, limit: int = 25):
    today = dt.date.today()
    data = _get(
        "company-news",
        {
            "symbol": symbol,
            "from": (today - dt.timedelta(days=days_back)).isoformat(),
            "to": today.isoformat(),
        },
    )
    return (data or [])[:limit]


@st.cache_data(ttl=1800, show_spinner=False)
def earnings_calendar(date_from: str, date_to: str):
    data = _get("calendar/earnings", {"from": date_from, "to": date_to})
    return (data or {}).get("earningsCalendar", [])


@st.cache_data(ttl=3600, show_spinner=False)
def earnings_surprises(symbol: str):
    """Last quarterly EPS estimate-vs-actual datapoints."""
    return _get("stock/earnings", {"symbol": symbol}) or []


@st.cache_data(ttl=3600, show_spinner=False)
def recommendation_trends(symbol: str):
    """Monthly analyst buy/hold/sell counts."""
    return _get("stock/recommendation", {"symbol": symbol}) or []


@st.cache_data(ttl=3600, show_spinner=False)
def insider_transactions(symbol: str, limit: int = 25):
    data = _get("stock/insider-transactions", {"symbol": symbol})
    return ((data or {}).get("data") or [])[:limit]
