# Field survey

Computed by `analysis/field_survey.py` from the published API snapshot (`docs/data/dept10/`, written by the
**Harvest Met records** Action); the **Vector space** Action recomputes it after each harvest. Full figures in
`docs/data/fields/survey.json` and on [fields.html](../fields.html).

## Roles
Each API field gets a role from its kind and coverage (`recommend()` in the script):

| Role | Rule | Use |
|---|---|---|
| Core | descriptive, filled for half the objects or more | in every object vector |
| Supporting | descriptive, filled for 3–50 % | embedded when present, never a penalty when absent |
| Sparse | descriptive, under 3 % | not embedded |
| Structured | dates, dimensions, measurements | numbers beside the vector (time bank), size for joins |
| Exact | objectID, accessionNumber | exact matching, never embedded |
| Link | ULAN, Wikidata, AAT URLs | graph edges |
| Image | primaryImage, additionalImages | a separate CLIP space, joined at object level |

## What to expect for Egyptian Art
From the Open Access CSV (see [DEPARTMENT.md](DEPARTMENT.md)): period, region, subregion, excavation and dynasty
should come out as core; reign and locus as supporting; culture and classification as empty. Documentation depth
is grouped by period here (there is no classification), and by accession decade. The figures from the API snapshot
appear here after the first harvest.
