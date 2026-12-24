"""Released RAG adapter and the public QuakeML extraction application."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urlsplit

from .benchmarks import ROOT
from .contracts import Output

CATALOG_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
ARCHIVE = "https://earthquake.usgs.gov/earthquakes/eventpage/"


def approved_bytes(path, digest):
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Source exceeds the configured limit")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Source checksum mismatch")
    return raw


def establish_rag():
    from importlib import import_module
    source = Path(os.environ["EVAL_RAG_SOURCE"]).resolve()
    if str(source) not in sys.path:
        sys.path.insert(0, str(source))
    frozen = json.loads((ROOT / "benchmarks/rag/frozen_config.json").read_text(encoding="utf8"))
    for name, checksum in frozen["source_sha256"].items():
        approved_bytes(source / name, checksum)
    search = import_module("rag.search")
    if Path(search.__file__).resolve() != source / "rag/search.py":
        raise ValueError("Imported RAG module does not match approved source")
    return search, import_module("rag.store"), import_module("rag.answer")


class DocumentRAG:
    def prepare(self, context, trace):
        cfg = json.loads((ROOT / "benchmarks/rag/frozen_config.json").read_text(encoding="utf8"))
        with trace.span("index.load"):
            search, store, generation = establish_rag()
            root = Path(os.environ["EVAL_RAG_VAULT"])
            manifest = json.loads((ROOT / "benchmarks/rag/final_manifest.json").read_text(encoding="utf8"))
            database = store.Store(root / "vault.sqlite3")
            if not database.documents() and (pdfs := os.getenv("EVAL_RAG_PDFS")):
                for document in manifest:
                    with trace.span("ingestion.pdf") as ingest:
                        payload = approved_bytes(Path(pdfs) / document["file"], document["sha256"])
                        ingest["input_size"] = len(payload)
                        indexed = database.ingest(payload, document["file"], document)
                        ingest["output_size"] = indexed["chunks"].get(cfg["strategy"], 0)
            if {(d["id"], d["sha256"]) for d in database.documents()} != {(d["id"], d["sha256"]) for d in manifest}:
                raise ValueError("Vault is not the locked final corpus")
            chunks = database.chunks(cfg["strategy"])
            if not chunks:
                raise ValueError("The RAG index is empty")
        self.config = cfg
        self.generation = generation
        class MeasuredIndex(search.SearchIndex):
            counter = None

            def coverage(self, chunk, query_terms):
                from time import perf_counter_ns
                started = perf_counter_ns()
                try:
                    return super().coverage(chunk, query_terms)
                finally:
                    if self.counter is not None:
                        self.counter[0] += perf_counter_ns() - started
                        self.counter[1] += 1

        with trace.span("index.fit", input_size=len(chunks)):
            self.index = MeasuredIndex(chunks)

    def execute(self, context, example, trace):
        question = example.inputs["question"]
        cfg = self.config
        with trace.span("retrieval", input_size=len(question)) as retrieval:
            self.index.counter = [0, 0]
            hits = self.index.search(question, cfg["mode"], cfg["k"], rerank=cfg["rerank"])
            rerank_ns, candidates = self.index.counter
            self.index.counter = None
            if candidates:
                from uuid import uuid4
                trace.entries.append(dict(id=uuid4().hex, trace_id=trace.id, parent=retrieval["id"],
                    operation="rerank.term_coverage", offset_ms=None, ms=rerank_ns/1e6, input_size=candidates,
                    output_size=None, retries=0, status="ok", error=None))
            retrieval["output_size"] = len(hits)
        with trace.span("generation.offline_extract", input_size=len(hits)) as gen:
            result = self.generation.answer(question, hits)
            gen["output_size"] = len(result["claims"])
        matches = {hit.chunk.id: hit.chunk for hit in hits}
        claims = []
        for claim in result["claims"]:
            chunk = matches.get(claim["chunk_id"])
            valid = bool(chunk and claim["quote"] in chunk.text and claim["document"] == chunk.document
                         and claim["location"] == chunk.location)
            claims.append({**claim, "valid": valid})
        return Output(status="abstained" if result["status"]=="insufficient" else "ok",
                      ranked=[(hit.chunk.document, hit.chunk.location) for hit in hits],
                      citations=claims, tokens=0, cost=0.0)


def event_identifier(event):
    url = urlsplit(event.attrib["publicID"])
    identifier = parse_qs(url.query)["eventid"][0]
    if not re.fullmatch(r"us[a-zA-Z0-9]{6,20}", identifier):
        return None
    return identifier


class SeismicExtraction:
    """Extract the preferred origin and magnitude from genuine USGS QuakeML."""
    def prepare(self, context, trace):
        from defusedxml.ElementTree import fromstring
        manifest = json.loads((ROOT / "benchmarks/usgs/sources.json").read_text(encoding="utf8"))
        path = Path(os.environ.get("EVAL_USGS_CACHE", ".eval/usgs")) / "events.quakeml"
        with trace.span("ingestion.read_quakeml") as read:
            raw = approved_bytes(path, manifest["quakeml"]["sha256"])
            self.events = {}
            for event in fromstring(raw).iterfind(".//{*}event"):
                identifier = event_identifier(event)
                if identifier:
                    if identifier in self.events:
                        raise ValueError("Duplicate event in source")
                    self.events[identifier] = event
            read.update(input_size=len(raw),output_size=len(self.events))

    def execute(self, context, example, trace):
        identifier = example.inputs["event_id"]
        with trace.span("tool.select_event",input_size=len(identifier)):
            event = self.events[identifier]
            origin_id = event.findtext("{*}preferredOriginID")
            magnitude_id = event.findtext("{*}preferredMagnitudeID")
            origin = next(x for x in event.findall("{*}origin") if x.get("publicID")==origin_id)
            magnitude = next(x for x in event.findall("{*}magnitude") if x.get("publicID")==magnitude_id)
        with trace.span("tool.extract_fields",input_size=len(list(origin))+len(list(magnitude))) as span:
            def value(node, key):
                return node.findtext("{*}"+key+"/{*}value")
            fields = dict(event_id=identifier,time_utc=value(origin,"time"),
                          latitude=float(value(origin,"latitude")),longitude=float(value(origin,"longitude")),
                          depth_km=float(value(origin,"depth"))/1000,
                          magnitude=float(value(magnitude,"mag")),magnitude_type=magnitude.findtext("{*}type"),
                          depth_unit="km",coordinate_unit="degree",source=ARCHIVE+identifier)
            span["output_size"] = len(fields)
        return Output(fields=fields, tokens=0, cost=0.0,
                      events=[{"tool":"select_event","valid":True},{"tool":"extract_fields","valid":True}])


APPLICATIONS = {
    "document-rag": {"version":"c87b82c485f95bb026801ea75ce2f6a678b2bdfe","task":"rag",
                     "dataset":"rag-final","adapter":DocumentRAG,"model":"offline extractive-selector-v3",
                     "config":{"embedding":"TF-IDF SVD 96","seed":42,"mode":"dense","k":5,"rerank":"idf term coverage","chunk_words":180,"overlap":30}},
    "usgs-quakeml": {"version":"1.0.0","task":"structured","dataset":"usgs-seismic","adapter":SeismicExtraction,
                     "model":"deterministic QuakeML preferred-origin parser","config":{"format":"QuakeML 1.2","provider":None}},
}
