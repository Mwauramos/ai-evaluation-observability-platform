from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from hmac import compare_digest
from io import StringIO
import csv
import json
import os
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .adapters import APPLICATIONS
from .benchmarks import ROOT, catalog, coverage, load
from .gates import RULES, compare, effective_rules
from .metrics import REGISTRY
from .runner import execute,metadata
from .store import Store

WEB=Path(__file__).with_name("web")


class RunRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    application:str=Field(min_length=1,max_length=80,pattern=r"^[a-z0-9-]+$")
    baseline:str|None=Field(default=None,max_length=90)
    timeout_ms:int=Field(default=5000,ge=20,le=30000)


class GateConfig(BaseModel):
    model_config=ConfigDict(extra="forbid")
    min:float|None=Field(default=None,ge=0,le=1)
    max:float|None=Field(default=None,ge=0,le=60000)
    max_drop:float|None=Field(default=None,ge=0,le=1)


class Replay:
    def __init__(self):
        self.records={item["id"]:item for item in json.loads((ROOT/"reports/public-replay.json").read_text(encoding="utf8"))}
    def list(self):
        return list(self.records.values())
    def get(self,run_id):
        return self.records[run_id]
    def rows(self,run_id):
        self.get(run_id)
        return []


def create_app(store=None):
    replay=os.getenv("EVAL_REPLAY")=="1"
    database=store or (Replay() if replay else Store())
    task_lock=Lock()

    @asynccontextmanager
    async def lifespan(app):
        app.state.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="evaluation")
        try:
            yield
        finally:
            app.state.executor.shutdown(wait=True)

    app=FastAPI(title="AI Evaluation & Observability",version="1.0.0",lifespan=lifespan)
    app.mount("/assets",StaticFiles(directory=WEB),name="assets")

    @app.middleware("http")
    async def request_limits(request:Request,call_next):
        if request.method in {"POST","PUT","PATCH"}:
            size=request.headers.get("content-length","")
            if not size.isdecimal() or len(size)>6 or int(size)>8192 or request.headers.get("transfer-encoding"):
                return Response(status_code=413)
        response=await call_next(request)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Cache-Control"]="no-store"
        if request.url.path=="/":
            response.headers["Content-Security-Policy"]="default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'"
        return response

    def authorize(authorization):
        expected=os.getenv("EVAL_ADMIN_TOKEN","")
        if replay or not expected:
            raise HTTPException(403,"Remote mutations are disabled")
        if not compare_digest((authorization or "").encode(),("Bearer "+expected).encode()):
            raise HTTPException(401,"A valid evaluation admin token is required")

    def find(run_id):
        try:return database.get(run_id)
        except KeyError:raise HTTPException(404,"Unknown run") from None

    @app.get("/",include_in_schema=False)
    def index():
        return FileResponse(WEB/"index.html")

    @app.get("/health")
    def health():
        return {"status":"ok","mode":"replay" if replay else "local","runs":len(database.list())}

    @app.get("/benchmarks")
    def benchmarks():
        results=[]
        for entry in catalog():
            try:
                dataset=load(entry["id"])
                results.append({**dataset.info,**coverage(dataset),"validated":True})
            except (ValueError,OSError):
                results.append({**entry,"validated":False,"validation_error":"Locked benchmark failed integrity or schema validation"})
        return results

    @app.post("/benchmarks/{dataset}",status_code=201)
    def register_benchmark(dataset:str, authorization:str|None=Header(None)):
        authorize(authorization)
        try: data=load(dataset)
        except KeyError:raise HTTPException(404,"Unknown bundled benchmark") from None
        database.register("benchmark",dataset,data.info)
        return data.info

    @app.get("/applications")
    def applications():
        return [{"id":key,**{k:v for k,v in spec.items() if k!="adapter"}} for key,spec in APPLICATIONS.items()]

    @app.post("/applications/{application}",status_code=201)
    def register_application(application:str,authorization:str|None=Header(None)):
        authorize(authorization)
        spec=next((x for x in applications() if x["id"]==application),None)
        if spec is None:raise HTTPException(404,"Unknown bundled adapter")
        database.register("application",application,{k:v for k,v in spec.items() if k!="id"})
        return spec

    @app.get("/runs")
    def runs():
        return database.list()

    @app.post("/runs",status_code=202)
    def start(config:RunRequest,authorization:str|None=Header(None)):
        authorize(authorization)
        if config.application not in APPLICATIONS:
            raise HTTPException(422,"Unknown bundled adapter")
        if not task_lock.acquire(blocking=False):
            raise HTTPException(409,"An evaluation is already running")
        try:
            run=metadata(config.application,baseline=config.baseline)
            if config.baseline:
                baseline=find(config.baseline)
                if baseline["benchmark_sha256"]!=run["benchmark_sha256"] or baseline["application"]!=run["application"]:
                    raise HTTPException(409,"Baseline has a different application or benchmark")
                if baseline["kind"]=="fault_injection" or baseline["status"]!="complete":
                    raise HTTPException(409,"Baseline must be a completed, unmodified run")
            database.put(run)
            def work():
                try: execute(database,run,timeout_ms=config.timeout_ms)
                finally: task_lock.release()
            app.state.executor.submit(work)
        except Exception:
            task_lock.release()
            raise
        return {"id":run["id"],"status":"queued"}

    @app.get("/runs/{run_id}")
    def status(run_id:str):
        return find(run_id)

    @app.get("/runs/{run_id}/cases")
    def cases(run_id:str,n:int=100):
        find(run_id)
        return database.rows(run_id)[:min(max(n,1),100)]

    @app.get("/runs/{run_id}/traces/{example}")
    def trace(run_id:str,example:str):
        find(run_id)
        row=next((x for x in database.rows(run_id) if x["id"]==example),None)
        if row is None:raise HTTPException(404,"Unknown case or aggregate-only replay")
        return row["trace"]

    @app.get("/runs/{run_id}/metrics")
    def metrics(run_id:str):
        return find(run_id)["metrics"]

    @app.get("/metrics")
    def definitions():
        return {key:value._asdict() for key,value in REGISTRY.items()}

    @app.get("/compare")
    def comparison(left:str,right:str, metric:str):
        a,b=find(left),find(right)
        if metric not in REGISTRY:
            raise HTTPException(404,"Unknown metric")
        try:return compare({"run":a,"rows":database.rows(left)},{"run":b,"rows":database.rows(right)},metric)
        except ValueError as exc:raise HTTPException(409,str(exc)) from None

    @app.get("/gates")
    def gate_registry():
        return RULES if replay else {task:effective_rules(database.path,task) for task in RULES}

    @app.put("/gates/{task}/{metric}")
    def configure_gate(task:str,metric:str,config:GateConfig,authorization:str|None=Header(None)):
        authorize(authorization)
        if task not in RULES or metric not in {"coverage","p95_ms"} and (metric not in REGISTRY or REGISTRY[metric].tasks not in ("all",task)):
            raise HTTPException(404,"Metric or task is not applicable")
        values=config.model_dump(exclude_none=True)
        if not values or metric!="p95_ms" and values.get("max",1)>1 or "max" in values and values.get("min",0)>values["max"] or metric=="p95_ms" and set(values)!={"max"} or metric=="coverage" and set(values)!={"min"}:
            raise HTTPException(422,"Invalid gate thresholds")
        from .gates import save_rule
        save_rule(database.path,task,metric,values)
        return values

    @app.get("/runs/{run_id}/report")
    def report(run_id:str,format:Literal["json","csv"]="json"):
        run=find(run_id)
        if format=="json":return run
        output=StringIO()
        writer=csv.writer(output)
        writer.writerow(("metric","value","numerator","denominator"))
        for key,value in run["metrics"].items():
            writer.writerow((key,value["value"],value["numerator"],value["denominator"]))
        return Response(output.getvalue(),media_type="text/csv",headers={"Content-Disposition":f'attachment; filename="{run_id}.csv"'})

    return app
