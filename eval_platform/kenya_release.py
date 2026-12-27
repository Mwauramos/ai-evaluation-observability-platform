"""Import the reviewed archived Kenya executions into an explicit local review database."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from .store import Store

EVIDENCE=Path(__file__).resolve().parents[1]/"reports/kenya-experimental/frozen-evidence.json"
CASE_FIELDS={"id","category","status","error","ms","scores","tokens","cost","trace","review"}


def records(path=EVIDENCE):
    raw=Path(path).read_bytes()
    packet=json.loads(raw)
    if len(packet["runs"])!=2 or {run["scope"] for run in packet["runs"]}!={"public","local"}:
        raise ValueError("Expected two distinct Kenya source scopes.")
    digest=sha256(raw).hexdigest()
    for run in packet["runs"]:
        rows,metrics=run["rows"],run["metrics"]
        if metrics["coverage"]["denominator"]!=len(rows) or len({row["id"] for row in rows})!=len(rows):
            raise ValueError("Evidence inventory differs from coverage.")
        if any(set(row)!=CASE_FIELDS or set(row["review"])!={"failure","evidence_count"} or
               any(set(span)!={"operation","status","ms"} for span in row["trace"]) for row in rows):
            raise ValueError("Unexpected fields in redacted case records.")
        if any(set(row["scores"])!=set(metrics) for row in rows):
            raise ValueError("Metric names differ between the summary and cases.")
        for name,wanted in metrics.items():
            n=sum(row["scores"][name][0] for row in rows)
            d=sum(row["scores"][name][1] for row in rows)
            if (n,d,n/d if d else None)!=(wanted["numerator"],wanted["denominator"],wanted["value"]):
                raise ValueError(f"Evidence does not reconcile: {name}")
        scope=run["scope"]
        record=dict(id=f"kenya-final-{scope}",kind="historical",scenario="none",status="complete",
                    application="kenya-final-evidence",application_version="kenya-evidence-v3.0",task="rag",
                    benchmark=packet["version"],benchmark_version=packet["version"],benchmark_sha256=packet["benchmark_sha256"],
                    expected=len(rows),evaluated=len(rows),metrics=metrics,gates=run["gates"],execution=run["latency"],
                    config={"scope":scope,"original_run_id":run["original_run_id"],"coverage":run["coverage"],
                            "source_execution_mode":run["source_execution"],"paired_baseline":run["baseline"]},
                    model="deterministic local evidence pipeline",artifact_sha256=digest,
                    started=run["started"],completed=run["completed"])
        yield record,rows


def import_evidence(db,path=EVIDENCE):
    pending=list(records(path))
    for record,rows in pending:
        try:
            existing=db.get(record["id"])
        except KeyError:
            continue
        if existing!=record or db.rows(record["id"])!=rows:
            raise ValueError("Existing release ID contains different evidence.")
    for record,rows in pending:
        db.import_run(record,rows)
    return [record["id"] for record,_ in pending]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--db",type=Path,required=True,help="Separate local review database.")
    args=parser.parse_args()
    print("Imported historical execution evidence:",", ".join(import_evidence(Store(args.db))))


if __name__=="__main__":
    main()
