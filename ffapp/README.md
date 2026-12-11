# FF Tracker (installable app + push alerts)
Tabs: Rank · Cheap/Fair/Expensive · Momentum · News · Orders · Corp actions · Results calendar · Lost.
Rank = 35% valuation (price vs fair value) + 25% momentum + 25% results + 15% news; recomputed on every ingest.

    pip install -r ../requirements.txt pywebpush
    python gen_vapid.py > .env && echo "FF_INGEST_TOKEN=<random>" >> .env
    uvicorn server:app --host 0.0.0.0 --port 8200
    python ingest_client.py --sample        # demo data

Open the URL over HTTPS (push requires it; e.g. Cloudflare Tunnel) > browser menu > "Install app" > tap "Enable alerts".
Real data: implement `ff_source.fetch()` and run `python ingest_client.py --ff` on a schedule (cron).
