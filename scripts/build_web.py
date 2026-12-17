#!/usr/bin/env python3
"""Build docs/data.json (trimmed) from data/processed/facilities.jsonl."""
import json, re, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
rows = [json.loads(l) for l in open(root/"data/processed/facilities.jsonl")]
out=[]
for r in rows:
    if r.get("name_missing"): continue
    name = re.sub(r'^\(\d+\)\s*','',r["name"]).strip()
    a=r.get("address") or {}; g=r.get("geo") or {}
    out.append({
        "n":name,"t":r.get("type"),"s":sorted(r.get("schemes",{}).keys()),
        "sp":r.get("specialties") or [],"addr":(a.get("raw") or "").strip(),
        "area":a.get("area"),"city":a.get("city"),"pin":a.get("pin"),
        "lat":g.get("lat"),"lng":g.get("lng"),"ml":g.get("match_level"),"ph":r.get("phones") or [],
        "tm":r.get("timings"),
    })
out.sort(key=lambda x:(x["city"] or "", x["n"].lower()))
dest=root/"docs/data.json"
dest.write_text(json.dumps(out,ensure_ascii=False,separators=(",",":")))
print(len(out),"facilities ->",dest, dest.stat().st_size,"bytes")
