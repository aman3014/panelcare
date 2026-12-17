# Data quality notes

## CHSS seed (Papa's list)
- 358 rows: 301 Ahmedabad, 57 Gandhinagar.
- Only 105/358 have a PIN code; only 103 have a clean street name.
- Geocoding v2 filled all 358 but only 79 at street/building/PIN level;
  rest fell back to sector (220) or city (40) centres.
- Fix needed at source: separate columns (name/area/city/PIN/phone),
  PIN on every row, verified map pins.
- Public CHSS lists are old (SAC Ahmedabad 2017, doctor list 2022) —
  Papa's list is likely more current; online data only cross-checks
  addresses/phones.

## CGHS / ECHS
- CGHS: official live directory (HEM 2.0), no single PDF, panel changes
  through the year — snapshot with fetch date, re-pull periodically.
- ECHS: official lists + mirrors; verify against echs.gov.in before use.
- GMDC: no public directory found.

## Import 2026-12-17
- CHSS v5: 358 rows, confidence High 314 / Medium 32 / Unresolved 12.
  252 rows have no facility name (seed is addresses only) — flagged
  `name_missing`, so CHSS overlap with other schemes is undercounted.
- Privacy: one personal mobile embedded in a CHSS address was stripped;
  CGHS phones kept (facility contacts published on the panel list).
  Raw CHSS seed stays out of this public repo (`data/raw/chss/` gitignored).
- CGHS Ahmedabad 42 (mirror of cghs.mohfw.gov.in, checked 2026-12-09);
  ECHS Ahmedabad 20 (HexaHealth mirror, fetched 2026-12-17).
- Dedupe: 420 rows → 406 facilities. Exact merges: 9 CGHS∩ECHS,
  Sal Hospital CGHS∩CHSS, Eye Care Hospital ECHS∩CHSS (2 CHSS rows),
  2 CHSS-internal duplicates. Fuzzy name-in-address: AIMS + Diva Eye
  also appear in CHSS addresses. Details: `data/processed/overlap-report.json`.
