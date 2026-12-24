"""Render the aggregate-only dashboard for static hosting without an API."""
import argparse
import csv
import json
from pathlib import Path
import re
import shutil

from eval_platform.api import WEB
from eval_platform.adapters import APPLICATIONS
from eval_platform.benchmarks import ROOT, catalog, coverage, load
from eval_platform.gates import RULES
from eval_platform.metrics import REGISTRY

PUBLIC_KEYS = {"id", "application", "application_version", "kind", "scenario", "status", "benchmark",
               "benchmark_version", "benchmark_sha256", "task", "expected", "evaluated", "metrics", "model",
               "config", "started", "completed", "gates", "execution", "artifact_sha256", "baseline"}
TIMING_KEYS = {"requests", "samples", "median_ms", "p95_ms", "p99_ms", "tokens", "token_samples",
               "cost_usd", "cost_samples"}


def build(destination):
    destination.mkdir(parents=True, exist_ok=True)
    assets = destination / "assets"
    assets.mkdir(exist_ok=True)
    reports = destination / "reports"
    reports.mkdir(exist_ok=True)
    runs = json.loads((ROOT / "reports/public-replay.json").read_bytes())
    safe_runs = []
    for run in runs:
        identifier = run["id"]
        if not re.fullmatch(r"[a-z0-9-]{4,80}", identifier) or run["kind"] not in {"historical", "new"}:
            raise ValueError("Only reviewed run IDs and types are allowed")
        safe = {key: value for key, value in run.items() if key in PUBLIC_KEYS}
        safe["execution"] = {key: val for key, val in run.get("execution", {}).items() if key in TIMING_KEYS}
        safe_runs.append(safe)
        (reports / f"{identifier}.json").write_text(json.dumps(safe, indent=2, allow_nan=False)+"\n", encoding="utf8")
        with (reports / f"{identifier}.csv").open("w", encoding="utf8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(("metric", "value", "numerator", "denominator"))
            for metric, result in safe["metrics"].items():
                writer.writerow((metric, result["value"], result["numerator"], result["denominator"]))
    benchmarks = []
    for registered in catalog():
        benchmark = load(registered["id"])
        summary = {key: val for key, val in benchmark.info.items() if key not in {"path", "checksum"}}
        benchmarks.append({**summary, **coverage(benchmark), "validated": True})
    source = {
        "/runs": safe_runs, "/benchmarks": benchmarks, "/health": {"mode": "replay", "runs": len(safe_runs)},
        "/applications": [{"id": key, **{k: v for k, v in item.items() if k != "adapter"}} for key, item in APPLICATIONS.items()],
        "/metrics": {key: item._asdict() for key, item in REGISTRY.items()}, "/gates": RULES,
    }
    (destination / "aggregate-replay.json").write_text(json.dumps(source, indent=2, allow_nan=False)+"\n", encoding="utf8")
    for filename in ("style.css", "app.js", "views.js"):
        shutil.copyfile(WEB / filename, assets / filename)
    index = (WEB / "index.html").read_text(encoding="utf8")
    index = index.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n  <meta name="static-replay" content="true">')
    (destination / "index.html").write_text(index.replace('="/assets/', '="./assets/'), encoding="utf8")
    print(len(safe_runs), "aggregate results. No case, trace, or execution endpoints.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    build(parser.parse_args().directory)
