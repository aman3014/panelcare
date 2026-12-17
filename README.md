# Empanelled Care Directory

One searchable directory of empanelled doctors/hospitals across Indian
employment-linked medical schemes, starting with Ahmedabad/Gandhinagar.

## Schemes

| Scheme | Who | Source of truth | Status |
|---|---|---|---|
| CHSS (ISRO) | ISRO staff/families | Papa's 358-row list (301 Ahmedabad, 57 Gandhinagar); no live public directory, only old station PDFs | Seed data exists locally, geocoding quality poor — see `docs/data-quality.md` |
| CGHS | Central govt employees/pensioners | Official live directory, cghs.mohfw.gov.in (HEM 2.0), city-wise | To pull: Ahmedabad first |
| ECHS | Ex-servicemen | echs.gov.in lists (~19 facilities in Ahmedabad) | To pull: Ahmedabad first |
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

1. Import Papa's 358 CHSS rows into the unified schema (no geocoding yet).
2. Pull CGHS Ahmedabad + ECHS Ahmedabad from official sources, snapshot raw.
3. Dedupe across schemes (name + PIN + phone), report overlap vs CHSS 358.
4. Geocode with PIN-first strategy; flag match level per row, never
   present sector/city-centre pins as exact clinic locations.
5. Simple search UI (name / specialty / area / scheme) over the JSONL.
