"""Read-only benchmark registration with validation against published byte hashes."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from .contracts import Example

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Benchmark:
    info: dict
    examples: tuple[Example, ...]


def catalog():
    return json.loads((ROOT / "benchmarks/catalog.json").read_text(encoding="utf8"))


def load(dataset):
    info = next((entry for entry in catalog() if entry["id"] == dataset), None)
    if info is None:
        raise KeyError(dataset)
    path = ROOT / info["path"]
    raw = path.read_bytes()
    checksum = sha256(raw).hexdigest()
    if checksum != (ROOT / info["checksum"]).read_text().strip():
        raise ValueError("Benchmark content does not match its pinned checksum")
    seen, inputs, rows = set(), set(), []
    for line in raw.splitlines():
        row = json.loads(line)
        if info["task"] == "rag":
            row = dict(id=row["id"], category=row["category"], partition=row["split"],
                       inputs={"question": row["question"]}, expected={"facts": row["facts"]},
                       answerable=row["answerable"], provenance=row["provenance"])
        sample = Example.model_validate(row)
        input_key = json.dumps(sample.inputs, sort_keys=True)
        if sample.id in seen or input_key in inputs:
            raise ValueError("Duplicate example ID or input")
        if info["task"] == "rag" and sample.answerable != bool(sample.expected.get("facts")):
            raise ValueError("Answerability does not match RAG labels")
        if info["task"] == "structured" and not sample.expected.get("fields"):
            raise ValueError("Structured reference has no fields")
        if sample.partition not in info["partitions"]:
            raise ValueError("Unknown benchmark partition")
        seen.add(sample.id)
        inputs.add(input_key)
        rows.append(sample)
    if not rows or len(rows) != info["count"]:
        raise ValueError("Unexpected benchmark size")
    return Benchmark({**info, "sha256": checksum}, tuple(rows))


def coverage(benchmark):
    from collections import Counter
    return {
        "count": len(benchmark.examples),
        "answerable": sum(row.answerable for row in benchmark.examples),
        "partitions": dict(Counter(row.partition for row in benchmark.examples)),
        "categories": dict(Counter(row.category for row in benchmark.examples)),
    }
