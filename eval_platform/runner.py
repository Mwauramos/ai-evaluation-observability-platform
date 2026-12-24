from datetime import datetime, timezone
from importlib.metadata import version, PackageNotFoundError
import os
import platform
import subprocess
from time import perf_counter
from uuid import uuid4

from .adapters import APPLICATIONS
from .benchmarks import load
from .contracts import Context, Output
from .gates import inspect,effective_rules
from .metrics import SCORERS, aggregate
from .trace import Trace


def utc():
    return datetime.now(timezone.utc).isoformat()


def metadata(application, scenario="none", baseline=None):
    spec=APPLICATIONS[application]
    benchmark=load(spec["dataset"])
    deps={}
    for key in ("scikit-learn","numpy","pypdfium2","defusedxml","fastapi"):
        try: deps[key]=version(key)
        except PackageNotFoundError: deps[key]=None
    try:
        revision=subprocess.run(["git","rev-parse","HEAD"],check=True,capture_output=True,text=True,timeout=3).stdout.strip()
        tracked_dirty=bool(subprocess.run(["git","status","--porcelain"],check=True,capture_output=True,text=True,timeout=3).stdout)
    except (OSError,subprocess.SubprocessError):
        revision,tracked_dirty=os.getenv("EVAL_BUILD_REVISION"),None
    return dict(id=uuid4().hex[:14],application=application,application_version=spec["version"],
                kind="new" if scenario=="none" else "fault_injection",scenario=scenario,baseline=baseline,
                status="queued",started=utc(),completed=None,benchmark=spec["dataset"],
                benchmark_version=benchmark.info["version"],benchmark_sha256=benchmark.info["sha256"],
                expected=len(benchmark.examples),evaluated=0,task=spec["task"],model=spec["model"],
                config=spec["config"],environment=dict(python=platform.python_version(),system=platform.system(),dependencies=deps),
                platform_commit=revision,platform_worktree_dirty=tracked_dirty,metrics={},gates=[])


def fault(result, scenario):
    if scenario=="retrieval":
        result.ranked=[];result.citations=[];result.status="abstained"
    elif scenario=="citation":
        for citation in result.citations:
            citation["valid"]=False
    elif scenario=="schema":
        result.fields.pop("depth_km",None)
        result.fields["depth_unit"]="meter"
    return result


def summarize(rows):
    import math
    from statistics import median
    values=sorted(row["ms"] for row in rows if row.get("ms") is not None)
    def percentile(q):
        return values[max(0,math.ceil(q*len(values))-1)] if values else None
    grouped={}
    for row in rows:
        for item in row.get("trace",[]):
            grouped.setdefault(item["operation"],[]).append(item["ms"])
    tokens=[r["tokens"] for r in rows if r.get("tokens") is not None]
    cost=[r["cost"] for r in rows if r.get("cost") is not None]
    return dict(requests=len(rows),samples=len(values),median_ms=median(values) if values else None,
                p95_ms=percentile(.95),p99_ms=percentile(.99) if len(values)>=100 else None,
                tokens=sum(tokens) if tokens else None,token_samples=len(tokens),
                cost_usd=sum(cost) if cost else None,cost_samples=len(cost),
                stages=[dict(operation=k,count=len(v),median_ms=median(v)) for k,v in sorted(grouped.items())])


def execute(store,record,*,timeout_ms=5000):
    run=record
    run["status"]="running"
    run["timeout_observation_ms"]=timeout_ms
    run["gate_rules"]=effective_rules(store.path,run["task"])
    store.put(run)
    spec=APPLICATIONS[run["application"]]
    data=load(run["benchmark"])
    context=Context(run["application"],spec["version"],spec["config"])
    app=spec["adapter"]()
    preparation=Trace()
    def finish(status, rows, error=None):
        summary=summarize(rows)
        metrics=aggregate(rows)
        ref=store.get(run["baseline"])["metrics"] if run.get("baseline") else None
        run.update(status=status,error=error,completed=utc(),evaluated=len(rows),
                   preparation=preparation.entries,metrics=metrics,execution=summary)
        run["gates"]=inspect(run["task"],metrics,run["expected"],len(rows),status,ref,summary["p95_ms"],run["gate_rules"])
        store.put(run)
        return run
    try:
        with preparation.span("prepare"):
            app.prepare(context,preparation)
    except Exception as exc:
        return finish("failed",[],type(exc).__name__)
    rows=[]
    try:
        for example in data.examples:
            trace=Trace()
            started=perf_counter()
            try:
                with trace.span("execute") as whole:
                    if run["scenario"]=="execution":
                        raise RuntimeError("Injected execution failure")
                    output=fault(app.execute(context,example.model_copy(deep=True),trace),run["scenario"])
                    if (perf_counter()-started)*1000>timeout_ms:
                        raise TimeoutError("Execution budget exceeded")
                error=None
            except Exception as exc:
                error=type(exc).__name__
                output=Output(status="timeout" if isinstance(exc,TimeoutError) else "error")
            with trace.span("validation"):
                sane=output.status in {"ok","abstained","error","timeout"}
                if not sane:
                    output=Output(status="error")
                    error="InvalidAdapterStatus"
            with trace.span("scoring"):
                scores=SCORERS[run["task"]](example,output,spec["config"])
                scores.update(execution_success=(int(output.status in {"ok","abstained"}),1),
                              error_rate=(int(output.status=="error"),1),timeout_rate=(int(output.status=="timeout"),1))
            facts=example.expected.get("facts",[])
            if run["task"]=="rag":
                review={"expected_sources":sorted({(f["document"],f["location"]) for f in facts}),
                        "retrieved_sources":output.ranked,
                        "cited_sources":[[c["document"],c["location"],c["valid"]] for c in output.citations]}
            elif run["task"]=="structured":
                safe_keys=example.expected["fields"].keys()
                review={"expected":example.expected["fields"],"actual":{k:output.fields[k] for k in safe_keys if k in output.fields}}
            else:
                review={"events":len(output.events),"reference_fields":len(example.expected.get("fields",{}))}
            row=dict(id=example.id, category=example.category, status=output.status, error=error, scores=scores,
                     ms=(perf_counter()-started)*1000,tokens=output.tokens,cost=output.cost,
                     trace=trace.entries, review=review)
            store.append(run["id"],row)
            rows.append(row)
    except Exception as exc:
        return finish("failed",rows,type(exc).__name__)
    return finish("complete" if any(row["status"] in {"ok","abstained"} for row in rows) else "failed",rows)
