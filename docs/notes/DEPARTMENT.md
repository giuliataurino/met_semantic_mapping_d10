# Department 10, Egyptian Art

The Met's Open Access CSV lists 28,159 Egyptian Art objects (download of 9 December 2026). Their records are
documented by **place and time**, not by culture and classification:

| Field | Filled | Notes |
|---|---|---|
| Culture, Classification | 0 % | empty for every object |
| Period | 100 % | New Kingdom, Middle Kingdom, New Kingdom (Ramesside), Third Intermediate Period ... |
| Dynasty | 83 % | Dynasty 18, Dynasty 12, Dynasty 19–20 ... |
| Reign | 41 % | reign of Amenhotep III, Joint reign of Hatshepsut and Thutmose III ... |
| Region | 71 % | "Upper Egypt, Thebes", "Memphite Region", "Middle Egypt" (the site often after the comma) |
| Subregion | 68 % | Lisht North, Deir el-Bahri, Malqata, Asasif ... |
| Locus | 27 % | tomb, chamber, pit, foundation deposit |
| Excavation | 60 % | mostly "MMA excavations, <season>": the Museum's own |
| Geography type | 100 % | From, Probably from, Said to be from ... |

What that changes, all set in [`analysis/department.py`](../../analysis/department.py):

- **Place** is Region › Subregion › Locus (Region split at its comma), with the excavation; **time** is
  Period › Dynasty › Reign. Both are kept as hierarchies: a finer level only makes sense with the coarser ones.
- **Grouping** (profiles, documentation depth) is by period, since there is no classification.
- **Vector space**: a *place* facet replaces *culture*; the *period* facet carries period, dynasty and reign; the
  tests recover object type, dynasty and site.
- **Word lists** for titles and media: Egyptian materials (faience, steatite, travertine, cartonnage ...) and
  representational types (shabti, scarab, stela, amulet, coffin ...).
- **No staging graph**: the repository describes the Met's own data; vocabulary links are the static AAT lookup
  tables and the Met's own Wikidata and AAT tags. Most Egyptian object names find no term in those tables (the
  audit lists them); adding terms for the department's own types is left for later.
- The browser pages keep records in an IndexedDB database of their own (`met-live-audit-dept10`), apart from other
  departments' sites on the same github.io origin.
