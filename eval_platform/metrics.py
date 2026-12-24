"""Metric functions return sufficient statistics for explicit denominators."""
from datetime import datetime
from decimal import Decimal
from math import isclose, log2
from statistics import mean
from typing import NamedTuple
import re


class Definition(NamedTuple):
    denominator: str
    tasks: str
    description: str
    aggregation: str = "sum numerator / sum denominator"


REGISTRY = {
    "recall": Definition("answerable cases with labelled pages","rag","Mean fraction of distinct relevant pages in the returned ranks"),
    "precision": Definition("answerable cases","rag","Mean relevant distinct page count divided by k"),
    "mrr": Definition("answerable cases","rag","Mean reciprocal rank of the first labelled page"),
    "ndcg": Definition("answerable cases","rag","Binary nDCG with duplicate pages receiving no extra credit"),
    "source_relevance": Definition("returned ranks on answerable cases","rag","Share of returned positions containing a distinct labelled page"),
    "evidence_coverage": Definition("answerable cases","rag","Share with every labelled page in the returned ranks"),
    "fact_coverage": Definition("labelled facts","rag","Labelled facts backed by a valid excerpt"),
    "numerical_accuracy": Definition("labelled non-imprint numeric facts","rag","Matches on source, value, comparator and unit"),
    "citation_validity": Definition("emitted citations","rag","Quote and provenance resolve to the retrieved chunk"),
    "citation_correctness": Definition("emitted citations","rag","Valid citations supporting at least one reference fact"),
    "citation_completeness": Definition("labelled facts","rag","Share of reference facts supported by at least one citation"),
    "unsupported_claims": Definition("emitted citations","rag","Share failing source/quote validity, excluding irrelevant but authentic quotes"),
    "abstention_accuracy": Definition("unanswerable cases","rag","Share that abstained without an error"),
    "answer_correctness": Definition("answerable cases","rag","Every reference fact supported"),
    "exact_match": Definition("cases with a text reference","qa","Exact string equality"),
    "normalized_match": Definition("cases with a text reference","qa","Case-, whitespace- and punctuation-normalized equality"),
    "schema_validity": Definition("attempted structured cases","structured","Exactly the required fields, valid typed output and ranges"),
    "field_accuracy": Definition("reference fields","structured","Share of reference fields matching within stated tolerances"),
    "required_completeness": Definition("required fields","structured","Share present and non-null"),
    "numeric_tolerance": Definition("reference numeric fields","structured","Absolute tolerance for coordinates, depth and magnitude"),
    "unit_consistency": Definition("required unit fields","structured","Exact declared unit matches"),
    "date_accuracy": Definition("expected event timestamps","structured","Same timezone-aware UTC instant within 1 ms"),
    "source_attribution": Definition("structured cases","structured","Exact approved event link"),
    "task_completion": Definition("agent cases","agent","Execution completed and reference outcome satisfies validator"),
    "tool_validity": Definition("agent tool calls","agent","Tool is on the case allowlist and adapter reports valid execution"),
    "output_validation": Definition("agent cases","agent","All reference output fields match"),
    "step_count": Definition("agent cases","agent","Mean emitted tool events"),
    "execution_success": Definition("attempted cases","all","Execution completed or abstained"),
    "error_rate": Definition("attempted cases","all","Cases with runtime errors, excluding timeouts"),
    "timeout_rate": Definition("attempted cases","all","Cases exceeding the configured observation budget"),
}


def retrieval(ranked, relevant, k):
    if not relevant:
        return {}
    seen = set()
    gains = []
    for target in ranked[:k]:
        gains.append(int(target in relevant and target not in seen))
        seen.add(target)
    found = sum(gains)
    ideal = sum(1/log2(i+2) for i in range(min(k,len(relevant))))
    return {"recall":(found/len(relevant),1),"precision":(found/k,1),
            "mrr":(next((1/(i+1) for i,hit in enumerate(gains) if hit),0),1),
            "ndcg":(sum(hit/log2(i+2) for i,hit in enumerate(gains))/ideal,1),
            "source_relevance":(found,len(gains)),"evidence_coverage":(int(found==len(relevant)),1)}


def supports(fact, citation):
    if not citation.get("valid") or (fact["document"],fact["location"]) != (citation["document"],citation["location"]):
        return False
    value = Decimal(str(fact["value"]))
    quote = citation["quote"].lower()
    indicator = fact["indicator"].lower()
    if indicator=="publication year":
        return bool(re.search(rf"(?<![\d.]){int(value)}(?![\d.])",quote))
    entity, unit = re.escape(fact["entity"].lower()), re.escape(fact["units"].lower())
    cell = re.search(rf"\b{entity}:\s*([<>]?)\s*(\d+(?:\.\d+)?)\s*{unit}(?=\s*(?:\||$))",quote)
    return bool(indicator in quote and cell and (cell[1] or "=")==fact.get("comparator","=") and Decimal(cell[2])==value)


def rag_scores(example, output, k):
    facts = example.expected["facts"]
    tiles = {(item["document"],item["location"]) for item in facts}
    hits = output.ranked
    if any(not isinstance(row, tuple) for row in hits):
        hits = [tuple(row) for row in hits]
    result = retrieval(hits, tiles, k)
    matches = [any(supports(fact,c) for c in output.citations) for fact in facts]
    valid = sum(bool(c.get("valid")) for c in output.citations)
    better = sum(any(supports(fact,c) for fact in facts) for c in output.citations)
    numeric = [ok for fact,ok in zip(facts,matches) if fact["indicator"]!="publication year"]
    nc = len(output.citations)
    result.update(fact_coverage=(sum(matches),len(matches)),citation_validity=(valid,nc),
                  citation_correctness=(better,nc),citation_completeness=(sum(matches),len(matches)),
                  numerical_accuracy=(sum(numeric),len(numeric)),unsupported_claims=(nc-valid,nc))
    if facts:
        result["answer_correctness"] = (int(all(matches)),1)
    else:
        result["abstention_accuracy"] = (int(output.status=="abstained"),1)
    return result


TOLERANCES = {"latitude":0.0001,"longitude":0.0001,"depth_km":0.001,"magnitude":0.001}
UNITS = ("depth_unit","coordinate_unit")


def timestamp(value):
    exact = datetime.fromisoformat(value)
    if exact.tzinfo is None:
        raise ValueError("Timezone required")
    return exact


def field_match(key, actual, expected):
    if key in TOLERANCES:
        return type(actual) in (float,int) and isclose(actual,expected,rel_tol=0,abs_tol=TOLERANCES[key])
    if key=="time_utc":
        try:
            return abs((timestamp(actual)-timestamp(expected)).total_seconds())<=0.001
        except (ValueError,TypeError):
            return False
    if key=="magnitude_type":
        return isinstance(actual,str) and actual.casefold()==expected.casefold()
    return actual==expected


def structured_scores(example, output):
    expected, observed = example.expected["fields"], output.fields
    matches = {key:field_match(key,observed.get(key),value) for key,value in expected.items()}
    valid = set(expected)==set(observed) and all(type(observed.get(k)) in (float,int) for k in TOLERANCES)
    valid = (valid and all(isinstance(observed.get(key),str) and observed[key].strip() for key in set(expected)-set(TOLERANCES))
             and observed["depth_unit"] in {"km","m"} and observed["coordinate_unit"] in {"degree","radian"}
             and -90<=observed["latitude"]<=90 and -180<=observed["longitude"]<=180 and -20<observed["depth_km"]<1000)
    if valid:
        try:
            timestamp(observed["time_utc"])
        except ValueError:
            valid=False
    return dict(schema_validity=(int(valid),1),field_accuracy=(sum(matches.values()),len(expected)),
                required_completeness=(sum(observed.get(k) is not None for k in expected),len(expected)),
                numeric_tolerance=(sum(matches[k] for k in TOLERANCES),len(TOLERANCES)),
                unit_consistency=(sum(matches[k] for k in UNITS),len(UNITS)),
                date_accuracy=(int(matches["time_utc"]),1),source_attribution=(int(matches["source"]),1))


def normal(text):
    return " ".join(re.findall(r"\w+",text.casefold()))


def qa_scores(example,output):
    reference=example.expected.get("text")
    if reference is None:return {}
    actual=output.answer or ""
    return {"exact_match":(int(actual==reference),1),"normalized_match":(int(normal(actual)==normal(reference)),1)}


def agent_scores(example,output):
    expected=example.expected["fields"]
    allowed=set(example.expected["tools"])
    matches=all(output.fields.get(k)==v for k,v in expected.items())
    good=sum(item.get("tool") in allowed and item.get("valid") is True for item in output.events)
    done = output.status=="ok" and matches and good==len(output.events)
    return {"task_completion":(int(done),1),"tool_validity":(good,len(output.events)),
            "output_validation":(int(matches),1),"step_count":(len(output.events),1)}


def aggregate(rows):
    totals={}
    for row in rows:
        for name,(num,den) in row["scores"].items():
            a,b=totals.get(name,(0,0))
            totals[name]=(a+num,b+den)
    return {k:dict(value=a/b if b else None,numerator=a,denominator=b) for k,(a,b) in totals.items()}


SCORERS = {
    "rag": lambda case, output, config: rag_scores(case, output, config["k"]),
    "structured": lambda case, output, config: structured_scores(case, output),
    "qa": lambda case, output, config: qa_scores(case, output),
    "agent": lambda case, output, config: agent_scores(case, output),
}
