"""RSS sources. Edit freely - a dead feed is skipped, never fatal.
NOTE: these URLs were written from memory; run `python -m newsdesk.run --check-feeds` to see which are alive."""

FEEDS = {
    "Economic Times - Stocks": "https://economictimes.indiatimes.com/markets/stocks/news/rssfeeds/2146842.cms",
    "Economic Times - Markets": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "Moneycontrol - Latest": "https://www.moneycontrol.com/rss/latestnews.xml",
    "Moneycontrol - Market Reports": "https://www.moneycontrol.com/rss/marketreports.xml",
    "Moneycontrol - Business": "https://www.moneycontrol.com/rss/business.xml",
    "Livemint - Markets": "https://www.livemint.com/rss/markets",
    "Business Standard - Markets": "https://www.business-standard.com/rss/markets-106.rss",
    "BusinessLine - Markets": "https://www.thehindubusinessline.com/markets/feeder/default.rss",
    # Google News as a catch-all for exchange filings / orders / results headlines
    "GNews - Order wins": "https://news.google.com/rss/search?q=%22bags+order%22+OR+%22order+win%22+NSE+OR+BSE&hl=en-IN&gl=IN&ceid=IN:en",
    "GNews - Results": "https://news.google.com/rss/search?q=Q2+OR+Q3+OR+Q4+results+net+profit+NSE&hl=en-IN&gl=IN&ceid=IN:en",
    "GNews - Govt/Regulator": "https://news.google.com/rss/search?q=SEBI+OR+RBI+OR+%22Union+Cabinet%22+stocks&hl=en-IN&gl=IN&ceid=IN:en",
}
