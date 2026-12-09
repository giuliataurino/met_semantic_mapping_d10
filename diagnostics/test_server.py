"""Offline test: fake cache + mocked MetClient, exercises every endpoint."""
import json, threading, time, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import server

SAMPLE = {
    "objectID": 544320, "accessionNumber": "27.3.212", "accessionYear": "1927", "isPublicDomain": True,
    "department": "Egyptian Art", "objectName": "Scarab", "title": "Scarab Inscribed with the Name of Thutmose III", "culture": "",
    "period": "New Kingdom", "dynasty": "Dynasty 18", "reign": "reign of Thutmose III", "objectDate": "ca. 1479–1425 B.C.",
    "objectBeginDate": -1479, "objectEndDate": -1425, "medium": "Steatite, glazed", "classification": "",
    "region": "Upper Egypt, Thebes", "subregion": "Deir el-Bahri", "excavation": "MMA excavations, 1926–27",
    "creditLine": "Rogers Fund, 1927", "country": "Egypt", "primaryImageSmall": "https://example.invalid/x.jpg",
    "additionalImages": [], "constituents": [], "tags": [{"term": "Scarabs", "AAT_URL": "http://vocab.getty.edu/page/aat/300015363"}],
    "measurements": [{"elementName": "Overall", "elementMeasurements": {"Length": 1.8}}], "objectURL": "https://www.metmuseum.org/art/collection/search/544320",
}


def get(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}") as r:
        return json.loads(r.read()) if "json" in r.headers.get("Content-Type", "") else r.read().decode()


def post(port, path):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method="POST")
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def test_everything(tmp_path: Path):
    cache_dir = tmp_path / "cache"; cache_dir.mkdir()
    (cache_dir / "deadbeef.json").write_text(json.dumps(SAMPLE))
    (cache_dir / "ids.json").write_text(json.dumps({"total": 1, "objectIDs": [544320]}))
    cache = server.Cache(cache_dir); assert cache.refresh() == 1
    harvest = server.Harvest(cache)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(cache, harvest))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    assert "<title>Met harvest diagnostics" in get(port, "/")
    assert get(port, "/api/status")["in_cache"] == 1
    objs = get(port, "/api/objects?q=scarab"); assert objs["total"] == 1
    assert get(port, "/api/objects?q=deir%20el-bahri")["total"] == 1 and objs["items"][0]["period"] == "New Kingdom"
    assert get(port, "/api/objects?missing=culture")["total"] == 1
    assert get(port, "/api/objects?missing=title")["total"] == 0
    d = get(port, "/api/object/544320")
    assert d["model_fields"] > 15 and '"dynasty": "Dynasty 18"' in d["model"] and d["nodes"]["measurements"] == 1
    assert "turtle" not in d and "triples" not in d   # no staging graph in this repository
    assert {a["field"] for a in d["aat"]} == {"objectName", "medium"}   # culture and classification are empty
    cov = get(port, "/api/coverage"); assert cov["objects"] == 1 and cov["fields"]["title"] == 1

    # mocked harvest: three ids - one already cached, one new, one 404
    import requests
    (cache_dir / "544320.json").write_text(json.dumps(SAMPLE))
    def fake_get(self, path, params=None):
        oid = int(path.rsplit("/", 1)[1])
        if oid == 7:
            resp = requests.Response(); resp.status_code = 404
            raise requests.HTTPError(response=resp)
        return dict(SAMPLE, objectID=oid)
    with patch.object(server.MetClient, "object_ids", lambda self, d: [544320, 2, 7]), \
         patch.object(server.MetClient, "_get", fake_get):
        assert post(port, "/api/harvest?department=10&limit=3")["started"]
        for _ in range(50):
            s = get(port, "/api/status")
            if not s["running"]: break
            time.sleep(0.1)
    assert (s["done"], s["fetched"], s["cached"], s["failed"]) == (3, 1, 1, 1)
    assert s["skipped"][0]["objectID"] == 7
    assert get(port, "/api/objects")["total"] == 2
    assert (cache_dir / "2.json").exists()  # new record written to the cache as {id}.json
    # live compare, with the Met API mocked: the Met changed creditLine and added an unknown key
    live = dict(SAMPLE, creditLine="Rogers Fund, 1927 (updated)", newKey="x", metadataDate="2026-10-01T00:00:00Z")
    class R:
        status_code = 200
        def json(self): return live
    with patch.object(server.requests, "get", lambda *a, **k: R()):
        d = get(port, "/api/live/544320")
    assert d["status"] == 200
    assert {x["field"] for x in d["cache_diff"]} == {"creditLine", "newKey", "metadataDate"}
    assert d["model_unknown_keys"] == ["newKey"]
    assert {x["field"] for x in d["model_changed"]} == set()   # "1927" -> 1927 counts as equivalent
    assert "unstaged" not in d
    srv.shutdown()
