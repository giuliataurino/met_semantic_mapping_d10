"""Reconcile the department's place, time, type, material and maker terms with standard vocabularies.

For each distinct value of the fields in department.RECONCILE (sites, regions, periods, dynasties, rulers named in
the reign field, object types, materials, makers), the script looks for the matching entry in

  Wikidata   search (wbsearchentities), then one SPARQL query for the candidates' type, description, country,
             coordinates and the identifiers Wikidata records for other vocabularies: Getty AAT (P1014), ULAN
             (P245), TGN (P1667), Pleiades (P1584), PeriodO (P9350), Trismegistos places (P1958)
  Getty      the Getty Vocabularies reconciliation service (AAT for types and materials, ULAN for makers, TGN for
             places), and the Getty record service (data.getty.edu/vocab, Linked Art JSON) for each chosen AAT, TGN
             or ULAN entry: its preferred label and its broader terms

A candidate is accepted when its label or one of its aliases is the value itself (after normalising case, accents,
"el-" prefixes and plurals) and its type fits the field (a site must be a place in Egypt, a dynasty a dynasty, a
ruler a person described as a king or pharaoh). Wikidata and Getty are compared: when Wikidata's AAT identifier for
the item is among Getty's own candidates, the two sources agree. Each value gets a status:

  matched     one candidate passes both tests
  broader     matched only after removing a part name ("Lisht North" -> el-Lisht): the link is to the larger site
  review      a candidate passes one test, or two candidates pass both
  none        nothing found

The Met's own links (object Wikidata items, the makers' ULAN and Wikidata identifiers, subject tags' AAT and
Wikidata identifiers) are counted separately and never overwritten. Corrections go in analysis/reconcile_overrides.json.

Writes docs/data/reconciled/entities.json (every value, its links, status and reason) and a cache of the services'
answers, so a rerun only asks for what is new.

    python analysis/reconcile.py [--limit N]
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
from department import PERIOD_ALIASES, RECONCILE, SITE_PARTS, SLUG  # noqa: E402

SNAP = ROOT / "docs" / "data" / SLUG
OUT = ROOT / "docs" / "data" / "reconciled"
CACHE = OUT / "cache.json.gz"
OVERRIDES = ROOT / "analysis" / "reconcile_overrides.json"
UA = {"User-Agent": "met_semantic_mapping_d10 (https://github.com/giuliataurino/met_semantic_mapping_d10)"}
WD_API, WD_SPARQL = "https://www.wikidata.org/w/api.php", "https://query.wikidata.org/sparql"
GETTY_RECON, GETTY_REC = "https://services.getty.edu/vocab/reconcile/", "https://data.getty.edu/vocab"
ORD = ["Zeroth", "First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth",
       "Eleventh", "Twelfth", "Thirteenth", "Fourteenth", "Fifteenth", "Sixteenth", "Seventeenth", "Eighteenth",
       "Nineteenth", "Twentieth", "Twenty-first", "Twenty-second", "Twenty-third", "Twenty-fourth", "Twenty-fifth",
       "Twenty-sixth", "Twenty-seventh", "Twenty-eighth", "Twenty-ninth", "Thirtieth", "Thirty-first"]

# what the type of a candidate must look like, by kind (matched against its P31 labels and description)
FITS = {
    "site": r"archaeolog|necropol|cemeter|tomb|temple|site|village|city|town|settlement|pyramid|palace|quarry|valley|"
            r"oasis|fort|tell|mound|locality|human settlement|neighborhood|district|island|wadi|mountain|monastery|"
            r"mastaba|complex|capital|nome|bay|lake|harbou?r|port|area",
    "region": r"region|governorate|area|delta|oasis|nome|valley|geographic|desert|country|egypt|nubia|sinai|levant|"
              r"peninsula|historical",
    "period": r"period|kingdom|era|age|dynasty|historical|culture|epoch|state|empire|province|egypt",
    "dynasty": r"dynasty|royal house|period",
    "ruler": r"pharaoh|king|queen|ruler|monarch|regent|emperor|consort|wife|ptolem",
    "maker": r"human|painter|artist|sculptor|photograph|engraver|draftsm|architect|potter|egyptolog|copyist|illustrat",
    "type": r".", "material": r".",
}
EGYPT = r"egypt|nubia|sudan|thebes|theban|nile|pharaoh|sinai|libyan desert|kharga|dakhla|fayum|faiyum|memphi"
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s, flush=True)


# ---------------------------------------------------------------- parsing the department's values (no network)

def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"\b(el|al|er|es|ed|en|ez|et|tell|tel)[- ]", " ", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def singular(s: str) -> str:
    w = s.split()
    if not w:
        return s
    t = w[-1]
    if t.endswith("ies") and len(t) > 4:
        t = t[:-3] + "y"
    elif re.search(r"(ss|sh|ch|x)es$", t):
        t = t[:-2]
    elif t.endswith("s") and not t.endswith(("ss", "us", "is")) and len(t) > 3:
        t = t[:-1]
    return " ".join(w[:-1] + [t])


def same(a: str, b: str) -> bool:
    return singular(norm(a)) == singular(norm(b))


def type_head(name: str) -> str:
    h = re.split(r"[,;(]", (name or "").lower())[0].strip()
    h = re.sub(r"\bfragments?\b|\?|\bpossibly\b|\bprobably\b", "", h).strip() or h
    return singular(re.sub(r"\s+", " ", h))


def materials(medium: str) -> list[str]:
    out = []
    for p in re.split(r",|;| and | with | or |/", re.sub(r"\([^)]*\)", "", (medium or "").lower())):
        p = re.sub(r"\b(traces of|remains of|possibly|probably|modern|ancient|painted|gilded|inlaid|glazed)\b", "", p).strip(" .?")
        if 2 < len(p) < 40:
            out.append(p)
    return out


def dynasties(v: str) -> list[int]:
    out = []
    for m in re.finditer(r"dynast(?:y|ies)\s+(\d{1,2})(?:\s*[–-]\s*(\d{1,2}))?", (v or "").lower()):
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        out += list(range(a, b + 1)) if 0 <= b - a <= 6 else [a, b]
    return [d for d in dict.fromkeys(out) if 0 <= d <= 31]


def periods(v: str) -> list[str]:
    out = []
    for p in re.split(r",|–|—|;| or | to ", v or ""):
        p = re.sub(r"\b(probably|possibly|or later|or earlier)\b|\?", "", p, flags=re.I).strip(" .")
        p = re.sub(r"^(early|late|middle|end of|beginning of)\s+(?!kingdom\b|period\b|intermediate\b)", "", p, flags=re.I).strip(" .")
        p = re.sub(r"^original:?\s*", "", p, flags=re.I)
        p = re.sub(r"\b([IV]*)l\b$", lambda m: m.group(1) + "I", p)  # "Naqada l" -> "Naqada I"
        if p and not re.fullmatch(r"\d.*|later|earlier|period", p, flags=re.I):
            out.append(p)
    return list(dict.fromkeys(out))


def rulers(v: str) -> list[str]:
    s = re.sub(r"\b(joint|sole|early|late|probably|possibly|or later|or earlier|first half|second half|year \d+)\b|\?", "",
               v or "", flags=re.I)
    m = re.search(r"reigns? of (.+)", s, re.I)
    if not m:
        return []
    out = []
    for p in re.split(r"\band\b|\bor\b|,|–|;|/", m.group(1)):
        p = re.sub(r"^\s*(king|queen|pharaoh)\s+", "", p.strip(" .()"), flags=re.I)
        if 2 < len(p) < 40 and not re.search(r"\d{3}", p):
            out.append(p)
    return list(dict.fromkeys(out))


def region_parts(v: str) -> list[str]:
    return [p.strip() for p in re.split(r"[,;]", v or "") if p.strip()]


def values_of(kind: str, r: dict) -> list[str]:
    """The entities of one kind that a record names (also used by vector_space.py)."""
    v = r.get(RECONCILE[kind])
    if not v:
        return []
    if kind == "dynasty":
        return [f"Dynasty {d}" for d in dynasties(v)]
    if kind == "period":
        return periods(v)
    if kind == "ruler":
        return rulers(v)
    if kind == "region":
        return region_parts(v)
    if kind == "type":
        return [type_head(v)] if type_head(v) else []
    if kind == "material":
        return materials(v)
    return [v.strip()]


def variants(kind: str, v: str) -> list[tuple[str, bool]]:
    """Search strings for a value; the flag marks a broader form (a part name removed)."""
    out = [(v, False)]
    m = re.match(r"(.+?)\s*\(([^)]+)\)\s*$", v)
    if m:  # "Amarna (Akhetaten)": both names
        out += [(m.group(1), False), (m.group(2), False)]
    if kind == "dynasty":
        n = int(v.split()[-1])
        out = [(f"{ORD[n]} Dynasty of Egypt", False)] + ([("Dynasty 0", False)] if n == 0 else [])
    elif kind == "period":
        out += [(a, False) for a in PERIOD_ALIASES.get(v.lower(), [])] + [(f"{v} of Egypt", False)]
    elif kind == "site":
        b = re.sub(SITE_PARTS, "", v, flags=re.I).strip(" ,-")
        if b and b != v:
            out.append((b, True))
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------- services, with a cache

class Services:
    def __init__(self):
        import requests
        self.S = requests.Session()
        self.S.headers.update(UA)
        self.cache = json.loads(gzip.decompress(CACHE.read_bytes())) if CACHE.exists() else {}
        self.calls = Counter()
        self.failures = Counter()

    def _get(self, key, fn, pause=0.15):
        if key in self.cache:
            return self.cache[key]
        for k in range(4):
            try:
                r = fn()
                if r.status_code == 404:
                    val = None
                    break
                if r.status_code in (429, 500, 502, 503, 504):
                    raise RuntimeError(f"HTTP {r.status_code}")
                r.raise_for_status()
                val = r.json()
                break
            except Exception as e:  # noqa: BLE001 - logged and retried; a final failure is not cached
                if k == 3:
                    self.failures[key.split(":")[0]] += 1
                    log(f"  failed {key[:120]}: {e}")
                    return None
                time.sleep(2 ** (k + 1))
        self.calls[key.split(":")[0]] += 1
        self.cache[key] = val
        time.sleep(pause)
        return val

    def wd_search(self, q: str) -> list[dict]:
        j = self._get(f"wdsearch:{q}", lambda: self.S.get(WD_API, params={"action": "wbsearchentities", "search": q,
                      "language": "en", "type": "item", "limit": 7, "format": "json"}, timeout=60))
        return (j or {}).get("search") or []

    def wd_info(self, qids: list[str]) -> dict[str, dict]:
        out, todo = {}, []
        for q in dict.fromkeys(qids):
            (out.__setitem__(q, self.cache[f"wdinfo:{q}"]) if f"wdinfo:{q}" in self.cache else todo.append(q))
        for s in range(0, len(todo), 80):
            part = todo[s:s + 80]
            query = """SELECT ?item (SAMPLE(?d) AS ?desc) (GROUP_CONCAT(DISTINCT ?tl; separator="|") AS ?types)
              (GROUP_CONCAT(DISTINCT ?c; separator="|") AS ?countries) (SAMPLE(?co) AS ?coord)
              (SAMPLE(?aat) AS ?aat) (SAMPLE(?ulan) AS ?ulan) (SAMPLE(?tgn) AS ?tgn) (SAMPLE(?pl) AS ?pleiades)
              (SAMPLE(?po) AS ?periodo) (SAMPLE(?tm) AS ?tm) (SAMPLE(?lab) AS ?label) WHERE {
              VALUES ?item { %s }
              OPTIONAL { ?item rdfs:label ?lab FILTER(LANG(?lab) = "en") }
              OPTIONAL { ?item schema:description ?d FILTER(LANG(?d) = "en") }
              OPTIONAL { ?item wdt:P31 ?t. ?t rdfs:label ?tl FILTER(LANG(?tl) = "en") }
              OPTIONAL { ?item wdt:P17 ?c } OPTIONAL { ?item wdt:P625 ?co }
              OPTIONAL { ?item wdt:P1014 ?aat } OPTIONAL { ?item wdt:P245 ?ulan } OPTIONAL { ?item wdt:P1667 ?tgn }
              OPTIONAL { ?item wdt:P1584 ?pl } OPTIONAL { ?item wdt:P9350 ?po } OPTIONAL { ?item wdt:P1958 ?tm }
            } GROUP BY ?item""" % " ".join(f"wd:{q}" for q in part)
            j = self._get(f"wdsparql:{','.join(part)}", lambda: self.S.post(WD_SPARQL, data={"query": query, "format": "json"},
                          headers={"Accept": "application/sparql-results+json"}, timeout=120), pause=1.0)
            for b in ((j or {}).get("results") or {}).get("bindings") or []:
                q = b["item"]["value"].rsplit("/", 1)[-1]
                g = lambda k: b.get(k, {}).get("value", "")
                info = {"label": g("label"), "description": g("desc"), "types": [t for t in g("types").split("|") if t],
                        "egypt_country": "Q79" in g("countries"), "coord": g("coord"), "aat": g("aat"), "ulan": g("ulan"),
                        "tgn": g("tgn"), "pleiades": g("pleiades"), "periodo": g("periodo"), "tm": g("tm")}
                self.cache[f"wdinfo:{q}"] = out[q] = info
        return out

    def getty_reconcile(self, vocab: str, queries: list[str]) -> dict[str, list[dict]]:
        out, todo = {}, []
        for q in dict.fromkeys(queries):
            k = f"gettyrecon:{vocab}:{q}"
            (out.__setitem__(q, self.cache[k]) if k in self.cache else todo.append(q))
        for s in range(0, len(todo), 10):
            part = todo[s:s + 10]
            qs = {f"q{i}": {"query": q, "type": f"/{vocab}", "limit": 5} for i, q in enumerate(part)}
            j = self._get(f"gettybatch:{vocab}:{'|'.join(part)}", lambda: self.S.post(GETTY_RECON, data={"queries": json.dumps(qs)}, timeout=120), pause=0.5)
            for i, q in enumerate(part):
                res = [{"id": x.get("id", ""), "name": x.get("name", ""), "score": x.get("score")}
                       for x in ((j or {}).get(f"q{i}") or {}).get("result") or []]
                self.cache[f"gettyrecon:{vocab}:{q}"] = out[q] = res
        return out

    def getty_record(self, vocab: str, gid: str) -> dict | None:
        """Label and direct broader terms of a Getty record (Linked Art JSON from data.getty.edu)."""
        k = f"gettyrec:{vocab}/{gid}"
        if k in self.cache:
            return self.cache[k]
        j = self._get(f"gettyraw:{vocab}/{gid}", lambda: self.S.get(f"{GETTY_REC}/{vocab}/{gid}", headers={"Accept": "application/json"}, timeout=60), pause=0.1)
        if j is None:
            self.cache[k] = None
            return None
        self.cache.pop(f"gettyraw:{vocab}/{gid}", None)  # keep only what is used
        up = []
        for key in ("broader", "part_of", "member_of"):
            for x in j.get(key) or []:
                if isinstance(x, dict) and x.get("id"):
                    up.append({"id": x["id"].rsplit("/", 1)[-1], "label": x.get("_label", "")})
        for a in j.get("attributed_by") or []:
            if re.search(r"broader|parent|part_of", str(a.get("assigned_property", "")), re.I):
                for x in a.get("assigned") or []:
                    if isinstance(x, dict) and x.get("id"):
                        up.append({"id": x["id"].rsplit("/", 1)[-1], "label": x.get("_label", "")})
        rec = {"label": j.get("_label", ""), "broader": list({u["id"]: u for u in up}.values())[:3],
               "keys": sorted(j)[:30]}
        self.cache[k] = rec
        return rec

    def getty_chain(self, vocab: str, gid: str, depth: int = 6) -> list[str]:
        """Labels of the broader terms, nearest first, following the first broader term up to depth levels."""
        chain, seen = [], {gid}
        while depth:
            rec = self.getty_record(vocab, gid)
            if not rec or not rec["broader"]:
                break
            up = rec["broader"][0]
            label = up["label"] or (self.getty_record(vocab, up["id"]) or {}).get("label", "")
            if up["id"] in seen or re.search(r"hierarch|facet|top of|world|\bthesaurus\b", label, re.I):
                break
            if label and not label.startswith("<"):  # AAT guide terms ("<sculpture by technique>") are not concepts
                chain.append(label)
            seen.add(up["id"])
            gid, depth = up["id"], depth - 1
        return chain

    def save(self):
        OUT.mkdir(parents=True, exist_ok=True)
        CACHE.write_bytes(gzip.compress(json.dumps(self.cache, ensure_ascii=False, sort_keys=True).encode(), mtime=0))


# ---------------------------------------------------------------- matching

ARTWORK = re.compile(r"metropolitan museum|artwork|work of art|painting by|sculpture by|\bobject\b.*\bmuseum|\b\d{3,4} (?:bce?|ad|ce)\b|"
                     r"museum object|archaeological artifact|item in", re.I)
PROCESS = re.compile(r"\((?:process|processes|technique|techniques|function|activity|action|discipline|concept|"
                     r"species|genus|family|people|culture|style|period)\b", re.I)


def choose_wikidata(svc: Services, kind: str, value: str, override: str | None, gids: set[str] = frozenset()):
    """The Wikidata item for a value, with status, reason and the candidates considered. For types and materials,
    gids are the AAT entries the Getty search returns: an item whose AAT identifier is among them is preferred, and
    items that are single artworks (Wikidata holds many Met objects, labelled "Jar Label" or "Bead") are left out."""
    cands = []
    if override:
        info = svc.wd_info([override]).get(override, {})
        return {"id": override, **info}, "matched", "set by hand in reconcile_overrides.json", []
    for rank, (q, broader) in enumerate(variants(kind, value)):
        for i, hit in enumerate(svc.wd_search(q)):
            labels = [hit.get("label", "")] + list(hit.get("aliases") or []) + [((hit.get("match") or {}).get("text") or "")]
            exact = any(same(l, q) for l in labels if l)
            cands.append({"id": hit["id"], "query": q, "broader": broader, "exact": exact, "rank": rank * 10 + i})
    if not cands:
        return None, "none", "no Wikidata item found", []
    info = svc.wd_info([c["id"] for c in cands])
    fits = re.compile(FITS[kind], re.I)
    for c in cands:
        i = info.get(c["id"], {})
        text = " ".join(i.get("types", [])) + " " + i.get("description", "")
        c["fits"] = bool(fits.search(text))
        c["egypt"] = i.get("egypt_country") or bool(re.search(EGYPT, i.get("description", "") + " " + i.get("label", ""), re.I))
        c["score"] = 3 * c["exact"] + 2 * c["fits"] + (2 if c["egypt"] else 0) * (kind in ("site", "region", "period", "dynasty", "ruler")) - 0.05 * c["rank"] - 1.5 * c["broader"]
        if kind in ("type", "material"):
            if ARTWORK.search(i.get("description", "") + " " + " ".join(i.get("types", []))) and not i.get("aat"):
                c["fits"], c["score"] = False, c["score"] - 5
            c["score"] += 2.5 * (i.get("aat", "") in gids) + 0.5 * bool(i.get("aat"))
        c["label"], c["description"] = i.get("label", ""), i.get("description", "")
    best = {}
    for c in sorted(cands, key=lambda c: -c["score"]):
        best.setdefault(c["id"], c)
    ranked = sorted(best.values(), key=lambda c: -c["score"])
    top = ranked[0]
    egypt_needed = kind in ("site", "dynasty", "ruler")
    ok = top["exact"] and top["fits"] and (top["egypt"] or not egypt_needed)
    brief = [{"id": c["id"], "label": c["label"], "description": c["description"][:90], "score": round(c["score"], 2)} for c in ranked[:3]]
    chosen = {"id": top["id"], **info.get(top["id"], {})}
    if ok and len(ranked) > 1 and ranked[1]["score"] >= top["score"] - 0.2 and ranked[1]["exact"] and ranked[1]["fits"]:
        return chosen, "review", f"two items fit equally well: {top['label']} and {ranked[1]['label']}", brief
    if ok:
        why = f"label matches \"{top['query']}\"; " + (f"described as {top['description']}" if top["description"] else "type fits")
        return chosen, ("broader" if top["broader"] else "matched"), why, brief
    missing = [w for w, t in (("the label", top["exact"]), ("the type", top["fits"]), ("a link to Egypt", top["egypt"] or not egypt_needed)) if not t]
    return chosen, "review", "best candidate lacks " + " and ".join(missing), brief


def choose_getty(svc: Services, vocab: str, value: str, wd_id: str, results: list[dict]):
    """A Getty entry for a value: Wikidata's identifier when Getty's own search agrees or Getty has nothing better,
    else Getty's best candidate when its name is the value. For AAT, an entry named exactly as the value wins over a
    Wikidata item that points elsewhere ("scarab": "scarabs (carvings)", not the beetle family)."""
    ids = [r["id"].split("/")[-1] for r in results]
    if wd_id and wd_id in ids:
        return wd_id, "agree", "Wikidata and the Getty search give the same entry"
    if wd_id and vocab == "aat":
        for r in results[:3]:
            if same(r["name"], value) and not PROCESS.search(r["name"]):
                return r["id"].split("/")[-1], "getty", "the Getty search's entry has this name; the Wikidata item points to another AAT entry"
    if wd_id:
        return wd_id, "wikidata", "from Wikidata; the Getty search ranks other entries first" if ids else "from Wikidata"
    for r in results[:3]:
        if same(r["name"], value) and not PROCESS.search(r["name"]):
            return r["id"].split("/")[-1], "getty", "the Getty search's entry has this name"
    return "", "", ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="values per kind (0 = all; types and materials keep those used by 3+ objects)")
    a = ap.parse_args()
    man = json.loads((SNAP / "manifest.json").read_text())
    recs = []
    for p in man["parts"]:
        for line in gzip.decompress((SNAP / p["file"]).read_bytes()).decode("utf-8").splitlines():
            if line.strip():
                recs.append(json.loads(line))
    n = len(recs)
    counts = {k: Counter() for k in RECONCILE}
    objects_with = Counter()
    for r in recs:
        for k in RECONCILE:
            vs = values_of(k, r)
            counts[k].update(vs)
            objects_with[k] += bool(vs)
    overrides = json.loads(OVERRIDES.read_text()) if OVERRIDES.exists() else {}
    svc = Services()
    # the Met's own links: makers with ULAN/Wikidata, objects with Wikidata items, tags with AAT/Wikidata
    met_maker = {}
    for r in recs:
        if r.get("artistDisplayName") and (r.get("artistULAN_URL") or r.get("artistWikidata_URL")):
            met_maker[r["artistDisplayName"].strip()] = {"ulan": (r.get("artistULAN_URL") or "").rstrip("/").rsplit("/", 1)[-1],
                                                         "wikidata": (r.get("artistWikidata_URL") or "").rstrip("/").rsplit("/", 1)[-1]}
    tags = [t for r in recs for t in (r.get("tags") or []) if isinstance(t, dict)]
    met_links = {"objects_with_wikidata_item": sum(1 for r in recs if r.get("objectWikidata_URL")),
                 "makers_with_ulan_or_wikidata": len(met_maker),
                 "objects_with_linked_maker": sum(1 for r in recs if r.get("artistULAN_URL") or r.get("artistWikidata_URL")),
                 "tags": len(tags), "tags_with_aat": sum(1 for t in tags if t.get("AAT_URL")),
                 "tags_with_wikidata": sum(1 for t in tags if t.get("Wikidata_URL"))}
    log("The Met's own links:", met_links)
    getty_vocab = {"type": "aat", "material": "aat", "maker": "ulan", "site": "tgn", "region": "tgn"}
    kinds = {}
    for kind in RECONCILE:
        vals = counts[kind].most_common()
        if kind in ("type", "material"):
            vals = [(v, c) for v, c in vals if c >= 3]
        if a.limit:
            vals = vals[:a.limit]
        log(f"\n== {kind}: {len(vals)} values to reconcile (of {len(counts[kind])}), {objects_with[kind]} objects")
        gres = svc.getty_reconcile(getty_vocab[kind], [v for v, _ in vals]) if kind in getty_vocab else {}
        ents = []
        for v, c in vals:
            e = {"value": v, "objects": c}
            if kind == "maker" and v in met_maker:
                m = met_maker[v]
                info = svc.wd_info([m["wikidata"]]).get(m["wikidata"], {}) if m["wikidata"] else {}
                e.update(status="met", reason="the Met's record gives the ULAN and Wikidata identifiers",
                         wikidata=m["wikidata"], ulan=m["ulan"] or info.get("ulan", ""), label=info.get("label", ""),
                         description=info.get("description", ""))
            else:
                gids = {x["id"].split("/")[-1] for x in (gres.get(v) or [])[:5] if not PROCESS.search(x.get("name", ""))}
                wd, status, why, cands = choose_wikidata(svc, kind, v, (overrides.get(kind) or {}).get(v) if isinstance(overrides.get(kind), dict) else None, gids)
                e.update(status=status, reason=why, candidates=cands)
                if wd and status != "none":
                    e.update(wikidata=wd["id"], label=wd.get("label", ""), description=wd.get("description", ""))
                    for x in ("aat", "ulan", "tgn", "pleiades", "periodo", "tm", "coord"):
                        if wd.get(x):
                            e[x] = wd[x]
                if kind in getty_vocab:
                    gv = getty_vocab[kind]
                    wd_gid = e.get(gv, "") if status in ("matched", "broader", "review") else ""
                    gid, agree, gwhy = choose_getty(svc, gv, v, wd_gid, gres.get(v) or [])
                    if gid and gv == "tgn" and agree == "getty" and not re.search(r"egypt|sudan|nubia|misr", norm(" ".join(svc.getty_chain("tgn", gid, 5)))):
                        gid = ""  # a place of that name elsewhere (Thebes in Greece)
                    if gid:
                        e[gv], e["getty_agreement"], e["getty_reason"] = gid, agree, gwhy
                        if agree == "getty" and (status in ("none", "review") or wd_gid):
                            # the Getty entry alone: the Wikidata candidate was not accepted, so none of its links are kept
                            for x in ("wikidata", "label", "description", "aat", "ulan", "tgn", "pleiades", "periodo", "tm", "coord"):
                                if x != gv:
                                    e.pop(x, None)
                            e["status"], e["reason"] = "matched", gwhy
                        elif agree == "agree" and status == "review":
                            e["status"], e["reason"] = "matched", f"Wikidata and the Getty search give the same {gv.upper()} entry; " + why
            for gv in ("aat", "tgn", "ulan"):
                if e.get(gv) and e["status"] in ("matched", "broader", "met", "review"):
                    rec = svc.getty_record(gv, e[gv])
                    if rec:
                        e[f"{gv}_label"] = rec["label"]
                        if gv == "aat":
                            e["aat_broader"] = svc.getty_chain("aat", e[gv])
                        elif gv == "tgn":
                            e["tgn_broader"] = svc.getty_chain("tgn", e[gv], depth=4)
                    else:
                        e[f"{gv}_record"] = "not found in the Getty record service"
            ents.append(e)
        st = Counter(e["status"] for e in ents)
        good = ("matched", "broader", "met")
        covered = sum(e["objects"] for e in ents if e["status"] in good)
        kinds[kind] = {"field": RECONCILE[kind], "values": len(counts[kind]), "values_tried": len(ents),
                       "objects_with_field": objects_with[kind], "status": dict(st),
                       "mentions_linked": covered, "mentions": sum(counts[kind].values()),
                       "linked_to": {x: sum(1 for e in ents if e.get(x) and e["status"] in good)
                                     for x in ("wikidata", "aat", "ulan", "tgn", "pleiades", "periodo", "tm")},
                       "entities": ents}
        log(f"   status {dict(st)}; mentions linked {covered}/{kinds[kind]['mentions']}; links {kinds[kind]['linked_to']}")
        for e in ents[:6]:
            log(f"   {e['value']!r} ({e['objects']}): {e['status']} -> {e.get('wikidata', '')} {e.get('label', '')} "
                f"aat={e.get('aat', '')} tgn={e.get('tgn', '')} pleiades={e.get('pleiades', '')} | {e['reason']}")
        svc.save()
    sample_keys = {k: v.get("keys") for k, v in svc.cache.items() if k.startswith("gettyrec:") and v}
    log("Getty record fields seen:", dict(list(sample_keys.items())[:3]))
    (OUT / "entities.json").write_text(json.dumps({
        "objects": n, "harvested": man.get("harvested"), "generated": time.strftime("%Y-%m-%d"),
        "sources": {"wikidata": "wbsearchentities and query.wikidata.org", "getty_reconcile": GETTY_RECON,
                    "getty_records": GETTY_REC, "calls": dict(svc.calls), "failures": dict(svc.failures)},
        "met_links": met_links, "kinds": kinds}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    svc.save()
    log("written", OUT / "entities.json")


if __name__ == "__main__":
    main()
