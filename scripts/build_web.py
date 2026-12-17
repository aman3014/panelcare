#!/usr/bin/env python3
"""Build docs/data.json: CHSS-only, cleaned/deduped, from facilities.jsonl.

Deterministic cleanup (2026-12-17 audit):
- CHSS membership only; other schemes removed from web data entirely.
- Names: strip list numbering, fix known truncations, flag generic/truncated.
- Restrictions extracted from address into structured `rs` field.
- Phones/timings extracted from address text (landlines only).
- Type re-derived from name/specialties.
- Duplicates merged: same core name + (near coords | similar address | same phone),
  plus explicit alias groups (CIMS/Marengo, HCG, Apollo Bhat, Apex, ...).
- Pin outliers vs area median flagged `ml=unverified` (never shown as exact).
- Multispeciality hospitals flagged `ms=1` so lay search (heart etc.) finds them.
"""
import json, re, pathlib, math, statistics, collections, hashlib, html as _html

root = pathlib.Path(__file__).resolve().parent.parent
rows = [json.loads(l) for l in open(root / "data/processed/facilities.jsonl")]
chss = [r for r in rows if "chss" in (r.get("schemes") or {}) and not r.get("name_missing")]

NAME_FIX = [
    (r"^\(\d+\)\s*", ""), (r"^\d+\.\s*", ""), (r"^Dr\.\s*Dr\.\s*", "Dr. "),
    (r"\bHospi\b", "Hospital"), (r"\bHOSPITA\b", "HOSPITAL"),
    (r"\(Apex Heart Ins$", "(Apex Heart Institute)"),
    (r"\bPri$", "Pvt. Ltd."), (r"\s+", " "),
]
# explicit alias groups: regex on name -> canonical name (merge only if same city area-ish, checked by coords/address below unless force)
ALIASES = [
    (r"care institute of medical scien|cims hospital|cims cancer|marengo (asia|cims)", "Marengo CIMS Hospital (CIMS)"),
    (r"apollo hospitals international|apollo hosp.*(bhat|int)", "Apollo Hospitals International, Bhat"),
    (r"apex heart|tcvs \(apex", "Apex Heart Institute"),
    (r"^(?!dr\.).*bodyline hospitals", "Bodyline Hospitals"),
    (r"akhandanand ayurved", "Akhandanand Ayurvedic Hospital"),
    (r"aashka (hospitals|multispecialty)", "Aashka Multispecialty Hospital"),
    (r"prakas\w*vir parikh", "Dr. Prakashvir Parikh"),
    (r"sanjivani super speciality", "Sanjivani Super Speciality Hospital"),
    (r"hcg cancer centre|hc global ent|hcg.*sola", "HCG Cancer Centre, Sola"),
    (r"hcg (hospitals a unit|medi ?-? ?surge|medisurge)", "HCG Hospitals, Mithakhali"),
    (r"shalby limited\(hospi|shalby hospital sg|shalby hospital$|krishna shalby|shalby krishna|yogeshwar health", "Krishna Shalby Hospital, SG Highway"),
    (r"inst\.? of kidney|ikdrc|institute of kidney", "IKDRC — Institute of Kidney Diseases (Civil Hospital campus)"),
    (r"apollo (cvhf|hrt|heart|city cent)", "Apollo Heart Centre, Ellisbridge"),
    (r"^new civil hospital$|^civil hospital$", None),  # handled by city below
]
GENERIC = {"dr", "dr.", "shah", "patel", "singh", "talati", "ramtri", "k.", "dr. v", "dr.(mrs.", "dr. pixel"}

def clean_name(n):
    n = _html.unescape((n or "")).strip().strip('"').strip()
    n = re.sub(r"_2$", "", n)
    for pat, rep in NAME_FIX:
        n = re.sub(pat, rep, n, flags=re.I)
    return n.strip(" ,-")

def extract_restriction(addr):
    rs = []
    for m in re.finditer(r"\(([^)]*(?:except|recogn\w+ for|all treatment|exclusive|only for)[^)]*)\)", addr, re.I):
        t = re.sub(r"\s+", " ", m.group(1)).strip()
        if t and t.lower() not in [x.lower() for x in rs]:
            rs.append(t)
    for m in re.finditer(r"\b(?:ALL|GENERAL)\s*\((?:INCL\s+([^)]*?)\s+)?EXCL\s+([^)]+)\)", addr, re.I):
        t = (f"Incl. {m.group(1).strip().lower()}, excl. {m.group(2).strip().lower()}" if m.group(1)
             else f"Except {m.group(2).strip().lower()}")
        if t not in rs: rs.append(t)
    if re.search(r"for consultation only", addr, re.I) and "Consultation only" not in rs:
        rs.append("Consultation only")
    if re.search(r"prior appointment|by appointment", addr, re.I) and "By prior appointment" not in rs:
        rs.append("By prior appointment")
    return rs

def clean_addr(addr):
    a = " " + _html.unescape(addr or "").replace("�", "-") + " "
    a = re.sub(r"[\uf000-\uf8ff]", " ", a)
    a = re.sub(r"(Off|Mob|Res)\s*\(\s*\)\s*:\s*0?\b", " ", a)
    # cut embedded next-facility / contact tails
    a = re.split(r"\s\(\d+\)\s+[A-Z]", a)[0]
    a = re.split(r"\s\d\.\s+(?=[A-Z][a-z]+\s+(?:Hospital|Cancer|Heart|Centre|Center))", a)[0]
    a = re.split(r"Contact Person\s*:", a, flags=re.I)[0]
    a = re.sub(r"\((?:city/PIN|PIN) as listed\)", "", a, flags=re.I)
    a = re.sub(r"\([^)]*(?:except|recogn\w+ for|all treatment|exclusive)[^)]*\)", "", a, flags=re.I)
    a = re.sub(r"Science Cit\b", "Science City", a)
    a = re.sub(r"-{3,}", " ", a)
    a = re.sub(r"\s*,\s*,+", ", ", a)
    a = re.sub(r"\s+", " ", a).strip(" ,-")
    return a

def extract_phones(addr, existing):
    ph = list(existing or [])
    for m in re.finditer(r"\b0\d{2,4}[\s-]?\d{6,8}\b", addr or ""):
        p = re.sub(r"[\s-]", "", m.group(0))
        if len(p) == 11 and p not in ph:
            ph.append(p)
    if not ph:  # labelled 8-digit subscriber + STD from context
        std = {"Ahmedabad":"079","Gandhinagar":"079","Bengaluru":"080","Mumbai":"022","Hyderabad":"040"}
        for m in re.finditer(r"(?:off|ph|phone|tel)[^\d]{0,10}(\d{8})\b", addr or "", re.I):
            ph.append(m.group(1))  # STD prepended by caller via city if needed
    # drop junk
    return [p for p in ph if re.fullmatch(r"0\d{10}", re.sub(r"[\s-]", "", p))][:4]

def extract_timings(addr, existing):
    if existing:
        return existing if isinstance(existing, str) else " · ".join(str(v) for v in existing.values())
    m = re.search(r"(?:timings?|time)\s*[:;]?\s*([^.]{4,80})", addr or "", re.I)
    return m.group(1).strip(" ,") if m else None

def fix_type(name, specs, t):
    n, s = name.lower(), " ".join(specs).lower()
    if re.search(r"pharmacy|chemist|medical store", n) or s.strip() in ("chemist", "chemists", "pharmacy"):
        return "pharmacy"
    if re.search(r"dental clinic|dental hospital", n):
        return "clinic"
    if re.search(r"\bhospital|medical college|institute of medical|multispecial|super special|cancer centre|heart institute|heart centre", n):
        return "hospital"
    if re.search(r"diagnostic|laborator|\blab\b|imaging centre|patholog", n) and not re.search(r"hospital", n):
        return "lab"
    if t == "doctor":
        return "clinic"
    if t == "hospital" and re.match(r"dr\.", n):
        return "clinic"
    if t in ("hospital", "clinic", "lab", "pharmacy"):
        return t
    return "clinic"

def core_name(n):
    n = n.lower()
    n = re.sub(r"\b(dr|hospital|hospitals|clinic|centre|center|institute|medical|pvt|ltd|limited|private|the|and|of)\b", " ", n)
    return re.sub(r"[^a-z0-9 ]", " ", n).split()

def dist_km(a, b):
    if not (a.get("lat") and b.get("lat")):
        return 999
    p = math.pi / 180
    h = math.sin((b["lat"]-a["lat"])*p/2)**2 + math.cos(a["lat"]*p)*math.cos(b["lat"]*p)*math.sin((b["lng"]-a["lng"])*p/2)**2
    return 2*6371*math.asin(math.sqrt(h))

_clusters = json.loads((root / "data/processed/chss-merge-clusters.json").read_text())
_merge_alias = {}
for _c in _clusters["merges"]:
    for _i in _c["ids"]:
        _merge_alias[_i] = _c["name"] or _c["ids"][0]
_drops = set(_clusters["drops"])
out = []
for r in chss:
    if r.get("id") in _drops:
        continue
    a, g = r.get("address") or {}, r.get("geo") or {}
    name = clean_name(r["name"])
    raw_addr = a.get("raw") or ""
    specs = [s.strip() for s in (r.get("specialties") or []) if s and s.strip()]
    # strip junk specialties
    specs = [re.sub(r"^\(?[ivx]+\.?\s*", "", s, flags=re.I).rstrip(" :") for s in specs]
    specs = [s for s in specs if s and not re.search(
        r"facility=|ward charges|implants$|consultation$|unspecified|package|^(private|public|zonal|government|recognised|recognized) hospitals?$|^hospitals?$|^\(I{2,3}\)", s, re.I)]
    SPEC_MAP = {"general surgeon":"General Surgery","surgeon":"General Surgery","e.n.t.":"ENT",
      "ent surgeon":"ENT","pathologist":"Pathology & Lab","kidney specialist":"Nephrology (Kidney)",
      "heart specialist (cardiologist)":"Cardiology","child specialist":"Paediatrics",
      "skin specialist":"Dermatology (Skin)","chemist":"Pharmacy","chemists":"Pharmacy",
      "ayurvedic":"Ayurveda & Homeopathy","gp (amo)":"General Physician (AMO)",
      "allopathy":"General Physician (AMO)","i allopathy (amo)":"General Physician (AMO)"}
    specs = list(dict.fromkeys(SPEC_MAP.get(s.lower(), s) for s in specs))[:24]
    city = a.get("city")
    if re.search(r"\bbhat\b", raw_addr, re.I) and "apollo" in name.lower():
        city = "Gandhinagar"
    if re.search(r"rajkot", raw_addr, re.I) and city == "Ahmedabad" and "aiims" in name.lower():
        city = "Rajkot"
    if re.match(r"^[#\d]", name) and specs and ";" in specs[0]:
        name = specs[0].split(";")[0].strip()
    warn = None
    if not clean_addr(raw_addr):
        warn = "No address in source list — verify before visiting"
    if name.lower() in GENERIC or len(re.sub(r"[^A-Za-z]", "", name)) < 6:
        warn = "Name missing/truncated in source list — verify before visiting"
        area = a.get("area") or ""
        name = f"Unnamed listing{(' — ' + area) if area else ''} (name missing in source)"
        specs = []  # merged super-doctor specialties are not trustworthy for one person
    elif re.search(r"\b(ins|hospi|pri|mank|dis\.)$", name, re.I):
        warn = "Name truncated in source list"
    alias = _merge_alias.get(r.get("id"))
    for pat, canon in ([] if alias else ALIASES):
        if canon and re.search(pat, name, re.I):
            alias = canon
            break
    if re.fullmatch(r"(new )?civil hospital", name, re.I):
        alias = f"Civil Hospital, {city}" if city else "Civil Hospital"
    pin = a.get("pin") if a.get("pin") and re.fullmatch(r"\d{6}", str(a.get("pin"))) else None
    if pin in ("074064", "098451"):
        pin = None
    if not pin:
        pins = set(re.findall(r"(?<!\d)(\d{3})[\s-]?(\d{3})(?!\d)", raw_addr))
        pins = {x + y for x, y in pins}
        city_prefix = {"Ahmedabad":("380","382"),"Gandhinagar":("382",),"Bengaluru":("560","562"),
                       "Mumbai":("400","401","421"),"Hyderabad":("500","501")}
        ok = [x for x in pins if x[:3] in city_prefix.get(city, ())]
        if len(ok) == 1:
            pin = ok[0]
    if pin == "411006":
        city = "Pune"
    if "nimhans" in name.lower() or "national institute of mental health" in name.lower():
        city = "Bengaluru"; pin = pin or "560029"
    if "apex kidney" in name.lower() and "mira road" in name.lower() and "mulund" in raw_addr.lower():
        name = name.replace("MIRA ROAD", "MULUND")
    elif "apex kidney" in name.lower() and "mulund" in name.lower() and "mira road" in raw_addr.lower():
        name = name.replace("MULUND", "MIRA ROAD")
    area = a.get("area")
    if area and (re.match(r"^(ahmedabad|gandhinagar)\b.*\d", area, re.I)
                 or re.fullmatch(r"-?\d{3}\s?\d{3}", area)
                 or re.match(r"^(nr\.?|opp\.?|near)\b", area, re.I) or len(area) > 40):
        area = None
    if area:
        area = {"Ellis-Bridge":"Ellisbridge","BapuNagar":"Bapunagar","Drive-In-Road":"Drive-in Road",
                "Sg Highway":"SG Highway","memnagar Ahmedabad":"Memnagar"}.get(area, area)
    src_year = None
    for prov in r.get("provenance") or []:
        m = re.search(r"(20\d\d)", prov.get("source") or "")
        if m:
            src_year = max(src_year or 0, int(m.group(1)))
    # geo downgrade by source
    ml = g.get("match_level")
    gsrc = (g.get("source") or "").lower()
    if ml == "exact" and ("unverified" in gsrc or "copied from" in gsrc or "2nd pass" in gsrc):
        ml = "street"
    if ml == "exact" and re.search(r"airport|railway station|brts station", gsrc) and "airport" not in name.lower():
        ml = "unverified"
    ms = 1 if (fix_type(name, specs, r.get("type")) == "hospital" and
               (len(specs) >= 6 or any("recognised hospitals" in s.lower() or "government hospitals" in s.lower() for s in specs)
                or re.search(r"multispecial|super special|medical college", name, re.I))) else 0
    out.append({
        "id": hashlib.sha1((name + "|" + raw_addr[:80]).encode()).hexdigest()[:10],
        "n": alias or name, "_alias": alias, "_orig": name, "t": fix_type(alias or name, specs, r.get("type")),
        "sp": specs, "addr": clean_addr(raw_addr), "area": area, "city": city,
        "pin": pin, "yr": src_year,
        "lat": round(g["lat"],6) if g.get("lat") else None, "lng": round(g["lng"],6) if g.get("lng") else None, "ml": ml,
        "ph": extract_phones(raw_addr, r.get("phones")),
        "tm": extract_timings(raw_addr, r.get("timings")),
        "rs": extract_restriction(raw_addr + " " + name), "ms": ms, "warn": warn,
    })

# ---- dedupe / merge ----
merged, used = [], [False]*len(out)
for i, f in enumerate(out):
    if used[i]:
        continue
    group = [f]; used[i] = True
    for j in range(i+1, len(out)):
        if used[j]:
            continue
        o = out[j]
        same_alias = f["_alias"] and f["_alias"] == o["_alias"] and f["city"] == o["city"]
        same_core = core_name(f["n"]) and core_name(f["n"]) == core_name(o["n"]) and f["city"] == o["city"]
        near = dist_km(f, o) < 0.35
        addr_sim = len(set(f["addr"].lower().split()) & set(o["addr"].lower().split())) >= 5
        same_phone = bool(set(f["ph"]) & set(o["ph"]))
        if same_alias or (same_core and (near or addr_sim or same_phone)):
            group.append(o); used[j] = True
    if len(group) == 1:
        merged.append(f); continue
    # prefer exact geo, most specs, longest address
    group.sort(key=lambda x: (x["ml"] != "exact", -len(x["sp"]), -len(x["addr"])))
    base = dict(group[0])
    if base["n"] == base["n"].lower() and "-" in base["n"]:
        base["n"] = max((g["_orig"] for g in group), key=len)
    for o in group[1:]:
        base["sp"] = sorted(set(base["sp"]) | set(o["sp"]))
        base["ph"] = list(dict.fromkeys(base["ph"] + o["ph"]))[:4]
        base["rs"] = list(dict.fromkeys(base["rs"] + o["rs"]))
        base["tm"] = base["tm"] or o["tm"]
        base["area"] = base["area"] or o["area"]
        base["pin"] = base["pin"] or o["pin"]
        base["ms"] = base["ms"] or o["ms"]
        if not base["lat"] and o["lat"]:
            base["lat"], base["lng"], base["ml"] = o["lat"], o["lng"], o["ml"]
        if len(o["addr"]) > len(base["addr"]) and "science city" in o["addr"].lower():
            base["addr"] = o["addr"]
    merged.append(base)

# ---- pin outlier flagging vs area median ----
by_area = collections.defaultdict(list)
for f in merged:
    if f["area"] and f["lat"]:
        by_area[(f["city"], f["area"].lower())].append(f)
for f in merged:
    peers = [p for p in by_area.get((f["city"], (f["area"] or "").lower()), []) if p["lat"]]
    if f["lat"] and len(peers) >= 5:
        mlat = statistics.median(p["lat"] for p in peers)
        mlng = statistics.median(p["lng"] for p in peers)
        if dist_km(f, {"lat": mlat, "lng": mlng}) > 3.5:
            f["ml"] = "unverified"
by_pin = collections.defaultdict(list)
for f in merged:
    if f["pin"] and f["lat"]:
        by_pin[f["pin"]].append(f)
for f in merged:
    if not f["lat"]:
        continue
    far_area = far_pin = False
    peers = [p for p in by_area.get((f["city"], (f["area"] or "").lower()), []) if p["lat"]]
    if len(peers) >= 5:
        far_area = dist_km(f, {"lat": statistics.median(p["lat"] for p in peers),
                               "lng": statistics.median(p["lng"] for p in peers)}) > 5
    peers = [p for p in by_pin.get(f["pin"], []) if p["lat"]]
    if len(peers) >= 5:
        far_pin = dist_km(f, {"lat": statistics.median(p["lat"] for p in peers),
                             "lng": statistics.median(p["lng"] for p in peers)}) > 5
    if far_area and far_pin:
        f["lat"] = f["lng"] = None; f["ml"] = "none"
    elif (far_area or far_pin) and f["ml"] == "exact":
        f["ml"] = "area"
# known wrong pin
for f in merged:
    if f["n"] == "Apollo Pharmacy" and (f["area"] or "") == "Paldi":
        f["ml"] = "unverified"
    f.pop("_alias", None); f.pop("_orig", None)
    if not f["warn"]:
        f.pop("warn")
    if not f["rs"]:
        f.pop("rs")
    if not f["ms"]:
        f.pop("ms")
    if not f["tm"]:
        f.pop("tm")

# shared centroid coords (>=6 facilities) are not exact pins
coord_counts = collections.Counter((f["lat"], f["lng"]) for f in merged if f["lat"])
for f in merged:
    if f["lat"] and coord_counts[(f["lat"], f["lng"])] >= 6 and f["ml"] == "exact":
        f["ml"] = "area"
# label duplicate branches by area so identical names are distinguishable
name_counts = collections.Counter((f["n"].lower(), f["city"]) for f in merged)
for f in merged:
    if name_counts[(f["n"].lower(), f["city"])] > 1 and not f["n"].startswith("Unnamed"):
        label = f["area"] or (f["addr"].split(",")[-2].strip() if f["addr"].count(",") >= 2 else None)
        if label and label.lower() not in f["n"].lower():
            f["n"] = f"{f['n']} — {label}"
merged.sort(key=lambda x: (x["city"] or "", x["n"].lower()))
dest = root / "docs/data.json"
dest.write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")))
stats = {
    "chss_named_in": len(chss), "web_out": len(merged),
    "cities": dict(collections.Counter(f["city"] for f in merged)),
    "types": dict(collections.Counter(f["t"] for f in merged)),
    "pinned": sum(bool(f["lat"]) for f in merged),
    "unverified_pins": sum(f["ml"] == "unverified" for f in merged),
    "with_phone": sum(bool(f["ph"]) for f in merged),
    "with_timings": sum(bool(f.get("tm")) for f in merged),
    "with_restriction": sum(bool(f.get("rs")) for f in merged),
    "multispeciality": sum(bool(f.get("ms")) for f in merged),
    "warned": sum(bool(f.get("warn")) for f in merged),
    "no_specialties": sum(not f["sp"] for f in merged),
}
(root / "data/processed/chss-web-report.json").write_text(json.dumps(stats, indent=1))
print(json.dumps(stats, indent=1), dest.stat().st_size, "bytes")
