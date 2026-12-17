"""Import official CGHS Ahmedabad CSV (cghs.mohfw.gov.in download).

Usage: python3 scripts/import_cghs_official.py <downloaded.csv>
Writes data/raw/cghs/ahmedabad-official-2026-12-17.csv, sanitized:
HCO Nodal Contact (personal mobile) is dropped, never committed.
Official Specialities are concatenated with no delimiter; segmented
greedily against the known CGHS specialty vocabulary below + mirror list.
Fails loudly if any specialty string cannot be fully segmented.
"""
import csv, re, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/raw/cghs/ahmedabad-official-2026-12-17.csv"

EXTRA_TERMS = [
    "Abdomen/GI Surgery", "Annual Health Check-up", "Behavioural Therapy", "Blood Component Charges",
    "Burns And Plastic Surgery", "Cardiology",
    "Cardio-thoracic & Vascular surgery", "Cardiovascular And Cardiac Surgery",
    "Chemotherapy", "Consultation", "Critical Care", "Dentistry", "ENT",
    "General Medicine", "General Procedure", "General Surgery", "Head and Neck Surgery",
    "Implants", "Interventional Neuro Radiology",
    "Interventional Neuroradiology", "Interventional Radiology",
    "Laboratory Medicine", "Medical Gastroenterology", "Medical Oncology", "Nephrology And Urology",
    "Neurology", "Neuro-Surgery", "Nuclear Medicine",
    "Obstetrics And Gynaecology", "Oncology Investigations", "Ophthalmology",
    "Orthopaedics", "Paediatric Surgery", "Physiotherapy", "Polytrauma",
    "Pulmonology", "Radiology", "Radiotherapy", "Skin", "Surgical Oncology",
    "Unspecified Surgical Package", "Urology", "Ward charges",
]


def vocab():
    terms = set(EXTRA_TERMS)
    mirror = ROOT / "data/raw/cghs/ahmedabad-2026-12-09.csv"
    if mirror.exists():
        for row in csv.DictReader(open(mirror)):
            terms.update(s.strip() for s in row["specialties_as_listed"].split(";")
                         if s.strip() and "truncated" not in s)
    # terms only seen in official full lists
    terms.update(["Physiotherapy", "Ophthalmology", "Oncology", "ENT",
                  "Paediatrics", "Psychiatry", "Dermatology", "Anaesthesia"])
    return sorted(terms, key=len, reverse=True)


def segment(s, terms):
    if s.startswith('["'):
        return re.findall(r'"([^"]+)"', s)
    out, i = [], 0
    while i < len(s):
        for t in terms:
            if s[i:i + len(t)].lower() == t.lower():
                out.append(t); i += len(t); break
        else:
            raise ValueError(f"cannot segment specialties at {s[i:i+60]!r}")
    return out


def parse_validity(s):
    m = re.findall(r"(\d{1,2} \w{3} \d{4})", s or "")
    iso = [datetime.strptime(d, "%d %b %Y").date().isoformat() for d in m]
    return (iso + [None, None])[:2]


def main():
    rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")))
    assert len(rows) == 42, len(rows)
    terms = vocab()
    out = []
    for r in rows:
        assert r["Status"] == "Empanelled" and r["City/State"] == "Ahmedabad, Gujarat", r
        valid_from, valid_to = parse_validity(r["Validity Range"])
        lat = lng = ""
        m = re.search(r"q=([\d.]+),([\d.]+)", r["Map"] or "")
        if m:
            lat, lng = m.groups()
        specs = segment(r["Specialities"], terms)
        out.append({
            "name": r["Hospital Name"].strip(),
            "address": re.sub(r"\s+", " ", r["Address"]).strip().rstrip(","),
            "specialties_as_listed": "; ".join(dict.fromkeys(specs)),
            "phone": "",  # HCO nodal mobile dropped (personal)
            "empanelled_from": valid_from or "",
            "empanelled_till": valid_to or "",
            "hfr_id": r["HFR ID"].strip(),
            "accreditation": r["Accreditation"].strip(),
            "status": r["Status"].strip(),
            "lat": lat, "lng": lng,
        })
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    print(f"Wrote {len(out)} official CGHS rows -> {OUT.relative_to(ROOT)} "
          f"(nodal mobiles dropped, {sum(bool(r['lat']) for r in out)} with coords)")


if __name__ == "__main__":
    main()
