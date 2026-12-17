#!/usr/bin/env python3
"""Build docs/data.json from Papa's final list (Doctor_Panel_Final.xlsx).

This is now the Panelcare dataset: exactly Papa's list ("keep our list"),
CHSS Ahmedabad+Gandhinagar, one row per doctor per clinic (358 rows).
The raw workbook stays OUT of this public repo: it contains personal
mobiles/emails, which are stripped here — only landlines (079…) and
1800 numbers are published, same policy as the earlier CHSS imports.

Usage: python3 scripts/import_papa_final.py [path-to-xlsx]
Default path: ~/workspace/user/files/Doctor_Panel_Final.xlsx
"""
import collections, hashlib, json, pathlib, re, sys
import openpyxl

root = pathlib.Path(__file__).resolve().parent.parent
src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path.home() / "workspace/user/files/Doctor_Panel_Final.xlsx"

wb = openpyxl.load_workbook(src, data_only=True)
ws = wb["Doctors"]
rows = [r for r in ws.iter_rows(values_only=True)][1:]
rows = [r for r in rows if any(v not in (None, "") for v in r)]
assert rows, "no data rows"

def s(v):
    t = re.sub(r"\s+", " ", str(v)).strip() if v not in (None, "") else ""
    t = re.sub(r"[\w.]+@[\w.]+\.\w+", "", t)                     # emails
    t = re.sub(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)", "", t)  # mobiles in text
    return re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s+", " ", t)).strip(" ,-")

def landlines(r):
    out = []
    for v in r[9:12]:  # Phone, Alternate_Phone x2 — mobiles/emails never published
        d = re.sub(r"\D", "", str(v or ""))
        if d.startswith("91") and len(d) == 12:
            d = d[2:]
        if re.fullmatch(r"079\d{8}|1800\d{7}", d) and d not in out:
            out.append(d)
    return out

def ftype(name, spec):
    n, sp = name.lower(), spec.lower()
    if "chemist" in sp or re.search(r"pharmacy|medical store|chemist", n):
        return "pharmacy"
    if re.search(r"patholog|radiolog|sonolog|diagnostic", sp) or \
       re.search(r"diagnostic|laborator|\blab\b|imaging", n):
        return "lab"
    if re.search(r"\bhospital\b|medical college|multispecial", n):
        return "hospital"
    return "clinic"

def clock(v):
    x=s(v)
    m=re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?",x)
    if not m or x=="0:00": return None
    h,mi=int(m.group(1)),int(m.group(2))
    return f"{h:02d}:{mi:02d}" if h<24 and mi<60 else None

def hours(r):
    o,c,bs,be=[clock(r[i]) for i in (13,14,15,16)]
    if o and c:
        return [[o,bs],[be,c]] if bs and be and o<bs<be<c else [[o,c]]
    given=s(r[22])
    if given and "(" not in given:
        pairs=[[a,b] for a,b in re.findall(r"(\d{1,2}:\d{2})\s*(?:to|–|-)\s*(\d{1,2}:\d{2})",given) if clock(a) and clock(b)]
        pairs=[[clock(a),clock(b)] for a,b in pairs if clock(a)<clock(b)]
        if pairs: return pairs
    pairs=[]
    for a,b in ((24,25),(26,27)):
        x,y=clock(r[a]),clock(r[b])
        if x and y and x<y: pairs.append([x,y])
    return pairs

def timings(r):
    parts = []
    given = s(r[22])  # Timings_As_Given
    if given:
        parts.append(given)
    else:
        morn = f"{clock(r[24])}–{clock(r[25])}" if clock(r[24]) and clock(r[25]) else ""
        eve = f"{clock(r[26])}–{clock(r[27])}" if clock(r[26]) and clock(r[27]) else ""
        t = " | ".join(x for x in (morn, eve) if x)
        if t:
            parts.append(t)
    so,sc=clock(r[28]),clock(r[29])
    if so and sc: parts.append(f"Sunday {so}–{sc}")
    if s(r[17]):
        parts.append(f"Weekly off: {s(r[17])}")
    if s(r[18]).lower() == "yes":
        parts.append("Appointment required")
    note = s(r[19])
    if note and "best guess" not in note:
        parts.append(note.strip("()"))
    if s(r[30]):
        parts.append(s(r[30]))
    return "; ".join(parts) or None

out, seen_ids = [], collections.Counter()
for r in rows:
    name, spec, addr = s(r[1]), s(r[2]), s(r[3])
    city = s(r[5])
    assert city in ("Ahmedabad", "Gandhinagar"), (name, city)
    assert name and addr and r[7] and r[8], name
    # stable id: Doctor_ID + clinic address (same doctor, two clinics = two rows)
    base = f"{s(r[0])}|{addr.lower()}"
    fid = hashlib.sha1(base.encode()).hexdigest()[:10]
    seen_ids[fid] += 1
    flags = s(r[23])
    ml = "approx" if "Location approximate" in flags else "exact"
    rec = {
        "id": fid, "n": name, "t": ftype(name, spec),
        "sp": [spec] if spec else [],
        "addr": addr, "area": s(r[4]) or None, "city": city,
        "pin": s(r[6]) if re.fullmatch(r"3\d{5}", s(r[6])) else None,
        "yr": None,
        "lat": round(float(r[7]), 6), "lng": round(float(r[8]), 6),
        "ml": ml, "ph": landlines(r),
    }
    tm = timings(r)
    if tm:
        rec["tm"] = tm
    rec["did"]=s(r[0])
    hrs=hours(r)
    if hrs: rec["hrs"]=hrs
    so,sc=clock(r[28]),clock(r[29])
    if so and sc: rec["sun"]=[so,sc]
    if s(r[17]): rec["wo"]=s(r[17])
    if s(r[18]).lower()=="yes": rec["appt"]=True
    notes=[]
    for v in (r[19],r[30]):
        n=s(v).strip("()")
        if n and "best guess" not in n.lower() and n.lower() not in [x.lower() for x in notes]: notes.append(n)
    if notes: rec["note"]="; ".join(notes)
    # user-facing data-quality flags (internal structuring notes omitted)
    dq=[]
    if "No timings given" in flags: dq.append("No timings in list — call to confirm")
    if "Location approximate" in flags: dq.append("Location approximate")
    if dq: rec["dq"]=dq
    out.append(rec)

assert max(seen_ids.values()) == 1, "duplicate ids"
# privacy guard: no personal mobiles / emails anywhere in published data
blob = json.dumps([{k:v for k,v in f.items() if k not in ("lat","lng","id")} for f in out])
assert not re.search(r"[\w.]+@[\w.]+\.\w+", blob), "email leaked"
assert not re.search(r"(?<!\d)(?:\+?91)?[6-9]\d{9}(?!\d)", blob), "mobile leaked"

out.sort(key=lambda f: (f["n"].lower(), f["addr"].lower()))
(root / "docs/data.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
report = {
    "source": "Doctor_Panel_Final.xlsx (Papa's final list)",
    "rows": len(out),
    "cities": dict(collections.Counter(f["city"] for f in out)),
    "types": dict(collections.Counter(f["t"] for f in out)),
    "with_landline": sum(bool(f["ph"]) for f in out),
    "with_timings": sum(bool(f.get("tm")) for f in out),
    "approx_pins": sum(f["ml"] != "exact" for f in out),
    "unique_doctor_ids": len({s(r[0]) for r in rows}),
    "with_structured_hours": sum(bool(f.get("hrs")) for f in out),
    "with_sunday_hours": sum(bool(f.get("sun")) for f in out),
    "with_weekly_off": sum(bool(f.get("wo")) for f in out),
    "appointment_required": sum(bool(f.get("appt")) for f in out),
    "with_notes": sum(bool(f.get("note")) for f in out),
    "with_data_flags_shown": sum(bool(f.get("dq")) for f in out),
}
(root / "data/processed/papa-final-report.json").write_text(
    json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
