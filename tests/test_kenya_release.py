import json
import pytest
from eval_platform.kenya_release import EVIDENCE, import_evidence
from eval_platform.store import Store


def test_reconciled_runs_import_once(tmp_path):
    store=Store(tmp_path/"review.sqlite3")
    ids=import_evidence(store)
    assert ids==["kenya-final-public","kenya-final-local"]
    assert import_evidence(store)==ids
    assert len(store.list())==2
    assert all(store.get(key)["kind"]=="historical" and len(store.rows(key))==82 for key in ids)
    assert all(store.get(key)["config"]["source_execution_mode"]=="actual frozen application engine" for key in ids)


def test_tampered_aggregate_is_rejected_before_import(tmp_path):
    data=json.loads(EVIDENCE.read_bytes())
    data["runs"][1]["metrics"]["correctness"]["numerator"]+=1
    artifact=tmp_path/"invalid.json"
    artifact.write_text(json.dumps(data))
    store=Store(tmp_path/"test.sqlite3")
    with pytest.raises(ValueError,match="does not reconcile"):
        import_evidence(store,artifact)
    assert not store.list()
