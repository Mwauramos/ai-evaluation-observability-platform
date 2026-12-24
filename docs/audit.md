# Audit and preservation

## Existing projects

- LLMOps Pipeline at `b9ff3ca` ran a single Pinecone/OpenAI workflow with proprietary model access, a small legacy question set, fallback judge scores of 0.5 on errors and approximate token economics. Its monitor separates gates from scoring, though failed judges can affect aggregate results. The replacement uses deterministic measurements and explicit unavailable values. The original tracked questions and legacy scripts remain in the development history.
- The legacy SQLite file was opened read-only. It had 6 runs, 3 experiments, 24 metric rows, 10 parameters, 24 tags and no trace records. The historical JSON monitor contains stored query fields and estimated costs. The new platform imports neither file. The inherited branch removes their active copies. The original checkout and its history remain intact. A separate clean release snapshot excludes the inherited history.
- Enterprise Document Intelligence RAG at `c87b82c` supplies the 100-question and 63-question benchmark locks, final source manifest and historical aggregates. The adapter verifies the frozen application code bytes and calls the original in-process search and offline selection functions. Windows and Linux differences in the upstream release remain visible.
- Financial Analysis Agent at `bba8728` has a useful deterministic analysis API with filing-, fiscal-period-, accession- and unit-aware SEC facts, plus an optional agent tool layer. Six issuers' submissions and CompanyFacts endpoints each returned HTTP 403 to this environment. Without the source data there was no reproducible way to evaluate its actual outputs. The second evaluated application is a USGS QuakeML extractor verified independently against the FDSN CSV representation. The financial repository and deployment were left in place.

The worktree is `dev/evaluation-observability`. No original checkout or deployment configuration was edited. The implementation sequence was to freeze inputs, reconcile the upstream artifacts, run both applications and controls, and add the API and seven views around the same SQLite records.

[SEC EDGAR API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) · [USGS catalog API](https://earthquake.usgs.gov/fdsnws/event/1/)
