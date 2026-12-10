# Met Egyptian Art (dept. 10): diagnostics, fields, semantic mapping, vector space — context summary

## Goal
Understand what the Metropolitan Museum's Collection API and Open Access CSV say about the Egyptian Art department
(department 10), which fields can carry meaning into a semantic map, and propose and test a vector space for it.
The repository describes the Met's own data: it does not map onto Perseus or any staging graph.

## Origin (2026-12-09)
Replicated from the department 13 workflow (paa_met_semantic_mapping: harvest, diagnostics, field survey, semantic
analysis, vector space), without the Perseus parts (staging mapping, Perseus accession check) and without the
cross-collection discovery pipeline.

## What differs for Egyptian Art
- Culture and Classification are empty; place (Region › Subregion › Locus, Excavation) and time (Period › Dynasty
  › Reign) carry the description. `analysis/department.py` holds these choices; notes in `docs/notes/DEPARTMENT.md`.
- Front page Part 1 is "Documentation and shared vocabularies" (fields filled, hierarchies, AAT and Wikidata links);
  Part 2 (title anatomy, field agreement, place against period, object-name families, subjects, vocabulary map) as
  before.
- The metadata audit is built from `analysis/audit_template.html` by `analysis/build_audit.py`.
- Vector space facets: what, subject, material, place, period, maker, time; tests on object type, dynasty, site, maker.
- AAT: the static lookup tables miss most Egyptian object names; the audit lists them. A first Getty lookup was set
  aside (2026-12-09); since 2026-12-10 `analysis/reconcile.py` (the Reconcile vocabularies Action) matches sites,
  regions, periods, dynasties, rulers, object types, materials and makers to Wikidata and the Getty vocabularies
  (reconciliation service, and records from the new data.getty.edu/vocab platform), with Pleiades, PeriodO and
  Trismegistos identifiers taken from Wikidata. See docs/notes/VOCABULARIES.md and docs/reconciliation.html.
- Browser storage: IndexedDB `met-live-audit-dept10`.

## Files
`analysis/` (department.py, analyze.py, survey.py, site_data.py, build_site.py, build_audit.py,
fetch_api.py, publish_snapshot.py, field_survey.py, vector_space.py), `met_harvester/` (client, models, aat),
`diagnostics/` (server.py, index.html, static_backend.js, build_static.py), `docs/` (pages, data, notes);
Actions: harvest.yml, vector-space.yml, site.yml.
