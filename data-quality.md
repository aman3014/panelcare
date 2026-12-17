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

## Ansh import 2026-12-17
- SAC Ansh public list (data version 2026-2): 251 entries, all with
  geolocation + PIN; 204 keep a clinic landline after mobile-strip.
- Union 1,126 -> 1,146 facilities (CHSS 864 -> 888, multi-scheme
  45 -> 48): 16 seed names recovered by address match (score>=0.70,
  greedy 1-to-1; 204 name-missing remain, mostly Gandhinagar/IPR),
  200 merged into existing, 15 branch rows collapsed by name+city
  convention, 20 new (incl. Devasya x4 branches collapsed to 1 row,
  Pushya, Palash Eye/Dental, K. D. Hospital, Sterling Cancer).
  Details: `data/processed/ansh-import-report.json`.
- Names are truncated in source for some rows (e.g. "Pixel Dignostics
  (Usmanpura", "Aashka Hospitals Pri") — kept verbatim.
- Pre-existing issue spotted: ~23 mobile numbers embedded in
  specialties/address text from the earlier station-list union
  (e.g. Bengaluru contact persons) are in facilities.jsonl; not from
  Ansh. Scrub in a follow-up.

## IPR import 2026-12-17
- IPR CHSS list (ipr.res.in/chss-info, PDF last updated 2026-06-16,
  Ahmedabad + Gandhinagar): 418 entries extracted from crawler text
  (direct VM fetch blocked — empty reply; PDF not in Wayback),
  416 after exact dedupe. Mobiles/emails stripped, landlines only
  (verified 0 mobile patterns in snapshot/report).
- Union 1,146 -> 1,270 facilities (CHSS 888 -> 1,018, multi-scheme
  48 -> 53): **193 seed names recovered** (204 -> 11 name-missing;
  seed addresses match IPR PDF near-verbatim, lowest score 0.77),
  66 merged into existing, 33 branch rows collapsed, 124 new.
  Details: `data/processed/ipr-import-report.json`.
- Excluded tail of PDF: TIFR Bangalore link + 6 Heavy Water Plant
  Baroda hospital names (no addresses) — not imported.

## Fill-missing 2026-12-17

Fill-missing + dedupe 2026-12-17 (`scripts/fill_missing.py`, Nominatim
rate-limited + cached in `data/processed/geocode-cache.json`):
37 duplicate rows merged (same normalised name + similar address /
same phone / near coords; e.g. Dr Vipul Thakkar 5 listings -> 2 genuine
branches, Sector 3/D and Koba, both pinned; Dr Rajesh Patel Radhe
Clinic Sector 2/C now pinned). Genuine branches kept with area labels.
Coordinates: 480 missing -> 42 missing (web: 1,183/1,225 pinned;
exact/street/area match_level kept, approx. pins labelled in UI).
Specialisation inferred for 147 rows from name/type; 101 rows still
have none, 223 no canonical specialisation. 47 embedded personal
mobiles scrubbed from 23 rows (verified 0 remain). 1 of 6 nameless
rows identified (C-5 Sector 21 Gandhinagar = P. Manubhai Medical
Stores); 5 remain ambiguous. Union now **1,230 facilities**
(1,225 named in web data). Details:
`data/processed/fill-missing-report.json`.
