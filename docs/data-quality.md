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
