"""Probe the vocabulary services reconcile.py relies on, and print what each one answers.

The Getty Vocabularies moved to a new platform in autumn 2026 (records as Linked Art JSON-LD at
data.getty.edu/vocab/<vocab>/<id>, a new SPARQL endpoint); this shows which interfaces answer today and what a record
looks like, so the parser in reconcile.py can be checked against real responses. Run by the "Probe vocabularies"
GitHub Action (the services cannot be reached from every machine).

    python analysis/probe_vocab.py
"""
from __future__ import annotations

import json

import requests

UA = {"User-Agent": "met_semantic_mapping_d10 (https://github.com/giuliataurino/met_semantic_mapping_d10)"}
S = requests.Session()
S.headers.update(UA)


def show(name, fn):
    print(f"\n===== {name}", flush=True)
    try:
        r = fn()
        print(f"HTTP {r.status_code} {r.headers.get('content-type', '')} {r.url}")
        print(r.text[:2500])
        return r
    except Exception as e:  # noqa: BLE001 - a probe reports every failure
        print(f"FAILED: {e!r}")


WD = "https://www.wikidata.org/w/api.php"
show("Wikidata search: Deir el-Bahri", lambda: S.get(WD, params={"action": "wbsearchentities", "search": "Deir el-Bahri",
     "language": "en", "type": "item", "limit": 5, "format": "json"}, timeout=60))
q = """SELECT ?item ?itemLabel ?tgn ?pleiades ?aat ?ulan ?periodo ?tm WHERE {
 VALUES ?item { wd:Q215089 wd:Q193424 wd:Q11768 wd:Q157899 wd:Q1131476 }
 OPTIONAL { ?item wdt:P1667 ?tgn } OPTIONAL { ?item wdt:P1584 ?pleiades } OPTIONAL { ?item wdt:P1014 ?aat }
 OPTIONAL { ?item wdt:P245 ?ulan } OPTIONAL { ?item wdt:P9350 ?periodo } OPTIONAL { ?item wdt:P1958 ?tm }
 SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }"""
show("Wikidata SPARQL: external ids", lambda: S.get("https://query.wikidata.org/sparql", params={"query": q, "format": "json"}, timeout=60))
show("Wikidata SPARQL: AAT ids for scarab, shabti, faience", lambda: S.get("https://query.wikidata.org/sparql", params={"format": "json", "query":
     'SELECT ?item ?itemLabel ?aat WHERE { ?item wdt:P1014 ?aat. ?item rdfs:label ?l. FILTER(LANG(?l)="en" && LCASE(STR(?l)) IN ("scarab","shabti","faience","canopic jar")) SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } } LIMIT 20'}, timeout=60))
show("Getty reconciliation (old service), POST", lambda: S.post("https://services.getty.edu/vocab/reconcile/",
     data={"queries": json.dumps({"q0": {"query": "scarabs", "type": "/aat"}, "q1": {"query": "Thebes", "type": "/tgn"}})}, timeout=60))
show("Getty reconciliation (old service), manifest", lambda: S.get("https://services.getty.edu/vocab/reconcile/", timeout=60))
for v, i in (("aat", "300198841"), ("aat", "300011037"), ("ulan", "500011051"), ("tgn", "7001302")):
    show(f"Getty record data.getty.edu {v}/{i}", lambda v=v, i=i: S.get(f"https://data.getty.edu/vocab/{v}/{i}", headers={"Accept": "application/json"}, timeout=60))
show("Getty record vocab.getty.edu aat/300198841.json", lambda: S.get("https://vocab.getty.edu/aat/300198841.json", timeout=60))
show("Getty SPARQL (new)", lambda: S.get("https://data.getty.edu/vocab/sparql", params={"query":
     "SELECT ?p ?o WHERE { <https://data.getty.edu/vocab/aat/300198841> ?p ?o } LIMIT 30"}, headers={"Accept": "application/sparql-results+json"}, timeout=60))
show("Getty SPARQL (old)", lambda: S.get("https://vocab.getty.edu/sparql.json", params={"query":
     "SELECT ?l WHERE { <http://vocab.getty.edu/aat/300198841> <http://www.w3.org/2004/02/skos/core#prefLabel> ?l } LIMIT 5"}, timeout=60))
show("Pleiades place JSON (Thebes 786017)", lambda: S.get("https://pleiades.stoa.org/places/786017/json", timeout=60))
show("PeriodO dataset (headers only)", lambda: S.head("https://n2t.net/ark:/99152/p0d.json", timeout=60, allow_redirects=True))
