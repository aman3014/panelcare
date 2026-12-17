# Gujarat Mukhyamantri Amrutam (MA) / PMJAY-MA — state scheme note

Checked: 2026-12-17. No separate data file here: in Gujarat the MA scheme
runs converged with PM-JAY as "PMJAY-MA" on the same empanelled-hospital
list, so the Ahmedabad (184) and Gandhinagar (50) rows in
`data/raw/pmjay/` are the Gujarat state-scheme rows as well. Do not count
them twice as two schemes. See `data/raw/pmjay/SOURCE.md` for provenance
(mirror of the NHA HEM portal, checked 13 Nov 2026) and count disputes.

Official state sources found but not saved:

- Surat Municipal Corporation, "PMJAY-MA Yojna Ayushman Bharat Empanalled
  Hospital List" (official PDF, 12 pp, created 27 Jun 2024):
  https://www.suratmunicipal.gov.in/Content/Documents/Departments/PMJAY/PMJAYHospitals.pdf
  ~80 hospital codes for Surat district. Not saved: stale (2024), outside
  the Ahmedabad/Gandhinagar scope, and every row carries a named nodal
  officer + personal mobile, which would need stripping from a messy
  layout extraction.
- A "MA PMJAY empanelled private hospitals Gujarat" PDF (25 pp, hospital
  code/name/address/PIN/district + nodal officer name/mobile/email)
  circulates via Google Drive / educationgujarat.com mirrors; no official
  Gujarat-government URL for it was found, it is undated, and it carries
  personal contact data — not pulled.
- No current official Ahmedabad/Gandhinagar MA/PMJAY-MA list was found on
  gujarat.gov.in / magujarat.com; the live official route is the NHA HEM
  search (blocked from this VM — see pmjay SOURCE.md).
