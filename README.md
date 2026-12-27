# AI Evaluation & Observability Platform

Evaluate document RAG and structured extraction in one local workspace. The platform records metric denominators, redacted traces, benchmark digests, and regression-gate outcomes in SQLite. The dashboard has seven views covering benchmark inventory, comparisons, quality, failures, traces, and reports.

![Evaluation Lab overview with recorded runs and gate outcomes](visuals/overview.png)

[Read-only evaluation dashboard](https://mwauramos.github.io/zenik-ai/projects/ai-evaluation-observability-platform/demo/) · [ZENIK.AI case study](https://mwauramos.github.io/zenik-ai/projects/ai-evaluation-observability-platform/)

## Verified results

| Evaluation | Windows | Docker |
|---|---:|---:|
| RAG Recall@5, 51 answerable questions | 47/51 · 92.2% | 47/51 · 92.2% |
| RAG fully correct answers | 41/51 | 43/51 |
| RAG correct emitted citations | 46/46 | 48/48 |
| RAG correct abstentions | 12/12 | 12/12 |
| USGS schema-valid outputs | 44/44 | 44/44 |
| USGS field accuracy | 440/440 | 440/440 |

The released RAG benchmarks of 100 and 63 questions are preserved byte for byte. Twenty historical configurations reconciled against published per-case artifacts. Four labelled fault controls triggered their expected gates. Reported citation accuracy is conditional on citation emission. No benchmark labels were human-reviewed.

The SEC endpoints needed by the financial application returned HTTP 403 in this environment. The second evaluation therefore uses USGS QuakeML with independent CSV reference extraction. No investment advice, paid API calls, or real agent evaluation results are included.

## Start

```powershell
py -3.14 -m venv .venv
& .venv/Scripts/python.exe -m pip install -r requirements-dev.txt
& .venv/Scripts/python.exe -m eval_platform init
& .venv/Scripts/python.exe -m uvicorn eval_platform.api:create_app --factory --host 127.0.0.1 --port 8080 --no-access-log
```

Open `http://127.0.0.1:8080/`. The init command imports historical evidence. Run the adapters to populate new local traces, or set `EVAL_REPLAY=1` for a restricted aggregate replay of reviewed runs. [Reproduction and deployment](docs/reproduce.md)

## Evidence and documentation

- [Evaluation methodology and results](reports/validation.md)
- [Run aggregates](reports/recorded-runs.json) and [metrics CSV](reports/aggregate-metrics.csv)
- [Failure analysis and experiments](reports/failure-analysis.md)
- [Repository audit](docs/audit.md), [architecture](docs/architecture.md), [adapter development](docs/adapters.md)
- [Benchmarks and metric definitions](docs/methodology.md), [security and privacy](docs/security.md)
- [Public release and run modes](docs/release.md), [USGS reference extraction and field definitions](docs/usgs-evaluation.md)
- [Benchmark inventory](visuals/benchmarks.png), [paired comparison](visuals/compare.png), [RAG quality](visuals/quality.png), [USGS quality](visuals/quality-structured.png), [failures](visuals/failures.png), [traces](visuals/traces.png), [quality gates](visuals/gates.png), [mobile](visuals/overview-mobile.png)

The public demonstration uses static replay. The optional judge and agent metrics are fixture-tested only.

## Archived Kenyan research runs

The [Kenyan evidence guide](docs/kenya-experimental.md) describes both actual frozen scopes, missed quality gates, and a separate local importer for the redacted evidence from those executions.
