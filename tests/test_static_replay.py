import csv
import json

from evaluation.build_static_replay import PUBLIC_KEYS, TIMING_KEYS, build


def test_static_replay_exposes_only_reviewed_aggregate_routes(tmp_path):
    build(tmp_path)
    replay = json.loads((tmp_path / "aggregate-replay.json").read_bytes())
    assert set(replay) == {"/health", "/applications", "/runs", "/benchmarks", "/metrics", "/gates"}
    assert replay["/health"] == {"mode": "replay", "runs": len(replay["/runs"])}
    assert {run["kind"] for run in replay["/runs"]} == {"historical", "new"}
    assert {run["application"] for run in replay["/runs"]} == {"document-rag", "usgs-quakeml"}

    for run in replay["/runs"]:
        assert set(run) <= PUBLIC_KEYS
        assert set(run["execution"]) <= TIMING_KEYS
        report = tmp_path / "reports" / run["id"]
        assert json.loads(report.with_suffix(".json").read_bytes()) == run
        with report.with_suffix(".csv").open(encoding="utf8") as file:
            records = list(csv.DictReader(file))
        assert {record["metric"] for record in records} == set(run["metrics"])

    index = (tmp_path / "index.html").read_text(encoding="utf8")
    assert 'name="static-replay"' in index
    for asset in ("style.css", "app.js", "views.js"):
        assert f"./assets/{asset}" in index
        assert (tmp_path / "assets" / asset).is_file()

