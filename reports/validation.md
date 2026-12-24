# Technical validation

## Historical evidence

The independent importer reconciled **20 published RAG configurations**. The set includes 18 historical selection configurations and the approved Windows and Linux final runs. It reconstructed 12 metrics from case-level numerators, checked case IDs against the locked splits and matched published results within floating-point precision. The 100-question benchmark SHA-256 is `57f0a8f4d36a602e667bfea807a2cd51251b2141aad551945a453927ab8fc451`. The separate 63-question benchmark SHA-256 is `1f9d992221cfb25d0b754c1960c88f07732ad0709215874a8cd4ed73e922fe96`. The original-scorer artifact is preserved for historical provenance.

## New offline executions

| Metric | Windows | Linux Docker |
|---|---:|---:|
| RAG cases | 63/63 | 63/63 |
| RAG source-page Recall@5 | 47/51 · 92.2% | 47/51 · 92.2% |
| Fully correct answerable cases | 41/51 | 43/51 |
| Valid and relevant emitted citations | 46/46 | 48/48 |
| Correct abstentions | 12/12 | 12/12 |
| Required RAG facts supported | 56/69 | 58/69 |
| USGS schema-valid outputs | 44/44 | 44/44 |
| USGS field matches | 440/440 | 440/440 |
| USGS numeric fields within tolerance | 176/176 | 176/176 |
| USGS timestamps and source links | 44/44 each | 44/44 each |
| Execution errors and timeouts | 0/107 each | 0/107 each |

The new runs used the unchanged dense and IDF-weighted term-reranked RAG implementation. The Windows RAG run matched the approved Windows baseline on all 51 paired answerable cases. Docker built a new vault from all 13 pinned PDFs and matched the approved Linux aggregates. Reproducing results within each environment does not imply identical results across operating systems. The two environment-specific answer differences are retained. The 12 abstentions and the 46 or 48 correct emitted citations have limited sample sizes and do not establish broader accuracy.

The deterministic USGS adapter uses the same payload checksum on both operating systems. Its CSV annotations were rebuilt and checked without calling the evaluated XML parser. Both types of verification were programmatic, without human review.

## Operational evidence

| Executed application | Windows p95 | Docker p95 | Observations per environment |
|---|---:|---:|---:|
| RAG | 12.79 ms | 8.88 ms | 63 |
| USGS | 0.40 ms | 0.35 ms | 44 |

These are wall-clock per-case evaluation measurements, including scoring and excluding preparation and database append. The UI shows measured preparation and execution spans separately. P99 is unavailable because neither run reached 100 observations. The two local adapters consumed zero provider tokens and incurred no external inference cost. Release claims exclude deployment and service load performance.

## Validation and review

- Windows clean virtual environment and non-root Docker each passed the 13-test automated suite and dependency consistency checks. A strict Python advisory scan of the runtime lock reported no known vulnerabilities.
- Authenticated API smoke tests executed both source-backed adapters, verified that both runs passed their configured gates after 107 attempted cases, and retrieved a trace and CSV report from each completed run. A short initial polling deadline expired during RAG index preparation. The worker completed successfully.
- The browser checked all seven dashboard views at 1,440 and 390 CSS pixels. It exercised run selection, paired comparison, details expansion, trace opening, and CSV export. The screenshots are from the local evaluation store.
- The offline CI workflow is included. No GitHub-hosted execution or publication was authorised during development.
- Financial SEC data access returned HTTP 403 for six issuers and both endpoints. The financially deterministic service is preserved and was not evaluated. Real agent orchestration and a paid model judge were not executed.

[Aggregate results](recorded-runs.json) · [CSV export](aggregate-metrics.csv) · [Control results](failure-analysis.md)
