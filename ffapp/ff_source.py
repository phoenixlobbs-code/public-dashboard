"""
Connector for financiallyfree.in  —  NOT IMPLEMENTED YET (needs your input).

I couldn't reach the site from the build sandbox, so I don't know its pages/API.
To finish: open financiallyfree.in in your browser > DevTools > Network, find the JSON
requests behind the Rank / Valuation / Orders / Corp-actions / Results pages, and fill in fetch().
Authenticate with YOUR session cookie via env FF_COOKIE (never commit it).

fetch() must return {"stocks":[...], "events":[...]} in the shape ingest_client.SAMPLE shows.
"""
import os

def fetch() -> dict:
    cookie = os.getenv("FF_COOKIE")
    if not cookie:
        raise SystemExit("Set FF_COOKIE (your logged-in session cookie) first.")
    raise NotImplementedError("Fill in endpoints for financiallyfree.in — see docstring.")
