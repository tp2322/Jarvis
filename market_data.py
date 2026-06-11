"""Index quotes via Yahoo Finance's public chart endpoint (no key needed).

Finnhub's free tier can't quote raw indices, so the Market Overview uses
Yahoo for true index levels and falls back to a Finnhub ETF proxy when
Yahoo is unreachable.
"""

from __future__ import annotations

import csv
import io

import requests
import streamlit as st

import finnhub_client as fh

# (display name, yahoo symbol, finnhub ETF proxy)
INDICES = [
    ("S&P 500",      "^GSPC",      "SPY"),
    ("NASDAQ",       "^IXIC",      "QQQ"),
    ("Dow 30",       "^DJI",       "DIA"),
    ("Russell 2000", "^RUT",       "IWM"),
    ("Nikkei 225",   "^N225",      "EWJ"),
    ("Nifty 50",     "^NSEI",      "INDA"),
    ("CSI 300",      "000300.SS",  "MCHI"),
    ("WTI Crude",    "CL=F",       "USO"),
    ("10Y Yield",    "^TNX",       "IEF"),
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


# ------------------------------------------------------------- OHLCV charts

CHART_RANGES = {
    "1D": ("1d", "5m"), "1W": ("5d", "15m"), "1M": ("1mo", "1d"),
    "3M": ("3mo", "1d"), "6M": ("6mo", "1d"), "1Y": ("1y", "1d"),
}


@st.cache_data(ttl=120, show_spinner=False)
def yahoo_chart(symbol: str, range_: str = "1mo", interval: str = "1d"):
    """OHLCV candles + quote meta from Yahoo's public chart endpoint."""
    try:
        resp = requests.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
            params={"range": range_, "interval": interval,
                    "includePrePost": "false"},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        )
        res = resp.json()["chart"]["result"][0]
        q = res["indicators"]["quote"][0]
        rows = [
            (t, o, h, l, c, v)
            for t, o, h, l, c, v in zip(res.get("timestamp", []), q["open"],
                                        q["high"], q["low"], q["close"],
                                        q["volume"])
            if c is not None and o is not None
        ]
        if not rows:
            return None
        return {"meta": res["meta"], "rows": rows}
    except Exception:
        return None


# ------------------------------------------------------------- Russell 1000

@st.cache_data(ttl=86400, show_spinner=False)
def russell_1000_tickers() -> set:
    """Russell 1000 constituents from iShares IWB holdings CSV (cached 24h)."""
    try:
        resp = requests.get(
            "https://www.ishares.com/us/products/239707/ISHARES-RUSSELL-1000-ETF/"
            "1467271812596.ajax",
            params={"fileType": "csv", "fileName": "IWB_holdings", "dataType": "fund"},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        lines = resp.text.splitlines()
        # iShares CSV has preamble rows — find the row that starts the data header
        header_idx = next(
            (i for i, ln in enumerate(lines) if ln.startswith("Ticker,")), None
        )
        if header_idx is None:
            return set()
        reader = csv.DictReader(io.StringIO("\n".join(lines[header_idx:])))
        return {row["Ticker"].strip().upper()
                for row in reader if row.get("Ticker", "").strip()}
    except Exception:
        return set()


# ------------------------------------------------------------- SEC EDGAR

SEC_HEADERS = {"User-Agent": "InvestingTerminal personal-use tp2322@stern.nyu.edu"}


@st.cache_data(ttl=86400, show_spinner=False)
def _sec_cik_map() -> dict:
    try:
        resp = requests.get("https://www.sec.gov/files/company_tickers.json",
                            headers=SEC_HEADERS, timeout=10)
        return {v["ticker"].upper(): int(v["cik_str"])
                for v in resp.json().values()}
    except Exception:
        return {}


@st.cache_data(ttl=21600, show_spinner=False)
def sec_filings(symbol: str):
    """Recent SEC filings for a ticker, newest first, with EDGAR links."""
    cik = _sec_cik_map().get(symbol.upper())
    if not cik:
        return []
    try:
        resp = requests.get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json",
                            headers=SEC_HEADERS, timeout=10)
        rec = resp.json()["filings"]["recent"]
        out = []
        for form, filed, acc, doc, period in zip(
                rec["form"], rec["filingDate"], rec["accessionNumber"],
                rec["primaryDocument"], rec["reportDate"]):
            out.append({
                "form": form, "filed": filed, "period": period or "—",
                "url": (f"https://www.sec.gov/Archives/edgar/data/{cik}/"
                        f"{acc.replace('-', '')}/{doc}"),
            })
        return out
    except Exception:
        return []
