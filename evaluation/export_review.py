"""Create aggregate review artifacts. Omit case text, traces, raw files and SQLite state."""
import csv
import json
from pathlib import Path

from eval_platform.store import Store

REVIEW = {"id","application","application_version","kind","scenario","status","benchmark",
          "benchmark_version","benchmark_sha256","task","expected","evaluated","metrics","model","config",
          "started","completed","gates","artifact_sha256","baseline","execution","environment","platform_commit",
          "platform_worktree_dirty"}
PUBLIC = REVIEW - {"environment","platform_commit","platform_worktree_dirty"}
HISTORICAL = {"hist-win","hist-linux","sel-table-dense-rerank","sel-table-hybrid-base","sel-table-lexical-base"}


def strip(run, public=False):
    result={key:value for key,value in run.items() if key in (PUBLIC if public else REVIEW)}
    if public:
        result["execution"]={k:v for k,v in result.get("execution",{}).items() if k!="stages"}
    return result


def main():
    db=Store()
    directory=Path("reports")
    directory.mkdir(exist_ok=True)
    windows=db.list()
    docker_path=Path(".eval/docker-runs.json")
    docker=json.loads(docker_path.read_text(encoding="utf-8-sig")) if docker_path.exists() else []
    curated=[strip(run) for run in windows if run["kind"]!="historical" or run["id"] in HISTORICAL]
    curated.extend(strip(run) for run in docker)
    (directory/"recorded-runs.json").write_text(json.dumps(curated,indent=2,allow_nan=False)+"\n",encoding="utf8")
    replay=[strip(run,True) for run in windows if run["id"] in HISTORICAL or run["kind"]=="new"]
    (directory/"public-replay.json").write_text(json.dumps(replay,indent=2,allow_nan=False)+"\n",encoding="utf8")
    with (directory/"aggregate-metrics.csv").open("w",encoding="utf8",newline="") as file:
        out=csv.writer(file)
        out.writerow(("id","application","kind","scenario","metric","value","numerator","denominator"))
        for run in curated:
            for name,row in run["metrics"].items():
                out.writerow((run["id"],run["application"],run["kind"],run["scenario"],name,
                              row["value"],row["numerator"],row["denominator"]))
    print(len(curated),"reviewed aggregate records and",len(replay),"read-only replay records")


if __name__=="__main__":
    main()
