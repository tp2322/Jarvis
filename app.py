"""Investing Terminal — Bloomberg-style Streamlit UI."""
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

# ── page config ───────────────────────────────────────────────
st.set_page_config(page_title="TERMINAL", page_icon="▪",
                   layout="wide", initial_sidebar_state="collapsed")

# ── palette ───────────────────────────────────────────────────
AMBER  = "#F7931E"
WHITE  = "#E8E8E8"
DIM    = "#666666"
GREEN  = "#00C805"
RED    = "#FF3D3D"
BG     = "#000000"
PANEL  = "#080808"
BORDER = "#1A1A1A"
BDR2   = "#282828"

# ── CSS ───────────────────────────────────────────────────────
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,300..900;1,8..60,300..900&display=swap');

* {{
    font-family: "Anthropic Serif", "Source Serif 4", Georgia, serif !important;
    box-sizing: border-box;
}}
.mono, code, pre,
[data-testid="stMetricValue"],
[data-testid="stDataFrame"] * {{
    font-family: "SF Mono", "Consolas", "Courier New", monospace !important;
    font-variant-numeric: tabular-nums;
}}

html, body, [data-testid="stAppViewContainer"] {{
    background: {BG}; color: {WHITE};
}}
[data-testid="stHeader"], [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stSidebar"] {{
    display: none !important;
}}
.block-container {{
    padding: 0 1.5rem 3rem !important; max-width: 100% !important;
}}

/* ── top bar ──────────────────────────────────────────────── */
.topbar-wrap {{
    border-bottom: 2px solid {AMBER};
    padding: 8px 0 10px; margin-bottom: 12px;
}}
.brand {{
    color: {AMBER}; font-weight: 900; font-size: 1rem;
    letter-spacing: 6px; font-family: monospace !important;
    text-shadow: 0 0 18px rgba(247,147,30,.5);
}}

/* ── section header ──────────────────────────────────────── */
.sec-hdr {{
    color: {AMBER}; font-size: 0.6rem; letter-spacing: 3px;
    font-weight: 700; text-transform: uppercase;
    margin: 16px 0 8px; padding-bottom: 3px;
    border-bottom: 1px solid {BDR2};
    font-family: monospace !important;
    display: flex; justify-content: space-between; align-items: baseline;
}}
.sec-hdr .r {{ color: {DIM}; font-size: 0.58rem; }}

/* ── index cards ─────────────────────────────────────────── */
.cards {{ display: flex; gap: 6px; flex-wrap: wrap; }}
.card {{
    flex: 1 1 125px; background: {PANEL}; border: 1px solid {BORDER};
    border-top: 2px solid {AMBER}; padding: 8px 11px; min-width: 115px;
}}
.card .top {{
    display: flex; justify-content: space-between;
    font-size: 0.57rem; margin-bottom: 5px; font-family: monospace !important;
}}
.card .top .lbl {{ color: {DIM}; letter-spacing: 1px; text-transform: uppercase; }}
.card .top .sym {{ color: {AMBER}; }}
.card .px  {{
    color: {WHITE}; font-size: 1.15rem; font-weight: 700;
    font-family: "SF Mono", monospace !important;
}}
.card .chg {{ font-size: 0.67rem; margin-top: 3px;
              font-family: "SF Mono", monospace !important; }}

/* ── sector tiles ────────────────────────────────────────── */
.tiles {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(138px, 1fr));
    gap: 5px;
}}
.tile {{
    background: {PANEL}; border: 1px solid {BORDER};
    border-left: 3px solid; padding: 7px 10px;
}}
.tile .n {{ font-size: 0.66rem; color: {DIM}; letter-spacing: .4px; }}
.tile .v {{ font-size: 0.77rem; font-weight: 700; margin-top: 3px;
            font-family: monospace !important; }}

/* ── news / list panel ───────────────────────────────────── */
.panel {{ background: {PANEL}; border: 1px solid {BORDER}; }}
.nrow {{ border-bottom: 1px solid {BORDER}; padding: 8px 14px; }}
.nrow:last-child {{ border-bottom: none; }}
.nrow a {{ color: {WHITE} !important; text-decoration: none; font-size: 0.81rem; }}
.nrow a:hover {{ color: {AMBER} !important; }}
.nmeta {{ color: {DIM}; font-size: 0.65rem; margin-top: 2px;
          font-family: monospace !important; }}
.ntag  {{ color: {AMBER}; font-weight: 700; margin-right: 6px;
          font-size: 0.68rem; font-family: monospace !important; }}

/* ── tabs = function-key bar ─────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {{
    gap: 2px; border-bottom: 2px solid {AMBER}; background: transparent;
}}
.stTabs [data-baseweb="tab"] {{
    color: {DIM}; font-size: 0.6rem; letter-spacing: 2px;
    text-transform: uppercase; padding: 5px 18px;
    background: {PANEL}; border: 1px solid {BORDER}; border-bottom: none;
    font-family: "SF Mono", monospace !important;
}}
.stTabs [aria-selected="true"] {{
    color: {BG} !important; background: {AMBER} !important;
    border-color: {AMBER} !important;
}}
.stTabs [data-baseweb="tab-highlight"] {{ display: none; }}
.stTabs [data-baseweb="tab-panel"] {{ padding: 10px 0 0; }}

/* ── metrics ─────────────────────────────────────────────── */
div[data-testid="stMetric"] {{
    background: {PANEL}; border: 1px solid {BORDER};
    border-top: 2px solid {AMBER}; padding: 10px 14px; border-radius: 0;
}}
[data-testid="stMetricValue"] {{ font-size: 1.1rem; color: {WHITE}; }}
[data-testid="stMetricLabel"] p {{
    font-size: 0.57rem !important; color: {AMBER} !important;
    text-transform: uppercase; letter-spacing: 2px;
    font-family: monospace !important;
}}

/* ── buttons ─────────────────────────────────────────────── */
.stButton button, .stFormSubmitButton button {{
    background: transparent !important; border: 1px solid {AMBER} !important;
    border-radius: 0 !important; color: {AMBER} !important;
    font-size: 0.62rem !important; letter-spacing: 2px !important;
    text-transform: uppercase !important; padding: 5px 16px !important;
    font-family: "SF Mono", monospace !important;
}}
.stButton button:hover, .stFormSubmitButton button:hover {{
    background: {AMBER} !important; color: {BG} !important;
}}

/* ── inputs ──────────────────────────────────────────────── */
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stSelectbox"] div[data-baseweb="select"] > div {{
    background: #0D0D0D !important; border: 1px solid {BDR2} !important;
    border-radius: 0 !important; color: {WHITE} !important;
    font-family: "SF Mono", monospace !important;
}}
input::placeholder, textarea::placeholder {{ color: {DIM} !important; }}

/* ── pill / badge ────────────────────────────────────────── */
.pill {{
    display: inline-block; padding: 1px 8px;
    font-size: 0.58rem; letter-spacing: 1px; text-transform: uppercase;
    border: 1px solid; font-family: monospace !important;
}}

/* ── kv rows ─────────────────────────────────────────────── */
.kvrow {{
    display: flex; justify-content: space-between;
    border-bottom: 1px solid {BORDER}; padding: 5px 0; font-size: 0.79rem;
}}
.kvrow .k {{ color: {DIM}; font-size: 0.67rem; letter-spacing: .5px; }}
.kvrow .v {{
    color: {WHITE}; font-family: "SF Mono", monospace !important;
    font-variant-numeric: tabular-nums;
}}

/* ── kill switch ─────────────────────────────────────────── */
.kill {{ color: {RED}; font-size: 0.79rem; padding: 3px 0; }}

/* ── multi-view panel border ─────────────────────────────── */
.mv-panel-wrap {{
    border: 1px solid {AMBER}; background: {PANEL}; overflow: hidden;
}}
.mv-panel-hdr {{
    background: {AMBER}; color: {BG}; padding: 4px 12px;
    font-size: 0.6rem; letter-spacing: 3px; font-weight: 700;
    font-family: monospace !important; text-transform: uppercase;
}}

/* ── API key banner ──────────────────────────────────────── */
.api-banner {{
    background: #110800; border: 1px solid {AMBER};
    padding: 10px 16px; margin-bottom: 10px;
}}
.api-banner-lbl {{
    color: {AMBER}; font-size: 0.62rem; letter-spacing: 2px;
    font-family: monospace !important; font-weight: 700;
    text-transform: uppercase; margin-bottom: 4px;
}}
</style>
""", unsafe_allow_html=True)

# ── constants ─────────────────────────────────────────────────
SECTOR_ETFS = {
    "Technology":    "XLK", "Healthcare":    "XLV", "Financials":    "XLF",
    "Energy":        "XLE", "Consumer Disc.":"XLY", "Industrials":   "XLI",
    "Consumer Stap.":"XLP", "Utilities":     "XLU", "Real Estate":   "XLRE",
    "Materials":     "XLB", "Comm. Services":"XLC",
}
ALL_VIEWS = ["Market Overview", "Watchlist", "Earnings",
             "News Feed", "Thesis", "Portfolio", "Research"]

# ── session state ─────────────────────────────────────────────
if "data" not in st.session_state:
    st.session_state.data = storage.load()
if "multiview" not in st.session_state:
    st.session_state.multiview = False
if "mv_n" not in st.session_state:
    st.session_state.mv_n = 2
if "mv_views" not in st.session_state:
    st.session_state.mv_views = ["Market Overview", "Portfolio",
                                  "Watchlist", "Earnings"]

# ── computed globals (refreshed every run) ────────────────────
data          = st.session_state.data
watch_symbols = sorted({p["symbol"] for p in data["positions"]})
has_key       = bool(fh.get_api_key())

# ══════════════════════════════════════════════ HELPERS ════════

def esc(text) -> str:
    return _html.escape(str(text) if text is not None else "")


def safe_url(url: str, fallback: str = "#") -> str:
    s = (url or "").strip().lower()
    return url if s.startswith(("https://", "http://")) else fallback


def pnl_color(val):
    if isinstance(val, (int, float)):
        return f"color: {GREEN}" if val > 0 else (f"color: {RED}" if val < 0 else "")
    return ""


def rel_time(unix_ts) -> str:
    try:
        delta = dt.datetime.now() - dt.datetime.fromtimestamp(unix_ts)
    except (TypeError, ValueError, OSError):
        return "—"
    secs = int(delta.total_seconds())
    if secs < 60:   return "just now"
    if secs < 3600: return f"{secs // 60}m ago"
    if secs < 86400:
        hrs = secs // 3600
        return f"{hrs}h ago"
    return f"{secs // 86400}d ago"


def sec_hdr(title: str, right: str = ""):
    rt = (f"<span class='r'>{esc(right)}</span>") if right else ""
    st.markdown(f"<div class='sec-hdr'><span>{esc(title)}</span>{rt}</div>",
                unsafe_allow_html=True)


def chg_html(d: float, dp: float, decimals: int = 2) -> str:
    color, arrow = (GREEN, "&#9650;") if d >= 0 else (RED, "&#9660;")
    return (f"<span class='mono' style='color:{color}'>{arrow} "
            f"{d:+,.{decimals}f} ({dp:+.2f}%)</span>")


def news_row(item, tag: str = "") -> str:
    tag_html = f"<span class='ntag'>{esc(tag)}</span>" if tag else ""
    return (f"<div class='nrow'>{tag_html}"
            f"<a href='{safe_url(item.get('url', ''))}' target='_blank' rel='noopener'>"
            f"{esc(item.get('headline', ''))}</a>"
            f"<div class='nmeta'>{esc(item.get('source', ''))} &middot; "
            f"{rel_time(item.get('datetime'))}</div></div>")


def kv_rows(pairs) -> str:
    out = ""
    for k, v in pairs:
        out += (f"<div class='kvrow'><span class='k'>{esc(k)}</span>"
                f"<span class='v'>{v if not isinstance(v, str) else esc(v)}</span></div>")
    return out


def fmt_num(v, fmt="{:,.2f}", dash="—"):
    return fmt.format(v) if isinstance(v, (int, float)) else dash


def candle_chart(rows, intraday: bool, height: int = 430):
    dates = [dt.datetime.fromtimestamp(r[0]) for r in rows]
    opens = [r[1] for r in rows]; highs = [r[2] for r in rows]
    lows  = [r[3] for r in rows]; closes = [r[4] for r in rows]
    vols  = [r[5] or 0 for r in rows]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        row_heights=[0.78, 0.22], vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(
        x=dates, open=opens, high=highs, low=lows, close=closes,
        showlegend=False,
        increasing_line_color=GREEN, increasing_fillcolor=GREEN,
        decreasing_line_color=RED, decreasing_fillcolor=RED,
        line=dict(width=1)), row=1, col=1)
    fig.add_trace(go.Bar(
        x=dates, y=vols, showlegend=False,
        marker_color=[GREEN if c >= o else RED for o, c in zip(opens, closes)],
        marker_line_width=0), row=2, col=1)
    breaks = [dict(bounds=["sat", "mon"])]
    if intraday:
        breaks.append(dict(bounds=[16, 9.5], pattern="hour"))
    fig.update_layout(
        paper_bgcolor=PANEL, plot_bgcolor=PANEL, height=height,
        margin=dict(l=0, r=0, t=4, b=0),
        font=dict(family="SF Mono, Consolas, monospace", size=10, color=DIM),
        xaxis_rangeslider_visible=False, bargap=0.25,
    )
    fig.update_xaxes(gridcolor=BORDER, rangebreaks=breaks, color=DIM)
    fig.update_yaxes(gridcolor=BORDER, side="right", tickformat=",.2f",
                     row=1, col=1, color=DIM)
    fig.update_yaxes(gridcolor=BORDER, side="right", row=2, col=1, color=DIM)
    return fig


# ══════════════════════════════════════════ RESEARCH VIEW ══════

def render_research(sym: str, pfx: str = ""):
    year = md.yahoo_chart(sym, "1y", "1d")
    if not year:
        st.markdown(f"<div class='panel' style='padding:12px 16px; color:{DIM}'>"
                    f"No data found for &ldquo;{esc(sym)}&rdquo;.</div>",
                    unsafe_allow_html=True)
        return
    meta   = year["meta"]
    closes = [r[4] for r in year["rows"]]
    vols   = [r[5] or 0 for r in year["rows"]]
    price  = meta.get("regularMarketPrice") or closes[-1]
    prev   = closes[-2] if len(closes) > 1 else price
    chg, chg_pct = price - prev, (price / prev - 1) * 100 if prev else 0
    day_hi  = meta.get("regularMarketDayHigh")
    day_lo  = meta.get("regularMarketDayLow")
    wk52_hi = meta.get("fiftyTwoWeekHigh") or max(r[2] for r in year["rows"])
    wk52_lo = meta.get("fiftyTwoWeekLow")  or min(r[3] for r in year["rows"])
    name    = meta.get("longName") or meta.get("shortName") or ""
    exch    = meta.get("fullExchangeName") or meta.get("exchangeName") or ""

    st.markdown(
        f"<div class='panel' style='padding:12px 16px; margin-bottom:6px'>"
        f"<div style='display:flex; justify-content:space-between; align-items:center'>"
        f"<div>"
        f"<span class='mono' style='color:{AMBER}; font-size:1rem; font-weight:700'>{esc(sym)}</span>"
        f"&nbsp;<span style='color:{DIM}'>{esc(name)}</span>"
        f"&nbsp;<span class='pill' style='color:{DIM}; border-color:{BDR2}'>{esc(exch)}</span>"
        f"</div>"
        f"<div style='text-align:right'>"
        f"<span class='mono' style='color:{WHITE}; font-size:1.4rem; font-weight:700'>{price:,.2f}</span>"
        f"&nbsp;{chg_html(chg, chg_pct)}"
        f"</div></div>"
        f"<div style='display:flex; gap:24px; margin-top:8px'>"
        + "".join(
            f"<div><div style='color:{DIM}; font-size:0.62rem; font-family:monospace'>{k}</div>"
            f"<div class='mono' style='color:{WHITE}'>{fmt_num(v)}</div></div>"
            for k, v in [("HIGH", day_hi), ("LOW", day_lo), ("PREV CLOSE", prev),
                         ("52W HI", wk52_hi), ("52W LO", wk52_lo)])
        + "</div></div>", unsafe_allow_html=True)

    rng = st.radio("Range", list(md.CHART_RANGES), index=2, horizontal=True,
                   label_visibility="collapsed", key=f"{pfx}rng")
    r_, i_ = md.CHART_RANGES[rng]
    chart = year if (r_, i_) == ("1y", "1d") else md.yahoo_chart(sym, r_, i_)
    if chart:
        st.plotly_chart(candle_chart(chart["rows"], intraday=i_.endswith("m")),
                        use_container_width=True, config={"displayModeBar": False})

    sub_ov, sub_earn, sub_an, sub_own, sub_news, sub_fil = st.tabs(
        ["Overview", "Earnings", "Analyst", "Ownership", "News", "Filings"])

    with sub_ov:
        returns   = pd.Series(closes).pct_change().dropna()
        ann_vol   = returns.std() * (252 ** 0.5) * 100 if len(returns) > 2 else None
        ytd_start = next((r[4] for r in year["rows"]
                          if dt.datetime.fromtimestamp(r[0]).year == dt.date.today().year), None)
        ytd = (price / ytd_start - 1) * 100 if ytd_start else None
        profile = fh.company_profile(sym) if has_key else {}
        mcap    = profile.get("marketCapitalization")
        c1, c2  = st.columns(2)
        with c1:
            sec_hdr("PRICE DATA")
            st.markdown(kv_rows([
                ("Price", fmt_num(price)), ("Day High", fmt_num(day_hi)),
                ("Day Low", fmt_num(day_lo)), ("Prev Close", fmt_num(prev)),
                ("52W High", fmt_num(wk52_hi)), ("52W Low", fmt_num(wk52_lo)),
            ]), unsafe_allow_html=True)
            sec_hdr("MARKET DATA")
            st.markdown(kv_rows([
                ("Market Cap", fmt_num(mcap * 1e6, "${:,.0f}") if mcap else "—"),
                ("Industry", profile.get("finnhubIndustry") or "—"),
                ("Data Points (1Y)", f"{len(closes):,}"),
            ]), unsafe_allow_html=True)
        with c2:
            sec_hdr("VOLUME & VOLATILITY")
            st.markdown(kv_rows([
                ("Volume",       fmt_num(meta.get("regularMarketVolume"), "{:,.0f}")),
                ("Avg Vol (1Y)", fmt_num(sum(vols) / len(vols) if vols else None, "{:,.0f}")),
                ("Ann. Vol",     fmt_num(ann_vol, "{:.1f}%")),
                ("YTD Return",   fmt_num(ytd, "{:+.2f}%")),
                ("Currency",     meta.get("currency") or "—"),
                ("Exchange",     exch or "—"),
            ]), unsafe_allow_html=True)

    with sub_earn:
        if not has_key:
            st.caption("Finnhub API key required.")
        else:
            surprises = fh.earnings_surprises(sym)
            if not surprises:
                st.caption("No earnings history.")
            else:
                edf = pd.DataFrame([{
                    "Period": e.get("period"), "EPS Est": e.get("estimate"),
                    "EPS Actual": e.get("actual"), "Surprise": e.get("surprise"),
                    "Surprise %": e.get("surprisePercent"),
                } for e in surprises])
                st.dataframe(
                    edf.style.map(pnl_color, subset=["Surprise", "Surprise %"])
                       .format({"EPS Est": "{:.2f}", "EPS Actual": "{:.2f}",
                                "Surprise": "{:+.2f}", "Surprise %": "{:+.2f}%"},
                               na_rep="—"),
                    use_container_width=True, hide_index=True)

    with sub_an:
        if not has_key:
            st.caption("Finnhub API key required.")
        else:
            recs = fh.recommendation_trends(sym)
            if not recs:
                st.caption("No analyst data.")
            else:
                latest = recs[0]
                total  = sum(latest.get(k, 0) for k in
                             ("strongBuy", "buy", "hold", "sell", "strongSell"))
                if total:
                    seg = [("Strong Buy", latest["strongBuy"], "#2ea043"),
                           ("Buy",        latest["buy"],       GREEN),
                           ("Hold",       latest["hold"],      AMBER),
                           ("Sell",       latest["sell"],      RED),
                           ("Strong Sell",latest["strongSell"],"#da3633")]
                    bar = "".join(
                        f"<div style='background:{c}; width:{n/total*100:.1f}%' "
                        f"title='{k}: {n}'></div>" for k, n, c in seg if n)
                    legend = " &nbsp; ".join(
                        f"<span style='color:{c}'>&#9632;</span> {k} {n}"
                        for k, n, c in seg)
                    st.markdown(
                        f"<div style='display:flex; height:13px; overflow:hidden; "
                        f"border:1px solid {BORDER}; margin:6px 0'>{bar}</div>"
                        f"<div class='mono' style='font-size:0.72rem; color:{DIM}'>"
                        f"{legend} &nbsp;&middot;&nbsp; {latest.get('period')}</div>",
                        unsafe_allow_html=True)
                rdf = pd.DataFrame([{
                    "Period": r.get("period"), "Strong Buy": r.get("strongBuy"),
                    "Buy": r.get("buy"), "Hold": r.get("hold"),
                    "Sell": r.get("sell"), "Strong Sell": r.get("strongSell"),
                } for r in recs[:6]])
                st.dataframe(rdf, use_container_width=True, hide_index=True)

    with sub_own:
        if not has_key:
            st.caption("Finnhub API key required.")
        else:
            ins = fh.insider_transactions(sym)
            if not ins:
                st.caption("No insider transactions.")
            else:
                idf = pd.DataFrame([{
                    "Date": i.get("transactionDate"), "Insider": i.get("name"),
                    "Change": i.get("change"), "Shares": i.get("share"),
                    "Price": i.get("transactionPrice"), "Code": i.get("transactionCode"),
                } for i in ins])
                st.dataframe(
                    idf.style.map(pnl_color, subset=["Change"])
                       .format({"Change": "{:+,.0f}", "Shares": "{:,.0f}",
                                "Price": "${:,.2f}"}, na_rep="—"),
                    use_container_width=True, hide_index=True)

    with sub_news:
        items = fh.company_news(sym, days_back=14) if has_key else []
        if not items:
            st.caption("No recent news" + ("" if has_key else " — API key required") + ".")
        else:
            rows_html = "".join(news_row(a) for a in items[:25])
            st.markdown(f"<div class='panel'>{rows_html}</div>", unsafe_allow_html=True)

    with sub_fil:
        filings = md.sec_filings(sym)
        tenq    = [f for f in filings if f["form"] == "10-Q"][:6]
        tenk    = [f for f in filings if f["form"] == "10-K"][:2]
        picked  = sorted(tenq + tenk, key=lambda f: f["filed"], reverse=True)
        if not picked:
            st.caption("No 10-Q/10-K filings on SEC EDGAR for this ticker.")
        else:
            rows_html = ""
            for f in picked:
                color = AMBER if f["form"] == "10-K" else "#58a6ff"
                rows_html += (
                    f"<div class='nrow' style='display:flex; gap:14px; align-items:center'>"
                    f"<span class='pill' style='color:{color}; border-color:{color}; "
                    f"min-width:44px; text-align:center'>{esc(f['form'])}</span>"
                    f"<a href='{safe_url(f['url'])}' target='_blank' rel='noopener' "
                    f"style='flex:1'>Period {esc(f['period'])}</a>"
                    f"<span class='nmeta'>Filed {esc(f['filed'])}</span></div>")
            st.markdown(f"<div class='panel'>{rows_html}</div>", unsafe_allow_html=True)
            st.caption("6 most recent 10-Qs · 2 most recent 10-Ks · Source: SEC EDGAR")


# ══════════════════════════════════════════════ VIEW FUNCTIONS ══
# Each function renders a complete tab view.
# pfx="" in normal mode; "p0_", "p1_", ... in multi-view (for key uniqueness).

def view_market_overview(pfx: str = ""):
    today_str = dt.date.today().strftime("%a, %b %d, %Y")
    sec_hdr("KEY INDICES", today_str)
    cards = ""
    for label, ysym, proxy in md.INDICES:
        q, shown = md.index_quote(ysym, proxy)
        if q:
            body = (f"<div class='px'>{q['c']:,.2f}</div>"
                    f"<div class='chg'>{chg_html(q['d'], q['dp'])}</div>")
        else:
            body = (f"<div class='px' style='color:{DIM}'>—</div>"
                    f"<div class='chg'></div>")
        cards += (f"<div class='card'>"
                  f"<div class='top'><span class='lbl'>{esc(label)}</span>"
                  f"<span class='sym'>{esc(shown)}</span></div>"
                  f"{body}</div>")
    st.markdown(f"<div class='cards'>{cards}</div>", unsafe_allow_html=True)

    sec_hdr("SECTOR PERFORMANCE")
    tiles = ""
    for sname, sym in SECTOR_ETFS.items():
        q = fh.quote(sym) if has_key else None
        if q is None:
            q = md.yahoo_quote(sym)
        if q:
            dp = q["dp"]
            if dp > 0.1:
                fg, acc = GREEN, GREEN
                bg = f"rgba(0,200,5,{min(0.05 + abs(dp)*0.05, 0.2):.2f})"
            elif dp < -0.1:
                fg, acc = RED, RED
                bg = f"rgba(255,61,61,{min(0.05 + abs(dp)*0.05, 0.2):.2f})"
            else:
                fg, acc, bg = DIM, BDR2, PANEL
            tiles += (f"<div class='tile' style='background:{bg}; border-left-color:{acc}'>"
                      f"<div class='n'>{esc(sname)}</div>"
                      f"<div class='v' style='color:{fg}'>{dp:+.2f}%</div></div>")
        else:
            tiles += (f"<div class='tile' style='border-left-color:{BDR2}'>"
                      f"<div class='n'>{esc(sname)}</div>"
                      f"<div class='v' style='color:{DIM}'>—</div></div>")
    st.markdown(f"<div class='tiles'>{tiles}</div>", unsafe_allow_html=True)

    sec_hdr("LATEST HEADLINES")
    headlines = fh.general_news("general", limit=30) if has_key else []
    if not headlines:
        st.markdown(f"<div class='panel' style='padding:12px 14px; color:{DIM}'>"
                    "No headlines — API key required.</div>", unsafe_allow_html=True)
    else:
        rows_html = "".join(news_row(hl) for hl in headlines[:6])
        st.markdown(f"<div class='panel'>{rows_html}</div>", unsafe_allow_html=True)
        if len(headlines) > 6:
            with st.expander("More headlines"):
                rows_html = "".join(news_row(hl) for hl in headlines[6:])
                st.markdown(f"<div class='panel'>{rows_html}</div>", unsafe_allow_html=True)


def view_watchlist(pfx: str = ""):
    sec_hdr("WATCHLIST", f"{len(data['positions'])} position(s)")
    if not data["positions"]:
        st.info("No positions yet — add one in the Portfolio tab.")
        return
    rows = []
    for p in data["positions"]:
        q       = fh.quote(p["symbol"]) if has_key else None
        current = q["c"] if q else None
        pnl = pnl_pct = None
        if current is not None and p["entry_price"]:
            pnl     = (current - p["entry_price"]) * p["shares"]
            direction = 1 if p["shares"] >= 0 else -1
            pnl_pct = direction * (current / p["entry_price"] - 1) * 100
        rows.append({
            "id": p["id"], "Symbol": p["symbol"],
            "Entry": p["entry_price"], "Current": current,
            "Shares": p["shares"], "P&L": pnl, "P&L %": pnl_pct,
            "Thesis": p["thesis"], "Status": p["status"], "Notes": p["notes"],
        })
    df = pd.DataFrame(rows)
    st.dataframe(
        df.drop(columns=["id"])
          .style.map(pnl_color, subset=["P&L", "P&L %"])
          .format({"Entry": "${:,.2f}", "Current": "${:,.2f}",
                   "Shares": "{:,.2f}", "P&L": "${:+,.2f}",
                   "P&L %": "{:+.2f}%"}, na_rep="—"),
        use_container_width=True, hide_index=True)

    sec_hdr("REMOVE POSITION")
    del_cols = st.columns(min(6, len(rows)))
    for i, row in enumerate(rows):
        with del_cols[i % len(del_cols)]:
            if st.button(f"X {row['Symbol']}", key=f"{pfx}del_{row['id']}",
                         use_container_width=True):
                storage.remove_position(data, row["id"])
                st.rerun()


def view_earnings(pfx: str = ""):
    sec_hdr("EARNINGS CALENDAR")
    c1, c2, c3, c4 = st.columns(4)
    d_from    = c1.date_input("From", dt.date.today(), key=f"{pfx}earn_from")
    d_to      = c2.date_input("To", dt.date.today() + dt.timedelta(days=30),
                               key=f"{pfx}earn_to")
    only_watch = c3.toggle("Watchlist only", value=False, key=f"{pfx}earn_watch")
    only_r1k   = c4.toggle("Russell 1000", value=True,   key=f"{pfx}earn_r1k")

    cal = fh.earnings_calendar(d_from.isoformat(), d_to.isoformat()) if has_key else []
    if only_watch and watch_symbols:
        cal = [e for e in cal if e.get("symbol") in watch_symbols]
    if only_r1k:
        r1k = md.russell_1000_tickers()
        if r1k:
            cal = [e for e in cal if e.get("symbol") in r1k]

    if not cal:
        st.caption("No earnings found"
                   + (" / watchlist" if only_watch else "")
                   + (" / Russell 1000" if only_r1k else "")
                   + ("." if has_key else " — API key required."))
        return

    edf = pd.DataFrame([{
        "Date": e.get("date"), "Symbol": e.get("symbol"),
        "Hour": {"bmo": "Pre-mkt", "amc": "Post-mkt",
                 "dmh": "Intraday"}.get(e.get("hour"), e.get("hour") or "—"),
        "EPS Est": e.get("epsEstimate"), "EPS Act": e.get("epsActual"),
        "Rev Est ($M)": (e.get("revenueEstimate") or 0) / 1e6 or None,
        "Rev Act ($M)": (e.get("revenueActual")   or 0) / 1e6 or None,
        "Quarter": f"Q{e.get('quarter')} {e.get('year')}",
    } for e in cal]).sort_values("Date")

    def _surprise(row):
        est, act = row["EPS Est"], row["EPS Act"]
        return (act - est) if (est is not None and act is not None) else None
    edf["Surprise"] = edf.apply(_surprise, axis=1)
    st.dataframe(
        edf.style.map(pnl_color, subset=["Surprise"])
           .format({"EPS Est": "{:.2f}", "EPS Act": "{:.2f}",
                    "Rev Est ($M)": "{:,.0f}", "Rev Act ($M)": "{:,.0f}",
                    "Surprise": "{:+.2f}"}, na_rep="—"),
        use_container_width=True, hide_index=True)


def view_news(pfx: str = ""):
    sec_hdr("NEWS FEED")
    if not watch_symbols:
        st.info("Add positions in Portfolio to see symbol news.")
        return
    c1, c2, c3 = st.columns([1, 1, 2])
    sel  = c1.multiselect("Symbols", watch_symbols, default=watch_symbols,
                           key=f"{pfx}news_sym")
    days = c2.slider("Days back", 1, 30, 7, key=f"{pfx}news_days")
    kw   = c3.text_input("Keyword filter", placeholder="e.g. datacenter",
                          key=f"{pfx}news_kw")

    articles = []
    for sym in sel:
        for a in (fh.company_news(sym, days_back=days) if has_key else []):
            a["_symbol"] = sym
            articles.append(a)
    if kw:
        kw_l = kw.lower()
        articles = [a for a in articles
                    if kw_l in (a.get("headline","") + " " + a.get("summary","")).lower()]
    articles.sort(key=lambda a: a.get("datetime", 0), reverse=True)

    st.caption(f"{len(articles)} article(s)")
    if articles:
        rows_html = "".join(news_row(a, tag=a["_symbol"]) for a in articles[:80])
        st.markdown(f"<div class='panel'>{rows_html}</div>", unsafe_allow_html=True)


def view_thesis(pfx: str = ""):
    sec_hdr("THESIS DASHBOARD")
    if not data["theses"]:
        st.info("Theses are created when you add a position with a thesis name.")
        return
    for tname in sorted(data["theses"]):
        t         = data["theses"][tname]
        positions = [p for p in data["positions"] if p["thesis"] == tname]
        badge = {"Forming": ":orange[●]", "Active": ":green[●]",
                 "Validating": ":blue[●]", "Invalidated": ":red[●]"}.get(t["status"], "○")
        with st.expander(f"{badge} **{tname}** — {t['status'].upper()} · "
                         f"{len(positions)} position(s)",
                         expanded=t["status"] == "Active"):
            if positions:
                st.markdown("**Positions:** " + ", ".join(
                    f"`{p['symbol']}` ({p['status']})" for p in positions))
            with st.form(f"{pfx}thesis_{tname}"):
                t_status = st.selectbox(
                    "Status", storage.THESIS_STATUSES,
                    index=storage.THESIS_STATUSES.index(t["status"]),
                    key=f"{pfx}ts_{tname}")
                t_kills = st.text_area(
                    "Kill switches (one per line)",
                    value="\n".join(t["kill_switches"]), height=80,
                    placeholder="HBM pricing rolls over\nCapex guidance cut",
                    key=f"{pfx}tk_{tname}")
                t_notes = st.text_area("Notes", value=t["notes"], height=80,
                                       key=f"{pfx}tn_{tname}")
                if st.form_submit_button("Save"):
                    storage.update_thesis(
                        data, tname, t_status,
                        [k.strip() for k in t_kills.splitlines() if k.strip()],
                        t_notes)
                    st.rerun()
            if t["kill_switches"]:
                for ks in t["kill_switches"]:
                    st.markdown(f"<div class='kill'>&#9654; {esc(ks)}</div>",
                                unsafe_allow_html=True)


def view_portfolio(pfx: str = ""):
    sec_hdr("PORTFOLIO SUMMARY")
    open_pos = [p for p in data["positions"]
                if p["status"] in ("Long", "Short") and p["shares"]]

    if not open_pos:
        st.info("No open Long/Short positions with shares set.")
    elif not has_key:
        st.info("Live prices require a Finnhub API key.")
    else:
        total_value = total_cost = total_pnl = day_pnl = 0.0
        long_exp = short_exp = 0.0
        beta_w = beta_v = 0.0
        for p in open_pos:
            q = fh.quote(p["symbol"])
            if not q: continue
            mv = q["c"] * p["shares"]
            total_value += mv
            total_cost  += p["entry_price"] * p["shares"]
            total_pnl   += (q["c"] - p["entry_price"]) * p["shares"]
            day_pnl     += q["d"] * p["shares"]
            if p["shares"] > 0: long_exp  += mv
            else:               short_exp += mv
            beta = fh.stock_beta(p["symbol"])
            if beta is not None:
                beta_w += beta * abs(mv); beta_v += abs(mv)

        gross   = long_exp + abs(short_exp)
        ret_pct = (total_pnl / abs(total_cost) * 100) if total_cost else 0
        day_pct = (day_pnl / abs(total_value - day_pnl) * 100) \
                  if total_value != day_pnl else 0
        port_beta = beta_w / beta_v if beta_v else None

        r1 = st.columns(4)
        r1[0].metric("Portfolio Value", f"${total_value:,.2f}")
        r1[1].metric("Total P&L",  f"${total_pnl:+,.2f}",  f"{ret_pct:+.2f}%")
        r1[2].metric("1D Return",  f"${day_pnl:+,.2f}",    f"{day_pct:+.2f}%")
        r1[3].metric("Portfolio Beta",
                     f"{port_beta:.2f}" if port_beta is not None else "—")
        r2 = st.columns(4)
        r2[0].metric("Long Exposure",  f"${long_exp:,.2f}")
        r2[1].metric("Short Exposure", f"${short_exp:,.2f}")
        r2[2].metric("Net Exposure",   f"${long_exp + short_exp:,.2f}")
        r2[3].metric("Gross Exposure", f"${gross:,.2f}")

        sec_hdr("EXPOSURE BY THESIS")
        by_thesis: dict = {}
        for p in open_pos:
            q = fh.quote(p["symbol"])
            if q:
                key = p["thesis"] or "(none)"
                by_thesis[key] = by_thesis.get(key, 0) + q["c"] * p["shares"]
        if by_thesis:
            tdf = pd.DataFrame(
                [{"Thesis": k, "Net Exposure": v} for k, v in by_thesis.items()]
            ).sort_values("Net Exposure", ascending=False)
            st.dataframe(
                tdf.style.map(pnl_color, subset=["Net Exposure"])
                   .format({"Net Exposure": "${:+,.2f}"}),
                use_container_width=True, hide_index=True)

    # ── Add Position form ─────────────────────────────────────
    sec_hdr("ADD POSITION")
    existing_theses = sorted(data["theses"].keys())
    with st.form(f"{pfx}add_position", clear_on_submit=True):
        fc1, fc2, fc3 = st.columns(3)
        f_symbol = fc1.text_input("Symbol", placeholder="NVDA",
                                   key=f"{pfx}f_sym")
        f_entry  = fc2.number_input("Entry price", min_value=0.0, step=0.01,
                                     format="%.2f", key=f"{pfx}f_entry")
        f_shares = fc3.number_input("Shares (neg = short)", step=1.0,
                                     value=0.0, format="%.2f",
                                     key=f"{pfx}f_shares")
        fd1, fd2, fd3 = st.columns(3)
        f_thesis    = fd1.selectbox("Thesis", ["(new thesis…)"] + existing_theses,
                                     key=f"{pfx}f_thesis")
        f_new_thesis = fd2.text_input("New thesis name",
                                      placeholder="AI Power Infrastructure",
                                      key=f"{pfx}f_new_thesis")
        f_status    = fd3.selectbox("Status", storage.POSITION_STATUSES, index=1,
                                     key=f"{pfx}f_status")
        f_notes = st.text_area("Notes", height=60, key=f"{pfx}f_notes")
        if st.form_submit_button("Add Position", use_container_width=True):
            thesis = f_new_thesis.strip() if f_thesis == "(new thesis…)" else f_thesis
            if not f_symbol.strip():
                st.error("Symbol is required.")
            else:
                storage.add_position(data, f_symbol, f_entry, f_shares,
                                     thesis, f_status, f_notes)
                st.success(f"Added {f_symbol.upper().strip()}")
                st.rerun()

    ca, cb = st.columns([1, 5])
    if ca.button("Refresh Prices", key=f"{pfx}refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()


def view_research(pfx: str = ""):
    sym = st.text_input("Ticker", placeholder="NVDA, CL=F, ^N225 ...",
                         label_visibility="collapsed", key=f"{pfx}res_ticker").strip().upper()
    if sym:
        render_research(sym, pfx=pfx)
    else:
        st.markdown(f"<div style='color:{DIM}; font-size:0.8rem; padding:20px 0'>"
                    "Enter a ticker above to load the research view.</div>",
                    unsafe_allow_html=True)


VIEW_FNS: dict = {
    "Market Overview": view_market_overview,
    "Watchlist":       view_watchlist,
    "Earnings":        view_earnings,
    "News Feed":       view_news,
    "Thesis":          view_thesis,
    "Portfolio":       view_portfolio,
    "Research":        view_research,
}


# ══════════════════════════════════════════════ TOP BAR ════════

def render_topbar():
    c_brand, c_search, c_clock, c_mv = st.columns([2, 4, 3, 2])

    with c_brand:
        st.markdown("<div style='padding-top:12px'>"
                    "<span class='brand'>TERMINAL</span></div>",
                    unsafe_allow_html=True)

    with c_search:
        ticker_q = st.text_input(
            "Search", placeholder="Search ticker or press Multi-View →",
            label_visibility="collapsed", key="ticker_q_input",
        ).strip().upper()

    with c_clock:
        components.html(f"""
        <div id="clk" style="font-family:'SF Mono',monospace;
            font-size:12px; color:{DIM}; text-align:right; padding-top:14px;"></div>
        <script>
        function tick() {{
            const now = new Date();
            const ny  = new Date(now.toLocaleString('en-US', {{timeZone:'America/New_York'}}));
            const day = ny.getDay(), mins = ny.getHours()*60 + ny.getMinutes();
            const open = day>=1 && day<=5 && mins>=570 && mins<960;
            const t = now.toTimeString().slice(0,8);
            document.getElementById('clk').innerHTML =
                '<span style="color:'+(open?'{GREEN}':'{RED}')+'">&#9679;</span> '
                +(open?'MARKET OPEN':'MARKET CLOSED')
                +' &nbsp;<b style="color:{WHITE}">'+t+'</b>';
        }}
        tick(); setInterval(tick, 1000);
        </script>""", height=46)

    with c_mv:
        if st.session_state.multiview:
            if st.button("EXIT MULTI-VIEW", use_container_width=True, key="btn_exit_mv"):
                st.session_state.multiview = False
                st.rerun()
        else:
            if st.button("MULTI-VIEW", use_container_width=True, key="btn_enter_mv"):
                st.session_state.multiview = True
                st.rerun()

    st.markdown(f"<div style='height:0; border-bottom:2px solid {AMBER}; "
                f"margin:-6px 0 10px'></div>", unsafe_allow_html=True)
    return ticker_q


# ══════════════════════════════════════════ API KEY BANNER ══════

def _save_key_to_secrets(key: str) -> None:
    """Persist key to .streamlit/secrets.toml so it survives restarts."""
    import pathlib, re
    secrets_path = pathlib.Path(__file__).parent / ".streamlit" / "secrets.toml"
    secrets_path.parent.mkdir(exist_ok=True)
    existing = secrets_path.read_text() if secrets_path.exists() else ""
    # Replace existing FINNHUB_API_KEY line or append
    line = f'FINNHUB_API_KEY = "{key}"\n'
    if re.search(r"^FINNHUB_API_KEY\s*=", existing, re.MULTILINE):
        existing = re.sub(r"^FINNHUB_API_KEY\s*=.*$", line.rstrip(),
                          existing, flags=re.MULTILINE)
    else:
        existing = existing.rstrip("\n") + ("\n" if existing else "") + line
    secrets_path.write_text(existing)


def render_api_banner():
    if has_key:
        return
    st.markdown(f"<div class='api-banner-lbl'>"
                f"&#9888; FINNHUB API KEY REQUIRED — index quotes load without a key; "
                f"all other data needs one. Free at finnhub.io</div>",
                unsafe_allow_html=True)
    kc1, kc2 = st.columns([4, 1])
    key_in = kc1.text_input(
        "api_key", type="password",
        placeholder="Paste your Finnhub API key here …",
        label_visibility="collapsed", key="api_key_input")
    if kc2.button("CONNECT", use_container_width=True, key="btn_connect_key"):
        if key_in.strip():
            _save_key_to_secrets(key_in.strip())
            st.session_state.finnhub_api_key = key_in.strip()
            st.rerun()
        else:
            st.error("Key cannot be empty.")


# ══════════════════════════════════════════════ MULTI-VIEW ══════

def render_multiview():
    ticker_q = render_topbar()  # noqa: F841 (unused in multiview)

    # panel count selector
    mc1, mc2, mc3 = st.columns([2, 4, 3])
    with mc1:
        n = st.radio("Panels", [2, 3, 4], index=st.session_state.mv_n - 2,
                     horizontal=True, key="mv_n_radio",
                     label_visibility="collapsed")
        if n != st.session_state.mv_n:
            st.session_state.mv_n = n
            st.rerun()

    n = st.session_state.mv_n
    while len(st.session_state.mv_views) < n:
        st.session_state.mv_views.append("Market Overview")

    # panel columns
    cols = st.columns(n, gap="small")
    for idx, col in enumerate(cols):
        with col:
            # view selector in amber header
            selected = st.selectbox(
                f"Panel {idx+1}",
                ALL_VIEWS,
                index=ALL_VIEWS.index(st.session_state.mv_views[idx])
                      if st.session_state.mv_views[idx] in ALL_VIEWS else 0,
                key=f"mv_sel_{idx}",
                label_visibility="collapsed",
            )
            st.session_state.mv_views[idx] = selected

            st.markdown(f"<div class='mv-panel-hdr'>{esc(selected)}</div>",
                        unsafe_allow_html=True)

            with st.container(height=780, border=False):
                VIEW_FNS[selected](pfx=f"p{idx}_")


# ══════════════════════════════════════════════ NORMAL MODE ════

def render_normal():
    ticker_q = render_topbar()
    render_api_banner()

    if ticker_q:
        render_research(ticker_q, pfx="main_")
        return

    tabs = st.tabs(["Market Overview", "Watchlist", "Earnings",
                    "News Feed", "Thesis", "Portfolio", "Research"])
    view_fns_ordered = [
        view_market_overview, view_watchlist, view_earnings,
        view_news, view_thesis, view_portfolio, view_research,
    ]
    for tab, fn in zip(tabs, view_fns_ordered):
        with tab:
            fn(pfx="main_")


# ══════════════════════════════════════════════════ MAIN ════════

if st.session_state.multiview:
    render_multiview()
else:
    render_normal()
