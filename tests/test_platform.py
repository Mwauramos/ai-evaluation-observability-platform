from hashlib import sha256
import json

import pytest
from fastapi.testclient import TestClient

from eval_platform import benchmarks
from eval_platform.api import create_app
from eval_platform.contracts import Example,Output
from eval_platform.gates import compare,inspect
from eval_platform.history import import_history
from eval_platform.judge import evaluate_with_judge
from eval_platform.metrics import agent_scores,aggregate,qa_scores,retrieval,structured_scores,supports
from eval_platform.runner import fault,summarize
from eval_platform.store import Store
from eval_platform.trace import Trace


def test_released_benchmark_integrity_and_reconciliation(tmp_path):
    original=benchmarks.load("rag-selection")
    final=benchmarks.load("rag-final")
    assert original.info["sha256"]=="57f0a8f4d36a602e667bfea807a2cd51251b2141aad551945a453927ab8fc451"
    assert final.info["sha256"]=="1f9d992221cfb25d0b754c1960c88f07732ad0709215874a8cd4ed73e922fe96"
    assert (len(original.examples),len(final.examples))==(100,63)
    assert sum(x.answerable for x in final.examples)==51
    store=Store(tmp_path/"data.sqlite3")
    assert len(import_history(store))==20
    assert len(import_history(store))==20
    assert len(store.list())==20
    assert store.get("hist-win")["metrics"]["answer_correctness"]["numerator"]==41
    assert store.get("hist-linux")["metrics"]["citation_correctness"]["denominator"]==48


def test_reject_tampering_and_duplicates(tmp_path,monkeypatch):
    monkeypatch.setattr(benchmarks,"ROOT",tmp_path)
    row=dict(id="a",category="format",partition="development",inputs={"id":"test"},expected={"fields":{"x":1}},
             answerable=True,provenance="synthetic fixture")
    blob=(json.dumps(row)+"\n").encode()
    seed={"id":"fixture","path":"cases.jsonl","checksum":"digest","task":"structured","count":2,"partitions":["development"]}
    monkeypatch.setattr(benchmarks,"catalog",lambda:[seed])
    (tmp_path/"cases.jsonl").write_bytes(blob)
    (tmp_path/"digest").write_text("wrong")
    with pytest.raises(ValueError,match="checksum"):
        benchmarks.load("fixture")
    (tmp_path/"cases.jsonl").write_bytes(blob+blob)
    (tmp_path/"digest").write_text(sha256(blob+blob).hexdigest())
    with pytest.raises(ValueError,match="Duplicate"):
        benchmarks.load("fixture")


def test_retrieval_rank_hand_calculation():
    result=retrieval([("x","1"),("a","1"),("a","1"),("b","2")],{("a","1"),("b","2")},5)
    assert result["recall"]==(1,1)
    assert result["precision"]==(.4,1)
    assert result["mrr"]==(.5,1)
    assert result["source_relevance"]==(2,4)
    assert result["ndcg"][0]==pytest.approx((1/1.58496250072+1/2.32192809489)/(1+1/1.58496250072))
    assert aggregate([{"scores":{"undefined":(0,0)}}])["undefined"]["value"] is None


@pytest.mark.parametrize("quote,ok",[("rate | Area: <1 %",True),("rate | Area: 1 %",False),("rate | Area: <1 m",False)])
def test_citation_value_units_and_comparator(quote,ok):
    target=dict(document="d",location="p1",indicator="rate",entity="Area",comparator="<",value=1,units="%")
    assert supports(target,dict(document="d",location="p1",quote=quote,valid=True)) is ok
    assert not supports(target,dict(document="d",location="p1",quote=quote,valid=False))


def test_structured_schema_and_fault_injection():
    example=benchmarks.load("usgs-seismic").examples[0]
    correct=Output(fields=dict(example.expected["fields"]))
    assert structured_scores(example,correct)["field_accuracy"]==(10,10)
    incorrect=fault(correct,"schema")
    scores=structured_scores(example,incorrect)
    assert scores["schema_validity"]==(0,1)
    assert scores["field_accuracy"]==(8,10)
    summary=aggregate([{"scores":scores}])
    failed={g["metric"] for g in inspect("structured",summary,1,1,"complete",p95=1) if not g["passed"]}
    assert {"schema_validity","field_accuracy"}<=failed


def test_trace_redacts_exception_and_records_hierarchy():
    trace=Trace()
    with pytest.raises(ValueError):
        with trace.span("root"):
            with trace.span("nested",input_size=31,retries=1):
                raise ValueError("API token or raw text should not be retained")
    parent,child=trace.entries
    assert child["parent"]==parent["id"] and child["trace_id"]==trace.id and child["retries"]==1
    assert child["error"]=="ValueError" and "API token" not in json.dumps(trace.entries)


def test_benchmark_comparison_pairs_and_missing():
    left={"run":{"benchmark_sha256":"same"},"rows":[{"id":str(i),"scores":{"recall":[1,1]}} for i in range(12)]}
    right={"run":{"benchmark_sha256":"same"},"rows":[{"id":str(i),"scores":{"recall":[0,1]}} for i in range(11)]}
    outcome=compare(left,right,"recall")
    assert outcome["pairs"]==11 and outcome["delta"]==-1 and outcome["interval"]==[-1,-1]
    right["run"]["benchmark_sha256"]="different"
    with pytest.raises(ValueError):compare(left,right,"recall")
    assert summarize([])["p99_ms"] is None


def test_qa_agent_metrics_and_optional_judge():
    example=Example(id="fixture",category="synthetic",partition="dev",inputs={},expected={"text":"A value.","fields":{"x":1},"tools":["read"]},answerable=True,provenance="synthetic")
    out=Output(answer=" A VALUE ",fields={"x":1},events=[{"tool":"read","valid":True}])
    assert qa_scores(example,out)=={"exact_match":(0,1),"normalized_match":(1,1)}
    assert agent_scores(example,out)["task_completion"]==(1,1)
    out.events.append({"tool":"unregistered","valid":True})
    assert agent_scores(example,out)["tool_validity"]==(1,2)
    assert evaluate_with_judge(lambda _: '{"malformed":true}',"fixture",{},"",{}, {})["status"]=="unavailable"
    result=evaluate_with_judge(lambda _:json.dumps(dict(correctness=1,faithfulness=.8,relevance=.9,
              evidence_ids=["A"],explanation="Evidence reference fixture")),"fixture",{},"",{"A":"evidence"},{"exact_match":1})
    assert result["status"]=="ok" and not result["human_reviewed"]


def test_api_reports_registration_and_permissions(tmp_path,monkeypatch):
    store=Store(tmp_path/"data.sqlite3")
    import_history(store)
    with TestClient(create_app(store)) as client:
        assert client.get("/").status_code==200
        assert len(client.get("/benchmarks").json())==3
        assert client.post("/runs",json={"application":"document-rag"}).status_code==403
        assert "numerator" in client.get("/runs/hist-win/report?format=csv").text
        assert client.get("/runs/unknown").status_code==404
        assert client.post("/runs",content=b"x"*9000).status_code==413
        monkeypatch.setenv("EVAL_ADMIN_TOKEN","local-test-only")
        headers={"Authorization":"Bearer local-test-only"}
        assert client.post("/applications/usgs-quakeml",headers=headers,content=b"").status_code==201
        assert client.post("/benchmarks/rag-final",headers=headers,content=b"").status_code==201
        gate=client.put("/gates/rag/recall",headers=headers,json={"min":.9,"max_drop":.04})
        assert gate.status_code==200
        assert client.get("/gates").json()["rag"]["recall"]["min"]==.9
        assert client.post("/runs",headers=headers,json={"application":"arbitrary"}).status_code==422


def test_public_replay_blocks_writes_and_traces(monkeypatch):
    monkeypatch.setenv("EVAL_REPLAY","1")
    monkeypatch.setenv("EVAL_ADMIN_TOKEN","local-test-only")
    with TestClient(create_app()) as client:
        assert client.get("/health").json()["mode"]=="replay"
        assert client.get("/runs/hist-win/cases").json()==[]
        assert client.get("/runs/hist-win/traces/x").status_code==404
        assert client.post("/runs",headers={"Authorization":"Bearer local-test-only"},
                           json={"application":"usgs-quakeml"}).status_code==403
