# Unified facility schema

One JSON object per facility in `data/processed/facilities.jsonl`.

```json
{
  "id": "stable slug: normalised-name + pin",
  "name": "display name",
  "type": "hospital | clinic | lab | doctor",
  "specialties": ["cardiology"],
  "address": {"raw": "...", "area": "...", "city": "Ahmedabad", "pin": "380015"},
  "geo": {"lat": null, "lng": null, "match_level": "exact|street|pin|sector|city|none", "source": "osm|google|manual"},
  "phones": ["+91..."],
  "schemes": {
    "chss": {"empanelled": true, "valid_from": null, "valid_to": null, "source_ref": "papa-list row 12"},
    "cghs": {"empanelled": true, "valid_from": null, "valid_to": null, "source_ref": "cghs.mohfw.gov.in 2026-12-17"},
    "echs": {"empanelled": false}
  },
  "provenance": [{"source": "...", "fetched": "2026-12-17", "raw_ref": "data/raw/..."}]
}
```

Rules:
- `match_level` is mandatory whenever lat/lng present. Sector/city pins
  must never render as exact locations.
- Every scheme membership carries a `source_ref` + fetch date; panels change.
- Raw snapshots are immutable; all fixes happen in the pipeline.
