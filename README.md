# Panelcare — CHSS directory

CHSS-only searchable directory in Ahmedabad & Gandhinagar only. **Dataset is now exactly Papa's final list** (`Doctor_Panel_Final.xlsx`, uploaded 2026-12-17: 358 rows, one per doctor per clinic, Ahmedabad 304 + Gandhinagar 54, all named/pinned/with speciality, 211 with landline, 342 with timings) — Papa asked to keep our list, replacing the expanded 711-facility CHSS union. Rebuild: `python3 scripts/import_papa_final.py` (raw workbook stays out of this public repo; personal mobiles/emails stripped, landlines only). Earlier expanded-union history below is retained for reference; other schemes' raw snapshots remain in `data/raw/` but are not shown.

## Schemes

| Scheme | Who | Source of truth | Status |
|---|---|---|---|
| CHSS (ISRO) | ISRO staff/families | Papa's 358-row list + SAC Ansh public list (251) + IPR CHSS list (ipr.res.in/chss-info, updated 2026-06-16, 416 entries Ahmedabad+Gandhinagar) | Imported 2026-12-17 → `data/processed/chss-ahmedabad.csv`; raw seed kept out of repo |
| CGHS | Central govt employees/pensioners | Official live directory, cghs.mohfw.gov.in (HEM 2.0), city-wise | Ahmedabad official CSV 2026-12-17 (42) via live browser — see `data/raw/cghs/SOURCE.md` |
| ECHS | Ex-servicemen | echs.gov.in lists | Ahmedabad snapshot 2026-12-17 (20) via mirror; official list blank/down 2026-12-17 — see `data/raw/echs/SOURCE.md` |
| GMDC | GMDC employees | No public directory found; internal tie-ups | Parked until a source appears |

## Idea

Same model in every scheme — empanelled panel + package rates +
cashless/reimbursement — only the employer, card and doctor list differ.
So: one facility record, many scheme memberships. A hospital empanelled
under CGHS + ECHS + CHSS is one row with three memberships, which makes
overlap/coverage questions ("where can both Papa and a CGHS card go?")
a simple filter.

## Layout

- `data/raw/<scheme>/` — untouched source snapshots, dated. Never edit.
- `data/processed/` — normalised output (`facilities.jsonl`).
- `src/empanelled/` — normalise, dedupe, geocode pipeline.
- `docs/` — schema, source notes, data-quality log.

## First milestones

1. ~~Import Papa's 358 CHSS rows~~ done 2026-12-17 (v5 geocodes included,
   match_level per row; 252/358 rows have no facility name in the seed).
2. ~~Pull CGHS + ECHS Ahmedabad~~ CGHS official CSV pulled 2026-12-17
   (42, same facilities as mirror, +HFR ID/accreditation/coords; nodal
   mobiles dropped). ECHS official list blank/down 2026-12-17, mirror
   (20) retained.
3. ~~Dedupe across schemes~~ done: 420 rows → 406 facilities; 9 CGHS∩ECHS,
   1 CGHS∩CHSS + 1 ECHS∩CHSS exact, plus fuzzy CHSS matches — see
   `data/processed/overlap-report.json`. Rebuild: `python3 scripts/build_dataset.py <chss-xlsx>`.
4. Geocode with PIN-first strategy; flag match level per row, never
   present sector/city-centre pins as exact clinic locations.
5. Simple search UI (name / specialty / area / scheme) over the JSONL.

## Union dataset (2026-12-17 expansion)

`data/processed/facilities.jsonl`: **1,126 deduped facilities** (union, one row
per facility, scheme memberships merged): CHSS 864, PM-JAY 231, CGHS 42,
ESIC 25, ECHS 20; 45 multi-scheme. Sources: PM-JAY Ahmedabad 184 +
Gandhinagar 50 (mirror of NHA HEM, checked 2026-11-13), ESIC Gujarat 12+13
(official PDFs transcribed), CHSS station lists 682 rows (SAC Ahmedabad
2022/2017, Bengaluru URSC/RRI, Mumbai BARC, Hyderabad NFC; sanitized in
`data/raw/chss-public/`, personal mobiles stripped). 32 CHSS seed names
recovered by address match (>=0.85); 220 still name-missing.
Official CGHS pulled via live browser 2026-12-17 (42 Ahmedabad,
replacing mirror; counts unchanged at 1,126). SAC Ansh CHSS list
found public 2026-12-17 (251 entries, no login): union now **1,146
facilities** (CHSS 888, multi-scheme 48), 16 more seed names
recovered (204 name-missing remain, mostly Gandhinagar/IPR), 20 new
facilities, landline phones on 197. Rebuild:
`python3 scripts/import_ansh_chss.py --fetch` (raw JSON with mobiles
stays gitignored; sanitized CSV in `data/raw/chss-public/`).
See `data/processed/ansh-import-report.json`. ECHS official list
blank/down that day (mirror retained); PM-JAY official HEM shows
Ahmedabad 209 (61 gov + 148 private) vs mirror 184 — paginated HEM
scrape deferred, see `data/raw/pmjay/SOURCE.md`. Rebuild union: restore base then
`python3 scripts/build_union.py`. See `data/processed/union-report.json`.

IPR CHSS list imported 2026-12-17: union now **1,270 facilities** (CHSS 1,018, multi-scheme 53), **193 seed names recovered** (11 name-missing remain), 124 new facilities, landlines on 385. Direct ipr.res.in fetch blocked from VM; extracted via crawler text. See `data/processed/ipr-import-report.json`, `scripts/import_ipr_chss.py`.

Manual identification 2026-12-17 of last 11 name-missing seed rows:
5 identified high-confidence (PHC Hearing Health Care, Chandkheda Dental
Clinic; duplicates merged: Jayprakash Vyas, Infocus Diagnostics 45/B,
Harmony Hospital), 6 left unidentified (ambiguous unit/landmark).
Union now **1,267 facilities**, 6 name-missing remain.
See `data/processed/manual-identify-report.json`,
`scripts/manual_identify_seed.py`.

## Web app

`docs/` is a map-first static UI (Leaflet/OpenStreetMap, clustered pins,
search + scheme/specialisation/city/type filters floating over the map,
results as a bottom sheet on mobile / side panel on desktop, facility
detail card, near-me sorting, call + directions links), served via
GitHub Pages (currently `gh-pages` branch root — verified 2026-12-17: main push did not update live site, gh-pages push did; switch Settings → Pages to main `/docs` to consolidate, then delete gh-pages) at https://aman3014.github.io/panelcare/
Regenerate its data with `python3 scripts/build_web.py`. The same
`docs/data.json` can power an Android build.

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


## CHSS-only cleanup (2026-12-17)

`scripts/build_web.py` now emits CHSS-only Ahmedabad+Gandhinagar `docs/data.json` (711 facilities after dedupe/enrichment; no city filter): alias merges (CIMS/Marengo, Apollo Bhat, HCG Sola/Mithakhali, Apex Heart, Bodyline, Sanjivani, Shalby SG Highway, Akhandanand, Aashka), generic/truncated names flagged with specialties dropped, CHSS restrictions extracted to a structured field, landline phones/timings extracted, type re-derived, pin outliers vs area median flagged unverified, multispeciality hospitals flagged for lay search. UI: no scheme/city filter, facet counts, URL state + shareable facility links, clear-all/reset-map, debounced fuzzy/PIN search with synonyms (heart -> Cardiology + multispeciality), sort, legend, near-me fallback. Stats: `data/processed/chss-web-report.json`.

## Android app (2026-12-17)

One shared codebase: `docs/` is the single source for web **and** Android.
`scripts/build_android.sh` copies `docs/index.html`, `docs/data.json` and
`docs/vendor/` into the APK at build time and wraps them in the thin native
shell in `android/` (WebView + offline asset serving + tel:/Maps intents +
location permission). Fix a bug once in `docs/`, push for web, rerun the
script and resend the APK for Android — nothing to sync by hand.
Directory/search work offline; only map tiles need internet.
Signing key is kept outside this public repo (`~/workspace/panelcare-signing/`);
updates must be signed with the same key or Android will refuse the install.
