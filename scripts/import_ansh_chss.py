"""Import SAC Ansh CHSS Doctor/Hospital/Lab list (current, public).

Source page: https://www.sac.gov.in/Ansh/doctors.html
Data file it loads: https://www.sac.gov.in/Ansh/data/DoctorsData.json
(version field e.g. "2026-2"; 251 entries on 2026-12-17.)

Usage:
  python3 scripts/import_ansh_chss.py [--fetch] [raw-json-path]

Raw JSON contains doctor mobiles -> kept ONLY in gitignored
data/raw/chss/. Committed snapshot is sanitized CSV in
data/raw/chss-public/ (clinic landlines kept, mobiles/(R) stripped,
same policy as other CHSS station lists).

Matching, in order:
1. Seed name recovery: name_missing facilities (Papa's 358) matched
   1-to-1 (greedy) to Ansh rows by IDF-weighted address-token overlap
   + name-in-seed-address + PIN bonus; accept score>=0.70 with a shared
   rare token (df<=4). Below that, landmark-only false matches dominate
   (inspected 2026-12-17: 0.60-0.70 band is mixed, <0.60 mostly false).
2. Remaining Ansh rows deduped into union by name (Jaccard>=0.8 or
   containment, same city; 0.60-0.80 accepted only with address
   overlap>=0.5), enriching specialty/timings/landline/geo/provenance.
3. Rest added as new facilities. Multi-location doctors/hospitals
   collapse to one row per name+city (repo convention); every branch
   row is preserved in the sanitized raw CSV.
"""
import csv, json, math, re, sys, urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from empanelled.normalise import normalise_name, facility_id

FETCHED = "2026-12-17"
URL = "https://www.sac.gov.in/Ansh/data/DoctorsData.json"
REF = f"SAC Ansh CHSS Doctor/Hospital/Lab List (sac.gov.in/Ansh/doctors.html), data version {{ver}}, fetched {FETCHED}"
RAW_LOCAL = ROOT / "data/raw/chss/ansh-DoctorsData-2026-12-17.json"
PUB_CSV = ROOT / "data/raw/chss-public/sac-ansh-current-2026-12-17.csv"
STOP = set("ahmedabad gandhinagar near nr opp opposite road rd street st floor "
           "ground first second society soc complex complx house building".split())


def toks(s):
    return set(normalise_name(s or "").split()) - STOP


def jac(a, b):
    return len(a & b) / len(a | b) if a and b else 0


# --- phones: keep clinic landlines, strip mobiles + residence ----------
def landlines(*fields):
    out = []
    for field in fields:
        # drop (R)/(M)-labelled numbers first
        field = re.sub(r"[\d][\d\s-]{5,}\d\s*\((?:R|M)\)", " ", field or "", flags=re.I)
        for tok in re.findall(r"\+?\d[\d\s-]{6,}\d", field):
            d = re.sub(r"\D", "", tok)
            if d.startswith("91") and len(d) == 12:
                d = d[2:]
            if re.fullmatch(r"079\d{8}", d) or re.fullmatch(r"027\d{7,8}", d) \
               or re.fullmatch(r"026\d{7,8}", d):
                num = d
            elif re.fullmatch(r"\d{8}", d):          # Ahmedabad landline, no STD
                num = "079" + d
            elif re.fullmatch(r"79\d{8}", d):        # STD without trunk 0
                num = "0" + d
            else:                                    # mobile / other -> strip
                continue
            if num not in out:
                out.append(num)
    return out


def parse_geo(s):
    s = (s or "").strip()
    m = re.fullmatch(r"(2[23]\.\d+)[,\s]+(7[12]\.\d+)", s) or \
        re.fullmatch(r"(2[23]\.\d{6,})\.(\d{2}\.\d+)", s)  # "23.1357308.72.5395108"
    if not m:
        return None, None
    lat, lng = float(m.group(1)), float(m.group(2))
    return (lat, lng) if 22 < lat < 24 and 71 < lng < 73.5 else (None, None)


def title(s):
    return re.sub(r"\s+", " ", (s or "").strip()).title().replace("Dr.", "Dr")


def main():
    args = [a for a in sys.argv[1:] if a != "--fetch"]
    if "--fetch" in sys.argv or not RAW_LOCAL.exists():
        req = urllib.request.Request(URL, headers={"User-Agent": "panelcare-research/0.1"})
        RAW_LOCAL.parent.mkdir(parents=True, exist_ok=True)
        RAW_LOCAL.write_bytes(urllib.request.urlopen(req, timeout=30).read())
    raw = json.loads(Path(args[0] if args else RAW_LOCAL).read_text())
    ver, rows = raw.get("version"), raw["Doctor"]
    ref = REF.format(ver=ver)
    print(f"Ansh version={ver} rows={len(rows)}")

    for i, r in enumerate(rows):
        r["_i"] = i
        r["_name"] = title(r["AMODOCTORNAME"])
        r["_addr"] = ", ".join(x.strip() for x in
                                [r["AMOHOUSENO"], r["AMOSTREET"], r["AMOPLACE"]] if x.strip())
        r["_city"] = "Gandhinagar" if "GANDHINAGAR" in (
            r["AMOPLACE"] + r["AMOAREANAME"]).upper() else "Ahmedabad"
        r["_at"] = toks(r["_addr"])
        r["_nt"] = toks(re.sub(r"^dr\.?\s*(\(mrs\))?\s*", "", r["_name"], flags=re.I))
        r["_phones"] = landlines(r["PRIMARYPHONE"], r["AMOPHONENO"])
        r["_geo"] = parse_geo(r["GEOLOCATION"])
        # remark may embed a mobile -> scrub
        r["_remark"] = re.sub(r"(?:\+91[\s-]?)?[6-9]\d{9}\b", "", r["REMARK"] or "").strip(" -")

    # sanitized public snapshot
    PUB_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(PUB_CSV, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["source", "station", "as_on", "code", "doctor_type", "specialty",
                    "medicine_type", "name", "address", "area", "city", "pin",
                    "timings", "phone_clinic", "lat", "lng", "remark"])
        for r in rows:
            w.writerow([ref, "Ahmedabad/Gandhinagar (SAC Ansh)", FETCHED,
                        r["AMODOCTORCODE"], r["DOCTORTYPE"], title(r["MEDDISCIPLNAME"]),
                        title(r["MEDICINETYPE"]), r["_name"], title(r["_addr"]),
                        title(r["AMOAREANAME"]), r["_city"], r["AMOPINCODE"],
                        r["AMOTIMINGS"], " / ".join(r["_phones"]),
                        r["_geo"][0] or "", r["_geo"][1] or "", r["_remark"]])

    facs = [json.loads(l) for l in open(ROOT / "data/processed/facilities.jsonl")]
    base = len(facs)
    report = {"source": ref, "ansh_rows": len(rows), "base_facilities": base,
              "seed_names_recovered": [], "merged_into_existing": 0,
              "added_new": [], "branches_collapsed": 0}

    def enrich(f, r):
        f["schemes"].setdefault("chss", {"empanelled": True, "valid_from": None,
                                         "valid_to": None, "source_ref": ref})
        if not any(p["source"] == ref for p in f["provenance"]):
            f["provenance"].append({"source": ref, "fetched": FETCHED,
                                    "raw_ref": f"data/raw/chss-public/{PUB_CSV.name}"})
        spec = title(r["MEDDISCIPLNAME"])
        if spec and spec not in f["specialties"]:
            f["specialties"] = sorted(f["specialties"] + [spec])
        for p in r["_phones"]:
            if p not in f["phones"]:
                f["phones"].append(p)
        if r["AMOTIMINGS"]:
            f.setdefault("timings", r["AMOTIMINGS"])
        if not f["address"].get("area") and r["AMOAREANAME"]:
            f["address"]["area"] = title(r["AMOAREANAME"])
        if not f["address"].get("pin") and r["AMOPINCODE"]:
            f["address"]["pin"] = r["AMOPINCODE"]
        if f["geo"].get("lat") is None and r["_geo"][0] is not None:
            f["geo"] = {"lat": r["_geo"][0], "lng": r["_geo"][1],
                        "match_level": "exact", "source": "SAC Ansh GEOLOCATION"}

    # 1) seed name recovery, greedy 1-to-1
    seed = [f for f in facs if f.get("name_missing")]
    for f in seed:
        f["_at"] = toks(f["address"]["raw"])
    df = Counter(t for d in rows + seed for t in d["_at"])
    idf = lambda t: math.log((len(rows) + len(seed) + 1) / (df[t] + 1)) + 0.5
    wsum = lambda ts: sum(idf(t) for t in ts)
    pairs = []
    for f in seed:
        for r in rows:
            inter = f["_at"] & r["_at"]
            # rare-token evidence must be distinctive, not a landmark type
            # (else "Civil Campus" falsely matches M P Shah Cancer Hospital)
            generic = {"civil", "campus", "stadium", "bank", "school", "temple",
                       "mandir", "college", "garden", "park", "nagar", "chowk",
                       "crossing", "char", "rasta", "main", "new", "old"}
            if not inter or not any(df[t] <= 4 and t not in generic for t in inter):
                continue
            ov = wsum(inter) / min(wsum(f["_at"]), wsum(r["_at"]))
            name_in = len(r["_nt"] & f["_at"]) / len(r["_nt"]) if r["_nt"] else 0
            pin = 1 if f["address"].get("pin") == r["AMOPINCODE"] and f["address"].get("pin") else 0
            pairs.append((ov + 0.25 * name_in + 0.05 * pin, ov, f, r))
    consumed, used_seed = set(), set()
    for score, ov, f, r in sorted(pairs, key=lambda x: -x[0]):
        if score < 0.70 or r["_i"] in consumed or id(f) in used_seed:
            continue
        consumed.add(r["_i"]); used_seed.add(id(f))
        f["name"] = r["_name"]; f["name_missing"] = False
        f["name_recovered"] = {"from": ref, "as_on": FETCHED,
                               "address_overlap": round(ov, 3), "score": round(score, 3)}
        enrich(f, r)
        report["seed_names_recovered"].append(
            {"seed_id": f["id"], "name": r["_name"], "score": round(score, 3),
             "seed_address": f["address"]["raw"], "ansh_address": r["_addr"]})

    # 2) dedupe remaining into union by name (+address check in 0.6-0.8 band)
    def find(r):
        t = toks(r["_name"]); best, bs = None, 0
        for f in facs:
            if f.get("name_missing"):
                continue
            if (f["address"].get("city") or "").lower() != r["_city"].lower():
                continue
            ft = toks(f["name"]); s = jac(t, ft)
            if (t <= ft or ft <= t) and min(len(t), len(ft)) >= 3:
                s = max(s, 0.85)
            if s > bs:
                bs, best = s, f
        if bs >= 0.8:
            return best
        if bs >= 0.6 and best is not None:
            at = toks(best["address"]["raw"])
            if at and r["_at"] and len(at & r["_at"]) / min(len(at), len(r["_at"])) >= 0.5:
                return best
        return None

    for r in rows:
        if r["_i"] in consumed:
            continue
        hit = find(r)
        if hit:
            already = any(p["source"] == ref for p in hit["provenance"])
            enrich(hit, r)
            report["branches_collapsed" if already else "merged_into_existing"] += 1
            continue
        pin = r["AMOPINCODE"] or None
        f = {"id": facility_id(r["_name"], pin), "name": r["_name"],
             "type": "hospital" if r["MEDDISCIPLNAME"] == "HOSPITAL" else
                     "lab" if "PATH" in r["MEDDISCIPLNAME"] or "RADIOLOG" in r["MEDDISCIPLNAME"]
                     else "clinic",
             "specialties": [title(r["MEDDISCIPLNAME"])],
             "address": {"raw": title(r["_addr"]), "area": title(r["AMOAREANAME"]),
                         "city": r["_city"], "pin": pin},
             "geo": {"lat": r["_geo"][0], "lng": r["_geo"][1],
                     "match_level": "exact" if r["_geo"][0] else "none",
                     "source": "SAC Ansh GEOLOCATION" if r["_geo"][0] else None},
             "phones": r["_phones"], "timings": r["AMOTIMINGS"],
             "schemes": {"chss": {"empanelled": True, "valid_from": None,
                                  "valid_to": None, "source_ref": ref}},
             "provenance": [{"source": ref, "fetched": FETCHED,
                             "raw_ref": f"data/raw/chss-public/{PUB_CSV.name}"}]}
        ids = {x["id"] for x in facs}; i, b = 2, f["id"]
        while f["id"] in ids:
            f["id"] = f"{b}-{i}"; i += 1
        facs.append(f)
        report["added_new"].append({"name": r["_name"], "specialty": title(r["MEDDISCIPLNAME"]),
                                    "area": title(r["AMOAREANAME"]), "city": r["_city"]})

    for f in facs:
        f.pop("_at", None)
    report["total_facilities"] = len(facs)
    report["scheme_counts"] = dict(Counter(s for f in facs for s in f["schemes"]))
    report["multi_scheme"] = sum(1 for f in facs if len(f["schemes"]) > 1)
    report["name_missing_remaining"] = sum(1 for f in facs if f.get("name_missing"))
    report["with_landline_phone"] = sum(1 for f in facs if f["phones"])

    with open(ROOT / "data/processed/facilities.jsonl", "w") as fh:
        for f in sorted(facs, key=lambda x: ((x["address"].get("city") or "").lower(),
                                             x["name"].lower())):
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")
    (ROOT / "data/processed/ansh-import-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False))

    # sync recovered names into seed CSV
    seed_csv = ROOT / "data/processed/chss-ahmedabad.csv"
    rec = {x["seed_id"]: x["name"] for x in report["seed_names_recovered"]}
    rows_csv = list(csv.DictReader(open(seed_csv)))
    with open(seed_csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_csv[0])); w.writeheader()
        for r in rows_csv:
            if r["id"] in rec:
                r["name"], r["name_missing"] = rec[r["id"]], "False"
            w.writerow(r)

    print(json.dumps({k: (len(v) if isinstance(v, list) else v)
                      for k, v in report.items()}, indent=2))
    print("recovered:", [x["name"] for x in report["seed_names_recovered"]])
    print("added:", [x["name"] for x in report["added_new"]])


if __name__ == "__main__":
    main()
