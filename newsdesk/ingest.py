import hashlib, re, time, calendar
from concurrent.futures import ThreadPoolExecutor
import feedparser
from .sources import FEEDS

def _clean(s): return re.sub(r"<[^>]+>|\s+", " ", s or "").strip()

def norm_title(t): return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()

def item_id(url): return hashlib.sha1(url.split("?")[0].encode()).hexdigest()[:16]

def fetch_one(name, url):
    try:
        d = feedparser.parse(url, agent="Mozilla/5.0 newsdesk")
    except Exception:
        return []
    out = []
    for e in d.entries:
        link = e.get("link")
        if not link or not e.get("title"): continue
        ts = e.get("published_parsed") or e.get("updated_parsed")
        out.append({
            "id": item_id(link), "title": _clean(e["title"]), "summary": _clean(e.get("summary"))[:600],
            "url": link, "source": name,
            "published": calendar.timegm(ts) if ts else int(time.time()),
        })
    return out

def fetch_all(feeds=FEEDS):
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(lambda kv: fetch_one(*kv), feeds.items()))
    return [i for r in results for i in r]

def dedupe(items, seen_ids=(), seen_titles=()):
    """Drop already-seen ids and near-identical headlines syndicated across sites."""
    ids, titles, out = set(seen_ids), set(seen_titles), []
    for i in sorted(items, key=lambda x: -x["published"]):
        nt = norm_title(i["title"])
        if i["id"] in ids or nt in titles: continue
        ids.add(i["id"]); titles.add(nt); out.append(i)
    return out
