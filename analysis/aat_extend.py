"""Look up the department's own object types and materials in the Getty AAT and record the concepts found.

The base AAT tables (met_harvester/aat.py) were written for another collection, so most Egyptian object names
(scarab, amulet, jar label, sealing, shabti ...) and many materials (faience, steatite, travertine ...) reach no
term. For the most frequent unmapped terms (from analysis/out/summary.json, written by analyze.py), this asks the
Getty SPARQL endpoint for an AAT concept whose English preferred or alternative label is exactly the term or its
plural, inside the Objects facet (object names) or the Materials facet (materials). A term is recorded only when
exactly one concept answers, with the concept's own preferred label, so every entry can be checked by eye.

Writes met_harvester/aat_extended.json: {term: {"id", "label", "category", "matched"}}; aat.py merges it into its
tables (the base tables win on conflict). Terms already recorded are not asked again; ambiguous and unfound terms
are listed in analysis/out/aat_unresolved.json.

    python analysis/analyze.py && python analysis/aat_extend.py [--max 120]
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
EXT = HERE.parent / "met_harvester" / "aat_extended.json"
ENDPOINTS = ["https://vocab.getty.edu/sparql", "https://vocab.getty.edu/sparql.json"]
PREFIXES = """PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX xl: <http://www.w3.org/2008/05/skos-xl#>
PREFIX gvp: <http://vocab.getty.edu/ontology#>
PREFIX aat: <http://vocab.getty.edu/aat/>
"""
SPARQL = ENDPOINTS[0]
FACET = {"object_types": "300264092", "materials": "300264091"}   # AAT Objects Facet, Materials Facet
UA = {"User-Agent": "met_semantic_mapping_dept10 (https://github.com/giuliataurino/met_semantic_mapping_dept10)",
      "Accept": "application/sparql-results+json"}


def query(q: str) -> list[dict]:
    r = requests.get(SPARQL, params={"query": PREFIXES + q}, headers=UA, timeout=60)
    r.raise_for_status()
    return r.json()["results"]["bindings"]


def plurals(t: str) -> list[str]:
    out = [t]
    if t.endswith(("s", "x", "ch", "sh")):
        out.append(t + "es")
    elif t.endswith("y") and t[-2:-1] not in "aeiou":
        out.append(t[:-1] + "ies")
    else:
        out.append(t + "s")
    return out


def ask(term: str, category: str) -> list[tuple[str, str]]:
    forms = " ".join(f'"{f}"@en' for f in plurals(term))
    q = f"""select distinct ?c ?pref where {{
      values ?form {{ {forms} }}
      ?c skos:inScheme aat: ; gvp:broaderExtended aat:{FACET[category]} ;
         (xl:prefLabel|xl:altLabel)/(xl:literalForm|gvp:term) ?form ;
         gvp:prefLabelGVP/xl:literalForm ?pref .
    }} limit 10"""
    for k in range(3):
        try:
            rows = query(q)
            return [(b["c"]["value"].rsplit("/", 1)[-1], b["pref"]["value"]) for b in rows]
        except Exception:
            if k == 2:
                raise
            time.sleep(2 ** k)
    return []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=120, help="terms to ask about, most frequent first")
    a = ap.parse_args()
    S = json.loads((HERE / "out" / "summary.json").read_text(encoding="utf-8"))
    ext = json.loads(EXT.read_text(encoding="utf-8")) if EXT.exists() else {}
    want = [(x["s"], "object_types", x["n"]) for x in S["shapes"]["top"] if not x["aat"]]
    want += [(x["p"], "materials", x["n"]) for x in S["medium"]["parts_top_unmapped"]]
    want = [(re.sub(r"\s*\(.*?\)", "", t).strip(), c, n) for t, c, n in want]
    want = [(t, c, n) for t, c, n in want if t and t not in ext and re.fullmatch(r"[a-z][a-z \-']*", t)][:a.max]
    global SPARQL
    errors = []
    for ep in ENDPOINTS:   # the SKOS endpoint; Getty is moving the vocabularies to a new platform from autumn 2026
        SPARQL = ep
        try:
            if query("select ?l where { aat:300264092 gvp:prefLabelGVP/xl:literalForm ?l } limit 1"):
                break
            errors.append(f"{ep}: no answer")
        except Exception as e:
            errors.append(f"{ep}: {e}")
    else:
        print("Getty SPARQL not reachable; aat_extended.json left as it is\n  " + "\n  ".join(errors))
        return
    print(f"Getty SPARQL: {SPARQL}")
    unresolved = []
    for term, cat, n in want:
        try:
            hits = ask(term, cat)
        except Exception as e:
            unresolved.append({"term": term, "category": cat, "objects": n, "why": f"error: {e}"})
            continue
        if len(hits) == 1:
            ext[term] = {"id": hits[0][0], "label": hits[0][1], "category": cat, "matched": "exact label"}
            print(f"  {term:28} -> aat:{hits[0][0]} {hits[0][1]}")
        else:
            unresolved.append({"term": term, "category": cat, "objects": n,
                               "why": "no concept" if not hits else "ambiguous", "candidates": [f"{i} {l}" for i, l in hits]})
        time.sleep(0.5)
    EXT.write_text(json.dumps(dict(sorted(ext.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (HERE / "out" / "aat_unresolved.json").write_text(json.dumps(unresolved, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(ext)} terms recorded in {EXT.name}; {len(unresolved)} unresolved (analysis/out/aat_unresolved.json)")


if __name__ == "__main__":
    main()
