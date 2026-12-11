# newsdesk - Indian stock news aggregator + Claude tagging

RSS (ET, Moneycontrol, Mint, BS, BusinessLine, Google News queries) -> dedupe -> Claude (category, good/bad/neutral,
impact 1-5, 20-word highlight, NSE tickers) -> `data/feed.json` -> Expo app (+ optional push for impact>=4).

## Setup
1. Repo secret `ANTHROPIC_API_KEY` (Settings > Secrets > Actions). Workflow `.github/workflows/newsdesk.yml` is the trigger:
   every 15 min on market hours, or "Run workflow" manually. Model defaults to Haiku (`NEWSDESK_MODEL` to change).
2. Local run: `pip install -r newsdesk/requirements.txt && python -m newsdesk.run` ; `--check-feeds` shows which feeds are alive.
3. App: `cd newsdesk/app && npm i && npx expo start` (scan with Expo Go). Set `FEED_URL` in App.js.
