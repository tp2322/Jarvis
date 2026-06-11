"""Investing Terminal — Streamlit + Finnhub.

Run:  streamlit run app.py
Set FINNHUB_API_KEY as an env var or in .streamlit/secrets.toml.
"""

from __future__ import annotations

import datetime as dt
import html as _html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from plotly.subplots import make_subplots

import finnhub_client as fh
import market_data as md
import storage

st.set_page_config(page_title="Terminal", page_icon="📈",
                   layout="wide", initial_sidebar_state="expanded")

ORANGE = "#f0883e"
GREEN = "#3fb950"
RED = "#f85149"
GRAY = "#8b949e"

# ---------------------------------------------------------------- styling
st.markdown(f"""
<style>
html, body, [data-testid="stAppViewContainer"] {{
    background: #0a0c10; font-family: "SF Mono", ui-monospace, Menlo, monospace;
}}
/* keep the header (it holds the sidebar toggle) but make it invisible */
[data-testid="stHeader"] {{ background: transparent; height: 2rem; }}
[data-testid="stToolbar"], [data-testid="stDecoration"] {{ display: none; }}
.block-container {{ padding-top: 0.8rem; padding-bottom: 3rem; max-width: 1400px; }}

/* top bar */
.topbar {{
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid #1e242c; padding: 6px 2px 12px 2px; margin-bottom: 4px;
}}
.brand {{ color: {ORANGE}; font-weight: 700; letter-spacing: 3px; font-size: 0.95rem; }}

/* section headers */
.sec {{
    display: flex; justify-content: space-between; align-items: baseline;
    margin: 22px 0 10px 0;
}}
.sec span.t {{ color: {GRAY}; font-size: 0.75rem; letter-spacing: 2px; font-weight: 600; }}
.sec span.r {{ color: {GRAY}; font-size: 0.75rem; }}
.page-title {{ color: #e6edf3; font-size: 1.05rem; font-weight: 700; letter-spacing: 1.5px; }}

/* index cards */
.cards {{ display: flex; gap: 10px; flex-wrap: wrap; }}
.card {{
    flex: 1 1 160px; background: #0f1319; border: 1px solid #1e242c;
    border-radius: 6px; padding: 12px 14px; min-width: 155px;
}}
.card .top {{ display: flex; justify-content: space-between; color: {GRAY};
              font-size: 0.72rem; margin-bottom: 6px; letter-spacing: 0.5px; }}
.card .px {{ color: #e6edf3; font-size: 1.35rem; font-weight: 700; }}
.card .chg {{ font-size: 0.78rem; margin-top: 4px; }}

/* sector tiles */
.tiles {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
          gap: 8px; }}
.tile {{ border: 1px solid #1e242c; border-left-width: 3px; border-radius: 3px;
         padding: 9px 12px; background: #0f1319; }}
.tile .n {{ font-size: 0.76rem; color: #c9d1d9; letter-spacing: 0.3px; }}
.tile .v {{ font-size: 0.84rem; font-weight: 700; margin-top: 2px;
            font-variant-numeric: tabular-nums; }}

/* news rows */
.panel {{ background: #0f1319; border: 1px solid #1e242c; border-radius: 6px;
          padding: 4px 16px; }}
.nrow {{ border-bottom: 1px solid #1a2029; padding: 11px 2px; }}
.nrow:last-child {{ border-bottom: none; }}
.nrow a {{ color: #e6edf3 !important; text-decoration: none; font-size: 0.88rem; }}
.nrow a:hover {{ color: {ORANGE} !important; }}
.nmeta {{ color: {GRAY}; font-size: 0.74rem; margin-top: 3px; }}
.ntag {{ color: {ORANGE}; font-weight: 700; margin-right: 6px; }}

/* tabs as terminal nav */
.stTabs [data-baseweb="tab-list"] {{
    gap: 4px; border-bottom: 1px solid #1e242c; background: transparent;
}}
.stTabs [data-baseweb="tab"] {{
    color: {GRAY}; font-size: 0.78rem; letter-spacing: 1.5px;
    text-transform: uppercase; padding: 8px 14px;
}}
.stTabs [aria-selected="true"] {{ color: {ORANGE} !important; }}
.stTabs [data-baseweb="tab-highlight"] {{ background-color: {ORANGE}; }}

div[data-testid="stMetric"] {{
    background: #0f1319; border: 1px solid #1e242c;
    border-radius: 4px; padding: 12px 16px;
}}
[data-testid="stMetricValue"] {{ font-size: 1.25rem; font-variant-numeric: tabular-nums; }}
[data-testid="stMetricLabel"] p {{
    font-size: 0.7rem !important; color: {GRAY} !important;
    text-transform: uppercase; letter-spacing: 1.5px;
}}
.kill-switch {{ color: {RED}; }}
[data-testid="stSidebar"] {{ background: #0d1117; border-right: 1px solid #1e242c; }}

/* numbers everywhere align */
.card .px, .nmeta, [data-testid="stDataFrame"] {{ font-variant-numeric: tabular-nums; }}

/* flat professional buttons */
.stButton button, .stFormSubmitButton button {{
    background: #161b22; border: 1px solid #2a313c; border-radius: 3px;
    color: #c9d1d9; font-size: 0.78rem; letter-spacing: 0.5px;
}}
.stButton button:hover, .stFormSubmitButton button:hover {{
    border-color: {ORANGE}; color: {ORANGE};
}}

/* status pill */
.pill {{ display: inline-block; padding: 1px 9px; border-radius: 2px;
         font-size: 0.7rem; letter-spacing: 1px; text-transform: uppercase;
         border: 1px solid; }}
</style>
""", unsafe_allow_html=True)

SECTOR_ETFS = {
    "Technology": "XLK", "Healthcare": "XLV", "Financials": "XLF",
    "Energy": "XLE", "Consumer Disc.": "XLY", "Industrials": "XLI",
    "Consumer Stap.": "XLP", "Utilities": "XLU", "Real Estate": "XLRE",
    "Materials": "XLB", "Comm. Services": "XLC",
}

# ---------------------------------------------------------------- state
if "data" not in st.session_state:
    st.session_state.data = storage.load()
data = st.session_state.data


def pnl_color(val):
    if isinstance(val, (int, float)):
        return f"color: {GREEN}" if val > 0 else (f"color: {RED}" if val < 0 else "")
    return ""


def rel_time(unix_ts) -> str:
    try:
        delta = dt.datetime.now() - dt.datetime.fromtimestamp(unix_ts)
    except (TypeError, ValueError, OSError):
        return "—"
    s = int(delta.total_seconds())
    if s < 60:
        return "just now"
    if s < 3600:
        return f"{s // 60} minutes ago"
    if s < 86400:
        h = s // 3600
        return f"about {h} hour{'s' if h > 1 else ''} ago"
    d = s // 86400
    return f"{d} day{'s' if d > 1 else ''} ago"


def h(text) -> str:
    """HTML-escape a value before interpolating into markup."""
    return _html.escape(str(text) if text is not None else "")


def safe_url(url: str, fallback: str = "#") -> str:
    """Return url only if it uses a safe scheme; otherwise fallback."""
    s = (url or "").strip().lower()
    return url if s.startswith(("https://", "http://")) else fallback


def section(title: str, right: str = ""):
    st.markdown(f"<div class='sec'><span class='t'>{title}</span>"
                f"<span class='r'>{right}</span></div>", unsafe_allow_html=True)


def chg_html(d: float, dp: float, decimals: int = 2) -> str:
    color, arrow = (GREEN, "↗") if d >= 0 else (RED, "↘")
    return (f"<span style='color:{color}'>{arrow} {d:+,.{decimals}f} "
            f"({dp:+.2f}%)</span>")


def news_row(item, tag: str = "") -> str:
    tag_html = f"<span class='ntag'>{h(tag)}</span>" if tag else ""
    return (f"<div class='nrow'>{tag_html}"
            f"<a href='{safe_url(item.get('url', ''))}' target='_blank' rel='noopener'>"
            f"{h(item.get('headline', ''))}</a>"
            f"<div class='nmeta'>{h(item.get('source', ''))} · "
            f"{rel_time(item.get('datetime'))}</div></div>")


def kv_rows(pairs) -> str:
    """Right-aligned key/value rows like a terminal quote panel."""
    rows = ""
    for k, v in pairs:
        rows += (f"<div style='display:flex; justify-content:space-between; "
                 f"border-bottom:1px solid #1a2029; padding:6px 2px; "
                 f"font-size:0.82rem'><span style='color:{GRAY}'>{k}</span>"
                 f"<span style='color:#e6edf3; font-variant-numeric:tabular-nums'>"
                 f"{v}</span></div>")
    return rows


def fmt_num(v, fmt="{:,.2f}", dash="–"):
    return fmt.format(v) if isinstance(v, (int, float)) else dash


def candle_chart(rows, intraday: bool):
    dates = [dt.datetime.fromtimestamp(r[0]) for r in rows]
    o = [r[1] for r in rows]; h = [r[2] for r in rows]
    l = [r[3] for r in rows]; c = [r[4] for r in rows]
    v = [r[5] or 0 for r in rows]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        row_heights=[0.78, 0.22], vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(
        x=dates, open=o, high=h, low=l, close=c, showlegend=False,
        increasing_line_color=GREEN, increasing_fillcolor=GREEN,
        decreasing_line_color=RED, decreasing_fillcolor=RED,
        line=dict(width=1)), row=1, col=1)
    fig.add_trace(go.Bar(
        x=dates, y=v, showlegend=False,
        marker_color=[GREEN if cc >= oo else RED for oo, cc in zip(o, c)],
        marker_line_width=0), row=2, col=1)
    fig.update_layout(
        paper_bgcolor="#0f1319", plot_bgcolor="#0f1319", height=430,
        margin=dict(l=0, r=0, t=8, b=0),
        font=dict(family="ui-monospace, Menlo, monospace", size=11,
                  color=GRAY),
        xaxis_rangeslider_visible=False, bargap=0.25,
    )
    breaks = [dict(bounds=["sat", "mon"])]
    if intraday:
        breaks.append(dict(bounds=[16, 9.5], pattern="hour"))
    fig.update_xaxes(gridcolor="#1a2029", rangebreaks=breaks)
    fig.update_yaxes(gridcolor="#1a2029", side="right",
                     tickformat=",.2f", row=1, col=1)
    fig.update_yaxes(gridcolor="#1a2029", side="right", row=2, col=1)
    return fig


def render_research(sym: str):
    """Full single-name view: header stats, candles, sub-tabs incl. filings."""
    year = md.yahoo_chart(sym, "1y", "1d")
    if not year:
        st.markdown(f”<div class='panel' style='padding:12px 16px; color:{GRAY}'>”
                    f”No data found for &#8220;{h(sym)}&#8221;.</div>”, unsafe_allow_html=True)
        return
    meta = year["meta"]
    closes = [r[4] for r in year["rows"]]
    vols = [r[5] or 0 for r in year["rows"]]
    price = meta.get("regularMarketPrice") or closes[-1]
    prev = closes[-2] if len(closes) > 1 else price
    chg, chg_pct = price - prev, (price / prev - 1) * 100 if prev else 0
    day_hi = meta.get("regularMarketDayHigh")
    day_lo = meta.get("regularMarketDayLow")
    wk52_hi = meta.get("fiftyTwoWeekHigh") or max(r[2] for r in year["rows"])
    wk52_lo = meta.get("fiftyTwoWeekLow") or min(r[3] for r in year["rows"])
    name = meta.get("longName") or meta.get("shortName") or ""
    exch = meta.get("fullExchangeName") or meta.get("exchangeName") or ""

    # quote header
    st.markdown(
        f"<div class='panel' style='padding:14px 18px; margin-bottom:8px'>"
        f"<div style='display:flex; justify-content:space-between; "
        f"align-items:center'>"
        f"<div><span class='ntag' style='font-size:1.05rem'>{h(sym)}</span>"
        f"<span style='color:#c9d1d9'>{h(name)}</span> "
        f"<span class='pill' style='color:{GRAY}; border-color:#2a313c; "
        f"margin-left:8px'>{h(exch)}</span></div>"
        f"<div style='text-align:right'>"
        f"<span style='color:#e6edf3; font-size:1.5rem; font-weight:700; "
        f"font-variant-numeric:tabular-nums'>{price:,.2f}</span> &nbsp;"
        f"{chg_html(chg, chg_pct)}</div></div>"
        f"<div style='display:flex; gap:28px; margin-top:10px; "
        f"font-size:0.78rem'>"
        + "".join(
            f"<div><div style='color:{GRAY}'>{k}</div>"
            f"<div style='color:#e6edf3'>{fmt_num(v)}</div></div>"
            for k, v in [("High", day_hi), ("Low", day_lo),
                         ("Prev Close", prev), ("52W High", wk52_hi),
                         ("52W Low", wk52_lo)])
        + "</div></div>", unsafe_allow_html=True)

    # chart
    rng = st.radio("Range", list(md.CHART_RANGES), index=2, horizontal=True,
                   label_visibility="collapsed", key="chart_range")
    r_, i_ = md.CHART_RANGES[rng]
    chart = year if (r_, i_) == ("1y", "1d") else md.yahoo_chart(sym, r_, i_)
    if chart:
        st.plotly_chart(candle_chart(chart["rows"], intraday=i_.endswith("m")),
                        use_container_width=True,
                        config={"displayModeBar": False})

    sub_ov, sub_earn, sub_an, sub_own, sub_news, sub_fil = st.tabs(
        ["Overview", "Earnings", "Analyst", "Ownership", "News", "Filings"])

    with sub_ov:
        returns = pd.Series(closes).pct_change().dropna()
        ann_vol = returns.std() * (252 ** 0.5) * 100 if len(returns) > 2 else None
        ytd_start = next((r[4] for r in year["rows"]
                          if dt.datetime.fromtimestamp(r[0]).year
                          == dt.date.today().year), None)
        ytd = (price / ytd_start - 1) * 100 if ytd_start else None
        profile = fh.company_profile(sym) if has_key else {}
        mcap = profile.get("marketCapitalization")
        c1, c2 = st.columns(2)
        with c1:
            section("PRICE DATA")
            st.markdown(kv_rows([
                ("Price", fmt_num(price)), ("Day High", fmt_num(day_hi)),
                ("Day Low", fmt_num(day_lo)), ("Prev Close", fmt_num(prev)),
                ("52W High", fmt_num(wk52_hi)), ("52W Low", fmt_num(wk52_lo)),
            ]), unsafe_allow_html=True)
            section("MARKET DATA")
            st.markdown(kv_rows([
                ("Market Cap", fmt_num(mcap * 1e6, "${:,.0f}") if mcap else "–"),
                ("Industry", profile.get("finnhubIndustry") or "–"),
                ("Data Points (1Y)", f"{len(closes):,}"),
            ]), unsafe_allow_html=True)
        with c2:
            section("VOLUME & VOLATILITY")
            st.markdown(kv_rows([
                ("Volume", fmt_num(meta.get("regularMarketVolume"), "{:,.0f}")),
                ("Avg Volume (1Y)",
                 fmt_num(sum(vols) / len(vols) if vols else None, "{:,.0f}")),
                ("Annualized Vol", fmt_num(ann_vol, "{:.1f}%")),
                ("YTD Return", fmt_num(ytd, "{:+.2f}%")),
                ("Currency", meta.get("currency") or "–"),
                ("Exchange", exch or "–"),
            ]), unsafe_allow_html=True)

    with sub_earn:
        if not has_key:
            st.caption("Finnhub API key required for earnings history.")
        else:
            surprises = fh.earnings_surprises(sym)
            if not surprises:
                st.caption("No earnings history available.")
            else:
                edf = pd.DataFrame([{
                    "Period": e.get("period"), "EPS Estimate": e.get("estimate"),
                    "EPS Actual": e.get("actual"),
                    "Surprise": e.get("surprise"),
                    "Surprise %": e.get("surprisePercent"),
                } for e in surprises])
                st.dataframe(
                    edf.style.map(pnl_color, subset=["Surprise", "Surprise %"])
                       .format({"EPS Estimate": "{:.2f}", "EPS Actual": "{:.2f}",
                                "Surprise": "{:+.2f}", "Surprise %": "{:+.2f}%"},
                               na_rep="—"),
                    use_container_width=True, hide_index=True)

    with sub_an:
        if not has_key:
            st.caption("Finnhub API key required for analyst data.")
        else:
            recs = fh.recommendation_trends(sym)
            if not recs:
                st.caption("No analyst recommendations available.")
            else:
                latest = recs[0]
                total = sum(latest.get(k, 0) for k in
                            ("strongBuy", "buy", "hold", "sell", "strongSell"))
                if total:
                    seg = [("Strong Buy", latest["strongBuy"], "#2ea043"),
                           ("Buy", latest["buy"], GREEN),
                           ("Hold", latest["hold"], ORANGE),
                           ("Sell", latest["sell"], RED),
                           ("Strong Sell", latest["strongSell"], "#da3633")]
                    bar = "".join(
                        f"<div style='background:{c}; width:{n / total * 100:.1f}%' "
                        f"title='{k}: {n}'></div>" for k, n, c in seg if n)
                    legend = " &nbsp; ".join(
                        f"<span style='color:{c}'>■</span> {k} {n}"
                        for k, n, c in seg)
                    st.markdown(
                        f"<div style='display:flex; height:14px; border-radius:3px; "
                        f"overflow:hidden; margin:6px 0'>{bar}</div>"
                        f"<div style='font-size:0.76rem; color:{GRAY}'>{legend} "
                        f"&nbsp;·&nbsp; {latest.get('period')}</div>",
                        unsafe_allow_html=True)
                rdf = pd.DataFrame([{
                    "Period": r.get("period"), "Strong Buy": r.get("strongBuy"),
                    "Buy": r.get("buy"), "Hold": r.get("hold"),
                    "Sell": r.get("sell"), "Strong Sell": r.get("strongSell"),
                } for r in recs[:6]])
                st.dataframe(rdf, use_container_width=True, hide_index=True)

    with sub_own:
        if not has_key:
            st.caption("Finnhub API key required for ownership data.")
        else:
            ins = fh.insider_transactions(sym)
            st.caption("Insider transactions (institutional 13F data is not "
                       "on Finnhub's free tier).")
            if not ins:
                st.caption("No insider transactions reported.")
            else:
                idf = pd.DataFrame([{
                    "Date": i.get("transactionDate"), "Insider": i.get("name"),
                    "Change": i.get("change"), "Shares Held": i.get("share"),
                    "Price": i.get("transactionPrice"),
                    "Code": i.get("transactionCode"),
                } for i in ins])
                st.dataframe(
                    idf.style.map(pnl_color, subset=["Change"])
                       .format({"Change": "{:+,.0f}", "Shares Held": "{:,.0f}",
                                "Price": "${:,.2f}"}, na_rep="—"),
                    use_container_width=True, hide_index=True)

    with sub_news:
        items = fh.company_news(sym, days_back=14) if has_key else []
        if not items:
            st.caption("No recent news" +
                       ("" if has_key else " — Finnhub API key required") + ".")
        else:
            st.markdown(f"<div class='panel'>"
                        + "".join(news_row(a) for a in items[:25])
                        + "</div>", unsafe_allow_html=True)

    with sub_fil:
        filings = md.sec_filings(sym)
        tenq = [f for f in filings if f["form"] == "10-Q"][:6]
        tenk = [f for f in filings if f["form"] == "10-K"][:2]
        picked = sorted(tenq + tenk, key=lambda f: f["filed"], reverse=True)
        if not picked:
            st.caption("No 10-Q/10-K filings found on SEC EDGAR for this ticker.")
        else:
            rows = ""
            for f in picked:
                color = ORANGE if f["form"] == "10-K" else "#58a6ff"
                rows += (f"<div class='nrow' style='display:flex; gap:16px; "
                         f"align-items:center'>"
                         f"<span class='pill' style='color:{color}; "
                         f"border-color:{color}; min-width:46px; "
                         f"text-align:center'>{h(f['form'])}</span>"
                         f"<a href='{safe_url(f['url'])}' target='_blank' "
                         f"rel='noopener' style='flex:1'>Period {h(f['period'])}</a>"
                         f"<span class='nmeta'>Filed {h(f['filed'])}</span></div>")
            st.markdown(f"<div class='panel'>{rows}</div>",
                        unsafe_allow_html=True)
            st.caption("Six most recent 10-Qs and two most recent 10-Ks · "
                       "Source: SEC EDGAR")


# ---------------------------------------------------------------- top bar
c_brand, c_search, c_clock = st.columns([2, 4, 3])
with c_brand:
    st.markdown("<div style='padding-top:14px'><span class='brand'>TERMINAL"
                "</span></div>", unsafe_allow_html=True)
with c_search:
    ticker_q = st.text_input("Search ticker", placeholder="🔍  Search ticker…",
                             label_visibility="collapsed").strip().upper()
with c_clock:
    components.html(f"""
    <div id="clk" style="font-family: ui-monospace, Menlo, monospace;
        font-size: 13px; color: #8b949e; text-align: right; padding-top: 12px;">
    </div>
    <script>
    function tick() {{
        const now = new Date();
        const ny = new Date(now.toLocaleString('en-US', {{timeZone: 'America/New_York'}}));
        const day = ny.getDay(), mins = ny.getHours() * 60 + ny.getMinutes();
        const open = day >= 1 && day <= 5 && mins >= 570 && mins < 960;
        const t = now.toTimeString().slice(0, 8);
        document.getElementById('clk').innerHTML =
            '<span style="color:' + (open ? '{GREEN}' : '{RED}') + '">●</span> ' +
            (open ? 'OPEN' : 'CLOSED') + ' &nbsp;<b style="color:#e6edf3">' + t + '</b>';
    }}
    tick(); setInterval(tick, 1000);
    </script>""", height=44)

st.markdown("<div style='border-bottom:1px solid #1e242c; "
            "margin:-10px 0 10px 0'></div>", unsafe_allow_html=True)

watch_symbols = sorted({p["symbol"] for p in data["positions"]})
has_key = bool(fh.get_api_key())

# ticker research view (chart, stats, filings, ...) replaces the page
if ticker_q:
    render_research(ticker_q)

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("<span class='brand'>TERMINAL</span>", unsafe_allow_html=True)

    if not fh.get_api_key():
        st.warning("No Finnhub API key found.")
        key_in = st.text_input("Finnhub API key", type="password",
                               help="Get a free key at finnhub.io")
        if key_in:
            st.session_state.finnhub_api_key = key_in
            st.rerun()
    else:
        st.markdown(f"<span style='color:{GREEN}; font-size:0.78rem'>● FINNHUB "
                    "CONNECTED</span>", unsafe_allow_html=True)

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

    if st.button("Refresh data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

if not has_key:
    with st.container(border=True):
        kc1, kc2 = st.columns([3, 1], vertical_alignment="bottom")
        key_main = kc1.text_input(
            "Finnhub API key — required for quotes, news and earnings "
            "(index levels load without it)",
            type="password", placeholder="Paste your free key from finnhub.io")
        if kc2.button("Connect", use_container_width=True) and key_main.strip():
            st.session_state.finnhub_api_key = key_main.strip()
            st.rerun()
        st.caption("Get a free key at [finnhub.io/register](https://finnhub.io/register) "
                   "— or set the `FINNHUB_API_KEY` environment variable before launch.")

# ---------------------------------------------------------------- tabs
tab_mkt, tab_watch, tab_earn, tab_news, tab_thesis, tab_port, tab_charts = st.tabs([
    "Market Overview", "Watchlist", "Earnings",
    "News Feed", "Thesis", "Portfolio", "Charts",
])

today_str = dt.date.today().strftime("%a, %b %d, %Y")

# ================================================================ MARKET
with tab_mkt:
    st.markdown(f"<div class='sec'><span class='page-title'>MARKET OVERVIEW"
                f"</span><span class='r'>{today_str}</span></div>",
                unsafe_allow_html=True)

    section("KEY INDICES")
    cards = ""
    for label, ysym, proxy in md.INDICES:
        q, shown = md.index_quote(ysym, proxy)
        if q:
            body = (f"<div class='px'>{q['c']:,.2f}</div>"
                    f"<div class='chg'>{chg_html(q['d'], q['dp'])}</div>")
        else:
            body = f"<div class='px' style='color:{GRAY}'>—</div><div class='chg'></div>"
        cards += (f"<div class='card'><div class='top'><span>{label}</span>"
                  f"<span>{shown}</span></div>{body}</div>")
    st.markdown(f"<div class='cards'>{cards}</div>", unsafe_allow_html=True)

    section("SECTOR PERFORMANCE")
    tiles = ""
    for name, sym in SECTOR_ETFS.items():
        q = fh.quote(sym) if has_key else None
        if q is None:
            q = md.yahoo_quote(sym)
        if q:
            dp = q["dp"]
            if dp > 0.1:
                fg, accent = GREEN, GREEN
                bg = f"rgba(46,160,67,{min(0.06 + abs(dp) * 0.06, 0.25):.2f})"
            elif dp < -0.1:
                fg, accent = RED, RED
                bg = f"rgba(248,81,73,{min(0.06 + abs(dp) * 0.06, 0.25):.2f})"
            else:
                fg, accent, bg = GRAY, "#2a313c", "#0f1319"
            tiles += (f"<div class='tile' style='background:{bg}; "
                      f"border-left-color:{accent}'>"
                      f"<div class='n'>{name}</div>"
                      f"<div class='v' style='color:{fg}'>{dp:+.2f}%</div></div>")
        else:
            tiles += (f"<div class='tile' style='border-left-color:#2a313c'>"
                      f"<div class='n'>{name}</div>"
                      f"<div class='v' style='color:{GRAY}'>—</div></div>")
    st.markdown(f"<div class='tiles'>{tiles}</div>", unsafe_allow_html=True)

    section("LATEST HEADLINES")
    headlines = fh.general_news("general", limit=30) if has_key else []
    if not headlines:
        st.markdown(f"<div class='panel' style='padding:14px 16px; color:{GRAY}'>"
                    "No headlines — an API key is required for news.</div>",
                    unsafe_allow_html=True)
    else:
        rows = "".join(news_row(h) for h in headlines[:6])
        st.markdown(f"<div class='panel'>{rows}</div>", unsafe_allow_html=True)
        if len(headlines) > 6:
            with st.expander("View all"):
                rows = "".join(news_row(h) for h in headlines[6:])
                st.markdown(f"<div class='panel'>{rows}</div>",
                            unsafe_allow_html=True)

# ================================================================ WATCHLIST
with tab_watch:
    st.markdown(f"<div class='sec'><span class='page-title'>WATCHLIST</span>"
                f"<span class='r'>{len(data['positions'])} position(s)</span></div>",
                unsafe_allow_html=True)
    if not data["positions"]:
        st.info("No positions yet — use the **Add Position** form in the sidebar "
                "(toggle with the arrow at the top-left).")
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

        section("REMOVE POSITION")
        del_cols = st.columns(min(6, len(rows)))
        for i, row in enumerate(rows):
            with del_cols[i % len(del_cols)]:
                if st.button(f"✕ {row['Symbol']}", key=f"del_{row['id']}",
                             use_container_width=True):
                    storage.remove_position(data, row["id"])
                    st.rerun()

# ================================================================ EARNINGS
with tab_earn:
    st.markdown("<div class='sec'><span class='page-title'>EARNINGS CALENDAR"
                "</span></div>", unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns([1, 1, 1, 1])
    d_from = c1.date_input("From", dt.date.today())
    d_to = c2.date_input("To", dt.date.today() + dt.timedelta(days=30))
    only_watch = c3.toggle("Watchlist only", value=False)
    only_r1k = c4.toggle("Russell 1000 only", value=True)

    cal = (fh.earnings_calendar(d_from.isoformat(), d_to.isoformat())
           if has_key else [])
    if only_watch and watch_symbols:
        cal = [e for e in cal if e.get("symbol") in watch_symbols]
    if only_r1k:
        r1k = md.russell_1000_tickers()
        if r1k:
            cal = [e for e in cal if e.get("symbol") in r1k]
        # if fetch failed, r1k is empty — don't filter (degrade gracefully)

    if not cal:
        st.caption("No earnings found for this range"
                   + (" / watchlist" if only_watch else "")
                   + (" / Russell 1000" if only_r1k else "")
                   + ("." if has_key else " — an API key is required."))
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
    st.markdown("<div class='sec'><span class='page-title'>NEWS FEED"
                "</span></div>", unsafe_allow_html=True)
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
        if articles:
            rows = "".join(news_row(a, tag=a["_symbol"]) for a in articles[:80])
            st.markdown(f"<div class='panel'>{rows}</div>",
                        unsafe_allow_html=True)

# ================================================================ THESIS
with tab_thesis:
    st.markdown("<div class='sec'><span class='page-title'>THESIS DASHBOARD"
                "</span></div>", unsafe_allow_html=True)
    if not data["theses"]:
        st.info("Theses are created automatically when you add a position "
                "with a thesis name (sidebar form).")
    for name in sorted(data["theses"]):
        t = data["theses"][name]
        positions = [p for p in data["positions"] if p["thesis"] == name]
        badge = {"Forming": ":orange[●]", "Active": ":green[●]",
                 "Validating": ":blue[●]", "Invalidated": ":red[●]"}.get(
                     t["status"], "○")
        with st.expander(f"{badge} **{name}** — {t['status'].upper()} · "
                         f"{len(positions)} position(s)",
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
                    st.markdown(f"<div class='kill-switch' style='font-size:0.85rem; "
                                f"padding:2px 0'>▪ {k}</div>",
                                unsafe_allow_html=True)

# ================================================================ PORTFOLIO
with tab_port:
    st.markdown("<div class='sec'><span class='page-title'>PORTFOLIO SUMMARY"
                "</span></div>", unsafe_allow_html=True)
    open_pos = [p for p in data["positions"]
                if p["status"] in ("Long", "Short") and p["shares"]]
    if not open_pos:
        st.info("No open positions (status Long/Short with shares ≠ 0).")
    elif not has_key:
        st.caption("Live prices required — enter an API key in the sidebar.")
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

        section("EXPOSURE BY THESIS")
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

# ================================================================ CHARTS
with tab_charts:
    st.markdown("<div class='sec'><span class='page-title'>MULTI-CHART VIEW"
                "</span></div>", unsafe_allow_html=True)

    # layout selector
    layout_opt = st.radio(
        "Layout", ["1 panel", "2 panels", "3 panels", "4 panels"],
        horizontal=True, label_visibility="collapsed",
        key="chart_layout",
    )
    n_panels = int(layout_opt[0])

    # initialise / resize session state ticker list
    if "chart_tickers" not in st.session_state:
        st.session_state.chart_tickers = ["SPY", "QQQ", "GLD", "CL=F"]
    while len(st.session_state.chart_tickers) < 4:
        st.session_state.chart_tickers.append("")

    RANGES = list(md.CHART_RANGES.keys())

    def _chart_panel(panel_idx: int, container):
        """Render one self-contained chart panel inside `container`."""
        with container:
            ticker_key = f"ct_{panel_idx}"
            range_key = f"cr_{panel_idx}"

            sym = st.text_input(
                f"Symbol {panel_idx + 1}",
                value=st.session_state.chart_tickers[panel_idx],
                key=ticker_key,
                label_visibility="collapsed",
                placeholder=f"Ticker {panel_idx + 1}…",
            ).strip().upper()
            st.session_state.chart_tickers[panel_idx] = sym

            rng = st.radio(
                "Range", RANGES, index=2, horizontal=True,
                label_visibility="collapsed", key=range_key,
            )

            if not sym:
                st.markdown(f"<div style='height:260px; display:flex; "
                            f"align-items:center; justify-content:center; "
                            f"color:{GRAY}; font-size:0.8rem; "
                            f"border:1px dashed #1e242c; border-radius:4px'>"
                            f"Enter a ticker above</div>",
                            unsafe_allow_html=True)
                return

            r_, i_ = md.CHART_RANGES[rng]
            chart = md.yahoo_chart(sym, r_, i_)
            if not chart:
                st.markdown(f"<div style='height:260px; display:flex; "
                            f"align-items:center; justify-content:center; "
                            f"color:{RED}; font-size:0.8rem; "
                            f"border:1px dashed #1e242c; border-radius:4px'>"
                            f"No data for {h(sym)}</div>",
                            unsafe_allow_html=True)
                return

            rows = chart["rows"]
            meta = chart["meta"]
            price = meta.get("regularMarketPrice") or rows[-1][4]
            prev_close = meta.get("chartPreviousClose") or (rows[-2][4] if len(rows) > 1 else price)
            chg = price - prev_close
            chg_pct = (price / prev_close - 1) * 100 if prev_close else 0
            name = meta.get("shortName") or meta.get("longName") or ""

            color = GREEN if chg >= 0 else RED
            st.markdown(
                f"<div style='display:flex; justify-content:space-between; "
                f"align-items:baseline; margin-bottom:2px'>"
                f"<span style='color:{ORANGE}; font-weight:700'>{h(sym)}</span>"
                f"<span style='color:#8b949e; font-size:0.72rem'>{h(name[:28])}</span>"
                f"</div>"
                f"<div style='display:flex; gap:10px; align-items:baseline; "
                f"margin-bottom:4px'>"
                f"<span style='color:#e6edf3; font-size:1.1rem; font-weight:700; "
                f"font-variant-numeric:tabular-nums'>{price:,.2f}</span>"
                f"<span style='color:{color}; font-size:0.8rem'>"
                f"{'↗' if chg >= 0 else '↘'} {chg:+,.2f} ({chg_pct:+.2f}%)</span>"
                f"</div>",
                unsafe_allow_html=True,
            )

            # compact candle+volume chart (shorter height for multi-panel)
            height = 320 if n_panels <= 2 else 240
            dates = [dt.datetime.fromtimestamp(r[0]) for r in rows]
            o = [r[1] for r in rows]; h = [r[2] for r in rows]
            l = [r[3] for r in rows]; c = [r[4] for r in rows]
            v = [r[5] or 0 for r in rows]
            intraday = i_.endswith("m")
            fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                                row_heights=[0.78, 0.22], vertical_spacing=0.02)
            fig.add_trace(go.Candlestick(
                x=dates, open=o, high=h, low=l, close=c, showlegend=False,
                increasing_line_color=GREEN, increasing_fillcolor=GREEN,
                decreasing_line_color=RED, decreasing_fillcolor=RED,
                line=dict(width=1)), row=1, col=1)
            fig.add_trace(go.Bar(
                x=dates, y=v, showlegend=False,
                marker_color=[GREEN if cc >= oo else RED for oo, cc in zip(o, c)],
                marker_line_width=0), row=2, col=1)
            breaks = [dict(bounds=["sat", "mon"])]
            if intraday:
                breaks.append(dict(bounds=[16, 9.5], pattern="hour"))
            fig.update_layout(
                paper_bgcolor="#0f1319", plot_bgcolor="#0f1319", height=height,
                margin=dict(l=0, r=0, t=4, b=0),
                font=dict(family="ui-monospace, Menlo, monospace", size=10, color=GRAY),
                xaxis_rangeslider_visible=False, bargap=0.2,
            )
            fig.update_xaxes(gridcolor="#1a2029", rangebreaks=breaks)
            fig.update_yaxes(gridcolor="#1a2029", side="right",
                             tickformat=",.2f", row=1, col=1)
            fig.update_yaxes(gridcolor="#1a2029", side="right", row=2, col=1)
            st.plotly_chart(fig, use_container_width=True,
                            config={"displayModeBar": False})

    # render grid
    if n_panels == 1:
        _chart_panel(0, st.container())
    elif n_panels == 2:
        col_a, col_b = st.columns(2, gap="medium")
        _chart_panel(0, col_a)
        _chart_panel(1, col_b)
    elif n_panels == 3:
        col_a, col_b, col_c = st.columns(3, gap="medium")
        _chart_panel(0, col_a)
        _chart_panel(1, col_b)
        _chart_panel(2, col_c)
    else:
        col_a, col_b = st.columns(2, gap="medium")
        _chart_panel(0, col_a)
        _chart_panel(1, col_b)
        col_c, col_d = st.columns(2, gap="medium")
        _chart_panel(2, col_c)
        _chart_panel(3, col_d)
