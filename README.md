# 📈 Investing Terminal

A dark-themed Streamlit investing terminal powered by the [Finnhub](https://finnhub.io) free-tier API.

## Features

| Tab | What it does |
|---|---|
| 🌍 Market Overview | Index proxies (SPY/QQQ/IWM/VIXY/IEF/UUP), sector ETF performance grid, market headlines |
| 👁 Watchlist | Add/remove positions, live prices, P&L color-coded green/red, persisted to `watchlist.json` |
| 📅 Earnings | Real Finnhub earnings calendar, EPS estimate vs actual + surprise, date-range & watchlist filters |
| 📰 News Feed | Company news for watchlist symbols with source, timestamp, article links, keyword filter |
| 🧠 Thesis Dashboard | Group positions by thesis, track status (Forming/Active/Validating/Invalidated), kill switches, notes |
| 💼 Portfolio | Total value, P&L, return %, long/short/net/gross exposure, weighted beta, 1D return |

> **Note:** Finnhub's free tier can't quote raw indices (^GSPC, ^VIX, …), so liquid ETF proxies are used on the Market Overview tab.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export FINNHUB_API_KEY="your_key_here"   # free key from https://finnhub.io/register
streamlit run app.py
```

If no key is set, the app starts anyway and lets you paste a key in the sidebar.

## Deploy to Streamlit Cloud

1. Push this repo to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) → **New app** → pick this repo, branch `main`, file `app.py`.
3. In the app's **Settings → Secrets**, add:
   ```toml
   FINNHUB_API_KEY = "your_key_here"
   ```
4. Deploy. The key is read from secrets — nothing is hardcoded.

> ⚠️ On Streamlit Cloud the filesystem is ephemeral: `watchlist.json` resets on every redeploy/restart. For durable persistence, swap `storage.py` for a hosted store (e.g. Supabase, gist, S3).

## Rate limits

Free tier = 60 API calls/minute. Quotes are cached 60 s, news 5 min, earnings 30 min, betas/profiles 1 h. Use the sidebar **Refresh data** button to force a refetch.
