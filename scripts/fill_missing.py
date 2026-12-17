#!/usr/bin/env python3
"""Fill missing info in facilities.jsonl:
- scrub embedded Indian mobiles from specialties/address/name/timings
- infer specialties from facility name/type where missing or non-canonical
- geocode missing coords via Nominatim (1.1s/req, cached in
  data/processed/geocode-cache.json), match_level exact/street/area
Report -> data/processed/fill-missing-report.json
"""
import json, re, time, pathlib, urllib.request, urllib.parse, collections, math

ROOT = pathlib.Path(__file__).resolve().parent.parent
FAC = ROOT / "data/processed/facilities.jsonl"
CACHE = ROOT / "data/processed/geocode-cache.json"
REPORT = ROOT / "data/processed/fill-missing-report.json"
MOBILE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")

# canonical-ish specialty inference from name (confident keywords only)
SPEC_RULES = [
    ("Ophthalmology", r"\beye\b|ophthalm|nethralaya|retina|lasik"),
    ("Dentistry", r"\bdental\b|\bdentist\b|orthodont"),
    ("Cardiology", r"\bheart\b|cardio"),
    ("Orthopaedics", r"orthop|arthroscop|bone & joint|joint replacement"),
    ("Paediatrics", r"children|paediatr|pediatr|child care|kids"),
    ("Obstetrics and Gynaecology", r"maternity|gynaec|gynec|women'?s hospital|ivf|fertility"),
    ("Oncology", r"cancer|oncolog"),
    ("Pathology", r"patholog|path ?lab|diagnostic|laborator|\blabs?\b|blood bank"),
    ("Radiology", r"imaging|radiolog|sonograph|mri|ct scan|x-?ray"),
    ("Neurology", r"neuro"),
    ("Urology", r"urolog|kidney|nephrolog|dialysis"),
    ("Gastroenterology", r"gastro|liver|endoscop"),
    ("Dermatology", r"skin|dermat"),
    ("ENT", r"\bent\b|ear nose|hearing"),
    ("Physiotherapy", r"physiotherap|rehabilitation"),
    ("Ayurveda", r"ayurved"),
    ("Homeopathy", r"homeopath|homoeopath"),
    ("Psychiatry", r"psychiatr|mental health|de-?addiction"),
    ("Pulmonology", r"chest|pulmon|respirat|asthma|tb hospital|tuberculosis"),
    ("Endocrinology", r"diabet|endocrin|thyroid"),
    ("Pharmacy", r"pharmacy|medical store|chemist"),
    ("General Medicine", r"general hospital|multispeciality|multi speciality|multispecialty"),
    ("Bariatrics", r"bariatric|obesity"),
    ("Rheumatology", r"rheumat"),
    ("Plastic Surgery", r"plastic surgery|cosmetic|burns"),
    ("Anaesthesia", r"anaesthe|anesthe"),
]
# UI canonical detection (mirror docs/index.html SPEC_RULES, on sp+type)
CANON = [r"cardio|\bheart\b", r"orthop|bone|joint replacement",
 r"general medicine|physician|internal medicine", r"general surgery|general procedure|abdomen|gi surgery",
 r"urolog", r"paediatr|pediatr|child specialist|neo-?natal|neonat", r"gyn|obstet|maternity",
 r"otorhinolaryng|\bent\b|\bear\b|\bnose\b|throat", r"ophthalm|\beye\b",
 r"\bdent|oral and maxillofacial", r"neuro", r"oncolog|cancer|chemotherap|radiation",
 r"patholog|laborator|diagnostic|blood bank", r"radiolog|sonolog|imaging|x-?ray",
 r"physiotherap", r"dermat|skin", r"gastro|hepatolog|liver", r"pulmon|chest|respirat",
 r"nephrolog|dialysis|kidney", r"psychiatr|mental", r"emergency|trauma|polytrauma|burns",
 r"critical care|intensive care|icu", r"plastic|reconstructive", r"endocrin|diabet",
 r"anaesthe|anesthe", r"ayurved|homeopath|homoeopath",
 r"amo|allopathy|general practitioner|\bgp\b", r"chemist|pharmacy|medical store",
 r"health check"]
def has_canon(r):
    raw = (" ".join(r.get("specialties") or []) + " " + (r.get("type") or "")).lower()
    return any(re.search(p, raw) for p in CANON)

def scrub_text(s):
    if not isinstance(s, str): return s, 0
    n = len(MOBILE.findall(s))
    s = MOBILE.sub("", s)
    s = re.sub(r"(?i)\b(mob|mobile|contact person|for appointment|ph|phone|tel|mail|email|web)\b\s*[:.-]?\s*(?=[,;/)]|$)", "", s)
    s = re.sub(r"\s{2,}", " ", s).strip(" ,;/")
    return s, n

def clean_name(n):
    n = re.sub(r"^\(\d+\)\s*", "", n or "")
    n = re.sub(r"^\d+\.\s*", "", n)
    n = n.split("(")[0].strip() if len(n.split("(")[0]) > 8 else n
    return re.sub(r"\s+", " ", n).strip(" ,-")

CITY_BBOX = {  # lat/lng ranges to reject wrong-city hits
 "Ahmedabad": (22.85, 23.45, 72.35, 72.85), "Gandhinagar": (22.95, 23.45, 72.45, 72.85),
 "Bengaluru": (12.75, 13.20, 77.35, 77.85), "Mumbai": (18.85, 19.35, 72.75, 73.05),
 "Hyderabad": (17.20, 17.65, 78.25, 78.75), "Rajkot": (22.20, 22.40, 70.70, 70.90),
 "Bhavnagar": (21.65, 21.85, 72.05, 72.25), "Patan": (23.75, 23.95, 72.05, 72.25),
}
def in_city(city, lat, lng):
    b = CITY_BBOX.get(city)
    return True if not b else (b[0] <= lat <= b[1] and b[2] <= lng <= b[3])

STOP = set("the and of hospital hospitals clinic centre center medical care institute dr doctor pvt ltd limited trust foundation society general multi speciality specialty".split())
def tokens(s):
    return {t for t in re.findall(r"[a-z]{3,}", (s or "").lower()) if t not in STOP}

def nominatim(q, cache):
    if q in cache: return cache[q]
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"format": "jsonv2", "limit": 5, "countrycodes": "in", "q": q})
    req = urllib.request.Request(url, headers={"User-Agent": "panelcare/1.0 (github.com/aman3014/panelcare)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.load(r)
    except Exception as e:
        res = {"error": str(e)}
    cache[q] = res
    CACHE.write_text(json.dumps(cache))
    time.sleep(1.1)
    return res

def pick(res, name, city):
    """Return (lat,lng,level,display) or None. Exact = named POI with token overlap."""
    if not isinstance(res, list): return None
    nt = tokens(name)
    best = None
    for r in res:
        try: lat, lng = float(r["lat"]), float(r["lon"])
        except Exception: continue
        if not in_city(city, lat, lng): continue
        rname = r.get("name") or ""
        overlap = len(nt & tokens(rname)) / max(1, len(nt))
        acro = {w for w in re.findall(r"[A-Z]{3,}", name)}
        if acro & {w.upper() for w in re.findall(r"[A-Za-z]{3,}", rname)}: overlap = max(overlap, 0.6)
        cat, typ = r.get("category"), r.get("type")
        rank = r.get("place_rank", 99)
        if rname and overlap >= 0.5:
            score = (3, overlap)
            level = "exact"
        elif cat in ("amenity", "healthcare", "building") and rname and overlap >= 0.34:
            score = (2, overlap); level = "exact"
        elif rank >= 26 and cat in ("highway", "building", "amenity"):
            score = (1, overlap); level = "street"
        elif cat in ("place", "boundary") and 12 <= rank <= 25:
            score = (0, overlap); level = "area"
        else:
            continue
        if not best or score > best[0]:
            best = (score, lat, lng, level, r.get("display_name"))
    return best[1:] if best else None


def dedupe(rows, rep, examples):
    """Merge same normalised name + similar address / same phone / near coords.
    Genuine branches (dissimilar address) kept, area label filled."""
    import difflib
    def nname(s):
        s = re.sub(r"(?i)\b(dr|doctor|mr|mrs|ms)\b\.?", "", s or "")
        s = re.sub(r"(?i)thakker", "thakkar", s)
        return re.sub(r"[^a-z0-9]", "", s.lower())
    def atoks(r):
        a = (r["address"].get("raw") or "").lower()
        a = re.sub(r"ahmedabad|gandhinagar|gujarat|india|\b\d{6}\b", "", a)
        return {w for w in re.findall(r"[a-z0-9]{3,}", a)}
    def sim(a, b):
        ta, tb = atoks(a), atoks(b)
        if not ta or not tb: return 0
        return len(ta & tb) / min(len(ta), len(tb))
    def dist(a, b):
        ga, gb = a.get("geo") or {}, b.get("geo") or {}
        if not (ga.get("lat") and gb.get("lat")): return 1e9
        return math.hypot((ga["lat"]-gb["lat"])*111, (ga["lng"]-gb["lng"])*98)
    groups = {}
    for r in rows:
        if r.get("name_missing"): continue
        groups.setdefault(nname(r["name"]), []).append(r)
    # also Vipul N. Thakkar -> vipulthakkar handled via phone check below separately
    removed = set()
    for key, grp in groups.items():
        if len(grp) < 2 or not key: continue
        # cluster by similarity
        clusters = []
        for r in grp:
            placed = False
            for cl in clusters:
                if any(sim(r, x) >= 0.45 or dist(r, x) < 0.25 or
                       (set(r.get("phones") or []) & set(x.get("phones") or []) and sim(r, x) >= 0.3)
                       for x in cl):
                    cl.append(r); placed = True; break
            if not placed: clusters.append([r])
        for cl in clusters:
            if len(cl) < 2: continue
            def richness(r):
                return (bool((r.get("geo") or {}).get("lat")), len(r.get("phones") or []),
                        bool(r.get("timings")), len(r.get("specialties") or []),
                        len(r["address"].get("raw") or ""))
            cl.sort(key=richness, reverse=True)
            keep = cl[0]
            for dup in cl[1:]:
                removed.add(id(dup)); rep["dup_merged"] += 1
                for s in dup.get("specialties") or []:
                    if s not in keep["specialties"]: keep["specialties"].append(s)
                for ph in dup.get("phones") or []:
                    if ph not in keep["phones"]: keep["phones"].append(ph)
                keep["schemes"].update(dup.get("schemes") or {})
                keep.setdefault("provenance", []).extend(dup.get("provenance") or [])
                if not keep.get("timings") and dup.get("timings"): keep["timings"] = dup["timings"]
                if not (keep.get("geo") or {}).get("lat") and (dup.get("geo") or {}).get("lat"):
                    keep["geo"] = dup["geo"]
                if len(examples["dup"]) < 25:
                    examples["dup"].append([keep["name"], dup["address"].get("raw", "")[:70]])
        if len(clusters) > 1:  # genuine branches: ensure area label
            for cl in clusters:
                r = cl[0]
                if not r["address"].get("area"):
                    raw = r["address"].get("raw") or ""
                    m = re.search(r"(?i)(sector[- ]?[0-9]+(?:/[a-z])?|koba|bopal|nikol|maninagar|paldi|satellite|vastrapur|navrangpura|ellisbridge|chandkheda|sargasan|kudasan|motera|sabarmati|naroda|vatva|isanpur|gota|thaltej|bodakdev|ambawadi|shahibaug|asarwa|bapunagar|ramnagar|ranip|vasna|jivraj|mithakhali|usmanpura|drive-in|gurukul|memnagar|naranpura|wadaj|shyamal|anandnagar|prahladnagar|sg highway|science city)", raw)
                    if m: r["address"]["area"] = m.group(1).title()
            rep["branch_groups_kept"] += 1
    # Vipul N. Thakkar (Koba) is same doctor as Shivam branch: label areas, keep both
    for r in rows:
        if "vipul" in r["name"].lower() and "thakk" in r["name"].lower():
            r["name"] = "Dr. Vipul Thakkar"
            raw = (r["address"].get("raw") or "").lower()
            r["address"]["area"] = "Koba" if "koba" in raw else "Sector 3/D, Gandhinagar"
            r["address"]["city"] = "Gandhinagar"
    return [r for r in rows if id(r) not in removed]

def main():
    rows = [json.loads(l) for l in open(FAC)]
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    rep = collections.Counter(); examples = collections.defaultdict(list)

    # 1 scrub
    for r in rows:
        total = 0
        r["name"], n = scrub_text(r.get("name") or ""); total += n
        specs = []
        for s in r.get("specialties") or []:
            s2, n = scrub_text(s); total += n
            # drop contact-person junk segments, keep specialty head
            s2 = re.split(r"(?i)contact person", s2)[0].strip(" ,;/")
            s2 = EMAIL.sub("", s2).strip(" ,;/")
            if s2 and len(s2) > 2: specs.append(s2)
        r["specialties"] = specs
        a = r.get("address") or {}
        if a.get("raw"):
            a["raw"], n = scrub_text(a["raw"]); total += n
        if isinstance(r.get("timings"), str):
            r["timings"], n = scrub_text(r["timings"]); total += n
        if total:
            rep["rows_scrubbed"] += 1; rep["mobiles_removed"] += total

    # manual identification (exact unit match, multiple sources 2026-12-17)
    for r in rows:
        if r["id"] == "chss-row-356" and r.get("name_missing"):
            r["name"] = "P. Manubhai Medical Stores"; r["type"] = "pharmacy"
            r["specialties"] = ["Pharmacy"]; r.pop("name_missing", None)
            r.setdefault("provenance", []).append(
                {"source": "Manual ID: C/5 Shopping Centre Sector 21 Gandhinagar = P Manubhai Medical Store (healthfrog/helloindia/promallu listings)",
                 "fetched": "2026-12-17", "raw_ref": "web search"})
            rep["names_identified"] += 1

    # 2 infer specialties
    for r in rows:
        if has_canon(r) and r.get("specialties"): continue
        name = (r.get("name") or "").lower()
        inferred = [label for label, pat in SPEC_RULES if re.search(pat, name)]
        if r.get("type") == "lab" and "Pathology" not in inferred: inferred.append("Pathology")
        if r.get("type") == "pharmacy" and "Pharmacy" not in inferred: inferred.append("Pharmacy")
        if inferred:
            before = list(r.get("specialties") or [])
            for s in inferred:
                if s not in r["specialties"]: r["specialties"].append(s)
            if r["specialties"] != before:
                rep["spec_inferred_rows"] += 1
                if len(examples["spec"]) < 15: examples["spec"].append([r["name"], inferred])
        elif not r.get("specialties"):
            rep["spec_still_missing"] += 1

    rows = dedupe(rows, rep, examples)
    rep["rows_after_dedupe"] = len(rows)

    # 3 copy coords from same name+city row with coords
    def norm(s): return re.sub(r"[^a-z0-9]", "", (s or "").lower())
    withc = {}
    for r in rows:
        g = r.get("geo") or {}
        if g.get("lat"):
            withc.setdefault((norm(clean_name(r["name"])), (r["address"].get("city") or "").lower()), g)
    for r in rows:
        g = r.get("geo") or {}
        if g.get("lat"): continue
        hit = withc.get((norm(clean_name(r["name"])), (r["address"].get("city") or "").lower()))
        if hit:
            r["geo"] = {"lat": hit["lat"], "lng": hit["lng"], "match_level": "exact",
                        "source": "copied from same-name+city facility in dataset"}
            rep["coords_copied_same_name"] += 1

    # 4 geocode rest
    todo = [r for r in rows if not (r.get("geo") or {}).get("lat")]
    rep["coords_missing_start"] = len(todo) + rep["coords_copied_same_name"]
    for i, r in enumerate(todo):
        city = r["address"].get("city") or ""
        addr0 = r["address"].get("raw") or ""
        if "gandhinagar" in addr0.lower() and city == "Ahmedabad": city = "Gandhinagar"
        name = clean_name(r["name"])
        short = re.sub(r"(?i)\b(pvt|ltd|limited|private|trust|foundation)\b\.?", "", name)
        short = re.sub(r"\s+", " ", short).strip(" ,-")
        queries = [f"{short} {city}"]
        addr = re.sub(r"\(.*?\)", "", addr0)
        addr = re.sub(r"\s+", " ", addr).strip(" ,")[:140]
        # locality: area field or a named segment of address
        loc = r["address"].get("area") or ""
        if not loc:
            segs = [s.strip() for s in addr.split(",") if 3 < len(s.strip()) < 40]
            segs = [s for s in segs if not re.search(r"(?i)opp|near|nr\.|b/h|behind|above|floor|road|nagar road|\d{6}", s)]
            loc = segs[-1] if segs else ""
        if loc and loc.lower() not in (city.lower(), name.lower()):
            queries.append(f"{short} {loc} {city}")
            queries.append(f"{loc} {city}")
        elif addr:
            queries.append(f"{addr[:80]} {city}")
        got = None
        for qi, q in enumerate(queries):
            res = nominatim(q, cache)
            got = pick(res, name, city)
            if got:
                if qi == len(queries) - 1 and len(queries) > 1 and got[2] == "exact":
                    got = (got[0], got[1], "street", got[3])
                break
        if got:
            lat, lng, level, disp = got
            r["geo"] = {"lat": lat, "lng": lng, "match_level": level,
                        "source": f"Nominatim/OSM 2026-12-17: {disp}"[:220]}
            rep[f"geocoded_{level}"] += 1
            if len(examples["geo"]) < 10: examples["geo"].append([r["name"], level, disp])
        else:
            rep["geocode_no_match"] += 1
            if len(examples["geo_miss"]) < 20: examples["geo_miss"].append([r["name"], city, addr[:80]])
        if i % 50 == 0: print(i, "/", len(todo), dict(rep), flush=True)


    # 5 second pass: embedded clinic name / locality keyword / PIN (area level)
    AREAS = ["sector-2","sector 2","sector-3","sector 3","sector-7","sector 7","sector-16","sector 16",
     "sector-21","sector 21","sector-22","sector 22","koba","sargasan","kudasan","raysan","bhat",
     "bopal","ambli","vastrapur","satellite","bodakdev","thaltej","gota","chandkheda","motera","sabarmati",
     "ranip","vadaj","naranpura","memnagar","gurukul","drive-in","navrangpura","ellisbridge","paldi","vasna",
     "ambawadi","maninagar","nikol","naroda","bapunagar","shahibaug","asarwa","isanpur","vatva","juhapura",
     "sarkhej","science city","sola","cg road","ashram road","sg highway","ring road","income tax",
     "parimal","doctor house","shahpur","ramnagar","koteshwar","visat","jodhpur","anandnagar","prahladnagar",
     "andheri","bandra","borivali","malad","goregaon","powai","mulund","thane","dadar","parel","worli",
     "chembur","ghatkopar","vikhroli","kurla","sion","matunga","khar","juhu","versova","dahisar","kandivali",
     "koramangala","indiranagar","whitefield","hsr layout","btm layout","jayanagar","jp nagar","malleshwaram",
     "rajajinagar","yelahanka","hebbal","marathahalli","electronic city","banashankari","vijayanagar",
     "basavanagudi","frazer town","richmond town","sadashivanagar","new bel road","bannerghatta",
     "hyderabad","secunderabad","kukatpally","madhapur","banjara hills"]
    for r in [x for x in rows if not (x.get("geo") or {}).get("lat")]:
        city = r["address"].get("city") or ""
        raw = r["address"].get("raw") or ""
        if "gandhinagar" in raw.lower() and city == "Ahmedabad": city = "Gandhinagar"
        queries = []
        first = raw.split(",")[0].strip()
        if re.search(r"(?i)clinic|hospital|maternity|nursing|diagnostic|path|eye|dental|centre|center", first) and len(first) > 6:
            queries.append(f"{first} {city}")
        low = raw.lower()
        for a in AREAS:
            if a in low:
                queries.append(f"{a.title()} {city}"); break
        pin = r["address"].get("pin") or (re.search(r"\b(\d{6})\b", raw) or [None, None])[1]
        if pin: queries.append(f"{pin} {city}")
        got = None
        for q in queries:
            got = pick(nominatim(q, cache), clean_name(r["name"]), city)
            if got:
                if got[2] == "exact" and q not in queries[:1]:
                    got = (got[0], got[1], "area", got[3])
                break
        if got:
            r["geo"] = {"lat": got[0], "lng": got[1], "match_level": got[2],
                        "source": f"Nominatim/OSM 2026-12-17 (2nd pass): {got[3]}"[:220]}
            rep[f"geocoded2_{got[2]}"] += 1
        else:
            rep["geocode2_no_match"] += 1

    rep["coords_missing_end"] = sum(1 for r in rows if not (r.get("geo") or {}).get("lat"))
    rep["spec_missing_end"] = sum(1 for r in rows if not r.get("specialties"))
    rep["canon_missing_end"] = sum(1 for r in rows if not r.get("name_missing") and not has_canon(r))
    rep["name_missing_end"] = sum(1 for r in rows if r.get("name_missing"))
    with open(FAC, "w") as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    REPORT.write_text(json.dumps({"date": "2026-12-17", "counts": dict(rep),
                                  "examples": dict(examples)}, indent=1, ensure_ascii=False))
    print(json.dumps(dict(rep), indent=1))

if __name__ == "__main__":
    main()
