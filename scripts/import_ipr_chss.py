"""Import IPR (Gandhinagar) CHSS doctors/hospital/chemists/labs list.

Source page: https://www.ipr.res.in/chss-info
PDF: https://www.ipr.res.in/storage/page-sections/table-rows/xi0Uwq7Ji4YifIk2ixgSr90EWV6UKnxTdlTYRp0o.pdf
"LIST OF DOCTORS/HOSPITAL/CHEMISTS/LABS ETC. UNDER CHSS", last updated
16/06/2026, Ahmedabad + Gandhinagar sections.

ipr.res.in returns empty reply to this VM (geo/IP block, checked
2026-12-17), and the PDF is not in Wayback. Rows were extracted from
the crawler text of the PDF (browser.open, 4608 lines) into chunk
JSONL files; this script takes those chunks, strips mobiles/emails
(landlines only), writes sanitized snapshot to data/raw/chss-public/,
recovers seed names by address match, dedupes into union.

Usage: python3 scripts/import_ipr_chss.py /tmp/ipr-chunk*.jsonl
"""
import csv, json, math, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from empanelled.normalise import normalise_name, facility_id

FETCHED = "2026-12-17"
REF = ("IPR CHSS List of Doctors/Hospital/Chemists/Labs (ipr.res.in/chss-info), "
       "last updated 2026-06-16, fetched 2026-12-17 via crawler text "
       "(direct VM fetch blocked: empty reply)")
PUB_CSV = ROOT / "data/raw/chss-public/ipr-gandhinagar-2026-06-16.csv"
STOP = set("ahmedabad gandhinagar near nr opp opposite road rd street st floor "
           "ground first second society soc complex complx house building".split())


def toks(s):
    return set(normalise_name(s or "").split()) - STOP


def jac(a, b):
    return len(a & b) / len(a | b) if a and b else 0


def landlines(s):
    out = []
    s = re.sub(r"[\d][\d\s-]{5,}\d\s*\((?:R|M)\)", " ", s or "", flags=re.I)
    s = re.sub(r"\b[6-9]\d{9}\b", " ", s)  # mobiles
    for tok in re.findall(r"\+?\d[\d\s-]{6,}\d", s):
        d = re.sub(r"\D", "", tok)
        if d.startswith("91") and len(d) == 12:
            d = d[2:]
        if re.fullmatch(r"079\d{8}", d) or re.fullmatch(r"02717\d{6}", d):
            num = d
        elif re.fullmatch(r"\d{8}", d):
            num = "079" + d
        elif re.fullmatch(r"79\d{8}", d):
            num = "0" + d
        elif re.fullmatch(r"232\d{5}", d):  # Gandhinagar landline no STD
            num = "079" + d
        else:
            continue
        if num not in out:
            out.append(num)
    return out


def clean(s):
    s = re.sub(r"\S+@\S+", "", s or "")
    s = re.sub(r"(?:\+91[\s-]?)?\b[6-9]\d{9}\b", "", s)
    return re.sub(r"\s+", " ", s).strip(" ,-")


def main():
    rows = []
    for p in sys.argv[1:]:
        for line in open(p):
            if line.strip():
                rows.append(json.loads(line))
    # dedupe exact chunk-boundary duplicates
    seen, uniq = set(), []
    for r in rows:
        k = (normalise_name(r.get("name") or ""), normalise_name(r.get("address") or ""))
        if k in seen or not r.get("name"):
            continue
        seen.add(k); uniq.append(r)
    rows = uniq
    for i, r in enumerate(rows):
        r["_i"] = i
        r["_name"] = clean(r["name"])
        r["_addr"] = clean(r.get("address", ""))
        city = (r.get("city") or "").strip().title()
        if city not in ("Ahmedabad", "Gandhinagar"):
            city = "Gandhinagar" if "gandhinagar" in r["_addr"].lower() else "Ahmedabad"
        r["_city"] = city
        pin = str(r.get("pin") or "").strip()
        if not re.fullmatch(r"38\d{4}", pin):
            m = re.search(r"\b(38\d{4})\b", r["_addr"])
            pin = m.group(1) if m else ""
        r["_pin"] = pin
        r["_spec"] = clean(r.get("specialty") or r.get("section") or "")
        r["_phones"] = landlines(str(r.get("landline") or ""))
        r["_at"] = toks(r["_addr"])
        r["_nt"] = toks(re.sub(r"^dr\.?\s*(\(mrs\))?\s*", "", r["_name"], flags=re.I))
    print(f"IPR rows={len(rows)} cities={Counter(r['_city'] for r in rows)}")

    PUB_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(PUB_CSV, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["source", "station", "as_on", "section", "specialty", "name",
                    "address", "city", "pin", "timings", "phone_clinic"])
        for r in rows:
            w.writerow([REF, "Ahmedabad/Gandhinagar (IPR)", "2026-06-16",
                        clean(r.get("section", "")), r["_spec"], r["_name"],
                        r["_addr"], r["_city"], r["_pin"],
                        clean(r.get("timings", "")), " / ".join(r["_phones"])])

    facs = [json.loads(l) for l in open(ROOT / "data/processed/facilities.jsonl")]
    report = {"source": REF, "ipr_rows": len(rows), "base_facilities": len(facs),
              "seed_names_recovered": [], "merged_into_existing": 0,
              "added_new": [], "branches_collapsed": 0}

    def enrich(f, r):
        f["schemes"].setdefault("chss", {"empanelled": True, "valid_from": None,
                                         "valid_to": None, "source_ref": REF})
        if not any(p["source"] == REF for p in f["provenance"]):
            f["provenance"].append({"source": REF, "fetched": FETCHED,
                                    "raw_ref": f"data/raw/chss-public/{PUB_CSV.name}"})
        if r["_spec"] and r["_spec"] not in f["specialties"]:
            f["specialties"] = sorted(f["specialties"] + [r["_spec"]])
        for p in r["_phones"]:
            if p not in f["phones"]:
                f["phones"].append(p)
        if r.get("timings"):
            f.setdefault("timings", clean(r["timings"]))
        if not f["address"].get("pin") and r["_pin"]:
            f["address"]["pin"] = r["_pin"]

    # 1) seed name recovery (same method/threshold as Ansh import)
    seed = [f for f in facs if f.get("name_missing")]
    for f in seed:
        f["_at"] = toks(f["address"]["raw"])
    df = Counter(t for d in rows + seed for t in d["_at"])
    idf = lambda t: math.log((len(rows) + len(seed) + 1) / (df[t] + 1)) + 0.5
    wsum = lambda ts: sum(idf(t) for t in ts)
    generic = {"civil", "campus", "stadium", "bank", "school", "temple",
               "mandir", "college", "garden", "park", "nagar", "chowk",
               "crossing", "char", "rasta", "main", "new", "old", "sector"}
    pairs = []
    for f in seed:
        for r in rows:
            if (f["address"].get("city") or "").lower() != r["_city"].lower():
                continue
            inter = f["_at"] & r["_at"]
            if not inter or not any(df[t] <= 4 and t not in generic for t in inter):
                continue
            ov = wsum(inter) / min(wsum(f["_at"]), wsum(r["_at"]))
            name_in = len(r["_nt"] & f["_at"]) / len(r["_nt"]) if r["_nt"] else 0
            pin = 1 if f["address"].get("pin") and f["address"]["pin"] == r["_pin"] else 0
            pairs.append((ov + 0.25 * name_in + 0.05 * pin, ov, f, r))
    consumed, used_seed = set(), set()
    for score, ov, f, r in sorted(pairs, key=lambda x: -x[0]):
        if score < 0.70 or r["_i"] in consumed or id(f) in used_seed:
            continue
        consumed.add(r["_i"]); used_seed.add(id(f))
        f["name"] = r["_name"]; f["name_missing"] = False
        f["name_recovered"] = {"from": REF, "as_on": "2026-06-16",
                               "address_overlap": round(ov, 3), "score": round(score, 3)}
        enrich(f, r)
        report["seed_names_recovered"].append(
            {"seed_id": f["id"], "name": r["_name"], "city": r["_city"],
             "score": round(score, 3), "seed_address": f["address"]["raw"],
             "ipr_address": r["_addr"]})

    # 2) dedupe remaining by name+city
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
            already = any(p["source"] == REF for p in hit["provenance"])
            enrich(hit, r)
            report["branches_collapsed" if already else "merged_into_existing"] += 1
            continue
        sec = (r.get("section") or "").lower()
        typ = ("hospital" if "hospital" in sec or "hospital" in r["_name"].lower()
               else "lab" if any(k in sec for k in ("lab", "patholog", "radiolog", "diagnostic"))
               else "pharmacy" if "chemist" in sec or "pharmacy" in sec else "clinic")
        f = {"id": facility_id(r["_name"], r["_pin"] or None), "name": r["_name"],
             "type": typ, "specialties": [r["_spec"]] if r["_spec"] else [],
             "address": {"raw": r["_addr"], "area": None, "city": r["_city"],
                         "pin": r["_pin"] or None},
             "geo": {"lat": None, "lng": None, "match_level": "none", "source": None},
             "phones": r["_phones"],
             "schemes": {"chss": {"empanelled": True, "valid_from": None,
                                  "valid_to": None, "source_ref": REF}},
             "provenance": [{"source": REF, "fetched": FETCHED,
                             "raw_ref": f"data/raw/chss-public/{PUB_CSV.name}"}]}
        if r.get("timings"):
            f["timings"] = clean(r["timings"])
        ids = {x["id"] for x in facs}; i, b = 2, f["id"]
        while f["id"] in ids:
            f["id"] = f"{b}-{i}"; i += 1
        facs.append(f)
        report["added_new"].append({"name": r["_name"], "specialty": r["_spec"],
                                    "city": r["_city"]})

    for f in facs:
        f.pop("_at", None)
    report["total_facilities"] = len(facs)
    report["scheme_counts"] = dict(Counter(s for f in facs for s in f["schemes"]))
    report["multi_scheme"] = sum(1 for f in facs if len(f["schemes"]) > 1)
    report["name_missing_remaining"] = sum(1 for f in facs if f.get("name_missing"))
    report["name_missing_by_city"] = dict(Counter(
        f["address"].get("city") for f in facs if f.get("name_missing")))
    report["with_landline_phone"] = sum(1 for f in facs if f["phones"])

    with open(ROOT / "data/processed/facilities.jsonl", "w") as fh:
        for f in sorted(facs, key=lambda x: ((x["address"].get("city") or "").lower(),
                                             x["name"].lower())):
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")
    (ROOT / "data/processed/ipr-import-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False))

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
    print("recovered:", [(x["name"], x["city"]) for x in report["seed_names_recovered"]])


if __name__ == "__main__":
    main()
