# ECHS official pull — BLOCKED at BPA portal, 0 rows (2026-12-17)

- Official source attempted: Ex-Servicemen Contributory Health Scheme
  (ECHS), Ministry of Defence — https://www.echs.gov.in/ , whose
  "Empanelled Hospitals → Search Empanelled Hospitals" menu item links to
  the Bill Processing Agency (BPA) portal run by UTIITSL:
  https://www.echsbpa.utiitsl.com/ECHS/
- Attempted: 2026-12-17 ~12:03–12:07 IST, from this VM, polite rate
  (single requests, ~2s apart), no login, no bypass attempted.
- Result: **0 facilities, 0 cities/regions pulled.** The ECHS main site
  was reachable and inspected; the empanelled-hospital search itself
  (on the BPA portal) timed out with zero bytes. Nothing in this folder
  is facility data. `facilities-2026-12-17.csv` is header-only to make
  the zero explicit; `probe-log-2026-12-17.json` is the attempt log.

## What was tried, exactly

| Request | Result |
|---|---|
| `GET https://echs.gov.in/robots.txt` and `https://www.echs.gov.in/robots.txt` | HTTP 200 but body is a "404 Page Not Found" HTML page (soft-404) — **no robots.txt exists**, so no crawl rules are published |
| `GET https://www.echs.gov.in/sitemap.xml` | Same soft-404 page — no sitemap |
| `HEAD https://www.echs.gov.in/` | HTTP 404 (HEAD appears unsupported) |
| `GET https://www.echs.gov.in/` (curl, browser UA) | HTTP 200, 61,903 bytes. Menu: "Empanelled Hospitals → Search Empanelled Hospitals" → `https://www.echsbpa.utiitsl.com/ECHS/`. Homepage claims "Search over 3,000 cashless civil hospitals, diagnostic centers & specialty clinics" (site claim, not a pulled count) |
| `GET https://www.echs.gov.in/med_sec.php` | HTTP 200, 124,427 bytes. Policy PDFs only; the two empanelment-order PDFs ("Emp of Hospitals Nursing Homes & Diag Centrs for ECHS 1/2") are dated 21-03-2022 — stale orders, **not** a current facility list, so not pulled |
| `GET https://www.echs.gov.in/circulars.php`, `sops.php` | HTTP 200; no empanelled-facility list |
| `GET https://www.echsbpa.utiitsl.com/ECHS/` (curl, 40s cap) | **Timeout after 40s, 0 bytes received** (`curl: (28)`) |
| Text fetch of `https://www.echsbpa.utiitsl.com/ECHS/` (browser.open) | Failed: page fetch timed out, no HTTP status |
| Web search `site:echs.gov.in empanelled hospitals Ahmedabad PDF` | No results — no facility list is published on echs.gov.in itself |

## Endpoint identified (not fetched)

Secondary sources quoting the official link give the public search page
as `https://www.echsbpa.utiitsl.com/ECHS/HospitalCriteria.jsp`
(select Region at top of page, click Submit; the hospital list is
described as public/no-login, checked 24 Sep 2026 by one guide). It was
**not fetched in this attempt**: the BPA portal root had just timed out
with zero bytes on two independent fetches, so hammering a deeper path
on the same unresponsive host was stopped on politeness grounds. Treat
the endpoint as identified-but-unverified as of 2026-12-17.

So the blocker is precise: echs.gov.in publishes no list and delegates
search to echsbpa.utiitsl.com, which did not respond at all from this
network (timeout, 0 bytes — not a login wall or captcha that we could
see).

## Counts

- Official rows pulled: **0** (all regions, Gujarat/Ahmedabad, and
  metros alike — the search host was unresponsive).
- Existing mirror snapshot (not official, unchanged by this attempt):
  Ahmedabad 20, dated 2026-12-17, in `../echs/`. Other mirrors claim
  ~2,945–2,968 ECHS facilities nationally; unverified against official.

## Next step to unblock

From a network the BPA portal accepts (or the user's own browser in
India), open the HospitalCriteria.jsp search, capture the form
action/parameters for one region (start with Ahmedabad), confirm the
response is a plain HTML table, then pull region by region at a polite
rate. Strip any personal mobiles if present; facility phones are fine.
No personal phone numbers from echs.gov.in pages were saved in this
attempt.

## Update 2026-12-17 (live browser)

Official ECHS empanelled-hospital list checked via live browser:
blank/down, 0 rows pulled. Mirror snapshot in `../echs/` (20
Ahmedabad) remains in the dataset.
