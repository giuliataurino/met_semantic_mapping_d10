# Vector space for the department

Code: `analysis/vector_space.py`, run by the **Vector space** Action. Results: `docs/data/vectors/evaluation.json`
and [vector-space.html](../vector-space.html).

## Proposal
Facets, each embedded on its own (distinct values once), concatenated after L2 normalisation and scaling by the
square root of the weight, so cosine = weighted mean of facet cosines; missing facets are zero.

| Facet | Fields | Encoder | Weight |
|---|---|---|---|
| what | objectName (classification is empty here) | sentence embedding | 0.20 |
| subject | title's own words + tags | sentence embedding | 0.18 |
| material | medium | sentence embedding | 0.14 |
| place | region › subregion › locus + excavation | sentence embedding | 0.16 |
| period | period › dynasty › reign + objectDate | sentence embedding | 0.12 |
| maker | artist prefix + name (rare) | sentence embedding | 0.04 |
| time | objectBeginDate, objectEndDate | 64 Gaussian bumps, −7000..700 | 0.16 |

Place and time carry more weight than in a department documented by culture, because they are what this
department records; the maker facet carries little, because makers are rare (about 2 % of objects, mostly modern
copyists and draughtsmen).

## Tests
Counterfactual: hide one facet and ask the space to recover it from the others, on up to 3,000 query objects.

| Test | Label | Facet removed |
|---|---|---|
| object type | head of the object name ("Shabti, worker, Nauny" → shabti) | what |
| dynasty | dynasty | period |
| site | subregion | place |
| maker | same maker among the 10 nearest | maker |

Spaces compared: one sentence per object (MiniLM), faceted with all-MiniLM-L6-v2, faceted with
BAAI/bge-small-en-v1.5. Ablation: how many of the 10 nearest neighbours change when each facet is removed.

Leakage to keep in mind: titles often name the king ("Scarab inscribed with the name of Thutmose III"), so the subject
facet can recover a dynasty even with the period facet removed. That is information the record really holds, but
the dynasty test is easier than the site test for that reason.

## Next steps
- Images: a CLIP facet joined at object level.
- Vocabulary: AAT concepts for object names and media ([VOCABULARY.md](VOCABULARY.md)), places linked to the Getty
  TGN or Pleiades, each embedded with its broader terms.
- Domain model: fine-tune on pairs the department confirms (same tomb or locus, same excavation lot, same owner named
  in the object name).
