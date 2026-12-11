"""
Push data into the app. Run this where financiallyfree.in is reachable & you're logged in.

  python ingest_client.py data.json                 # send a JSON file ({"stocks":[...],"events":[...]})
  python ingest_client.py --sample                  # send DEMO data (clearly fake) to test the app
  python ingest_client.py --ff                      # run ff_source.fetch() and send the result

Env: FF_URL (default http://localhost:8200), FF_INGEST_TOKEN
"""
import json, os, sys, httpx

URL = os.getenv("FF_URL", "http://localhost:8200")
TOKEN = os.getenv("FF_INGEST_TOKEN", "")

SAMPLE = {
 "stocks": [  # DEMO values, not real market data
  {"symbol":"DEMOA","name":"Demo Alpha Ltd","sector":"IT","price":820,"fair_value":1100,"momentum":35,"sentiment":0.4,"result_score":82},
  {"symbol":"DEMOB","name":"Demo Beta Ltd","sector":"Banks","price":1500,"fair_value":1480,"momentum":10,"sentiment":0.1,"result_score":65},
  {"symbol":"DEMOC","name":"Demo Gamma Ltd","sector":"Auto","price":900,"fair_value":600,"momentum":-20,"sentiment":-0.3,"result_score":40},
  {"symbol":"DEMOD","name":"Demo Delta Ltd","sector":"Pharma","price":300,"fair_value":420,"momentum":55,"sentiment":0.6,"result_score":74},
  {"symbol":"DEMOE","name":"Demo Epsilon Ltd","sector":"FMCG","price":2200,"fair_value":2000,"momentum":5,"sentiment":0,"result_score":58,"in_universe":False}],
 "events": [
  {"type":"news","symbol":"DEMOA","title":"Demo: wins large export contract","date":"2026-12-11"},
  {"type":"order","symbol":"DEMOD","title":"Demo: order book up 20% QoQ","detail":"₹450 cr new orders","date":"2026-12-10"},
  {"type":"corp_action","symbol":"DEMOB","title":"Demo: dividend ₹12/share","detail":"Ex-date 2026-12-20","date":"2026-12-20"},
  {"type":"result_date","symbol":"DEMOC","title":"Demo: Q3 results","date":"2027-01-15"},
  {"type":"result","symbol":"DEMOA","title":"Demo: Q2 PAT +18% YoY","date":"2026-11-05"}]}

def main():
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    if a[0] == "--sample": data = SAMPLE
    elif a[0] == "--ff":
        import ff_source; data = ff_source.fetch()
    else: data = json.load(open(a[0]))
    r = httpx.post(f"{URL}/api/ingest", json=data, headers={"Authorization": f"Bearer {TOKEN}"}, timeout=60)
    print(r.status_code, r.text)

if __name__ == "__main__": main()
