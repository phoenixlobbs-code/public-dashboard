"""
Parsers for text copied from financiallyfree.in tool pages (phone: long-press > Select all > Copy).
Layout-tolerant: works on the sequence of non-empty lines. Built from screenshots, so tune with real pastes.
"""
import re

SYM = re.compile(r"^[A-Z][A-Z0-9&.\-]{1,19}$")
DATE = re.compile(r"(\d{1,2})\s+([A-Za-z]{3,5})\.?\s+(\d{4})")
MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}

def num(x):
    if x is None: return None
    m = re.search(r"-?[\d,]*\.?\d+", x.replace("−", "-").replace("₹", ""))
    return float(m.group().replace(",", "")) if m else None

def iso(s):
    m = DATE.search(s or "")
    if not m: return ""
    mo = MON.get(m.group(2)[:3].lower())
    return f"{m.group(3)}-{mo:02d}-{int(m.group(1)):02d}" if mo else ""

def lines(text):
    return [l.strip() for l in text.splitlines() if l.strip()]

def after(block, label, nth=0):
    """value on the line after an exact (case-insens.) label line"""
    hits = [i for i, l in enumerate(block) if l.lower().rstrip(":") == label.lower()]
    return block[hits[nth] + 1] if len(hits) > nth and hits[nth] + 1 < len(block) else None

def master(text):
    L = lines(text); out = []
    starts = [i for i, l in enumerate(L) if l in ("ACTIVE", "INACTIVE", "EXITED", "REMOVED", "CLOSED")]
    for n, a in enumerate(starts):
        p = next((j for j in range(a - 1, max(a - 8, -1), -1) if L[j].startswith("₹")), None)
        if p is None or p < 1 or a < 1: continue
        end = starts[n + 1] - 4 if n + 1 < len(starts) else len(L)
        blk = L[a:end]
        sym, name, status = L[a - 1], L[p - 1], L[a]
        if not SYM.match(sym): continue
        grade = next((x for x in blk[1:4] if x.lower() in ("poor", "good", "average", "excellent", "not graded", "weak", "strong")), None)
        dma = sum(1 for i, l in enumerate(blk) if l.strip() == "✓" or l.startswith("✓"))
        w = next((i for i, l in enumerate(blk) if l.upper().startswith("52W")), None)
        lo = hi = None
        if w is not None:
            nums = [num(x) for x in [re.sub(r'^52W\s*', '', blk[w], flags=re.I)] + blk[w + 1:w + 4] if num(x) is not None]
            if len(nums) >= 2: lo, hi = nums[0], nums[1]
        price = num(L[p]); base = num(after(blk, "Base"))
        mom = (dma - 2) * 50 if dma or any("✗" in l for l in blk) else None
        out.append({"symbol": sym, "name": name, "price": price, "in_universe": status == "ACTIVE",
            "fair_value": round(price * (1 + base / 100), 2) if price and base is not None else None,
            "momentum": mom, "sentiment": {"poor": -0.6, "weak": -0.4, "average": 0, "good": 0.5, "strong": 0.7, "excellent": 0.9}.get((grade or "").lower(), 0),
            "extra": {"day_change": num(L[p + 1]) if p + 1 < len(L) else None, "ai_grade": grade, "base_upside": base,
                      "bull_upside": num(after(blk, "Bull")), "bear_upside": num(after(blk, "Bear")), "dma_above": dma,
                      "w52_low": lo, "w52_high": hi}})
    return {"stocks": out, "events": []}

def pead(text):
    L = lines(text); stocks, events = [], []
    starts = [i for i, l in enumerate(L) if re.match(r"Result\s+\d{1,2}\s+\w+\s+\d{4}", l)]
    for n, i in enumerate(starts):
        j = next((k for k in range(i - 1, max(i - 5, -1), -1) if SYM.match(L[k])), None)
        if j is None or j < 1: continue
        nxt = next((k for k in range(starts[n + 1] - 1, max(starts[n + 1] - 5, 0), -1) if SYM.match(L[k])), len(L)) - 1 if n + 1 < len(starts) else len(L)
        blk = L[i:nxt]; sym, name = L[j], L[j - 1]
        score = next((num(blk[k + 1]) for k, l in enumerate(blk) if l.upper() == "PEAD" and k + 1 < len(blk)), None)
        d = iso(L[i])
        ex = {"pead": score, "result_date": d, "returns": num(after(blk, "Returns")), "daily": num(after(blk, "Daily")),
              "fwd_pe": num(after(blk, "Fwd PE")), "rs_rating": num(after(blk, "RS Rating")), "sales_yoy": num(after(blk, "Sales YoY")),
              "np_yoy": num(after(blk, "NP YoY")), "roce": num(after(blk, "ROCE")), "debt_equity": num(after(blk, "Debt/Equity"))}
        stocks.append({"symbol": sym, "name": name, "result_score": score, "extra": ex, "update_only": True})
        events.append({"type": "result", "symbol": sym, "date": d,
                       "title": f"{name}: PEAD {score:g}" if score is not None else f"{name}: results out",
                       "detail": f"Sales YoY {ex['sales_yoy']}% · NP YoY {ex['np_yoy']}% · Fwd PE {ex['fwd_pe']}"})
    return {"stocks": stocks, "events": events}

def _corp(text, kind):
    L = lines(text); events = []
    starts = [i for i, l in enumerate(L) if re.match(r"^NSE\s+\S+", l)]
    for n, i in enumerate(starts):
        sym = L[i].split()[1]; name = L[i - 1] if i else sym
        blk = L[i + 1:(starts[n + 1] - 1) if n + 1 < len(starts) else len(L)]
        if kind == "buyback":
            ann, last, price, prem, rec = (after(blk, k) for k in ("Announced", "Last day to buy", "Buyback price", "Premium", "Record date"))
            if not price and not ann: continue
            events.append({"type": "corp_action", "symbol": sym, "date": iso(last) or iso(ann),
                "title": f"{name}: buyback" + (f" @ ₹{num(price):g}" if num(price) else "") + (f" ({prem} premium)" if prem else ""),
                "detail": " · ".join(x for x in (f"announced {ann}" if ann else "", f"record {rec}" if rec and rec != "—" else "", f"last day to buy {last}" if last else "") if x),
                "id": f"buyback:{sym}:{iso(ann)}"})
        else:
            stage = next((l for l in blk if re.search(r"approved|listed|record|pending|effective|completed", l, re.I) and len(l) < 40
                          and not re.match(r"^(board approval|nclt approval|record date|listing date)$", l, re.I)), "")
            b, nc, rc, ls = (after(blk, k) for k in ("Board approval", "NCLT approval", "Record date", "Listing date"))
            events.append({"type": "corp_action", "symbol": sym, "date": iso(ls) or iso(rc) or iso(nc) or iso(b),
                "title": f"{name}: demerger – {stage or 'update'}",
                "detail": f"board {b or '—'} · NCLT {nc or '—'} · record {rc or '—'} · listing {ls or '—'}",
                "id": f"demerger:{sym}:{stage}:{iso(b)}:{iso(nc)}:{iso(rc)}:{iso(ls)}"})
    return {"stocks": [], "events": events}

def orders(text):
    L = lines(text); ev = []
    st = [i for i, l in enumerate(L) if re.match(r"^\d{1,2}\s+\w{3,4}\s+\d{4}\s*·\s*Mcap", l)]
    for n, i in enumerate(st):
        if i < 1: continue
        name = L[i - 1]; blk = L[i + 1:(st[n + 1] - 1) if n + 1 < len(st) else len(L)]
        client = blk[0] if blk else ""
        amt = next((l for l in blk if l.startswith("₹")), "")
        pct = next((l for l in blk if re.match(r"^[\d.,]+%$", l)), "")
        mv = " ".join(l for l in blk if re.match(r"^(1D|3D|5D)\b", l))
        ev.append({"type": "order", "symbol": name, "date": iso(L[i]),
                   "title": f"{name}: order {amt.split('·')[0].strip()} – {client}"[:200],
                   "detail": f"{pct} of revenue · {mv}".strip(" ·"), "id": f"order:{name}:{iso(L[i])}:{client}:{amt}"})
    return {"stocks": [], "events": ev}

def updates(text):
    L = lines(text); ev = []
    st = [i for i, l in enumerate(L) if re.match(r"^\d{1,2}\s+\w{3,4}\s+\d{4},\s*\d{1,2}:\d{2}", l)]
    for n, i in enumerate(st):
        if i < 1: continue
        corp = re.compile(r"(Limited|Ltd\.?)$", re.I)
        name = L[i - 1] if corp.search(L[i - 1]) or i < 2 else L[i - 2]
        tag = "" if name == L[i - 1] else L[i - 1]
        blk = L[i + 1:(st[n + 1] - 2) if n + 1 < len(st) else len(L)]
        body = []
        for l in blk:
            if re.match(r"^(1D|3D|5D)\b", l) or l in ("—", "PDF"): break
            body.append(l)
        ev.append({"type": "news", "symbol": name, "date": iso(L[i]),
                   "title": f"{name}: " + (f"[{tag}] " if tag else "") + (" ".join(body)[:150] or "update"),
                   "detail": L[i], "id": f"update:{name}:{L[i]}"})
    return {"stocks": [], "events": ev}

def orderbook(text):
    L = lines(text); ev = []; stocks = []
    st = [i for i, l in enumerate(L) if re.match(r"^NSE:\s*\S+", l)]
    for n, i in enumerate(st):
        if i < 2: continue
        sym = re.match(r"^NSE:\s*(\S+)", L[i]).group(1); name = L[i - 2] if re.match(r"^[+-]?\d+%$", L[i - 1]) else L[i - 1]
        blk = L[i + 1:(st[n + 1] - 2) if n + 1 < len(st) else len(L)]
        ob, rev, br = after(blk, "Order book"), after(blk, "Revenue"), after(blk, "Book ÷ Rev")
        growth = next((l for l in L[max(i - 3, 0):i + 3] if re.match(r"^[+-]?\d+%$", l)), None)
        upd = next((iso(l) for l in blk if "Updated" in l), "")
        stocks.append({"symbol": sym, "name": name, "update_only": True,
                       "extra": {"order_book_cr": num(ob), "orderbook_growth_1y": num(growth), "book_to_rev": num(br)}})
        ev.append({"type": "order", "symbol": sym, "date": upd, "title": f"{name}: order book {ob} ({growth} 1Y, {br} revenue)",
                   "detail": f"revenue {rev}", "id": f"orderbook:{sym}:{upd}:{ob}"})
    return {"stocks": stocks, "events": ev}

PARSERS = {"orders": orders, "updates": updates, "orderbook": orderbook, "master": master, "pead": pead, "buyback": lambda t: _corp(t, "buyback"), "demerger": lambda t: _corp(t, "demerger")}
