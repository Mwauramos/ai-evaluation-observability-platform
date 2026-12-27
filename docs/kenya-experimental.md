# Archived Kenyan research executions

The package contains redacted evidence from actual executions of the frozen Kenyan engine. The optional importer displays them as historical records in a local observability database. It does not rerun the benchmark. It does not change the published dashboard, existing adapters, historical datasets, Render settings or default initialization.

| Final challenge metric | Experimental Kenyan preview | Extended local workspace |
| --- | ---: | ---: |
| Overall correctness | 68/82 | 68/82 |
| Cross-year accuracy | 9/10 | 12/13 |
| Multi-step accuracy | 8/9 | 12/13 |
| Abstention recall | 34/36 | 19/22 |

Both scopes missed overall and abstention thresholds. The underlying errors included answering a capacity request with electricity-access evidence, answering a change request without its baseline, and pooling incompatible fertility estimates in the local scope. No independent human label verification occurred. The archive stays the public RAG default. The [evidence packet](../reports/kenya-experimental/frozen-evidence.json) provides category failure counts, preserved development comparisons, 164 anonymous case score records, and one measured redacted execution span per case. It excludes prompts, full output, private source text and private indexes. Case ordinals are only for joining scores and timing records within the release.

From the repository root, run **python -m eval_platform.kenya_release --db .eval/kenya-publication-review.sqlite3**. The importer validates both inventories and independently reconciles aggregate numerators and denominators before writing. It uses distinct historical record IDs. The original execution mode and original and paired run IDs are retained as metadata. Existing datasets and archives stay independent.

The 61-question development comparison revisits known cases and is kept separate from the 82-question final challenge. The extended research corpus and full evaluation benchmark stay local. See the [Enterprise Document Intelligence repository](https://github.com/Mwauramos/enterprise-document-intelligence-rag) for architecture and corpus boundaries.
