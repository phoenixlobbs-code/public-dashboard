"""Expo push notifications for high-impact items. Tokens live in data/tokens.json (list of ExponentPushToken[...])."""
import json, os
import httpx

def notify(items, tokens_path="newsdesk/data/tokens.json", min_impact=4):
    if not os.path.exists(tokens_path): return 0
    tokens = json.load(open(tokens_path))
    hot = [i for i in items if i["impact"] >= min_impact and i["sentiment"] != "neutral"][:5]
    msgs = [{"to": t, "title": f"{'🟢' if i['sentiment']=='good' else '🔴'} {', '.join(i['tickers']) or i['category']}",
             "body": i["highlight"], "data": {"url": i["url"]}} for i in hot for t in tokens]
    for s in range(0, len(msgs), 100):
        httpx.post("https://exp.host/--/api/v2/push/send", json=msgs[s:s + 100], timeout=20)
    return len(msgs)
