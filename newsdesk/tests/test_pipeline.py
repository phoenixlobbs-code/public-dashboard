import json
from newsdesk.run import run
from newsdesk.ingest import dedupe

def item(i, title, ts=None):
    import time
    return {"id": i, "title": title, "summary": "", "url": f"http://x/{i}", "source": "t", "published": ts or int(time.time())}

def fake_classifier(items):
    return {i["id"]: {"id": i["id"], "relevant": "cricket" not in i["title"], "category": "order_win", "sentiment": "good",
                      "impact": 5, "highlight": "h", "tickers": ["LT"]} for i in items}

def test_dedupe_syndicated_titles():
    assert len(dedupe([item("a", "L&T bags order!"), item("b", "L&T bags order")])) == 1

def test_pipeline_filters_irrelevant_and_is_idempotent(tmp_path):
    p = str(tmp_path / "feed.json")
    f = lambda: [item("1", "L&T wins Rs 5000 cr order"), item("2", "cricket final tonight")]
    assert run(f, fake_classifier, p, do_push=False) == (2, 1)
    assert run(f, fake_classifier, p, do_push=False)[0] == 0   # already seen -> no second Claude call
    assert len(json.load(open(p))["items"]) == 1
