from random import Random
from .metrics import aggregate


RULES={
    "qa": {"normalized_match":{"min":.9},"error_rate":{"max":.02}},
    "agent": {"task_completion":{"min":.9},"error_rate":{"max":.02},"timeout_rate":{"max":.02}},
    "rag": {"recall":{"min":.85,"max_drop":.05},"citation_correctness":{"min":.9,"max_drop":.05},
            "abstention_accuracy":{"min":.9},"error_rate":{"max":.02},"timeout_rate":{"max":.02}},
    "structured": {"schema_validity":{"min":.95},"field_accuracy":{"min":.95},
                   "source_attribution":{"min":.98},"error_rate":{"max":.02},"timeout_rate":{"max":.02}},
}


def effective_rules(path, task):
    import json
    from .store import Store
    with Store(path).db() as db:
        rows=db.execute("SELECT id,payload FROM registrations WHERE kind=? AND id LIKE ?", ("gate",task+"/%")).fetchall()
    return {"coverage":{"min":1},"p95_ms":{"max":1000},**RULES[task],**{key.split("/",1)[1]:json.loads(value) for key,value in rows}}


def save_rule(path, task, metric, rule):
    import json
    from .store import Store
    with Store(path).db() as db:
        db.execute("INSERT INTO registrations VALUES (?,?,?) ON CONFLICT(kind,id) DO UPDATE SET payload=excluded.payload",
                   ("gate",task+"/"+metric,json.dumps(rule,allow_nan=False)))


def inspect(task, metrics, expected, evaluated, status, baseline=None, p95=None, rules=None):
    output=[]
    def add(metric,value,limit,passed,kind):
        output.append(dict(metric=metric,value=value,limit=limit,passed=passed,kind=kind))
    coverage=evaluated/expected if expected else 0
    add("completed",status,"complete",status=="complete","status")
    for name,rule in ({"coverage":{"min":1},"p95_ms":{"max":1000},**RULES[task]} if rules is None else rules).items():
        val={"coverage":coverage,"p95_ms":p95}.get(name,metrics.get(name,{}).get("value"))
        if "min" in rule:
            add(name,val,rule["min"],val is not None and val>=rule["min"],"minimum")
        if "max" in rule:
            add(name,val,rule["max"],val is not None and val<=rule["max"],"maximum")
        if baseline is not None and "max_drop" in rule:
            reference=baseline.get(name,{}).get("value")
            delta=val-reference if val is not None and reference is not None else None
            add(name,delta,-rule["max_drop"],delta is not None and delta>=-rule["max_drop"],"baseline_delta")
    return output


def compare(left,right,metric):
    if left["run"]["benchmark_sha256"]!=right["run"]["benchmark_sha256"]:
        raise ValueError("Paired comparisons require the same benchmark checksum")
    def matched(rows):
        return {row["id"]:row["scores"][metric] for row in rows
                if metric in row["scores"] and row["scores"][metric][1]>0}
    a,b=matched(left["rows"]),matched(right["rows"])
    keys=sorted(a.keys()&b.keys())
    if not keys:return dict(metric=metric,pairs=0,delta=None,interval=None,left_coverage=len(a),right_coverage=len(b))
    def delta(select):
        first=[a[key] for key in select]
        second=[b[key] for key in select]
        return sum(x for x,_ in second)/sum(y for _,y in second)-sum(x for x,_ in first)/sum(y for _,y in first)
    random=Random(42)
    draws=sorted(delta(random.choices(keys,k=len(keys))) for _ in range(1000)) if len(keys)>=10 else []
    return dict(metric=metric,pairs=len(keys),delta=delta(keys),
                interval=[draws[25],draws[974]] if draws else None,
                left_coverage=len(a),right_coverage=len(b),
                method="Paired case bootstrap, 1000 resamples, seed 42. Descriptive interval; shared sources may correlate cases.")
