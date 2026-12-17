# PM-JAY / Ayushman (Gujarat PMJAY-MA) empanelled hospitals, Ahmedabad + Gandhinagar

Fetched: 2026-12-17. **Mirror snapshot, not an official pull** — see blocker.

## Files

- `ahmedabad-2026-11-13.csv` — 184 rows (61 Government, 123 Private).
- `gandhinagar-2026-11-13.csv` — 50 rows (25 Government, 25 Private).

Source pages (single-page district lists, robots.txt: `Allow: /` except
/admin/; fetched once each, 2s apart):
https://gujaratgoverment.com/pmjay-hospitals/ahmedabad and
https://gujaratgoverment.com/pmjay-hospitals/gandhinagar
("Gujarat Goverment" is an independent site, not a government site despite
the name.) Each page states: "The list is taken from the National Health
Authority hospital empanelment portal and was last checked on 13 Nov 2026"
— hence the file dates. Card counts parsed (184 / 50) match the pages'
stated totals and gov/private splits exactly.

Columns: name, district, address, hospital_type (Government/Private),
facility_type, pmjay_hospital_id (HS24…/HOSP24…), empanelled_since
(month-year as listed), specialties (full list — the page's "+N more"
title attribute was expanded), specialty_codes (page's data-s codes),
lat/lon (from the page's Google Maps directions link; provenance of the
coordinates is the mirror's, unverified). Every row has an ID and lat/lon;
164/184 Ahmedabad and 41/50 Gandhinagar rows list specialties. No contact
persons, phones or emails are published on these pages; none added.

## Official source / blocker

Official search is the NHA Hospital Empanelment Module,
https://hem.nha.gov.in/search (by PIN/district/facility name), and the
older https://hospitals.pmjay.gov.in/Search/ (state/district/type/
speciality + captcha). From this VM on 2026-12-17: hem.nha.gov.in returned
403 (including robots.txt) and hospitals.pmjay.gov.in returned an empty
reply; the older search also requires solving a captcha per query. No
login, captcha-solving or API-key route was attempted. The documented
ABDM/UHI PM-JAY HEM discovery API needs HIE-CM Milestone 2 onboarding,
signed calls and a public callback — not a public scrape. National scale
for context: 39,728 empanelled hospitals reported 6 Dec 2026 (PIB via
secondary guides); no official national PDF/CSV list was found.

## Cross-checks / disagreement

Other mirrors disagree on Ahmedabad count, so do not treat 184 as settled:
pmjayhospitals.com lists 226 (incl. "Only CGHS" rows), happyinsurance.in
162 under PM-JAY/PMJAY-MA (checked Aug 2026), hexahealth 124, an older
apniyojana table 261. Differences likely mix empanelment type (PMJAY vs
Only CGHS/CAPF), CHC/PHC inclusion and snapshot date. Verify against
hem.nha.gov.in/search before relying on empanelment.

## Update 2026-12-17 (live browser): official HEM count

Official NHA HEM (hem.nha.gov.in) checked via live browser:
Ahmedabad 209 empanelled (61 Government + 148 Private), vs this
mirror's 184 (61 Government + 123 Private) — government count agrees,
mirror is missing ~25 private hospitals. Paginated HEM scrape NOT
done yet (deferred); mirror rows remain in the dataset until then.
