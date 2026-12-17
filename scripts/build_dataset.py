"""Build data/processed/facilities.jsonl from CHSS seed + CGHS/ECHS raw CSVs.

CHSS seed xlsx is NOT in the repo (public repo; source list kept local).
Pass its path:  python3 scripts/build_dataset.py /path/to/Addresses_geocoded_v5.xlsx
Without it, builds CGHS+ECHS only and says so.

Privacy: one personal mobile was embedded in a CHSS address string; all
10-digit mobiles are stripped from CHSS addresses. CGHS official CSV's
HCO Nodal Contact mobiles are dropped at import (personal), never kept.
"""
import csv, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from empanelled.normalise import dedupe_key, facility_id, normalise_name

FETCHED = "2026-12-17"
MOBILE = re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}\b")
PIN = re.compile(r"\b(3\d{5})\b")


def guess_type(name, address=""):
    t = f"{name} {address}".lower()
    if any(k in t for k in ("lab", "diagnostic", "imaging", "path")):
        return "lab"
    if "hospital" in t:
        return "hospital"
    if t.strip().startswith("dr"):
        return "doctor"
    return "clinic"


def base(name, address, city, scheme, source_ref, raw_ref, phone=None,
         specialties=None, valid_to=None, valid_from=None, lat=None, lng=None,
         extra=None):
    pin_m = PIN.search(address or "")
    pin = pin_m.group(1) if pin_m else None
    return {
        "id": facility_id(name, pin),
        "name": name,
        "type": guess_type(name, address),
        "specialties": specialties or [],
        "address": {"raw": address, "area": None, "city": city, "pin": pin},
        "geo": {"lat": float(lat) if lat else None,
                "lng": float(lng) if lng else None,
                "match_level": "exact" if lat else "none",
                "source": "official CGHS Map link" if lat else None},
        "phones": [f"+91{phone}"] if phone else [],
        "schemes": {scheme: {"empanelled": True, "valid_from": valid_from,
                             "valid_to": valid_to, "source_ref": source_ref}},
        "provenance": [{"source": source_ref, "fetched": FETCHED, "raw_ref": raw_ref}],
        **(extra or {}),
    }


def load_csv_scheme(scheme, rel, source_ref):
    out = []
    with open(ROOT / rel, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            specs = [s.strip() for s in (row.get("specialties_as_listed") or "").split(";")
                     if s.strip() and "truncated" not in s]
            valid = row.get("empanelled_till") or None
            if valid and len(valid.split("-")[0]) == 2:  # DD-MM-YYYY -> ISO
                d, m, y = valid.split("-"); valid = f"{y}-{m}-{d}"
            extra = {}
            if row.get("hfr_id"):
                extra = {"cghs_hfr_id": row["hfr_id"],
                         "accreditation": row.get("accreditation")}
            out.append(base(row["name"].strip(), row["address"].strip(), "Ahmedabad",
                            scheme, source_ref, rel, row.get("phone") or None,
                            specs, valid, valid_from=row.get("empanelled_from") or None,
                            lat=row.get("lat") or None, lng=row.get("lng") or None,
                            extra=extra))
    return out


MATCH = {"Building": "exact", "Clinic": "exact", "Street": "street",
         "Sector": "sector", "Village": "city"}


def load_chss(xlsx):
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    rows = list(wb.active.iter_rows(values_only=True))
    hdr, out, stripped = rows[0], [], 0
    for i, r in enumerate(rows[1:], start=1):
        d = dict(zip(hdr, r))
        address = (d["Address"] or "").strip()
        if MOBILE.search(address):
            stripped += 1
            address = MOBILE.sub("", address).strip(" -")
        # Name is mostly absent from the seed; only take a leading segment
        # that actually looks like a facility/doctor name.
        first = address.split(",")[0].strip()
        name = first if re.search(r"hospital|clinic|centre|center|dr\.?\s", first, re.I) else ""
        fac = base(name or f"CHSS panel facility (row {i}, name not in source)",
                   address, d["City"], "chss",
                   f"papa-list row {i} (Addresses_geocoded_v5.xlsx, geocode confidence {d['V5_Confidence']})",
                   "data/raw/chss/ (not in repo: source list kept local)")
        fac["id"] = f"chss-row-{i}"
        fac["name_missing"] = not bool(name)
        fac["address"]["area"] = d["Sector_or_Area"]
        level = MATCH.get(d["V5_Match_Level"], "none")
        if level != "none" and d["V5_Latitude"] is not None:
            fac["geo"] = {"lat": d["V5_Latitude"], "lng": d["V5_Longitude"],
                          "match_level": level, "source": "geocoding v5 (local-search/web, Dec 2026)"}
        out.append(fac)
    print(f"CHSS: {len(out)} rows, {stripped} address(es) had a mobile stripped, "
          f"{sum(f['name_missing'] for f in out)} without a facility name")
    return out


def merge(facilities):
    """Merge exact dedupe_key collisions across schemes; return (merged, collisions)."""
    by_key, collisions = {}, []
    for fac in facilities:
        if fac.get("name_missing"):
            by_key[fac["id"]] = fac; continue
        key = dedupe_key(fac)
        if key in by_key:
            keep = by_key[key]
            collisions.append((keep["name"], fac["name"], list(fac["schemes"])))
            keep["schemes"].update(fac["schemes"])
            keep["provenance"] += fac["provenance"]
            keep["phones"] = sorted(set(keep["phones"] + fac["phones"]))
            keep["specialties"] = sorted(set(keep["specialties"] + fac["specialties"]))
        else:
            by_key[key] = fac
    return list(by_key.values()), collisions


def main():
    cghs = load_csv_scheme("cghs", "data/raw/cghs/ahmedabad-official-2026-12-17.csv",
                           "official cghs.mohfw.gov.in CSV download via live browser, 2026-12-17")
    echs = load_csv_scheme("echs", "data/raw/echs/ahmedabad-2026-12-17.csv",
                           "hexahealth.com ECHS Ahmedabad mirror, fetched 2026-12-17 (verify echs.gov.in)")
    chss = load_chss(sys.argv[1]) if len(sys.argv) > 1 else []
    if not chss:
        print("WARNING: no CHSS xlsx path given; building CGHS+ECHS only")
    print(f"CGHS {len(cghs)}  ECHS {len(echs)}  CHSS {len(chss)}")

    merged, collisions = merge(cghs + echs + chss)
    print(f"Merged facilities: {len(merged)}; exact dedupe_key collisions: {len(collisions)}")
    for c in collisions:
        print("  collide:", c)

    # Fuzzy overlap: CGHS/ECHS normalised name appearing inside a CHSS address
    # (CHSS seed usually has no name column, so exact keys cannot collide).
    chss_addr = [(f["id"], normalise_name(f["address"]["raw"])) for f in chss]
    fuzzy = []
    for fac in cghs + echs:
        tokens = [t for t in normalise_name(fac["name"]).split() if len(t) > 3]
        if len(tokens) < 2:
            continue
        hits = [cid for cid, addr in chss_addr if all(t in addr.split() for t in tokens[:3])]
        if hits:
            fuzzy.append((fac["name"], list(fac["schemes"])[0], hits))
    print(f"Fuzzy name-in-CHSS-address matches: {len(fuzzy)}")
    for f in fuzzy:
        print("  fuzzy:", f)

    out = ROOT / "data/processed"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "facilities.jsonl", "w", encoding="utf-8") as fh:
        for fac in merged:
            fh.write(json.dumps(fac, ensure_ascii=False) + "\n")
    with open(out / "chss-ahmedabad.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "name", "name_missing", "type", "address", "area", "city",
                    "pin", "lat", "lng", "match_level", "source_ref"])
        for fac in chss:
            w.writerow([fac["id"], fac["name"], fac["name_missing"], fac["type"],
                        fac["address"]["raw"], fac["address"]["area"], fac["address"]["city"],
                        fac["address"]["pin"], fac["geo"]["lat"], fac["geo"]["lng"],
                        fac["geo"]["match_level"], fac["schemes"]["chss"]["source_ref"]])
    report = {
        "fetched": FETCHED, "cghs_rows": len(cghs), "echs_rows": len(echs),
        "chss_rows": len(chss), "merged_facilities": len(merged),
        "exact_collisions": [list(map(str, c)) for c in collisions],
        "fuzzy_chss_matches": [[n, s, h] for n, s, h in fuzzy],
    }
    (out / "overlap-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Wrote data/processed/facilities.jsonl, chss-ahmedabad.csv, overlap-report.json")


if __name__ == "__main__":
    main()
