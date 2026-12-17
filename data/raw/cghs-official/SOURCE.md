# CGHS official pull — BLOCKED, 0 rows (2026-12-17)

- Official source attempted: Central Government Health Scheme (CGHS),
  Ministry of Health & Family Welfare — https://cghs.mohfw.gov.in/
  ("Empanelled Hospitals and Labs" / Beneficiary Corner search).
- Attempted: 2026-12-17 ~12:03–12:06 IST, from this VM, polite rate
  (single requests, ~2s apart), no login, no bypass attempted.
- Result: **0 facilities, 0 cities pulled.** No official list was
  retrieved; nothing in this folder is facility data.
  `facilities-2026-12-17.csv` is header-only to make the zero explicit.
  `probe-log-2026-12-17.json` is the machine-readable attempt log.

## What was tried, exactly

| Request | Result |
|---|---|
| `GET https://cghs.mohfw.gov.in/robots.txt` (python urllib) | `RemoteDisconnected: Remote end closed connection without response` — robots rules could not be read |
| `HEAD https://cghs.mohfw.gov.in/` (curl, browser UA, 25s cap) | `curl: (52) Empty reply from server` |
| `HEAD https://www.cghs.mohfw.gov.in/` | `curl: (52) Empty reply from server` |
| `HEAD http://cghs.mohfw.gov.in/` | `curl: (52) Empty reply from server` |
| Text fetch of `https://cghs.mohfw.gov.in/` (browser.open) | Failed: network error (DNS, timeout, or connection refused), no HTTP status |
| Web search `site:cghs.mohfw.gov.in empanelled hospitals labs` | No results — the portal's search pages are not indexed |
| Web search `site:mohfw.gov.in CGHS empanelled hospitals Ahmedabad` | No CGHS facility list on mohfw.gov.in; only unrelated MoHFW subdomains |

So the blocker is at connection level from this network (server closes /
empty reply before any HTTP response), not a login wall, captcha, or
robots refusal that we could see. Whether this is geo/WAF filtering,
TLS fingerprinting, or a portal outage cannot be distinguished from here.
The portal was evidently reachable by others recently: a mirror in
`../cghs/SOURCE.md` states it checked the official list on 9 Dec 2026
(42 Ahmedabad entries), and secondary guides describe the public search
as Beneficiary Corner → "Search for Empanelled Hospitals, Diagnostic
Centres and CGHS Rates" → select state, city, hospital type, tier and
validity → Submit. No direct endpoint URL for that search is exposed in
search results, and the homepage HTML (which would reveal the link/API)
could not be fetched, so **no API endpoint is documented here — none was
observed**.

## Counts

- Official rows pulled: **0** (all cities, Gujarat, and metros alike —
  the portal itself was unreachable, so no city subset was possible).
- Existing mirror snapshot (not official, unchanged by this attempt):
  Ahmedabad 42, dated 2026-12-09, in `../cghs/`.

## Next step to unblock

Retry from a network the portal accepts (e.g. an Indian residential /
mobile connection, or the user's own browser in India), open
cghs.mohfw.gov.in → Empanelled Hospitals and Labs, capture the search
form's action/API endpoint from the page source, then pull city by city
at a polite rate. Strip nodal-officer/personal mobiles if the official
output includes them; facility phones are fine to keep.

## Update 2026-12-17 (live browser): SUCCESS

Official portal reached via live browser in India; Ahmedabad CSV
downloaded (42 entries, all Empanelled). Imported to
`../cghs/ahmedabad-official-2026-12-17.csv`, replacing the mirror in
the dataset (same 42 facilities). Header-only
`facilities-2026-12-17.csv` in this folder is the earlier blocked
probe artefact, superseded.
