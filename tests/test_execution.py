from time import monotonic, sleep

from fastapi.testclient import TestClient

from eval_platform.adapters import APPLICATIONS
from eval_platform.api import create_app
from eval_platform.benchmarks import load
from eval_platform.contracts import Output
from eval_platform.store import Store


class FixtureAdapter:
    """Known-output fixture tests orchestration. The measured adapter remains unchanged."""
    def prepare(self, context, trace):
        assert context.application == "usgs-quakeml"
        with trace.span("fixture.prepare"):
            pass

    def execute(self, context, example, trace):
        with trace.span("fixture.execute", input_size=1) as span:
            fields = dict(example.expected["fields"])
            span["output_size"] = len(fields)
        return Output(fields=fields)


def test_authenticated_run_reaches_complete_and_exports_metrics(tmp_path, monkeypatch):
    monkeypatch.setitem(APPLICATIONS["usgs-quakeml"], "adapter", FixtureAdapter)
    monkeypatch.setenv("EVAL_ADMIN_TOKEN", "fixture-only")
    store = Store(tmp_path / "orchestration.sqlite3")
    spec = APPLICATIONS["usgs-quakeml"]
    store.register("application", "usgs-quakeml", {k:v for k,v in spec.items() if k != "adapter"})
    headers = {"Authorization":"Bearer fixture-only"}
    with TestClient(create_app(store)) as client:
        reg = client.post("/applications/usgs-quakeml", headers=headers, content=b"")
        assert reg.status_code == 201
        kickoff = client.post("/runs", headers=headers, json={"application":"usgs-quakeml"})
        assert kickoff.status_code == 202
        runid = kickoff.json()["id"]
        deadline = monotonic() + 10
        while monotonic() < deadline:
            result = client.get(f"/runs/{runid}").json()
            if result["status"] in {"complete","failed"}:
                break
            sleep(0.01)
        assert result["status"] == "complete"
        assert result["evaluated"] == 44
        assert result["metrics"]["field_accuracy"]["denominator"] == 440
        example = load("usgs-seismic").examples[0].id
        trace = client.get(f"/runs/{runid}/traces/{example}").json()
        assert trace[0]["operation"] == "execute"
        assert trace[1]["parent"] == trace[0]["id"]
        assert "schema_validity" in client.get(f"/runs/{runid}/report?format=csv").text
