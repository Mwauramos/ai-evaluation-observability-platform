# Experiment comparison and failure analysis

## Paired evidence

The frozen Windows RAG execution and its approved Windows baseline matched all 51 paired answerable case outcomes, producing a zero percentage-point delta. This is within-sample reproduction. Docker preserved retrieval recall and made two additional answerable responses fully correct relative to Windows, consistent with the published platform-specific results. The final dataset was used to check reproduction, with no configuration search.

A paired case bootstrap with 1,000 resamples and seed 42 is available for runs sharing the same benchmark digest. The observed retrieval-drop control has a -92.2 percentage-point difference across 51 paired cases, with a descriptive percentile interval of roughly -98.0 to -84.3 percentage points. Shared source documents may correlate examples. Missing paired denominators are reported explicitly.

## Baseline misses that matter

- Publication-date comparisons across editions failed on all three final RAG questions. On one other date question the 1998 imprint page did not appear in the top five.
- The Windows run fully solved 24/30 direct table questions. A relevant PDF page can appear without the exact table row being retrieved. Several missed questions therefore count as retrieval successes and answer failures.
- Citation validity and correctness track the 46 or 48 citations emitted. Those denominators do not include unsupported or omitted claims.
- The USGS benchmark covered one catalog query and ten fields. The extraction matched all reference values within tolerance. It cannot verify the underlying seismic measurements or predict performance on other publishers.

## Controlled fault injection

The following runs purposefully modified outputs or raised an execution error. Their outcomes are excluded from genuine quality claims.

| Test scenario | Measured effect | Gates triggered |
|---|---|---|
| Retrieval removed | 0/51 relevant-page recall and no emitted citations | Recall minimum, baseline drop and missing citation metric |
| Invalid citations | 0/46 authenticated citations supported a reference fact, with retrieval unchanged | Citation minimum and baseline drop |
| Malformed structured output | Schema validity 0/44 and field accuracy 352/440 | Schema minimum and field accuracy |
| Injected execution error | 44/44 case errors and failed run status | Error rate, completed status, schema, field and source criteria |

The malformed control removes required depth and changes the depth unit. The execution control records only the exception class and discards the injected message. Run IDs, aggregate denominators and applied gates are preserved in the review report. [Run records](recorded-runs.json)
