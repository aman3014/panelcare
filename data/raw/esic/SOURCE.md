# ESIC tie-up hospitals, Gujarat / Ahmedabad-Gandhinagar snapshots

Fetched/transcribed: 2026-12-17. Official source (esic.gov.in PDFs), but see
blocker below — rows were transcribed from the search-crawler text of the
official PDFs, not from a direct download, so treat specialty/address text
as transcription-grade and re-pull the PDFs before relying on details.

## Files

- `gujarat-2026-01-12.csv` — 12 rows.
  "TIE UP HOSPITALS FOR ESI BENEFICIARIES, GUJARAT", ESIC Regional Office
  Ahmedabad, published 12/01/2026 (console 1150/2026, 198.95 KB) on the
  official List of Tie-up Hospitals index (esic.gov.in/ssts/index/page:3).
  PDF: https://esic.gov.in/attachments/sstfile/TIE_UP_HOSPITALS_FOR_ESI_BENEFICIARIES_GUJARAT_1768219593.pdf
  All 12 are government institutes (U N Mehta x3, GCRI x4, GMERS x2, SVP,
  AIIMS Rajkot, IKDRC); districts Ahmedabad 5, Gandhinagar 2, Rajkot 3,
  Patan 1, Bhavnagar 1. Validity to Dec 2027 on every row. This is NOT the
  full private SST panel.
- `ahmedabad-gandhinagar-sst-2025-12-17.csv` — 13 rows (5 Ahmedabad
  diagnostics + 7 Ahmedabad hospitals + 1 Gandhinagar hospital).
  "list of tie up hospital for SST care in Gujarat Region", published
  17/12/2025 (console 1125/2025, 145.73 KB).
  PDF: https://mcnaroda.esic.gov.in/attachments/sstfile/list_of_tie_up_hospital_for_SST_care_in_Gujarat_Region_1765956414.pdf
  Ahmedabad/Gandhinagar rows only; the same PDF also lists Vadodara-region
  (9) and Surat-region (5) hospitals and 3 non-Ahmedabad diagnostics, not
  transcribed. **Validity on these rows expired Jan–Mar 2026** (one
  diagnostic row shows no date in the extracted text) — kept as a dated
  snapshot of the private SST panel shape, not as current empanelment.
  Hospital Sr. No. 5 in the Ahmedabad section is missing from the crawler
  text extraction; not invented.

## Personal data stripped

Both source PDFs carry a named contact person, personal mobile and email
per facility. All three are omitted from the CSVs. No phone/email columns.

## Blockers / not pulled

- Direct download from esic.gov.in (and mcnaroda/rogujarat/romp subdomains)
  failed from this VM on 2026-12-17: timeouts / "Empty reply from server"
  after proxy CONNECT, including robots.txt. No login was attempted.
- No ESIC empanelled-hospitals .xlsx was found: search hits titled
  ".xlsx" resolve to PDFs under /attachments/sstfile/. ESIC publishes
  region-wise PDF lists via the ssts index, not one national spreadsheet.
- Newer official list exists but could not be fetched for the same reason:
  "List of SST tie up Hospitals and Diagnostics centre by RO-Ahmedabad for
  Gujarat region as on 15.06.2026", published 24/06/2026 (console
  1197/2026, 252.28 KB), plus a 13/05/2026 RO Ahmedabad SST list
  (1191/2026). Re-pull one of these from a network ESIC accepts; it should
  supersede both files above.
- Separate panel not pulled: ESIC employees/pensioners cashless /
  reimbursement tie-ups in Ahmedabad (circulars 10.12.2025, 28.01.2026,
  24.04.2026 on the same index) — different beneficiary group from IPs.
