"""Claude classification. One batched call per ~15 headlines, forced tool-use => guaranteed JSON schema."""
import json, os
import anthropic

MODEL = os.environ.get("NEWSDESK_MODEL", "claude-haiku-5-5")  # cheap + fast; use claude-sonnet-5-5 for higher accuracy

CATEGORIES = ["order_win", "corporate_action", "quarterly_results", "macro", "sector", "govt_policy",
              "management_change", "mna_deal", "fundraise_ipo", "regulatory_legal", "analyst_rating", "other"]

TOOL = {
    "name": "submit_classifications",
    "description": "Submit classification for every news item.",
    "input_schema": {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "required": ["id", "relevant", "category", "sentiment", "impact", "highlight", "tickers"],
        "properties": {
            "id": {"type": "string"},
            "relevant": {"type": "boolean", "description": "False if not about Indian listed stocks/markets/economy (sports, lifestyle, foreign-only news)."},
            "category": {"type": "string", "enum": CATEGORIES},
            "sentiment": {"type": "string", "enum": ["good", "bad", "neutral"], "description": "From the viewpoint of a shareholder of the named stocks (or the broad market for macro)."},
            "impact": {"type": "integer", "minimum": 1, "maximum": 5, "description": "Likely price relevance. 5 = large order/guidance cut/major regulatory action; 1 = noise."},
            "highlight": {"type": "string", "description": "<=20 words. Concrete numbers (Rs crore, % growth, order size) when present. No fluff."},
            "tickers": {"type": "array", "items": {"type": "string"}, "description": "NSE symbols, uppercase. Only if confident; else []."},
            "sectors": {"type": "array", "items": {"type": "string"}},
        }}}}},
}

SYSTEM = f"""You classify Indian stock-market news for retail investors.
Categories: {', '.join(CATEGORIES)}.
- order_win: company wins/bags orders, contracts, LoIs. corporate_action: dividend, bonus, split, buyback, rights, demerger, record dates.
- quarterly_results: earnings, profit/revenue, guidance. macro: RBI, inflation, GDP, FII/DII flows, crude, rupee, global cues.
- sector: industry-wide news. govt_policy: ministry/cabinet/SEBI/tax/PLI/tariff decisions affecting stocks.
Sentiment is about the likely effect on the stock(s)/market, NOT the tone of the words. Use 'neutral' when unclear or priced-in.
Never invent numbers or tickers that are not supported by the text. Classify EVERY item id given."""

def classify(items, client=None, batch=15):
    client = client or anthropic.Anthropic()
    out = {}
    for s in range(0, len(items), batch):
        chunk = items[s:s + batch]
        payload = [{"id": i["id"], "title": i["title"], "summary": i["summary"], "source": i["source"]} for i in chunk]
        resp = client.messages.create(
            model=MODEL, max_tokens=4000, system=SYSTEM,
            tools=[TOOL], tool_choice={"type": "tool", "name": TOOL["name"]},
            messages=[{"role": "user", "content": "Classify these:\n" + json.dumps(payload, ensure_ascii=False)}],
        )
        for b in resp.content:
            if b.type == "tool_use":
                for r in b.input.get("items", []):
                    out[r["id"]] = r
    return out
