# Vocabulary: AAT lookups

`met_harvester/aat.py` holds term → Getty AAT concept tables (object types, materials, techniques, cultures,
classifications). The base tables were written for Greek and Roman material, so most Egyptian object names reach
no term (on the CSV of 9 December 2026: 20,856 of 28,159 object names; scarab, amulet, jar label, sealing, bead,
shabti, inlay ... are the most common).

`analysis/aat_extend.py`, run by the **Site** Action, takes the most frequent unmapped object names and material
words (from `analysis/out/summary.json`) and asks the Getty SPARQL endpoint for an AAT concept whose English preferred
or alternative label is exactly the term or its plural, within the Objects facet (object names) or the Materials
facet (materials). A term is recorded only when exactly one concept answers, with that concept's preferred label, in
`met_harvester/aat_extended.json`; ambiguous and unfound terms go to `analysis/out/aat_unresolved.json` for a person
to decide. `aat.py` merges the file into its tables; the base tables win on conflict.

The lookup itself is the simple one the pages audit: exact match, then the first key found inside the term. The
audit shows where that goes wrong (a key inside another word, a vaguer key winning on table order); replacing the
substring fallback with whole-word, longest-key matching is the first fix it recommends.
