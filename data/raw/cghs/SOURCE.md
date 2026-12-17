# CGHS Ahmedabad snapshot — OFFICIAL

- File: `ahmedabad-official-2026-12-17.csv` (42 rows, all Empanelled,
  Ahmedabad, Gujarat; 26 NABH, 2 NABL, 14 unaccredited)
- Source: official Central Government Health Scheme portal,
  cghs.mohfw.gov.in, CSV downloaded via live browser 2026-12-17
  (`Central_Government_Health_Scheme.csv`). Import:
  `python3 scripts/import_cghs_official.py <downloaded.csv>`.
- Replaces the 2026-12-09 pacllatestnews mirror snapshot (same 42
  facilities, name-for-name; mirror file removed from repo HEAD).
  Official adds HFR ID, accreditation, validity from/to, full
  specialties (concatenated in source, segmented at import), and
  lat/lng from the official Map link for all 42.
- Privacy: official `HCO Nodal Contact` column (personal mobiles)
  dropped at import, never committed; CGHS phones are therefore empty
  in the processed dataset.
