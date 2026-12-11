"""Build ../docs/ (serverless phone version, for GitHub Pages) from static/. Run: python build_static.py"""
from pathlib import Path
H = Path(__file__).parent; D = H.parent / "docs"; s = (H / "static/index.html").read_text()
def rep(a, b):
    global s; assert a in s, a[:50]; s = s.replace(a, b, 1)
rep('<link rel="manifest" href="/manifest.webmanifest">', '<link rel="manifest" href="manifest.webmanifest">')
rep('<link rel="icon" href="/icon.svg"><link rel="apple-touch-icon" href="/icon.svg">', '<link rel="icon" href="icon.svg"><link rel="apple-touch-icon" href="icon.svg">')
rep('<script>\nconst TABS', '<script src="local-api.js"></script>\n<script>\nconst TABS')
rep('serviceWorker.register("/sw.js")', 'serviceWorker.register("sw.js")')
rep('if(!enabled)return alert("Server has no VAPID keys yet (see README).");',
    'if(!enabled){if(await Notification.requestPermission()==="granted"){$("#bell").textContent="🔔 Alerts on";alert("Alerts on. This phone-only version notifies you when you import new data.")}return}')
rep(' <p><input id=it type=password placeholder="Ingest token" value="${esc(localStorage.tok||"")}" style="width:100%;padding:8px"></p>', '')
rep('localStorage.tok=$("#it").value;', '')
rep(',authorization:"Bearer "+$("#it").value', '')
(D / "index.html").write_text(s)
(D / "manifest.webmanifest").write_text('{"name":"FF Tracker","short_name":"FF Tracker","start_url":".","scope":".","display":"standalone","background_color":"#0f1419","theme_color":"#0f1419","icons":[{"src":"icon.svg","sizes":"any","type":"image/svg+xml","purpose":"any maskable"}]}\n')
(D / "icon.svg").write_text((H / "static/icon.svg").read_text())
(D / "sw.js").write_text('''const CACHE = "fft-static-v1", SHELL = ["./", "index.html", "local-api.js", "manifest.webmanifest", "icon.svg"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener("activate", e => e.waitUntil(clients.claim()));
self.addEventListener("fetch", e => { if (e.request.method !== "GET") return;   // network first so updates arrive, cache when offline
  e.respondWith(fetch(e.request).then(r => { const k = r.clone(); caches.open(CACHE).then(c => c.put(e.request, k)); return r; }).catch(() => caches.match(e.request))); });
''')
print("built docs/")
