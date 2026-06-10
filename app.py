"""Investing Terminal — Streamlit + Finnhub.

Run:  streamlit run app.py
Set FINNHUB_API_KEY as an env var or in .streamlit/secrets.toml.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd
import streamlit as st

import finnhub_client as fh
import storage

st.set_page_config(page_title="Investing Terminal", page_icon="📈",
                   layout="wide", initial_sidebar_state="expanded")

# ---------------------------------------------------------------- styling
st.markdown("""
<style>
.block-container { padding-top: 1.5rem; }
[data-testid="stMetricValue"] { font-size: 1.4rem; }
[data-testid="stMetricDelta"] { font-size: 0.9rem; }
div[data-testid="stMetric"] {
    background: #161b22; border: 1px solid #21262d;
    border-radius: 8px; padding: 10px 14px;
}
.news-item { border-left: 3px solid #00d09c; padding: 6px 12px;
             margin-bottom: 10px; background: #161b22; border-radius: 4px; }
.news-meta { color: #8b949e; font-size: 0.8rem; }
.kill-switch { color: #f85149; }
</style>
""", unsafe_allow_html=True)

# Free tier can't quote raw indices, so liquid ETF/proxy tickers stand in.
INDEX_PROXIES = [
    ("S&P 500", "SPY"),
    ("Nasdaq 100", "QQQ"),
    ("Russell 2000", "IWM"),
    ("VIX (proxy)", "VIXY"),
    ("10Y Yield (proxy)", "IEF"),
    ("Dollar Index (proxy)", "UUP"),
]

SECTOR_ETFS = {
    "Technology": "XLK", "Financials": "XLF", "Energy": "XLE",
    "Healthcare": "XLV", "Industrials": "XLI", "Cons. Disc.": "XLY",
    "Cons. Staples": "XLP", "Utilities": "XLU", "Materials": "XLB",
    "Real Estate": "XLRE", "Comm. Services": "XLC",
}

# ---------------------------------------------------------------- state
if "data" not in st.session_state:
    st.session_state.data = storage.load()
data = st.session_state.data


def pnl_color(val):
    if isinstance(val, (int, float)):
        return "color: #3fb950" if val > 0 else ("color: #f85149" if val < 0 else "")
    return ""


def fmt_ts(unix_ts):
    try:
        return dt.datetime.fromtimestamp(unix_ts).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, OSError):
        return "—"


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("📈 Terminal")

    if not fh.get_api_key():
        st.warning("No Finnhub API key found.")
        key_in = st.text_input("Finnhub API key", type="password",
                               help="Get a free key at finnhub.io")
        if key_in:
            st.session_state.finnhub_api_key = key_in
            st.rerun()
    else:
        st.caption("✅ Finnhub connected")

    st.divider()
    st.subheader("Add Position")
    existing_theses = sorted(data["theses"].keys())
    with st.form("add_position", clear_on_submit=True):
        f_symbol = st.text_input("Symbol", placeholder="NVDA")
        f_entry = st.number_input("Entry price", min_value=0.0, step=0.01,
                                  format="%.2f")
        f_shares = st.number_input("Shares (negative = short)", step=1.0,
                                   value=0.0, format="%.2f")
        f_thesis = st.selectbox("Thesis", ["(new thesis…)"] + existing_theses)
        f_new_thesis = st.text_input("New thesis name",
                                     placeholder="AI Power Infrastructure")
        f_status = st.selectbox("Status", storage.POSITION_STATUSES, index=1)
        f_notes = st.text_area("Notes", height=68)
        if st.form_submit_button("Add", use_container_width=True):
            thesis = f_new_thesis if f_thesis == "(new thesis…)" else f_thesis
            if not f_symbol.strip():
                st.error("Symbol is required.")
            else:
                storage.add_position(data, f_symbol, f_entry, f_shares,
                                     thesis, f_status, f_notes)
                st.success(f"Added {f_symbol.upper().strip()}")
                st.rerun()

    if st.button("🔄 Refresh data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

watch_symbols = sorted({p["symbol"] for p in data["positions"]})
has_key = bool(fh.get_api_key())

if not has_key:
    st.info("👈 Enter your free Finnhub API key in the sidebar (or set the "
            "`FINNHUB_API_KEY` environment variable) to load live data.")

# ---------------------------------------------------------------- tabs
tab_mkt, tab_watch, tab_earn, tab_news, tab_thesis, tab_port = st.tabs([
    "🌍 Market Overview", "👁 Watchlist", "📅 Earnings",
    "📰 News Feed", "🧠 Thesis Dashboard", "💼 Portfolio",
])

# ================================================================ MARKET
with tab_mkt:
    st.subheader("Key Indices")
    st.caption("Free-tier Finnhub can't quote raw indices, so liquid ETF "
               "proxies are shown (SPY, QQQ, IWM, VIXY, IEF, UUP).")
    cols = st.columns(len(INDEX_PROXIES))
    for col, (label, sym) in zip(cols, INDEX_PROXIES):
        q = fh.quote(sym) if has_key else None
        with col:
            if q:
                st.metric(f"{label} ({sym})", f"{q['c']:,.2f}",
                          f"{q['d']:+,.2f} ({q['dp']:+.2f}%)")
            else:
                st.metric(f"{label} ({sym})", "—")

    st.subheader("Sector Performance")
    sector_rows = []
    for name, sym in SECTOR_ETFS.items():
        q = fh.quote(sym) if has_key else None
        sector_rows.append({
            "Sector": name, "ETF": sym,
            "Price": q["c"] if q else None,
            "Change %": q["dp"] if q else None,
        })
    sector_df = pd.DataFrame(sector_rows)
    if sector_df["Change %"].notna().any():
        sector_df = sector_df.sort_values("Change %", ascending=False)
    st.dataframe(
        sector_df.style.map(pnl_color, subset=["Change %"])
                 .format({"Price": "${:,.2f}", "Change %": "{:+.2f}%"},
                         na_rep="—"),
        use_container_width=True, hide_index=True,
    )

    st.subheader("Market Headlines")
    headlines = fh.general_news("general", limit=15) if has_key else []
    if not headlines:
        st.caption("No headlines available.")
    for item in headlines:
        st.markdown(
            f"<div class='news-item'>"
            f"<a href='{item.get('url', '#')}' target='_blank'>"
            f"<b>{item.get('headline', '')}</b></a><br>"
            f"<span class='news-meta'>{item.get('source', '')} · "
            f"{fmt_ts(item.get('datetime'))}</span></div>",
            unsafe_allow_html=True,
        )

# ================================================================ WATCHLIST
with tab_watch:
    st.subheader("Watchlist")
    if not data["positions"]:
        st.info("No positions yet — add one from the sidebar form.")
    else:
        rows = []
        for p in data["positions"]:
            q = fh.quote(p["symbol"]) if has_key else None
            current = q["c"] if q else None
            pnl = pnl_pct = None
            if current is not None and p["entry_price"]:
                pnl = (current - p["entry_price"]) * p["shares"]
                direction = 1 if p["shares"] >= 0 else -1
                pnl_pct = direction * (current / p["entry_price"] - 1) * 100
            rows.append({
                "id": p["id"], "Symbol": p["symbol"],
                "Entry Price": p["entry_price"], "Current Price": current,
                "Shares": p["shares"], "P&L": pnl, "P&L %": pnl_pct,
                "Thesis": p["thesis"], "Status": p["status"],
                "Notes": p["notes"],
            })
        df = pd.DataFrame(rows)
        st.dataframe(
            df.drop(columns=["id"])
              .style.map(pnl_color, subset=["P&L", "P&L %"])
              .format({"Entry Price": "${:,.2f}", "Current Price": "${:,.2f}",
                       "Shares": "{:,.2f}", "P&L": "${:+,.2f}",
                       "P&L %": "{:+.2f}%"}, na_rep="—"),
            use_container_width=True, hide_index=True,
        )

        st.markdown("**Quick delete**")
        del_cols = st.columns(min(6, len(rows)))
        for i, row in enumerate(rows):
            with del_cols[i % len(del_cols)]:
                if st.button(f"🗑 {row['Symbol']}", key=f"del_{row['id']}",
                             use_container_width=True):
                    storage.remove_position(data, row["id"])
                    st.rerun()

# ================================================================ EARNINGS
with tab_earn:
    st.subheader("Earnings Calendar")
    c1, c2, c3 = st.columns([1, 1, 1])
    d_from = c1.date_input("From", dt.date.today())
    d_to = c2.date_input("To", dt.date.today() + dt.timedelta(days=30))
    only_watch = c3.toggle("Watchlist symbols only", value=bool(watch_symbols))

    cal = (fh.earnings_calendar(d_from.isoformat(), d_to.isoformat())
           if has_key else [])
    if only_watch:
        cal = [e for e in cal if e.get("symbol") in watch_symbols]

    if not cal:
        st.caption("No earnings found for this range"
                   + (" / watchlist." if only_watch else "."))
    else:
        edf = pd.DataFrame([{
            "Date": e.get("date"), "Symbol": e.get("symbol"),
            "Hour": {"bmo": "Before Open", "amc": "After Close",
                     "dmh": "During Hours"}.get(e.get("hour"), e.get("hour") or "—"),
            "EPS Estimate": e.get("epsEstimate"),
            "EPS Actual": e.get("epsActual"),
            "Revenue Est ($M)": (e.get("revenueEstimate") or 0) / 1e6 or None,
            "Revenue Act ($M)": (e.get("revenueActual") or 0) / 1e6 or None,
            "Quarter": f"Q{e.get('quarter')} {e.get('year')}",
        } for e in cal]).sort_values("Date")

        def eps_surprise(row):
            est, act = row["EPS Estimate"], row["EPS Actual"]
            if est is None or act is None:
                return None
            return act - est
        edf["Surprise"] = edf.apply(eps_surprise, axis=1)
        st.dataframe(
            edf.style.map(pnl_color, subset=["Surprise"])
               .format({"EPS Estimate": "{:.2f}", "EPS Actual": "{:.2f}",
                        "Revenue Est ($M)": "{:,.0f}",
                        "Revenue Act ($M)": "{:,.0f}",
                        "Surprise": "{:+.2f}"}, na_rep="—"),
            use_container_width=True, hide_index=True,
        )

# ================================================================ NEWS
with tab_news:
    st.subheader("News Feed")
    if not watch_symbols:
        st.info("Add watchlist positions to see symbol-specific news.")
    else:
        c1, c2, c3 = st.columns([1, 1, 2])
        sel = c1.multiselect("Symbols", watch_symbols, default=watch_symbols)
        days = c2.slider("Days back", 1, 30, 7)
        kw = c3.text_input("Filter by keyword", placeholder="e.g. datacenter")

        articles = []
        for sym in sel:
            for a in (fh.company_news(sym, days_back=days) if has_key else []):
                a["_symbol"] = sym
                articles.append(a)
        if kw:
            kw_l = kw.lower()
            articles = [a for a in articles
                        if kw_l in (a.get("headline", "") + " "
                                    + a.get("summary", "")).lower()]
        articles.sort(key=lambda a: a.get("datetime", 0), reverse=True)

        st.caption(f"{len(articles)} articles")
        for a in articles[:80]:
            st.markdown(
                f"<div class='news-item'>"
                f"<b>[{a['_symbol']}]</b> "
                f"<a href='{a.get('url', '#')}' target='_blank'>"
                f"<b>{a.get('headline', '')}</b></a><br>"
                f"<span class='news-meta'>{a.get('source', '')} · "
                f"{fmt_ts(a.get('datetime'))}</span></div>",
                unsafe_allow_html=True,
            )

# ================================================================ THESIS
with tab_thesis:
    st.subheader("Thesis Dashboard")
    if not data["theses"]:
        st.info("Theses are created automatically when you add a position "
                "with a thesis name.")
    for name in sorted(data["theses"]):
        t = data["theses"][name]
        positions = [p for p in data["positions"] if p["thesis"] == name]
        badge = {"Forming": "🟡", "Active": "🟢",
                 "Validating": "🔵", "Invalidated": "🔴"}.get(t["status"], "⚪")
        with st.expander(f"{badge} {name} — {t['status']} "
                         f"({len(positions)} position(s))",
                         expanded=t["status"] == "Active"):
            if positions:
                st.markdown("**Positions:** " + ", ".join(
                    f"`{p['symbol']}` ({p['status']})" for p in positions))
            with st.form(f"thesis_{name}"):
                t_status = st.selectbox("Status", storage.THESIS_STATUSES,
                                        index=storage.THESIS_STATUSES.index(
                                            t["status"]))
                t_kills = st.text_area(
                    "Kill switches (one per line)",
                    value="\n".join(t["kill_switches"]), height=90,
                    placeholder="HBM pricing rolls over\nCapex guidance cut")
                t_notes = st.text_area("Thesis notes", value=t["notes"],
                                       height=90)
                if st.form_submit_button("Save thesis"):
                    storage.update_thesis(
                        data, name, t_status,
                        [k.strip() for k in t_kills.splitlines() if k.strip()],
                        t_notes)
                    st.rerun()
            if t["kill_switches"]:
                st.markdown("**Kill switches:**")
                for k in t["kill_switches"]:
                    st.markdown(f"- <span class='kill-switch'>⚠️ {k}</span>",
                                unsafe_allow_html=True)

# ================================================================ PORTFOLIO
with tab_port:
    st.subheader("Portfolio Summary")
    open_pos = [p for p in data["positions"]
                if p["status"] in ("Long", "Short") and p["shares"]]
    if not open_pos:
        st.info("No open positions (status Long/Short with shares ≠ 0).")
    elif not has_key:
        st.caption("Live prices required — enter an API key.")
    else:
        total_value = total_cost = total_pnl = day_pnl = 0.0
        long_exp = short_exp = 0.0
        beta_weighted = beta_value = 0.0
        for p in open_pos:
            q = fh.quote(p["symbol"])
            if not q:
                continue
            mv = q["c"] * p["shares"]
            total_value += mv
            total_cost += p["entry_price"] * p["shares"]
            total_pnl += (q["c"] - p["entry_price"]) * p["shares"]
            day_pnl += q["d"] * p["shares"]
            if p["shares"] > 0:
                long_exp += mv
            else:
                short_exp += mv
            beta = fh.stock_beta(p["symbol"])
            if beta is not None:
                beta_weighted += beta * abs(mv)
                beta_value += abs(mv)

        gross = long_exp + abs(short_exp)
        ret_pct = (total_pnl / abs(total_cost) * 100) if total_cost else 0
        day_pct = (day_pnl / (abs(total_value - day_pnl)) * 100) \
            if total_value != day_pnl else 0
        port_beta = beta_weighted / beta_value if beta_value else None

        r1 = st.columns(4)
        r1[0].metric("Portfolio Value", f"${total_value:,.2f}")
        r1[1].metric("Total P&L", f"${total_pnl:+,.2f}", f"{ret_pct:+.2f}%")
        r1[2].metric("1D Return", f"${day_pnl:+,.2f}", f"{day_pct:+.2f}%")
        r1[3].metric("Portfolio Beta",
                     f"{port_beta:.2f}" if port_beta is not None else "—")

        r2 = st.columns(4)
        r2[0].metric("Long Exposure", f"${long_exp:,.2f}")
        r2[1].metric("Short Exposure", f"${short_exp:,.2f}")
        r2[2].metric("Net Exposure", f"${long_exp + short_exp:,.2f}")
        r2[3].metric("Gross Exposure", f"${gross:,.2f}")

        st.divider()
        st.markdown("**Exposure by thesis**")
        by_thesis = {}
        for p in open_pos:
            q = fh.quote(p["symbol"])
            if q:
                by_thesis[p["thesis"] or "(none)"] = \
                    by_thesis.get(p["thesis"] or "(none)", 0) + q["c"] * p["shares"]
        if by_thesis:
            tdf = pd.DataFrame(
                [{"Thesis": k, "Net Exposure": v} for k, v in by_thesis.items()]
            ).sort_values("Net Exposure", ascending=False)
            st.dataframe(
                tdf.style.map(pnl_color, subset=["Net Exposure"])
                   .format({"Net Exposure": "${:+,.2f}"}),
                use_container_width=True, hide_index=True,
            )
