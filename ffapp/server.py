"""
FF Tracker backend.
  - SQLite store (stocks, events, rank history, push subscriptions)
  - /api/ingest  : push new data in (token protected). Diffs events -> sends web push.
  - rank is recomputed on every ingest (continuous update)
Run:  uvicorn server:app --host 0.0.0.0 --port 8200
"""
from __future__ import annotations
import json, os, sqlite3, time, hmac
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")
DB = os.getenv("FF_DB", str(HERE / "ff.db"))
INGEST_TOKEN = os.getenv("FF_INGEST_TOKEN", "")
VAPID_PRIVATE = os.getenv("VAPID_PRIVATE_KEY", "")
VAPID_PUBLIC = os.getenv("VAPID_PUBLIC_KEY", "")
VAPID_SUB = os.getenv("VAPID_SUBJECT", "mailto:admin@example.com")

EVENT_TYPES = {"news", "order", "corp_action", "result", "result_date"}

def db() -> sqlite3.Connection:
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init() -> None:
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS stocks(
          symbol TEXT PRIMARY KEY, name TEXT, sector TEXT,
          price REAL, fair_value REAL,        -- valuation: price vs fair value
          momentum REAL,                      -- -100..100
          sentiment REAL,                     -- news sentiment -1..1
          result_score REAL,                  -- latest results quality 0..100
          rank INTEGER, prev_rank INTEGER, score REAL,
          extra TEXT DEFAULT '{}',
          in_universe INTEGER DEFAULT 1,      -- 0 = dropped out ("lost")
          dropped_at TEXT, updated TEXT);
        CREATE TABLE IF NOT EXISTS events(
          id TEXT PRIMARY KEY, type TEXT, symbol TEXT, title TEXT, detail TEXT,
          date TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS rank_history(ts REAL, symbol TEXT, rank INTEGER, score REAL);
        CREATE TABLE IF NOT EXISTS subs(endpoint TEXT PRIMARY KEY, data TEXT);
        """)
init()
with db() as _c:
    try: _c.execute("ALTER TABLE stocks ADD COLUMN extra TEXT DEFAULT '{}'")
    except sqlite3.OperationalError: pass

# ---------------------------------------------------------------- ranking
def valuation(price, fair):
    if not price or not fair: return None, "unknown"
    ratio = price / fair
    return ratio, ("cheap" if ratio < 0.85 else "fair" if ratio <= 1.15 else "expensive")

def compute_score(s: sqlite3.Row) -> float:
    """0..100. Weights are a first cut — tune as we improve."""
    ratio, _ = valuation(s["price"], s["fair_value"])
    val = 50 if ratio is None else max(0, min(100, 100 - (ratio - 0.6) * 125))  # 0.6x->100, 1.4x->0
    mom = 50 + (s["momentum"] or 0) / 2
    news = 50 + (s["sentiment"] or 0) * 50
    res = s["result_score"] if s["result_score"] is not None else 50
    return round(0.35 * val + 0.25 * mom + 0.15 * news + 0.25 * res, 2)

def recompute_ranks(c: sqlite3.Connection) -> None:
    now = time.time()
    rows = c.execute("SELECT * FROM stocks WHERE in_universe=1").fetchall()
    scored = sorted(((compute_score(r), r["symbol"]) for r in rows), reverse=True)
    for i, (sc, sym) in enumerate(scored, 1):
        c.execute("UPDATE stocks SET prev_rank=rank, rank=?, score=? WHERE symbol=?", (i, sc, sym))
        c.execute("INSERT INTO rank_history VALUES(?,?,?,?)", (now, sym, i, sc))

# ---------------------------------------------------------------- push
def push_all(title: str, body: str, url: str = "/") -> int:
    if not (VAPID_PRIVATE and VAPID_PUBLIC):
        return 0
    from pywebpush import webpush, WebPushException
    sent = 0
    with db() as c:
        for r in c.execute("SELECT endpoint,data FROM subs").fetchall():
            try:
                webpush(json.loads(r["data"]),
                        json.dumps({"title": title, "body": body, "url": url}),
                        vapid_private_key=VAPID_PRIVATE, vapid_claims={"sub": VAPID_SUB})
                sent += 1
            except WebPushException as e:
                if getattr(e.response, "status_code", 0) in (404, 410):
                    c.execute("DELETE FROM subs WHERE endpoint=?", (r["endpoint"],))
            except Exception:
                pass
    return sent

# ---------------------------------------------------------------- API
class Stock(BaseModel):
    symbol: str; name: str = ""; sector: str = ""
    price: float | None = None; fair_value: float | None = None
    momentum: float | None = None; sentiment: float | None = None
    result_score: float | None = None
    in_universe: bool = True
    extra: dict[str, Any] = {}
    update_only: bool = False   # don't add unknown symbols (e.g. PEAD list of ~2000 stocks)

class Event(BaseModel):
    id: str | None = None
    type: str; symbol: str = ""; title: str; detail: str = ""; date: str = ""

class Ingest(BaseModel):
    stocks: list[Stock] = []
    events: list[Event] = []

app = FastAPI(title="FF Tracker")

def auth(authorization: str | None):
    if not INGEST_TOKEN:
        raise HTTPException(503, "FF_INGEST_TOKEN not configured")
    tok = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(tok, INGEST_TOKEN):
        raise HTTPException(401, "bad token")

@app.post("/api/ingest")
def ingest(body: Ingest, authorization: str | None = Header(None)):
    auth(authorization)
    now = time.time(); stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    new_events, dropped = [], []
    with db() as c:
        for s in body.stocks:
            old = c.execute("SELECT in_universe FROM stocks WHERE symbol=?", (s.symbol,)).fetchone()
            if s.update_only and not old:
                continue
            if old and old["in_universe"] and not s.in_universe:
                dropped.append(s.symbol)
            c.execute("""INSERT INTO stocks(symbol,name,sector,price,fair_value,momentum,sentiment,
                         result_score,in_universe,dropped_at,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                         ON CONFLICT(symbol) DO UPDATE SET
                         name=COALESCE(NULLIF(excluded.name,''),name),
                         sector=COALESCE(NULLIF(excluded.sector,''),sector),
                         price=COALESCE(excluded.price,price), fair_value=COALESCE(excluded.fair_value,fair_value),
                         momentum=COALESCE(excluded.momentum,momentum), sentiment=COALESCE(excluded.sentiment,sentiment),
                         result_score=COALESCE(excluded.result_score,result_score),
                         in_universe=excluded.in_universe,
                         dropped_at=CASE WHEN excluded.in_universe=0 THEN COALESCE(dropped_at,excluded.updated) ELSE NULL END,
                         updated=excluded.updated""",
                      (s.symbol, s.name, s.sector, s.price, s.fair_value, s.momentum, s.sentiment,
                       s.result_score, int(s.in_universe), None if s.in_universe else stamp, stamp))
            if s.extra:
                cur = json.loads(c.execute("SELECT extra FROM stocks WHERE symbol=?", (s.symbol,)).fetchone()["extra"] or "{}")
                cur.update({k: v for k, v in s.extra.items() if v is not None})
                c.execute("UPDATE stocks SET extra=? WHERE symbol=?", (json.dumps(cur), s.symbol))
        for e in body.events:
            if e.type not in EVENT_TYPES:
                raise HTTPException(422, f"type must be one of {sorted(EVENT_TYPES)}")
            eid = e.id or f"{e.type}:{e.symbol}:{e.title}:{e.date}"
            if c.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?)",
                         (eid, e.type, e.symbol, e.title, e.detail, e.date, now)).rowcount:
                new_events.append(e)
        recompute_ranks(c)
    pushed = 0
    for e in new_events[:5]:
        pushed += push_all(f"{e.type.replace('_',' ').title()}: {e.symbol}".strip(": "), e.title)
    if len(new_events) > 5:
        push_all("FF Tracker", f"+{len(new_events)-5} more updates")
    for sym in dropped:
        push_all(f"Dropped from universe: {sym}", "Stock removed from the ranked list")
    return {"stocks": len(body.stocks), "new_events": len(new_events), "dropped": dropped, "pushed": pushed}

# ---------------------------------------------------------------- paste import
import re
def _cells(line):
    return [c.strip() for c in re.split(r"\t|\s{2,}|\|", line) if c.strip()]

def _num(x):
    try: return float(re.sub(r"[₹,%\s]", "", x))
    except Exception: return None

COLS = {  # header keyword -> stock field
    "symbol": ("symbol", "stock", "company", "name", "scrip"), "price": ("cmp", "ltp", "price"),
    "fair_value": ("fair", "intrinsic", "target"), "momentum": ("momentum", "mom"),
    "sentiment": ("sentiment",), "result_score": ("result", "score", "quality")}

class TextImport(BaseModel):
    kind: str            # master | news | order | corp_action | result | result_date
    text: str

@app.post("/api/import")
def import_text(body: TextImport, authorization: str | None = Header(None)):
    """Parse pasted table text from a site page. Heuristic: first row = headers."""
    lines = [l for l in body.text.splitlines() if l.strip()]
    if body.kind not in ("master", "pead", "buyback", "demerger", "orders", "updates", "orderbook") and len(lines) < 2: raise HTTPException(422, "need a header row and at least one data row")
    from parsers import PARSERS
    if body.kind in PARSERS:
        data = PARSERS[body.kind](body.text)
        if not data["stocks"] and not data["events"]:
            raise HTTPException(422, f"could not find any {body.kind} cards in the pasted text")
        return ingest(Ingest(**data), authorization)
    head = [h.lower() for h in _cells(lines[0])]
    rows = [_cells(l) for l in lines[1:]]
    def col(keys):
        for i, h in enumerate(head):
            if any(k in h for k in keys): return i
    out = Ingest()
    if body.kind == "master":
        idx = {f: col(k) for f, k in COLS.items()}
        if idx["symbol"] is None: raise HTTPException(422, f"no symbol/stock column in headers {head}")
        for r in rows:
            g = lambda f: _num(r[idx[f]]) if idx[f] is not None and idx[f] < len(r) else None
            out.stocks.append(Stock(symbol=r[idx["symbol"]].upper().split()[0], name=r[idx["symbol"]],
                price=g("price"), fair_value=g("fair_value"), momentum=g("momentum"),
                sentiment=g("sentiment"), result_score=g("result_score")))
    else:
        si = col(COLS["symbol"]) or 0
        for r in rows:
            d = next((c for c in r if re.search(r"\d{4}-\d{2}-\d{2}|\d{1,2}[-/ ][A-Za-z]{3}[-/ ]\d{2,4}|\d{1,2}/\d{1,2}/\d{2,4}", c)), "")
            rest = [c for i, c in enumerate(r) if i != si and c != d]
            out.events.append(Event(type=body.kind, symbol=r[si].upper().split()[0],
                title=" · ".join(rest[:3]) or r[si], detail=" · ".join(rest[3:]), date=d))
    return ingest(out, authorization)

@app.get("/api/stocks")
def stocks(view: str = "rank"):
    with db() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM stocks").fetchall()]
    for r in rows:
        r["extra"] = json.loads(r.get("extra") or "{}")
        r["ratio"], r["valuation"] = valuation(r["price"], r["fair_value"])
        r["move"] = (r["prev_rank"] - r["rank"]) if r["rank"] and r["prev_rank"] else 0
    live = [r for r in rows if r["in_universe"]]
    if view == "lost":
        return sorted([r for r in rows if not r["in_universe"]], key=lambda r: r["dropped_at"] or "", reverse=True)
    if view in ("cheap", "fair", "expensive"):
        live = [r for r in live if r["valuation"] == view]
        return sorted(live, key=lambda r: r["ratio"] or 9)
    if view == "momentum":
        return sorted(live, key=lambda r: r["momentum"] or -999, reverse=True)
    return sorted(live, key=lambda r: r["rank"] or 9999)

@app.get("/api/events")
def events(type: str = "", limit: int = 100, upcoming: bool = False):
    q, a = "SELECT * FROM events", []
    w = []
    if type: w.append("type=?"); a.append(type)
    if upcoming: w.append("date>=date('now')")
    if w: q += " WHERE " + " AND ".join(w)
    q += " ORDER BY " + ("date ASC" if upcoming else "created DESC") + " LIMIT ?"
    with db() as c:
        return [dict(r) for r in c.execute(q, a + [limit]).fetchall()]

@app.get("/api/push/key")
def push_key():
    return {"key": VAPID_PUBLIC, "enabled": bool(VAPID_PUBLIC and VAPID_PRIVATE)}

@app.post("/api/push/subscribe")
def subscribe(sub: dict[str, Any]):
    if "endpoint" not in sub: raise HTTPException(422, "no endpoint")
    with db() as c:
        c.execute("INSERT OR REPLACE INTO subs VALUES(?,?)", (sub["endpoint"], json.dumps(sub)))
    return {"ok": True}

@app.post("/api/push/test")
def push_test(authorization: str | None = Header(None)):
    auth(authorization)
    return {"sent": push_all("FF Tracker", "Test notification works 🎉")}

@app.get("/")
def index(): return FileResponse(HERE / "static" / "index.html")
app.mount("/", StaticFiles(directory=HERE / "static"), name="static")

if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=8200)
