# CHSS station lists — source pull 2026-12-17

⚠️ `data/raw/chss/` is in `.gitignore` (Papa's raw list / personal contact
data), so everything here — including this file — is **local only** until
that is revisited. Nothing in `data/processed/` was touched.

Layout: `pdf/` downloaded PDFs, `text/` pdftotext / Scribd span dumps,
`csv/` parsed rows, `parse_scribd.py` + `parse_all.py` reproducible parsers.
CSV columns: source, station, as_on, specialty, name, address, pin,
timings, phone_raw, phone_clinic, phone_flag, page.

Phone policy: `phone_raw` verbatim as published (gitignored dir);
`phone_clinic` strips 10-digit mobiles (6–9 start) and (R)/(M)-labelled
numbers, keeping landline/clinic numbers; `phone_flag` =
`mobile_or_residence_stripped` where that happened. Doctor mobiles in
these lists are published panel contacts, but treat as personal — do not
publish `phone_raw` without deciding this first.

## Ahmedabad / Gandhinagar (the seed's station)

| Source | As on | Rows parsed | How obtained |
|---|---|---|---|
| SAC CHSS Doctor List, 25pp | 2022-10-01 | **289** (270 unique names; multi-location doctors repeat) | Scribd mirror https://www.scribd.com/document/654942023/Doctor-List — download gated, so text layer extracted from public embed with span coordinates (`parse_scribd.py`), 2-column cards split by x. Same doc also at Scribd 956318970 (Romanian UI mirror). |
| SAC CHSS Approved List (AMOs, hospitals, dispensaries, specialists), 39pp | 2017-06-01 | **246** | Scribd https://www.scribd.com/document/679730114/ahmedabad-doc, same span extraction. A slightly later revision (as on 26 Oct 2017, 41pp) is on DocsLib https://docslib.org/download/7750367/approved-list-of — preview text only, download gated; not parsed. |
| SAC CHSS empanelled RT-PCR labs + medical stores, 1p | 2021-04-27 (PDF date) | 10 (6 labs + 4 stores, transcribed) | Official: https://www.sac.gov.in/file/Covid/Medical%20Store%20&%20Testing%20Lab%20Info_v.2.pdf → `pdf/sac-ahmedabad-rtpcr-empanelled.pdf` |
| PRL CHSS scheme document, 13pp | 2019-08-19 (PDF date) | 0 (scheme rules, no panel list) | Official: https://www.prl.res.in/pension/assets/pdf/chssdoc.pdf. Lists CHSS stations: Ahmedabad, Bangalore, Hassan, Hyderabad, Lucknow, Mahendragiri, Nagercoil, Shillong, Sriharikota, Thiruvananthapuram, Tirupathi, Valiamala, Mumbai (DAE reciprocal). PRL itself runs Navrangpura + Thaltej dispensaries and refers to CHSS empanelled specialists (prl.res.in dispensary page) — no public PRL panel list found. |
| IPR (Bhat, Gandhinagar) | — | 0 | No public panel list found. Only empanelment advertisements: Advt IPR/CHSS/1/2019 (areas/specialties sought, no names; cppipr.res.in PDF refuses direct download) and AMO-IPR contract advt CHSS/01/2026 (~3,000 beneficiaries). |
| SAC current list | current | — | Now in SAC's employee "Ansh" PWA (sac.gov.in/Ansh — "View Latest Doctors / Hospital / Lab. List", search by specialisation/address). No public PDF newer than 2022 found; Ansh presumably needs employee login. **This is the obvious route to a current Ahmedabad list if Papa can open it.** |

2022 list quality: specialty on every row (Hospital 52, GP/AMO 31,
Pathologist 22, Physician 20, Ophthalmic 19, …), PIN on 286/289,
clinic phone surviving mobile-strip on 175/289, timings on most.
Addresses are truncated at card width in the original (e.g.
"SHRI NARAYAN GURU CULTURAL MIS") — kept verbatim, title-cased.
Only 3/289 addresses mention Gandhinagar.

2017 list quality: weaker — name column is clipped in the source text
layer for many specialists (~83/246 names ≤8 chars, e.g. just "Dr."),
some section headings (Ayurveda, ENT, Gynaecology, Orthopaedics…)
weren't detected so those rows carry the previous section as specialty,
and timings are mixed into `phone_raw`. Use as cross-check, not primary.

### Recovering names for the 252 name-missing seed rows

Token-overlap match of 2022+2017 addresses against
`data/processed/chss-ahmedabad.csv` addresses (stopwords removed,
score = shared/min tokens):

- score 1.00: 21 seed rows; ≥0.85: 26; ≥0.75: 49; ≥0.65: 64; ≥0.50: 94
- Spot checks: exact matches are real (e.g. row 4 = Dr Arvind T Panchal,
  E/G-1 Krishnabaug Flats Ranip; row 7 = Dr Suresh K Patel, Sarvodaynagar
  Sola Road). At 0.50 several are false (same road/complex, different
  clinic). **Realistic recoverable: ~25–50 names with manual review,
  not 252.** The seed is evidently a different/newer panel than SAC 2022:
  54/358 seed rows are Gandhinagar vs 3/289 in SAC 2022, suggesting the
  seed merges SAC + IPR (Bhat/Gandhinagar) and/or is post-2022. IPR's
  list (or Ansh) is needed for the Gandhinagar names.

## Other CHSS stations

| Station | Source | As on | Rows | Notes |
|---|---|---|---|---|
| Bengaluru (URSC/ISRO) | CHSS Panel Hospitals, 16pp, PDF title "SAMWAD \| URSC" | 2026-09-29 | **70** | Google Drive mirror https://drive.google.com/file/d/15xqx-PFWNwYUGmDeN0byqMsjxGKZZI7J/view downloaded → `pdf/`. Sr numbers in source skip 11/27/60/62/65, so 70 is complete. Branches merged into the parent row's address/specialty; contact-person mobiles in specialty column — strip before publishing. |
| Bengaluru (RRI/DAE) | RRI empanelled hospitals, 5pp | 2026-12-09 (PDF date) | 34 | Official https://www.rri.res.in/sites/default/files/hospitals/RRI-Empanelled-Hospitals-List.pdf. Mix of CHSS / CGHS / 20%-discount rows — facility kept in `specialty`. Name = first line, full block in `address`. |
| Hyderabad (NFC/DAE) | Zonal hospitals, Ref NFC/CHSS/04/2025 | 2025-04-01 | 18 (16 numbered, branches split) | Official https://www.nfc.gov.in/pdf/chss/list-of-zonal-hospitals-hyd.pdf — server refuses direct download (empty reply); transcribed from crawled text, mobiles omitted. No NRSC/ISRO Hyderabad list found (only RFPs mentioning empanelled hospitals in Hyderabad/Shadnagar). |
| Mumbai (BARC/DAE) | BARC Hospital panel hospitals, 6pp | 2021-05-05 | **74** | Mirror https://paramanuseniorshealth.org/files/panel-hospitals-of-barc-hospital.pdf (states downloaded from BARC Hospital website that date). No newer public BARC list found. |
| Kolkata (VECC/DAE) | List of Hospitals empanelled under CHSS VECC | **2026-12-01** | not parsed | Current and official: https://www.vecc.gov.in/chss-circular (also 2026-10-01, 2026-03-30, 2026-01-16 editions). PDF text extraction failed in this pull and the fetch was not retried — download from the circular page. Best-maintained public CHSS list found. |
| Thiruvananthapuram (VSSC/ISRO) | — | — | 0 | No panel list found. Only a Nov 2026 RFP for empanelment of pharmacy outlets (vssc.gov.in) whose Annexure-E lists locations where AMOs/hospitals exist, not names. |
| Others (Hassan, Sriharikota, Mahendragiri, Lucknow, Shillong, Tirupati…) | — | — | 0 | No public lists found in this pull. DAE AMD regional CHSS (Jaipur/Shillong/Jamshedpur/Nagpur, 2018 OM) names a few zonal hospitals/AMAs in an annexure — not pulled. |

## Mirrors (HexaHealth / cgseva / sarkarilist)

No CHSS scheme list found on any of them (site searches returned
nothing for CHSS; HexaHealth has CGHS/ECHS/PM-JAY lists only, as already
used for ECHS). CHSS has no aggregator mirror — station PDFs above are
the only public source. Counts therefore: n/a.

## Blockers / next steps

1. **Current Ahmedabad list**: SAC Ansh PWA (employee login) or IPR
   internal list — neither public. Papa opening Ansh would supersede
   both the 2022 list and possibly the seed.
2. Scribd/DocsLib downloads are gated; span-text extraction worked for
   2022 (clean) and 2017 (clipped names). The Oct-2017 DocsLib revision
   would need the same treatment via its preview or a Scribd copy.
3. NFC + IPR servers refuse direct PDF download; VECC PDF needs a
   manual download from its circular page.
4. Decide phone publication policy before any of this leaves the
   gitignored dir; `phone_clinic` is the publishable column.
5. Name recovery for seed: manual review of the ~49 ≥0.75 matches is
   the cheap win; Gandhinagar rows need IPR/Ansh.

## Update 2026-12-17: SAC Ansh list IS public

`https://www.sac.gov.in/Ansh/doctors.html` loads without login and
fetches `data/DoctorsData.json` (version `2026-2`, **251 entries**):
name, discipline, medicine type, area, timings, phone, address, PIN,
geolocation for every row. Imported via `scripts/import_ansh_chss.py`;
sanitized snapshot `sac-ansh-current-2026-12-17.csv` (clinic landlines
kept on 204/251, mobiles/(R) stripped; raw JSON with mobiles stays in
gitignored `data/raw/chss/`). This supersedes blocker 1 above for SAC
Ahmedabad — no employee login or Papa export needed. IPR/Gandhinagar
rows in the seed are still mostly unmatched (only 3 Ansh rows mention
Gandhinagar).
