# Met Egyptian Art (department 10): diagnostics, fields, semantic mapping, vector space

Tools for understanding how the Metropolitan Museum's **Egyptian Art** department (department 10, 28,159 objects in
the Open Access CSV) is documented: what the Met Collection API returns for it, which fields describe the objects
and can carry meaning into a semantic map, what the department's own descriptions say, and a tested vector space to
embed it. It describes the Met's own data; nothing is mapped onto another project's graph.

Egyptian Art records leave Culture and Classification empty and describe objects by **place** (Region › Subregion
› Locus, often from the Museum's own excavations) and **time** (Period › Dynasty › Reign). Every tool here is set
up for that; the choices live in [`analysis/department.py`](analysis/department.py) and
[`docs/notes/DEPARTMENT.md`](docs/notes/DEPARTMENT.md).

**Site:** <https://giuliataurino.github.io/met_semantic_mapping_dept10/>

| Page | Question it answers |
|---|---|
| [Overview](index.html) | How is the department documented, and what do its descriptions say? (Open Access CSV) |
| [`fields.html`](docs/fields.html) | Which API fields describe the objects, and which are candidates for semantic mapping? |
| [`semantic-analysis.html`](docs/semantic-analysis.html) | Object types and materials against AAT, place and time, makers, subjects, every field, a semantic map, every object |
| [`vector-space.html`](docs/vector-space.html) | How should the objects be embedded? A faceted space, tested by hiding a field |
| [`reconciliation.html`](docs/reconciliation.html) | Which Wikidata, AAT, TGN, ULAN, Pleiades and PeriodO entries match the department's sites, periods, rulers, types and materials? |
| [`diagnostics.html`](docs/diagnostics.html) | What does the harvester store, and how does the record model read each record? |
| [`live.html`](docs/live.html) | The same audit on today's API records, with images, measurements and geography |

## How the data gets to the pages

The Met refuses requests made by web pages on other sites, so the pages read data published with the site:

| Action | Does | Publishes |
|---|---|---|
| **Harvest Met records** ([`harvest.yml`](.github/workflows/harvest.yml)) | harvests department 10 from the Collection API (`analysis/fetch_api.py`), resuming from a cache | `docs/data/dept10/` |
| **Reconcile vocabularies** ([`reconcile.yml`](.github/workflows/reconcile.yml)) | matches place, time, type, material and maker values to Wikidata and the Getty vocabularies, after each harvest | `docs/data/reconciled/` |
| **Vector space** ([`vector-space.yml`](.github/workflows/vector-space.yml)) | field survey and vector space on the snapshot, after each reconciliation | `docs/data/fields/`, `docs/data/vectors/` |
| **Site** ([`site.yml`](.github/workflows/site.yml)) | downloads the Open Access CSV, builds the front page, the audit and the diagnostics | `index.html`, `docs/semantic-analysis.html`, `docs/objects.json` |

## Run locally

```bash
pip install -r analysis/requirements.txt -r diagnostics/requirements-dev.txt
python diagnostics/server.py                  # diagnostics on http://127.0.0.1:8765, reading data/met/objects
python analysis/fetch_api.py --limit 500      # harvest -> analysis/out/met_dept10.jsonl
python analysis/publish_snapshot.py           # -> docs/data/dept10/

export MET_CSV=/path/to/MetObjects.csv        # https://github.com/metmuseum/openaccess
python analysis/analyze.py && python analysis/survey.py && python analysis/site_data.py
python analysis/build_site.py                 # index.html
python analysis/build_audit.py                # docs/semantic-analysis.html, docs/objects.json
python diagnostics/build_static.py            # docs/diagnostics.html (and the AAT tables in docs/live.html)
make test
```

`make help` lists the same steps. The field survey and the vector space need the snapshot
(`python analysis/field_survey.py`, `python analysis/vector_space.py`; the latter downloads two sentence models).

## Layout

```
analysis/        department.py (the department's fields and word lists), the CSV analysis (analyze.py, survey.py,
                 site_data.py), page builders (build_site.py, build_audit.py and their templates), the API harvest
                 and snapshot, the field survey and the vector space
met_harvester/   API client, record model, AAT lookup tables (aat.py)
diagnostics/     the diagnostics server and page, and the browser version's back end (static_backend.js)
docs/            the GitHub Pages site and published data; docs/notes/ the project notes
```

## Notes
[Department](docs/notes/DEPARTMENT.md) · [field survey](docs/notes/FIELD_SURVEY.md) ·
[vector space](docs/notes/VECTOR_SPACE.md)

The record model and the base AAT tables originally came from paa_graph_kb (MIT). The Met's data is CC0. Licence:
GPL-3.0-or-later.
