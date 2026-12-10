# Vocabulary reconciliation

`analysis/reconcile.py`, run by the **Reconcile vocabularies** Action after each harvest; results in
`docs/data/reconciled/entities.json`, shown on [the Vocabularies page](../reconciliation.html). The **Vector space**
Action runs after it.

## Services (checked by `analysis/probe_vocab.py`, 2026-12-10)

- Wikidata: `wbsearchentities` and query.wikidata.org: both answer.
- Getty reconciliation service (`services.getty.edu/vocab/reconcile/`, POST): answers for AAT, TGN and ULAN.
- Getty records on the new platform (`data.getty.edu/vocab/<vocab>/<id>`): Linked Art JSON with `_label`,
  `part_of` (places) and broader terms; some TGN identifiers return 404.
- Getty SPARQL: the new endpoint returns no rows for a record's IRI; the old one returns 404. Not used.

## Rules

A value is matched when a candidate's name (or other name) is the value, its type fits the field, and, for sites,
dynasties and rulers, it is connected to Egypt. For object types and materials, the Wikidata item whose AAT identifier
the Getty search also returns is preferred, single artworks on Wikidata (many Met objects have items) are left out,
and an AAT entry named exactly as the value wins over a Wikidata item that points elsewhere ("scarab" is "scarabs
(carvings)", not the beetle family). A TGN place matched by name alone must lie in Egypt or Sudan. "Lisht North" and
"Southern Asasif" are matched to the larger site and marked *broader*. Corrections: `analysis/reconcile_overrides.json`.

## Results (run of 2026-12-10, 25,823 objects)

| Field | Matched values | Mentions linked |
|---|---|---|
| site | 106 of 221 | 89% |
| region | 14 of 41 | 77% |
| period | 47 of 131 | 88% |
| dynasty | 31 of 31 | 100% |
| ruler | 102 of 190 | 95% |
| type | 286 of 515 | 78% |
| material | 203 of 368 | 88% |
| maker | 11 of 21 | 94% |

## Effect on the vector space

The fourth space in `docs/data/vectors/evaluation.json` adds the matched terms to each facet. With bge-small, object
type is recovered 64.8% without terms and 64.6% with them,
dynasty 84.4% and 84.9%, site 84.9%
and 84.9%. A term is a fixed translation of a Met value, so it rarely changes which
objects share a value; it helps where several of the Met's forms map to one concept. The terms are more useful as
links (to Pleiades, TGN, PeriodO) than as text for the embedding.

## Open

- Values left for *review* (two equal candidates, or one that passes only some tests): the page lists them with
  their candidates.
- Object types the AAT has no entry for (jar label, sealing as an object): candidates for local terms.
