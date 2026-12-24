"""Freeze independent USGS CSV reference facts without invoking the XML adapter."""
from collections import Counter
from csv import DictReader
from datetime import date
from hashlib import sha256
import argparse
import json
from pathlib import Path

QUERY = "https://earthquake.usgs.gov/fdsnws/event/1/query?starttime=2024-01-01&endtime=2025-01-01&minmagnitude=6.3&orderby=time-asc&limit=45&format="


def build(folder, out, verify):
    rows = list(DictReader((folder/"events.csv").read_text(encoding="utf8").splitlines()))
    output=[]
    for item in rows:
        if any(item[key]!="us" for key in ("net","locationSource","magSource")):
            continue
        identifier=item["id"]
        record=dict(event_id=identifier,time_utc=item["time"],latitude=float(item["latitude"]),
                    longitude=float(item["longitude"]),depth_km=float(item["depth"]),magnitude=float(item["mag"]),
                    magnitude_type=item["magType"],depth_unit="km",coordinate_unit="degree",
                    source="https://earthquake.usgs.gov/earthquakes/eventpage/"+identifier)
        output.append(dict(id=identifier,category="preferred-hypocenter-and-magnitude",partition="verification",
                           inputs={"event_id":identifier},expected={"fields":record},answerable=True,
                           provenance="Independent programmatic extraction from USGS FDSN CSV; no human review"))
    assert 30<=len(output)<=50, len(output)
    assert len({row["id"] for row in output})==len(output)
    raw=("".join(json.dumps(row,sort_keys=True)+"\n" for row in output)).encode()
    sources={}
    for fmt in ("csv","quakeml"):
        data=(folder/f"events.{fmt}").read_bytes()
        sources[fmt]=dict(url=QUERY+fmt,sha256=sha256(data).hexdigest(),bytes=len(data))
    sources["exclusions"]={"non_us_source":len(rows)-len(output)}
    files={"events.jsonl":raw,"events.sha256":(sha256(raw).hexdigest()+"\n").encode(),
           "sources.json":(json.dumps(sources,indent=2)+"\n").encode()}
    out.mkdir(parents=True,exist_ok=True)
    for name,value in files.items():
        path=out/name
        if verify:
            assert path.read_bytes()==value, name
        else:
            with path.open("xb") as f:f.write(value)
    print(len(output),"USGS-source examples;",len(rows)-len(output),"other-source events excluded")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--cache",type=Path,default=Path(".eval/usgs"))
    parser.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    build(args.cache,Path("benchmarks/usgs"),args.verify)
