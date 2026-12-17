"""Union all raw sources into facilities.jsonl, deduped.
Starts from existing processed (CHSS seed+CGHS+ECHS), adds PMJAY, ESIC,
CHSS station lists (sanitized, phone_raw dropped). Fuzzy merge: same city,
name token Jaccard>=0.8 or containment; CHSS name recovery address overlap>=0.85.
"""
import csv, json, re, math, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
import sys; sys.path.insert(0,str(ROOT/"src"))
from empanelled.normalise import normalise_name, facility_id
FETCHED="2026-12-17"
MOB=re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}\b")
def clean(s): return MOB.sub("",s or "").strip()
def toks(s): return set(normalise_name(s or "").split())
def jac(a,b): return len(a&b)/len(a|b) if a and b else 0
facs=[json.loads(l) for l in open(ROOT/"data/processed/facilities.jsonl")]
report={"base":len(facs),"added":{},"merged_into_existing":{},"chss_names_recovered":0,"fuzzy_merges":[]}
# index
def city(f): return (f["address"].get("city") or "").lower()
def find(name,cityname,addr=""):
    t=toks(name)
    if not t: return None
    best=None;bs=0
    for f in facs:
        if f.get("name_missing"): continue
        if city(f)!=cityname.lower(): continue
        ft=toks(f["name"]); s=jac(t,ft)
        if (t<=ft or ft<=t) and min(len(t),len(ft))>=3: s=max(s,0.85)
        if s>bs: bs, best=s,f
    return best if bs>=0.8 else None
def add(name,addr,cityname,scheme,ref,raw,specs=None,valid=None,lat=None,lon=None,phone=None,extra=None):
    name=clean(name).strip(); addr=clean(addr)
    if not name: return
    hit=find(name,cityname,addr)
    if hit:
        hit["schemes"].setdefault(scheme,{"empanelled":True,"valid_from":None,"valid_to":valid,"source_ref":ref})
        hit["provenance"].append({"source":ref,"fetched":FETCHED,"raw_ref":raw})
        hit["specialties"]=sorted(set(hit["specialties"]+(specs or [])))
        if extra: hit.update({k:v for k,v in extra.items() if k not in hit})
        report["merged_into_existing"][scheme]=report["merged_into_existing"].get(scheme,0)+1
        report["fuzzy_merges"].append([name,scheme,hit["name"]])
        return
    pin=(re.search(r"\b(\d{6})\b",addr) or [None,None])[1]
    f={"id":facility_id(name,pin),"name":name,"type":"hospital" if "hospital" in name.lower() else "clinic",
       "specialties":specs or [],"address":{"raw":addr,"area":None,"city":cityname,"pin":pin},
       "geo":{"lat":float(lat) if lat else None,"lng":float(lon) if lon else None,
              "match_level":"exact" if lat else "none","source":"pmjay mirror maps link (unverified)" if lat else None},
       "phones":[phone] if phone else [],
       "schemes":{scheme:{"empanelled":True,"valid_from":None,"valid_to":valid,"source_ref":ref}},
       "provenance":[{"source":ref,"fetched":FETCHED,"raw_ref":raw}]}
    if extra: f.update(extra)
    # unique id
    ids={x["id"] for x in facs}; i=2; base=f["id"]
    while f["id"] in ids: f["id"]=f"{base}-{i}"; i+=1
    facs.append(f); report["added"][scheme]=report["added"].get(scheme,0)+1

# PMJAY
for fn in ["ahmedabad-2026-11-13.csv","gandhinagar-2026-11-13.csv"]:
    for r in csv.DictReader(open(ROOT/f"data/raw/pmjay/{fn}")):
        add(r["name"],r["address"],r["district"],"pmjay",
            "NHA HEM via gujaratgoverment.com mirror, checked 2026-11-13, fetched 2026-12-17",
            f"data/raw/pmjay/{fn}",[s.strip() for s in r["specialties"].split(";") if s.strip()],
            lat=r["lat"] or None,lon=r["lon"] or None,extra={"pmjay_hospital_id":r["pmjay_hospital_id"]})
# ESIC
for fn,ref in [("gujarat-2026-01-12.csv","ESIC RO Ahmedabad tie-up list 2026-01-12 (official PDF transcribed)"),
               ("ahmedabad-gandhinagar-sst-2025-12-17.csv","ESIC Gujarat SST list 2025-12-17 (official PDF transcribed; validity expired 2026)")]:
    for r in csv.DictReader(open(ROOT/f"data/raw/esic/{fn}")):
        add(r["name"],r["address"],r["district"],"esic",ref,f"data/raw/esic/{fn}",
            [s.strip() for s in r["tie_up_specialties_as_listed"].split(";") if s.strip()],valid=r["valid_up_to"] or None)
# CHSS station lists: sanitize publish + union. Ahmedabad 2022/2017 used for name recovery, not double-add all? Union: add them too (dedupe vs seed by address for name_missing)
chss_rows=[]
pub=ROOT/"data/raw/chss-public"; pub.mkdir(exist_ok=True)
for p in sorted((ROOT/"data/raw/chss/csv").glob("*.csv")):
    rows=list(csv.DictReader(open(p)))
    with open(pub/p.name,"w",newline="") as fh:
        w=csv.DictWriter(fh,fieldnames=[c for c in rows[0] if c!="phone_raw"]); w.writeheader()
        for r in rows: w.writerow({k:clean(v) for k,v in r.items() if k!="phone_raw"})
    chss_rows+=rows
shutil.copy(ROOT/"data/raw/chss/SOURCE.md",pub/"SOURCE.md")
# name recovery for seed
seed=[f for f in facs if f.get("name_missing")]
for f in seed:
    at=toks(f["address"]["raw"]); best=None;bs=0
    for r in chss_rows:
        if "Ahmedabad" not in r["station"]: continue
        rt=toks(r["address"]); s=len(at&rt)/min(len(at),len(rt)) if at and rt else 0
        if s>bs: bs,best=s,r
    if best and bs>=0.85 and best["name"]:
        f["name"]=clean(best["name"]); f["name_missing"]=False; f["name_recovered"]={"from":best["source"],"as_on":best["as_on"],"address_overlap":round(bs,3)}
        if best["specialty"]: f["specialties"]=sorted(set(f["specialties"]+[best["specialty"]]))
        report["chss_names_recovered"]+=1
# add CHSS station rows (skip 2017 Ahmedabad dup of 2022? include, dedupe handles)
citymap={"Ahmedabad/Gandhinagar (SAC)":"Ahmedabad","Ahmedabad (SAC)":"Ahmedabad","Bengaluru (URSC/ISRO)":"Bengaluru",
"Bengaluru (RRI/DAE)":"Bengaluru","Hyderabad (NFC/DAE)":"Hyderabad","Mumbai (BARC/DAE)":"Mumbai"}
for r in chss_rows:
    add(r["name"],r["address"],citymap.get(r["station"],"Ahmedabad"),"chss",
        f"{r['source']}, as on {r['as_on']}, fetched 2026-12-17","data/raw/chss-public/",
        [r["specialty"]] if r["specialty"] else [])
report["total_facilities"]=len(facs)
from collections import Counter
report["scheme_counts"]=dict(Counter(s for f in facs for s in f["schemes"]))
report["multi_scheme"]=sum(1 for f in facs if len(f["schemes"])>1)
report["name_missing_remaining"]=sum(1 for f in facs if f.get("name_missing"))
with open(ROOT/"data/processed/facilities.jsonl","w") as fh:
    for f in sorted(facs,key=lambda x:(city(x),x["name"].lower())): fh.write(json.dumps(f,ensure_ascii=False)+"\n")
(ROOT/"data/processed/union-report.json").write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!="fuzzy_merges"},indent=2))
