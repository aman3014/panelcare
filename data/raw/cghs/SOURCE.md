# CGHS Ahmedabad snapshot

- File: `ahmedabad-2026-12-09.csv` (42 rows transcribed)
- Fetched: 2026-12-17 from https://www.pacllatestnews.com/cghs-empanelled-hospitals-in-ahmedabad/
- That page states: last checked 9 December 2026, source CGHS empanelled
  hospitals list on cghs.mohfw.gov.in (status: empanelled), 42 entries.
  All 42 facility cards were present in the fetched page text.
  
- Official portal (cghs.mohfw.gov.in → Empanelled Hospitals and Labs) is
  the source of truth; this is a dated mirror snapshot, not an official pull.
  Other mirrors disagree on count (33 as on 2 Aug 2026; 83 incl. wellness
  centres Nov 2026), so re-pull from the official portal before relying on it.
- Specialties are truncated in the source ("+N more"); kept verbatim.
- Phones are facility contact numbers as published on the panel list.
