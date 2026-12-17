#!/usr/bin/env python3
"""Manual identification of remaining 11 name-missing CHSS seed rows (2026-12-17).

Each address searched verbatim on the web. Only high-confidence,
unit/address-exact matches applied; ambiguous rows left name_missing.
Duplicates of existing facilities merged (seed row removed, provenance kept).
"""
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATE = "2026-12-17"

# seed_id -> (name, confidence, evidence, merge_into_id or None, specialties)
IDENTIFIED = {
    "chss-row-108": ("PHC Hearing Health Care", "high",
        "Practo + Lybrate + Bajaj Finserv: '25, 26 Palm Spring Office Complex, Near Parimal Garden' = PHC Hearing Health Care (Dr B. Mallikarjun, audiologist)",
        None, ["Audiology", "Speech Therapy"]),
    "chss-row-168": ("Dr. Jayprakash S. Vyas", "high",
        "Medindia + HealthFinder + Infohind: Mahalaxmi Apts, Opp ADC Bank Ramnagar Sabarmati 380005 = Dr Jaiprakash Vyas / Ameep Maternity Home; already in dataset at same address",
        "dr-jayprakash-s-vyas", ["Paediatrics"]),
    "chss-row-253": ("Infocus Diagnostics", "high",
        "Lybrate + Bajaj Finserv + Medindia: '45/B Swastik Society, Opp Vipul Dudhiya, Stadium-Commerce Six Roads' = Infocus Diagnostics; identical to seed row 219",
        "chss-row-219", ["Diagnostics", "Radiology"]),
    "chss-row-81": ("Harmony Hospital", "high",
        "harmonyhospital.in: '301-401, Pushkar Icon, Above Chroma, Nikol-Naroda Road 382350' = Harmony Hospital; seed '5-10 Pushkar Icon Above croma' same building/pin, already in dataset",
        "harmony", []),
    "chss-row-61": ("Chandkheda Dental Clinic and Implant Center", "high",
        "MCA/ZaubaCorp: CHANDKHEDA DENTAL CLINIC AND IMPLANT CENTER LLP registered at '201, MEDICO HOUSE, Visat Gandhinagar Highway, Sabarmati 380005' — exact unit match",
        None, ["Dentistry"]),
}

UNIDENTIFIED = {
    "chss-row-185": "8/9 Narayan Chambers: unit 8 = Gupta Clinic (Dr M N Gupta / Dr Bhargavi Gupta), unit 10 = Dr Puransingh Thakur — 8/9 span ambiguous",
    "chss-row-292": "Opp Sardar Patel Stadium Navrangpura: generic landmark, multiple clinics (Shailya, Suryam, dentists) — no unit",
    "chss-row-57": "1st Floor Ellisbridge Shopping Centre Opp Town Hall: no unit; Manseta ENT (125, 1st Fl) and Dumra (110-112, 1st Fl) both fit",
    "chss-row-64": "16/A Line 11 Sector-6 Satyagrah Chavni: residential address, no web match",
    "chss-row-69": "Shop 11-12, 1st Floor Swagat Status-1 Chandkheda: building has Aaravya (3rd Fl) and Shree Maternity (4th Fl); no 1st-floor shop 11-12 match",
    "chss-row-356": "C-5 Shopping Centre Sector 21 Gandhinagar: no match (District Shopping Centre, many units)",
}

def main():
    facs = [json.loads(l) for l in open(ROOT / "data/processed/facilities.jsonl")]
    by_id = {f["id"]: f for f in facs}
    report = {"date": DATE, "identified": [], "unidentified": []}
    remove = set()
    for seed_id, (name, conf, ev, merge_into, specs) in IDENTIFIED.items():
        seed = by_id[seed_id]
        assert seed.get("name_missing"), seed_id
        entry = {"seed_id": seed_id, "address": seed["address"]["raw"],
                 "name": name, "confidence": conf, "evidence": ev,
                 "merged_into": merge_into}
        report["identified"].append(entry)
        if merge_into:
            target = by_id[merge_into]
            target.setdefault("provenance", []).append(
                {"source": f"manual identification {DATE}: seed {seed_id} duplicate",
                 "evidence": ev})
            remove.add(seed_id)
        else:
            seed["name"] = name
            seed["name_missing"] = False
            if specs:
                seed["specialties"] = specs
            seed["name_recovered"] = {"from": f"manual web search {DATE}",
                                      "confidence": conf, "evidence": ev}
    for seed_id, reason in UNIDENTIFIED.items():
        seed = by_id[seed_id]
        assert seed.get("name_missing"), seed_id
        report["unidentified"].append(
            {"seed_id": seed_id, "address": seed["address"]["raw"],
             "confidence": "unidentified", "reason": reason})

    facs = [f for f in facs if f["id"] not in remove]
    report["union_total"] = len(facs)
    report["name_missing_remaining"] = sum(1 for f in facs if f.get("name_missing"))
    with open(ROOT / "data/processed/facilities.jsonl", "w") as fh:
        for f in sorted(facs, key=lambda x: ((x["address"].get("city") or "").lower(),
                                             x["name"].lower())):
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")
    (ROOT / "data/processed/manual-identify-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False))

    seed_csv = ROOT / "data/processed/chss-ahmedabad.csv"
    rec = {x["seed_id"]: x["name"] for x in report["identified"]}
    rows = list(csv.DictReader(open(seed_csv)))
    with open(seed_csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader()
        for r in rows:
            if r["id"] in rec:
                r["name"], r["name_missing"] = rec[r["id"]], "False"
            w.writerow(r)
    print(json.dumps(report, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
