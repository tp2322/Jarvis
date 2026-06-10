Build me a full Streamlit investing terminal using Claude Code + sandbox.

REQUIREMENTS:
1. Real Finnhub API integration (free tier is fine for now, I'll get an API key)
2. Dark theme matching a professional trading terminal
3. All features working with real data in the sandbox before I deploy

FEATURES:
1. **Market Overview Page:**
   - Key indices (S&P 500, Nasdaq, Russell, VIX, 10Y Yield, Dollar Index)
   - Sector performance grid
   - Latest market headlines

2. **Watchlist Page:**
   - Add/remove positions via sidebar form
   - Columns: Symbol, Entry Price, Current Price, Shares, P&L, P&L %, Thesis, Status, Notes
   - Color-code by P&L (green/red)
   - Save watchlist to JSON (persistent across sessions)
   - Quick delete button per position

3. **Earnings Calendar:**
   - Pull real earnings dates from Finnhub
   - Show upcoming earnings for my watchlist symbols
   - Display EPS estimates vs actuals
   - Filter by date range

4. **News Feed:**
   - Real-time news for watchlist symbols
   - Display headline, source, timestamp
   - Link to full article
   - Filter by keyword

5. **Thesis Dashboard:**
   - Group positions by thesis (e.g., "AI Power Infrastructure", "Memory Supercycle", "Wafer Scarcity")
   - Show thesis status (Forming, Active, Validating, Invalidated)
   - List kill switches per thesis
   - Quick thesis notes

6. **Portfolio Summary:**
   - Total portfolio value, P&L, return %
   - Long exposure, short exposure, net exposure
   - Portfolio beta
   - 1D return

TECHNICAL:
- Streamlit for the UI
- Finnhub API for real-time data (free tier)
- Dark theme (use Streamlit's config or custom CSS)
- Watchlist stored as JSON file in app directory (auto-saves)
- All pages as tabs within Streamlit app
- Real data — test with actual market prices

TESTING IN SANDBOX:
- Build the full app
- Test each tab with real Finnhub data
- Make sure watchlist add/remove works
- Verify earnings calendar populates correctly
- Check that news feed pulls real articles
- Run it in the sandbox so I can see it working

DEPLOYMENT NOTES:
- Include instructions for deploying to Streamlit Cloud
- Use environment variable for Finnhub API key (I'll set this up in Streamlit Cloud dashboard)
- No API key hardcoded in the app

START BUILDING NOW and iterate until it's fully working in the sandbox.