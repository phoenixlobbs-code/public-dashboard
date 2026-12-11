"""Pipeline: fetch -> dedupe vs existing feed -> Claude classify -> merge -> data/feed.json -> push."""
import argparse, json, os, time
from .ingest import fetch_all, dedupe
from . import classify as C, push

FEED = "newsdesk/data/feed.json"
KEEP_DAYS, MAX_ITEMS = 7, 2000

def load(path=FEED):
    d = json.load(open(path)) if os.path.exists(path) else {}
    return d.get("items", []), d.get("seen", [])

def run(fetcher=fetch_all, classifier=C.classify, path=FEED, max_new=60, do_push=True):
    old, seen = load(path)
    fresh = dedupe(fetcher(), set(seen) | {o["id"] for o in old}, [o.get("_nt", "") for o in old])[:max_new]
    new = []
    if fresh:
        labels = classifier(fresh)
        from .ingest import norm_title
        for it in fresh:
            l = labels.get(it["id"])
            if not l or not l["relevant"]: continue
            new.append({**{k: it[k] for k in ("id", "title", "url", "source", "published")},
                        **{k: l[k] for k in ("category", "sentiment", "impact", "highlight", "tickers")},
                        "sectors": l.get("sectors", []), "_nt": norm_title(it["title"])})
    cutoff = time.time() - KEEP_DAYS * 86400
    items = sorted([i for i in new + old if i["published"] > cutoff], key=lambda x: -x["published"])[:MAX_ITEMS]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    seen = ([i["id"] for i in fresh] + seen)[:5000]   # includes irrelevant ones, so we never re-pay for them
    json.dump({"updated": int(time.time()), "items": items, "seen": seen}, open(path, "w"), ensure_ascii=False)
    if do_push and new: push.notify(new)
    return len(fresh), len(new)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--check-feeds", action="store_true"); a = ap.parse_args()
    if a.check_feeds:
        from .sources import FEEDS; from .ingest import fetch_one
        for n, u in FEEDS.items(): print(f"{len(fetch_one(n, u)):4d}  {n}")
    else:
        print("fetched/new-relevant:", run())
