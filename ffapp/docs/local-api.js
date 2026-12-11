/* Serverless mode: replaces the /api/* backend with code running inside the phone's browser.
   Data lives in localStorage on this device only. Ports parsers.py + server.py ranking logic. */
(() => {
const KEY = "ffData";
const load = () => JSON.parse(localStorage[KEY] || '{"stocks":{},"events":[]}');
const save = d => localStorage[KEY] = JSON.stringify(d);
const num = x => { if (x == null) return null; const m = String(x).replace(/−/g, "-").replace(/₹/g, "").match(/-?[\d,]*\.?\d+/); return m ? parseFloat(m[0].replace(/,/g, "")) : null };
const MON = {jan:1,feb:2,mar:3,apr:4,may:5,jun:6,jul:7,aug:8,sep:9,oct:10,nov:11,dec:12};
const iso = s => { const m = (s || "").match(/(\d{1,2})\s+([A-Za-z]{3,5})\.?\s+(\d{4})/); if (!m) return ""; const mo = MON[m[2].slice(0,3).toLowerCase()]; return mo ? `${m[3]}-${String(mo).padStart(2,"0")}-${String(+m[1]).padStart(2,"0")}` : "" };
const lines = t => t.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
const after = (b, label, n = 0) => { const h = []; b.forEach((l, i) => { if (l.toLowerCase().replace(/:$/, "") === label.toLowerCase()) h.push(i) }); return h.length > n && h[n] + 1 < b.length ? b[h[n] + 1] : null };
const SYM = /^[A-Z][A-Z0-9&.\-]{1,19}$/;
const idx = (L, re) => { const o = []; L.forEach((l, i) => { if (re.test(l)) o.push(i) }); return o };

function master(t) { const L = lines(t), out = []; const S = ["ACTIVE","INACTIVE","EXITED","REMOVED","CLOSED"];
  const starts = []; L.forEach((l, i) => { if (S.includes(l)) starts.push(i) });
  starts.forEach((a, n) => { let p = null; for (let j = a - 1; j > Math.max(a - 8, -1); j--) { if (L[j].startsWith("₹")) { p = j; break } }
    if (p === null || p < 1 || a < 1) return;
    const end = n + 1 < starts.length ? starts[n + 1] - 4 : L.length, blk = L.slice(a, end);
    const sym = L[a - 1], name = L[p - 1], status = L[a]; if (!SYM.test(sym)) return;
    const grades = ["poor","good","average","excellent","not graded","weak","strong"];
    const grade = blk.slice(1, 4).find(x => grades.includes(x.toLowerCase())) || null;
    const dma = blk.filter(l => l.startsWith("✓")).length;
    const w = blk.findIndex(l => l.toUpperCase().startsWith("52W")); let lo = null, hi = null;
    if (w >= 0) { const nums = [blk[w].replace(/^52W\s*/i, ""), ...blk.slice(w + 1, w + 4)].map(num).filter(x => x !== null); if (nums.length >= 2) { lo = nums[0]; hi = nums[1] } }
    const price = num(L[p]), base = num(after(blk, "Base"));
    const mom = (dma || blk.some(l => l.includes("✗"))) ? (dma - 2) * 50 : null;
    out.push({ symbol: sym, name, price, in_universe: status === "ACTIVE", fair_value: price && base != null ? +(price * (1 + base / 100)).toFixed(2) : null,
      momentum: mom, sentiment: ({poor:-.6,weak:-.4,average:0,good:.5,strong:.7,excellent:.9})[(grade || "").toLowerCase()] || 0,
      extra: { day_change: p + 1 < L.length ? num(L[p + 1]) : null, ai_grade: grade, base_upside: base, bull_upside: num(after(blk, "Bull")), bear_upside: num(after(blk, "Bear")), dma_above: dma, w52_low: lo, w52_high: hi } }) });
  return { stocks: out, events: [] } }

function pead(t) { const L = lines(t), stocks = [], events = []; const st = idx(L, /^Result\s+\d{1,2}\s+\w+\s+\d{4}/);
  st.forEach((i, n) => { let j = null; for (let k = i - 1; k > Math.max(i - 5, -1); k--) { if (SYM.test(L[k])) { j = k; break } }
    if (j === null || j < 1) return;
    let nxt = L.length; if (n + 1 < st.length) { let q = null; for (let k = st[n + 1] - 1; k > Math.max(st[n + 1] - 5, 0); k--) { if (SYM.test(L[k])) { q = k; break } } nxt = (q === null ? L.length : q) - 1 }
    const blk = L.slice(i, nxt), sym = L[j], name = L[j - 1];
    const pk = blk.findIndex(l => l.toUpperCase() === "PEAD"); const score = pk >= 0 && pk + 1 < blk.length ? num(blk[pk + 1]) : null; const d = iso(L[i]);
    const ex = { pead: score, result_date: d, returns: num(after(blk, "Returns")), daily: num(after(blk, "Daily")), fwd_pe: num(after(blk, "Fwd PE")), rs_rating: num(after(blk, "RS Rating")),
      sales_yoy: num(after(blk, "Sales YoY")), np_yoy: num(after(blk, "NP YoY")), roce: num(after(blk, "ROCE")), debt_equity: num(after(blk, "Debt/Equity")) };
    stocks.push({ symbol: sym, name, result_score: score, extra: ex, update_only: true });
    events.push({ type: "result", symbol: sym, date: d, title: score != null ? `${name}: PEAD ${score}` : `${name}: results out`, detail: `Sales YoY ${ex.sales_yoy}% · NP YoY ${ex.np_yoy}% · Fwd PE ${ex.fwd_pe}` }) });
  return { stocks, events } }

function corp(t, kind) { const L = lines(t), events = []; const st = idx(L, /^NSE\s+\S+/);
  st.forEach((i, n) => { const sym = L[i].split(/\s+/)[1], name = i ? L[i - 1] : sym; const blk = L.slice(i + 1, n + 1 < st.length ? st[n + 1] - 1 : L.length);
    if (kind === "buyback") { const [ann, last, price, prem, rec] = ["Announced","Last day to buy","Buyback price","Premium","Record date"].map(k => after(blk, k)); if (!price && !ann) return;
      events.push({ type: "corp_action", symbol: sym, date: iso(last) || iso(ann), title: `${name}: buyback` + (num(price) ? ` @ ₹${num(price)}` : "") + (prem ? ` (${prem} premium)` : ""),
        detail: [ann ? `announced ${ann}` : "", rec && rec !== "—" ? `record ${rec}` : "", last ? `last day to buy ${last}` : ""].filter(Boolean).join(" · "), id: `buyback:${sym}:${iso(ann)}` }) }
    else { const stage = blk.find(l => /approved|listed|record|pending|effective|completed/i.test(l) && l.length < 40 && !/^(board approval|nclt approval|record date|listing date)$/i.test(l)) || "";
      const [b, nc, rc, ls] = ["Board approval","NCLT approval","Record date","Listing date"].map(k => after(blk, k));
      events.push({ type: "corp_action", symbol: sym, date: iso(ls) || iso(rc) || iso(nc) || iso(b), title: `${name}: demerger – ${stage || "update"}`,
        detail: `board ${b || "—"} · NCLT ${nc || "—"} · record ${rc || "—"} · listing ${ls || "—"}`, id: `demerger:${sym}:${stage}:${iso(b)}:${iso(nc)}:${iso(rc)}:${iso(ls)}` }) } });
  return { stocks: [], events } }

function orders(t) { const L = lines(t), ev = []; const st = idx(L, /^\d{1,2}\s+\w{3,4}\s+\d{4}\s*·\s*Mcap/);
  st.forEach((i, n) => { if (i < 1) return; const name = L[i - 1], blk = L.slice(i + 1, n + 1 < st.length ? st[n + 1] - 1 : L.length);
    const client = blk[0] || "", amt = blk.find(l => l.startsWith("₹")) || "", pct = blk.find(l => /^[\d.,]+%$/.test(l)) || "", mv = blk.filter(l => /^(1D|3D|5D)\b/.test(l)).join(" ");
    ev.push({ type: "order", symbol: name, date: iso(L[i]), title: `${name}: order ${amt.split("·")[0].trim()} – ${client}`.slice(0, 200), detail: `${pct} of revenue · ${mv}`.replace(/^[ ·]+|[ ·]+$/g, ""), id: `order:${name}:${iso(L[i])}:${client}:${amt}` }) });
  return { stocks: [], events: ev } }

function updates(t) { const L = lines(t), ev = []; const st = idx(L, /^\d{1,2}\s+\w{3,4}\s+\d{4},\s*\d{1,2}:\d{2}/);
  st.forEach((i, n) => { if (i < 1) return; const corpRe = /(Limited|Ltd\.?)$/i; const name = corpRe.test(L[i - 1]) || i < 2 ? L[i - 1] : L[i - 2]; const tag = name === L[i - 1] ? "" : L[i - 1];
    const blk = L.slice(i + 1, n + 1 < st.length ? st[n + 1] - 2 : L.length), body = []; for (const l of blk) { if (/^(1D|3D|5D)\b/.test(l) || l === "—" || l === "PDF") break; body.push(l) }
    ev.push({ type: "news", symbol: name, date: iso(L[i]), title: `${name}: ` + (tag ? `[${tag}] ` : "") + (body.join(" ").slice(0, 150) || "update"), detail: L[i], id: `update:${name}:${L[i]}` }) });
  return { stocks: [], events: ev } }

function orderbook(t) { const L = lines(t), ev = [], stocks = []; const st = idx(L, /^NSE:\s*\S+/);
  st.forEach((i, n) => { if (i < 2) return; const sym = L[i].match(/^NSE:\s*(\S+)/)[1]; const name = /^[+-]?\d+%$/.test(L[i - 1]) ? L[i - 2] : L[i - 1];
    const blk = L.slice(i + 1, n + 1 < st.length ? st[n + 1] - 2 : L.length); const ob = after(blk, "Order book"), rev = after(blk, "Revenue"), br = after(blk, "Book ÷ Rev");
    const growth = L.slice(Math.max(i - 3, 0), i + 3).find(l => /^[+-]?\d+%$/.test(l)) || null; const ul = blk.find(l => l.includes("Updated")); const upd = ul ? iso(ul) : "";
    stocks.push({ symbol: sym, name, update_only: true, extra: { order_book_cr: num(ob), orderbook_growth_1y: num(growth), book_to_rev: num(br) } });
    ev.push({ type: "order", symbol: sym, date: upd, title: `${name}: order book ${ob} (${growth} 1Y, ${br} revenue)`, detail: `revenue ${rev}`, id: `orderbook:${sym}:${upd}:${ob}` }) });
  return { stocks, events: ev } }

const PARSERS = { master, pead, buyback: t => corp(t, "buyback"), demerger: t => corp(t, "demerger"), orders, updates, orderbook };

const valuation = (p, f) => { if (!p || !f) return [null, "unknown"]; const r = p / f; return [r, r < .85 ? "cheap" : r <= 1.15 ? "fair" : "expensive"] };
const score = s => { const [r] = valuation(s.price, s.fair_value); const v = r == null ? 50 : Math.max(0, Math.min(100, 100 - (r - .6) * 125));
  return +(.35 * v + .25 * (50 + (s.momentum || 0) / 2) + .15 * (50 + (s.sentiment || 0) * 50) + .25 * (s.result_score != null ? s.result_score : 50)).toFixed(2) };

async function notifyEvents(evs, dropped) {
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  const reg = navigator.serviceWorker && await navigator.serviceWorker.ready;
  const show = (t, b) => reg ? reg.showNotification(t, { body: b, icon: "icon.svg", badge: "icon.svg" }) : new Notification(t, { body: b });
  evs.slice(0, 5).forEach(e => show(e.type.replace("_", " ") + ": " + e.symbol, e.title));
  if (evs.length > 5) show("FF Tracker", `+${evs.length - 5} more updates`);
  dropped.forEach(s => show("Dropped: " + s, "Stock removed from ranked list")) }

function ingest(data) { const d = load(), stamp = new Date().toISOString().slice(0, 19).replace("T", " "), newEv = [], dropped = [];
  for (const s of data.stocks) { const old = d.stocks[s.symbol]; if (s.update_only && !old) continue;
    if (old && old.in_universe && s.in_universe === false) dropped.push(s.symbol);
    const n = old || { symbol: s.symbol, extra: {}, in_universe: true };
    for (const k of ["name","sector","price","fair_value","momentum","sentiment","result_score"]) { if (s[k] != null && s[k] !== "") n[k] = s[k] }
    if (s.in_universe !== undefined) n.in_universe = s.in_universe;
    n.dropped_at = n.in_universe ? null : (n.dropped_at || stamp); n.updated = stamp;
    n.extra = Object.assign(n.extra || {}, Object.fromEntries(Object.entries(s.extra || {}).filter(([, v]) => v != null))); d.stocks[s.symbol] = n }
  const ids = new Set(d.events.map(e => e.id));
  for (const e of data.events) { const id = e.id || `${e.type}:${e.symbol}:${e.title}:${e.date}`; if (ids.has(id)) continue; ids.add(id); const ev = { ...e, id, created: Date.now() }; d.events.push(ev); newEv.push(ev) }
  Object.values(d.stocks).forEach(s => { if (!s.in_universe) { s.prev_rank = s.rank ?? null; s.rank = null } });
  Object.values(d.stocks).filter(s => s.in_universe).map(s => [score(s), s]).sort((a, b) => b[0] - a[0]).forEach(([sc, s], i) => { s.prev_rank = s.rank ?? null; s.rank = i + 1; s.score = sc });
  save(d); notifyEvents(newEv, dropped); return { stocks: data.stocks.length, new_events: newEv.length, dropped } }

const J = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json" } });
const realFetch = window.fetch.bind(window);
window.fetch = async (url, opts = {}) => {
  if (!String(url).startsWith("/api/")) return realFetch(url, opts);
  const u = new URL(url, "http://x"), q = u.searchParams, d = load();
  if (u.pathname === "/api/push/key") return J({ key: "", enabled: false, local: true });
  if (u.pathname === "/api/push/subscribe") return J({ ok: true });
  if (u.pathname === "/api/import") { const b = JSON.parse(opts.body || "{}"); const p = PARSERS[b.kind];
    if (!p) return J({ detail: "unknown page type" }, 422); const data = p(b.text || "");
    if (!data.stocks.length && !data.events.length) return J({ detail: `could not find any ${b.kind} cards in the pasted text` }, 422);
    return J(ingest(data)) }
  if (u.pathname === "/api/stocks") { const view = q.get("view") || "rank";
    const rows = Object.values(d.stocks).map(r => { const [ratio, val] = valuation(r.price, r.fair_value); return { ...r, ratio, valuation: val, move: r.rank && r.prev_rank ? r.prev_rank - r.rank : 0 } });
    const live = rows.filter(r => r.in_universe);
    if (view === "lost") return J(rows.filter(r => !r.in_universe).sort((a, b) => (b.dropped_at || "").localeCompare(a.dropped_at || "")));
    if (["cheap","fair","expensive"].includes(view)) return J(live.filter(r => r.valuation === view).sort((a, b) => (a.ratio || 9) - (b.ratio || 9)));
    if (view === "momentum") return J(live.sort((a, b) => (b.momentum ?? -999) - (a.momentum ?? -999)));
    return J(live.sort((a, b) => (a.rank || 9999) - (b.rank || 9999))) }
  if (u.pathname === "/api/events") { const type = q.get("type"), up = q.get("upcoming") === "true", today = new Date().toISOString().slice(0, 10);
    let ev = d.events.filter(e => (!type || e.type === type) && (!up || (e.date || "") >= today));
    ev = up ? ev.sort((a, b) => (a.date || "").localeCompare(b.date || "")) : ev.sort((a, b) => b.created - a.created); return J(ev.slice(0, 100)) }
  return J({ detail: "not found" }, 404) };
window.FF_LOCAL = true;
})();
