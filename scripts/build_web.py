#!/usr/bin/env python3
"""Build docs/data.json: CHSS-only Ahmedabad+Gandhinagar, cleaned/deduped/enriched.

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

def prov_class(source):
    s = source or ""
    if s.startswith("papa-list"): return "Papa seed"
    if "IPR CHSS" in s: return "IPR CHSS"
    if "SAC Ansh" in s: return "SAC Ansh CHSS"
    if "SAC Ahmedabad CHSS" in s: return "SAC Ahmedabad CHSS"
    if "SAC CHSS" in s: return "SAC CHSS labs/stores"
    if "BARC" in s: return "BARC CHSS station"
    if "URSC" in s or "CHSS Panel" in s: return "URSC CHSS"
    if "RRI" in s: return "RRI CHSS station"
    if "NFC" in s: return "NFC CHSS"
    if "manual" in s.lower() and "seed" in s.lower(): return "Papa seed (manual ID)"
    if s.startswith("Manual ID:"): return "Papa seed (manual ID)"
    return None  # CGHS/ECHS/PM-JAY/ESIC/other: not CHSS provenance

def has_chss_provenance(r):
    return any(prov_class(p.get("source")) for p in r.get("provenance") or [])

# CHSS-only guarantee: scheme membership AND at least one CHSS provenance
# source (Papa seed / SAC Ansh / IPR / SAC lists / CHSS stations). A record
# that is only in CGHS/ECHS/PM-JAY/ESIC can never enter the web/Android data.
_chss_scheme = [r for r in rows if "chss" in (r.get("schemes") or {})]
_no_chss_prov = [r for r in _chss_scheme if not has_chss_provenance(r)]
assert not _no_chss_prov, f"CHSS-scheme records without CHSS provenance: {[r['id'] for r in _no_chss_prov]}"
chss = [r for r in _chss_scheme if has_chss_provenance(r) and not r.get("name_missing")]
_prov_counts = collections.Counter()
for r in chss:
    for c in {prov_class(p.get("source")) for p in r.get("provenance") or []}:
        if c: _prov_counts[c] += 1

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
    a = re.sub(r"\b(Setellite|Setelite)\b", "Satellite", a, flags=re.I)
    a = re.sub(r"\b(Vishnodevi|Visnodevi)\b", "Vaishnodevi", a, flags=re.I)
    a = re.sub(r"\b(Elisbridge|Ellishbride|Ellis-Bridge)\b", "Ellisbridge", a, flags=re.I)
    a = re.sub(r"\b(Nr|Nr\.|Near)\s+", "Near ", a)
    a = re.sub(r"\b(Opp|Opp\.)\s+", "Opposite ", a)
    a = re.sub(r"\bB/h\.?\s+", "Behind ", a, flags=re.I)
    a = re.sub(r"\bS\.G\.(?=\s|$)", "SG", a); a = re.sub(r"\bSg\b", "SG", a)
    a = re.sub(r"\s*(?:Time|Timings?)\s*[;:][^,]*", "", a, flags=re.I)
    a = re.sub(r"\s*\bMO\s*;[\s,]*", " ", a, flags=re.I)
    a = re.sub(r"\s+([,.;])", r"\1", a)
    a = re.sub(r",(?=\S)", ", ", a)
    a = re.sub(r"\s+", " ", a).strip(" ,-")
    # drop exact duplicate comma segments
    seen=set(); parts=[]
    for part in a.split(", "):
        k=part.lower().strip()
        if k and k not in seen: seen.add(k); parts.append(part.strip())
    return ", ".join(parts)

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
    for m in re.finditer(r"\b1800[\s-]?(\d{3})[\s-]?(\d{4})\b", addr or ""):
        p="1800"+m.group(1)+m.group(2)
        if p not in ph: ph.append(p)
    for m in re.finditer(r"(?:off|ph|phone|tel|contact)[^\d]{0,14}(?:079[\s-]?)?(\d{8})\b", addr or "", re.I):
        p="079"+m.group(1)
        if p not in ph: ph.append(p)
    return [p for p in ph if re.fullmatch(r"(0\d{10}|1800\d{7})", re.sub(r"[\s-]", "", p))][:4]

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
        r"facility=|ward charges|implants$|consultation$|unspecified|package|^(private|public|zonal|government|recognised|recognized) hospitals?$|^hospitals?$|^\(I{2,3}\)|^\).*hospitals?$|^\).*dispensaries$", s, re.I)]
    SPEC_MAP = {"general surgeon":"General Surgery","surgeon":"General Surgery","e.n.t.":"ENT","e.n.t. surgeon":"ENT",
      "ent surgeon":"ENT","otorhinolaryngology":"ENT","pathologist":"Pathology & Lab","pathology":"Pathology & Lab",
      "rt-pcr lab":"Pathology & Lab","kidney specialist":"Nephrology (Kidney)","nephrology and urology":"Nephrology (Kidney)",
      "heart specialist (cardiologist)":"Cardiology","heart specialist":"Cardiology","cardiologist":"Cardiology","cardiologists":"Cardiology",
      "child specialist":"Paediatrics","paediatrician":"Paediatrics","paediatric medical management":"Paediatrics",
      "skin specialist":"Dermatology (Skin)","dermatologists":"Dermatology (Skin)","chemist":"Pharmacy","chemists":"Pharmacy",
      "medical store":"Pharmacy","ayurvedic":"Ayurveda","ayurveda & homeopathy":"Ayurveda","homeopathic":"Homeopathy",
      "gp (amo)":"General Physician (AMO)","allopathy":"General Physician (AMO)","allopathy (amo)":"General Physician (AMO)",
      "i allopathy (amo)":"General Physician (AMO)","authorised medical officers (amos) allopathy":"General Physician (AMO)",
      "physician":"General Medicine","dentist":"Dentistry","ophthalmologist":"Ophthalmology","ophthalmic surgeon":"Ophthalmology",
      "opthalmology":"Ophthalmology","orthopaedic surgeon":"Orthopaedics","arthroscopic surgeon":"Orthopaedics",
      "physiotherapist":"Physiotherapy","gynaecologist":"Gynaecology & Obstetrics","gynaecologists & obstreticians":"Gynaecology & Obstetrics",
      "obstetrics and gynaecology":"Gynaecology & Obstetrics","urologist":"Urology","radiologist":"Radiology & Imaging",
      "radiology":"Radiology & Imaging","radiology/sonology":"Radiology & Imaging","radiology & sonology":"Radiology & Imaging",
      "nterventional radiology":"Radiology & Imaging","nterventional neuroradiology":"Radiology & Imaging",
      "gastroenterologist":"Gastroenterology","endocrinologist":"Endocrinology & Diabetes","psychiatrist":"Psychiatry",
      "neuro":"Neurology","neuro-surgery":"Neurosurgery","cardio-thoracic and vascular surgery":"Cardiothoracic Surgery",
      "cardiovascular and cardiac surgery":"Cardiothoracic Surgery","abdomen/gi surgery":"General Surgery",
      "general procedure":"General Surgery","annual health check-up":"Health Check-up","biopsies":"Pathology & Lab",
      "mplants":"Dentistry","chemotherapy":"Oncology (Cancer)","oncology":"Oncology (Cancer)","medical oncology":"Oncology (Cancer)",
      "surgical oncology":"Oncology (Cancer)","oncology investigations":"Oncology (Cancer)","polytrauma":"Emergency & Trauma",
      "burns and plastic surgery":"Plastic Surgery","speech therapist":"Speech Therapy"}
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

# ---- Ahmedabad+Gandhinagar only + exhaustive enrichment ----
merged = [f for f in merged if f["city"] in ("Ahmedabad", "Gandhinagar")]
# donors: CHSS records only (fill phone/spec/pin/area/coords only, never
# empanelment). Non-CHSS schemes must not contribute even field-level data.
donors = []
for r in rows:
    if "chss" not in (r.get("schemes") or {}) or not has_chss_provenance(r):
        continue
    a, g = r.get("address") or {}, r.get("geo") or {}
    if a.get("city") not in ("Ahmedabad", "Gandhinagar"):
        continue
    donors.append({"core": set(core_name(clean_name(r.get("name") or ""))),
                   "addr_tokens": set(re.findall(r"[a-z0-9]+", (a.get("raw") or "").lower())),
                   "ph": extract_phones(a.get("raw") or "", r.get("phones")),
                   "sp": [x for x in (r.get("specialties") or []) if x and not re.search(r"package|ward charges|facility=|unspecified|general procedure|biopsies|implants|health check", x, re.I)],
                   "pin": a.get("pin") if a.get("pin") and re.fullmatch(r"\d{6}", str(a.get("pin"))) else None,
                   "area": a.get("area"), "lat": g.get("lat"), "lng": g.get("lng")})
filled = collections.Counter()
for f in merged:
    core = set(core_name(f["n"])); atoks = set(re.findall(r"[a-z0-9]+", f["addr"].lower()))
    for d in donors:
        if not core or not d["core"] or not (core <= d["core"] or d["core"] <= core):
            continue
        near = f["lat"] and d["lat"] and dist_km(f, d) < 1.0
        if not (near or len(atoks & d["addr_tokens"]) >= 5):
            continue
        if not f["ph"] and d["ph"]:
            f["ph"] = d["ph"][:4]; filled["phone_donor"] += 1
        if not f["pin"] and d["pin"]:
            f["pin"] = d["pin"]; filled["pin_donor"] += 1
        if not f["area"] and d["area"] and len(d["area"]) <= 40:
            f["area"] = d["area"]; filled["area_donor"] += 1
        if not f["lat"] and d["lat"]:
            f["lat"], f["lng"], f["ml"] = round(d["lat"],6), round(d["lng"],6), "street"; filled["coords_donor"] += 1
        if len(f["sp"]) < 2 and d["sp"] and not (f["t"]=="clinic" and len(d["sp"])>4):
            before = len(f["sp"])
            for x in d["sp"]:
                x = re.sub(r"^\(?[ivx]+\.?\s*", "", x.strip(), flags=re.I).rstrip(" :")
                if x and x not in f["sp"] and len(x) < 60:
                    f["sp"].append(x)
            if len(f["sp"]) > before: filled["spec_donor"] += 1
    f["sp"] = list(dict.fromkeys(f["sp"]))[:24]

AREAS = ["Vaishnodevi Circle","SG Highway","Science City","Bodakdev","Satellite","Bopal","South Bopal","Ambawadi","Ellisbridge",
 "Navrangpura","Paldi","Vasna","Maninagar","Khokhra","Naroda","Nikol","Vastral","Odhav","Bapunagar","Shahibaug","Asarwa",
 "Sabarmati","Chandkheda","Motera","Gota","Thaltej","Memnagar","Naranpura","Vadaj","Usmanpura","Jodhpur","Vastrapur",
 "Prahladnagar","Sarkhej","Jivraj Park","Isanpur","Vatva","Ghodasar","Hatkeshwar","Kubernagar","Sardarnagar","Meghaninagar",
 "Kudasan","Sargasan","Raysan","Bhat","Koba","Adalaj","Randesan","Pethapur","Vavol","Sector 30","Sector 29","Sector 28",
 "Sector 27","Sector 26","Sector 25","Sector 24","Sector 23","Sector 22","Sector 21","Sector 20","Sector 19","Sector 18",
 "Sector 17","Sector 16","Sector 15","Sector 14","Sector 13","Sector 12","Sector 11","Sector 10","Sector 9","Sector 8",
 "Sector 7","Sector 6","Sector 5","Sector 4","Sector 3","Sector 2","Sector 1"]
for f in merged:
    if not f["area"]:
        hay = f["addr"] + " " + f["n"]
        m = re.search(r"\bSec(?:tor)?\.?\s*-?\s*(\d{1,2})\s*-?\s*([A-D])?\b", hay, re.I)
        if f["city"] == "Gandhinagar" and m:
            f["area"] = f"Sector {m.group(1)}{m.group(2).upper() if m.group(2) else ''}"; filled["area_inferred"] += 1
        else:
            for area in AREAS:
                if re.search(r"\b" + re.escape(area) + r"\b", hay, re.I):
                    f["area"] = area; filled["area_inferred"] += 1; break
    if f["area"] and len(f["area"]) > 40:
        f["area"] = None
# postal PIN from unanimous-ish area peers
area_pins = collections.defaultdict(collections.Counter)
for f in merged:
    if f["area"] and f["pin"]:
        area_pins[(f["city"], re.sub(r"[A-D]$","",f["area"]))][f["pin"]] += 1
for f in merged:
    if not f["pin"] and f["area"]:
        c = area_pins.get((f["city"], re.sub(r"[A-D]$","",f["area"])))
        if c and sum(c.values()) >= 3 and c.most_common(1)[0][1] / sum(c.values()) >= 0.8:
            f["pin"] = c.most_common(1)[0][0]; filled["pin_area"] += 1
# speciality inference from name/address/type (broad, evidence-based)
SPEC_INFER = [
 (r"arthroscop|orthop|fracture|bone|joint|spine", "Orthopaedics"), (r"cardiac|heart|hruday", "Cardiology"),
 (r"children|child|paediatr|pediatr|kids", "Paediatrics"), (r"dental|dentist", "Dentistry"),
 (r"\beye\b|ophthalm|netralaya|retina", "Ophthalmology"), (r"\bent\b|ear nose|hearing", "ENT"),
 (r"maternity|gyn|obstet|women", "Gynaecology & Obstetrics"), (r"kidney|nephro|dialysis|urolog", "Nephrology (Kidney)"),
 (r"cancer|oncolog|tumour|tumor", "Oncology (Cancer)"), (r"blood bank|patholog|laborator|diagnostic|imaging|sonograph|x-?ray|radiolog", "Pathology & Lab"),
 (r"physiotherap|rehabilitation", "Physiotherapy"), (r"ayurved", "Ayurveda"), (r"homeo", "Homeopathy"),
 (r"skin|dermat", "Dermatology (Skin)"), (r"surgical|surgeon|surgery", "General Surgery"),
 (r"diabet|endocrin", "Endocrinology & Diabetes"), (r"gastro|digestive|liver", "Gastroenterology"),
 (r"neuro|brain|stroke", "Neurology"), (r"psych|mental|happiness|de-?addiction", "Psychiatry"),
 (r"chest|lung|pulmon|respiratory|tuberculosis", "Pulmonology (Chest)"), (r"pharmacy|chemist|medical store", "Pharmacy"),
 (r"infectious disease", "Infectious Diseases"), (r"child development|speech", "Speech Therapy")]
for f in merged:
    hay = (f["n"] + " " + f["addr"]).lower()
    inferred = [sp for pat, sp in SPEC_INFER if re.search(pat, hay)]
    if f["t"] == "lab" and "Pathology & Lab" not in inferred: inferred.append("Pathology & Lab")
    if f["t"] == "pharmacy" and "Pharmacy" not in inferred: inferred.append("Pharmacy")
    for sp in inferred:
        if sp not in f["sp"]:
            f["sp"].append(sp); filled["spec_inferred"] += 1
    if not f["sp"]:
        f["sp"] = ["Multispeciality / General"] if f["t"] == "hospital" else ["General / Multispeciality"]
        f["ms"] = 1 if f["t"] == "hospital" else f.get("ms")
        filled["spec_general_fallback"] += 1
    f["sp"] = list(dict.fromkeys(f["sp"]))[:24]
CANON = {"pathologist":"Pathology & Lab","pathology":"Pathology & Lab","laboratory medicine":"Pathology & Lab",
 "gp (amo)":"General Physician (AMO)","allopathy (amo)":"General Physician (AMO)","allopathy":"General Physician (AMO)",
 "physician":"General Medicine","dentist":"Dentistry","chemist":"Pharmacy","medical store":"Pharmacy",
 "radiology/sonology":"Radiology & Imaging","radiology":"Radiology & Imaging","radiologist":"Radiology & Imaging",
 "ntervention radiology":"Radiology & Imaging","diagnostic facilities: ct scan":"Radiology & Imaging","mri":"Radiology & Imaging",
 "echocardiography":"Cardiology","dialysis":"Nephrology (Kidney)","nephrology":"Nephrology (Kidney)",
 "orthopaedic surgeon":"Orthopaedics","physiotherapist":"Physiotherapy","paediatrician":"Paediatrics",
 "ophthalmic surgeon":"Ophthalmology","ophthalmologist":"Ophthalmology","cardiologists":"Cardiology",
 "cancer specialist":"Oncology (Cancer)","oncology":"Oncology (Cancer)","onco surgery":"Oncology (Cancer)",
 "radiotherapy":"Oncology (Cancer)","radiation oncology":"Oncology (Cancer)","skin":"Dermatology (Skin)",
 "ayurvedic":"Ayurveda","homeopathic":"Homeopathy","medical gastroenterology":"Gastroenterology",
 "gastro surgery":"Gastroenterology","neuro surgery":"Neurosurgery","nfectious diseases":"Infectious Diseases",
 "cardio-thoracic & vascular surgery":"Cardiothoracic Surgery","cardio thoracic vascular surgery":"Cardiothoracic Surgery",
 "cardiothoracic vascular surgery":"Cardiothoracic Surgery","super specialities: cardiology":"Cardiology",
 "critical care icu":"Critical Care","burns management":"Emergency & Trauma","polytrauma":"Emergency & Trauma",
 "renal transplant":"Nephrology (Kidney)","spine surgery":"Orthopaedics","paediatric surgery":"Paediatrics",
 "oral and maxillofacial surgery":"Dentistry","plastic and reconstructive surgery":"Plastic Surgery",
 "burns and plastic surgery":"Plastic Surgery","head and neck surgery":"ENT","otorhinolaryngology":"ENT",
 "obstetrics and gynaecology":"Gynaecology & Obstetrics","nephrology and urology":"Nephrology (Kidney)"}
for f in merged:
    f["sp"] = list(dict.fromkeys(CANON.get(x.lower(), x) for x in f["sp"]
        if not re.search(r"^\).*hospitals?$|^(private|public|government|recognised|recognized) hospitals?$|^hospital$|blood component|consultation$|facility=", x, re.I)))[:24]
    if not f["sp"]: f["sp"] = ["Multispeciality / General" if f["t"]=="hospital" else "General / Multispeciality"]
# pin everything: area median -> postal median -> city centre, always approx-labelled
def median_coords(keyfn):
    groups = collections.defaultdict(list)
    for f in merged:
        if f["lat"] and keyfn(f): groups[keyfn(f)].append(f)
    return {k: (round(statistics.median(x["lat"] for x in v),6), round(statistics.median(x["lng"] for x in v),6))
            for k, v in groups.items() if len(v) >= 2}
area_xy = median_coords(lambda f: (f["city"], re.sub(r"[A-D]$","",f["area"])) if f["area"] else None)
pin_xy = median_coords(lambda f: f["pin"])
CITY_XY = {"Ahmedabad": (23.0225, 72.5714), "Gandhinagar": (23.2232, 72.6500)}
for f in merged:
    if not f["lat"]:
        xy = (area_xy.get((f["city"], re.sub(r"[A-D]$","",f["area"]))) if f["area"] else None) or pin_xy.get(f["pin"])
        if xy:
            f["lat"], f["lng"], f["ml"] = xy[0], xy[1], "area"; filled["coords_area_centroid"] += 1
        else:
            f["lat"], f["lng"] = CITY_XY[f["city"]]; f["ml"] = "city"; filled["coords_city_centroid"] += 1
    # final address: cleaned, with city + postal PIN present
    addr = clean_addr(f["addr"])
    if f["city"].lower() not in addr.lower():
        addr = (addr + ", " + f["city"]).strip(", ")
    if f["pin"] and f["pin"] not in addr.replace(" ", "").replace("-", ""):
        addr += " – " + f["pin"]
    f["addr"] = addr
    if not f.get("ms"): f.pop("ms", None)

# ---- restrictions must never index as positive specialties ----
EXCL_MAP = [(r"dental|dentist", "Dentistry"), (r"pediatric|paediatric|child", "Paediatrics"),
            (r"oncolog|cancer", "Oncology (Cancer)"), (r"ophthalm|eye", "Ophthalmology"),
            (r"orthop", "Orthopaedics"), (r"cardio|heart", "Cardiology"), (r"gyn|obstet", "Gynaecology & Obstetrics"),
            (r"urolog", "Urology"), (r"nephrolog|kidney", "Nephrology (Kidney)")]
ONLY_MAP = [(r"urolog", "Urology"), (r"general surgery", "General Surgery"), (r"orthop", "Orthopaedics"),
            (r"obs|gyn", "Gynaecology & Obstetrics"), (r"radiolog", "Radiology & Imaging"),
            (r"dialysis", "Nephrology (Kidney)"), (r"cardio", "Cardiology"), (r"oncolog|cancer", "Oncology (Cancer)")]
for f in merged:
    for rs in f.get("rs") or []:
        low = rs.lower()
        m = re.search(r"except\s+(.+)", low)
        if m:
            banned = {sp for pat, sp in EXCL_MAP if re.search(pat, m.group(1))}
            # Ophthalmology in data may be "Ophthalmology (Eye)" in UI canon
            f["sp"] = [x for x in f["sp"] if x not in banned and not (x.startswith("Ophthalmology") and "Ophthalmology" in banned)]
        m = re.search(r"only for (?:treatment related to )?(.+)", low)
        if m and "consultation" not in low and "appointment" not in low:
            allowed = {sp for pat, sp in ONLY_MAP if re.search(pat, m.group(1))}
            if allowed:
                f["sp"] = [x for x in f["sp"] if x in allowed] or sorted(allowed)
    if not f["sp"]:
        f["sp"] = ["Multispeciality / General" if f["t"] == "hospital" else "General / Multispeciality"]
    # garbage area labels
    if f["area"] and re.fullmatch(r"(ahmedabad|gandhinagar)\s*[\u2013-]*", f["area"], re.I):
        f["area"] = "Ellisbridge" if "ellisbridge" in f["addr"].lower() else None
    # stale source lists: warn, never present as current
    if f.get("yr") and f["yr"] <= 2021 and not f.get("warn"):
        f["warn"] = f"From {f['yr']} CHSS list — may be stale, verify empanelment"
# branch disambiguation: identical/near-identical names get a landmark label
_base = lambda n: re.sub(r"\s*[\u2014-]\s*(ahmedabad|gandhinagar|vastrapur|ellisbridge)\s*[\u2013-]?\s*$", "", n, flags=re.I).strip()
_name_counts = collections.Counter(_base(f["n"]).lower() for f in merged)
for f in merged:
    if _name_counts[_base(f["n"]).lower()] > 1:
        segs = [x.strip() for x in f["addr"].split(",")]
        seg = next((x for x in segs if re.search(r"complex|plaza|arcade|square|tower|house|springfield|brook|mall|centre|center", x, re.I) and len(x) > 8), None) \
            or next((x for x in segs if len(x) > 12 and not re.search(r"^(shop|plot|second|first|ground|floor)", x, re.I)), f["area"] or "")
        seg = re.sub(r"^[^A-Za-z]+", "", seg)
        seg = re.sub(r"^(shop no\.?|plot no\.?|\d+[a-z/-]*\s+)", "", seg, flags=re.I)[:42].strip(" ,")
        if seg and seg.lower() not in f["n"].lower():
            f["n"] = f"{_base(f['n'])} \u2014 {seg}"
merged.sort(key=lambda x: (x["city"] or "", x["n"].lower()))
dest = root / "docs/data.json"
dest.write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")))
stats = {
    "chss_named_in": len(chss), "web_out": len(merged),
    "chss_provenance_records": dict(_prov_counts),
    "non_chss_only_in_web": 0,
    "cities": dict(collections.Counter(f["city"] for f in merged)),
    "types": dict(collections.Counter(f["t"] for f in merged)),
    "pinned": sum(bool(f["lat"]) for f in merged),
    "unverified_pins": sum(f["ml"] == "unverified" for f in merged),
    "with_phone": sum(bool(f["ph"]) for f in merged),
    "with_timings": sum(bool(f.get("tm")) for f in merged),
    "with_restriction": sum(bool(f.get("rs")) for f in merged),
    "multispeciality": sum(bool(f.get("ms")) for f in merged),
    "warned": sum(bool(f.get("warn")) for f in merged),
    "no_specialties": sum(not f["sp"] for f in merged), "no_phone": sum(not f["ph"] for f in merged),
    "no_postal_pin": sum(not f["pin"] for f in merged), "no_area": sum(not f["area"] for f in merged),
    "approx_or_unverified_pins": sum(f["ml"]!="exact" for f in merged), "enrichment_filled": dict(filled),
}
(root / "data/processed/chss-web-report.json").write_text(json.dumps(stats, indent=1))
print(json.dumps(stats, indent=1), dest.stat().st_size, "bytes")
