"""Operator commands. No credentials or paid service required for bundled evaluations."""
import argparse
import csv
import sys
from .adapters import APPLICATIONS
from .benchmarks import catalog,load
from .history import import_history
from .runner import metadata,execute
from .store import Store


def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["init","run","list","csv"])
    p.add_argument("id",nargs="?")
    p.add_argument("--scenario",choices=["none","retrieval","citation","schema","execution"],default="none")
    p.add_argument("--baseline")
    args=p.parse_args()
    db=Store()
    if args.action=="init":
        for manifest in catalog():
            dataset=load(manifest["id"])
            db.register("benchmark",manifest["id"],dataset.info)
        for name,spec in APPLICATIONS.items():
            db.register("application",name,{k:v for k,v in spec.items() if k!="adapter"})
        print("Reconciled",len(import_history(db)),"historical configurations")
    elif args.action=="run":
        if args.id not in APPLICATIONS:
            p.error("Choose an application: "+", ".join(APPLICATIONS))
        run=metadata(args.id,args.scenario,args.baseline)
        if args.baseline and db.get(args.baseline)["benchmark_sha256"]!=run["benchmark_sha256"]:
            p.error("Baseline dataset checksum differs")
        if args.scenario in {"retrieval","citation"} and run["task"]!="rag" or args.scenario=="schema" and run["task"]!="structured":
            p.error("Fault is not applicable to the chosen adapter")
        result=execute(db,run)
        print(result["id"],result["status"],result["evaluated"],"cases",
              {name:round(value["value"],4) if value["value"] is not None else None for name,value in result["metrics"].items()})
        if result["status"]!="complete":raise SystemExit(2)
    elif args.action=="csv":
        writer=csv.writer(sys.stdout)
        writer.writerow(("metric","value","numerator","denominator"))
        for name,item in db.get(args.id)["metrics"].items():
            writer.writerow((name,item["value"],item["numerator"],item["denominator"]))
    else:
        for row in db.list():
            print(row["id"],row["kind"],row["application"],row["status"],row["evaluated"])


if __name__=="__main__":
    main()
