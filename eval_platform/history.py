"""Import the released case aggregates with independent numerator reconciliation."""
from hashlib import sha256
import json
from math import isclose
from .benchmarks import ROOT,load
from .metrics import aggregate


def cases(raw):
    for case in raw:
        answerable=case["answerable"]
        scores={
            "citation_correctness":(case["correct_citations"],case["claims"]),
            "citation_validity":(case["faithful_claims"],case["claims"]),
            "citation_completeness":(case["facts_found"],case["expected_facts"]),
            "fact_coverage":(case["facts_found"],case["expected_facts"]),
        }
        if answerable:
            scores["answer_correctness"]=(int(case["correct"]),1)
            scores["numerical_accuracy"]=(case["facts_found"],case["expected_facts"]) if case["category"] not in {"publication_date","cross_edition"} else (0,0)
            for source,name in [("recall","recall"),("precision","precision"),("mrr","mrr"),("ndcg","ndcg"),("source_coverage","evidence_coverage")]:
                scores[name]=(case["retrieval"][source],1)
        else:
            scores["abstention_accuracy"]=(int(case["abstained"]),1)
        yield dict(id=case["id"],category=case["category"],scores=scores,ms=case.get("ms"),trace=[],
                   status="timeout" if case.get("timeout") else "error" if case.get("error") else "abstained" if case["abstained"] else "ok",
                   review={"retrieved_sources":case.get("observed_sources",[]),"facts_found":case["facts_found"],
                           "labelled_facts":case["expected_facts"]})


def import_history(store):
    imported=[]
    for filename,dataset,platform in (("windows_run.json","rag-final","Windows"),("linux_run.json","rag-final","Linux Docker"),
                                      ("selection_run.json","rag-selection","Historical selection")):
        path=ROOT/"benchmarks/rag"/filename
        blob=path.read_bytes()
        result=json.loads(blob)
        benchmark=load(dataset)
        if result["benchmark_sha256"]!=benchmark.info["sha256"]:
            raise ValueError("Historical benchmark checksum mismatch")
        case_map={example.id:example for example in benchmark.examples if example.partition==result["split"]}
        for line in result["combinations"]:
            raw=result["cases"][line["key"]]
            rows=list(cases(raw))
            if len(case_map)!=len(rows) or {row["id"] for row in rows}!=case_map.keys():
                raise ValueError("Historical case inventory mismatch")
            metrics=aggregate(rows)
            checks={"recall":"recall","precision":"precision","mrr":"mrr","ndcg":"ndcg",
                    "citation_correctness":"citation_correctness","citation_completeness":"citation_completeness",
                    "citation_validity":"faithfulness","abstention_accuracy":"abstention_accuracy",
                    "answer_correctness":"answerable_correctness","numerical_accuracy":"numerical_accuracy",
                    "evidence_coverage":"source_coverage"}
            for current,label in checks.items():
                left,right=metrics[current]["value"],line[label]
                if not (left is None and right is None or left is not None and right is not None and isclose(left,right,abs_tol=1e-12)):
                    raise ValueError(f"Released {label} does not reconcile for {line['key']}: {left} vs {right}")
            identifier="hist-win" if filename=="windows_run.json" else "hist-linux" if filename=="linux_run.json" else "sel-"+line["key"].replace("/","-")
            run=dict(id=identifier,application="document-rag",application_version="published-rag",
                     kind="historical",scenario="none",status="complete",benchmark=dataset,
                     benchmark_version=benchmark.info["version"],benchmark_sha256=benchmark.info["sha256"],
                     task="rag",expected=len(rows),evaluated=len(rows),metrics=metrics,
                     execution={"requests":len(rows),"p95_ms":line["p95_ms"],"p99_ms":None,"median_ms":None,
                                "tokens":line["provider_tokens"],"cost_usd":line["api_cost_usd"]},
                     model=result["prompt"],config={"key":line["key"],"platform":platform,"dataset_role":result["split"]},
                     started=result["timestamp"],completed=result["timestamp"],artifact_sha256=sha256(blob).hexdigest(),
                     gates=[{"metric":name,"passed":value,"kind":"published","value":None,"limit":None}
                            for name,value in line["gates"].items()])
            store.import_run(run,rows)
            imported.append(identifier)
    return imported
