# Adapter development

Implement `prepare(context, trace)` and `execute(context, example, trace) -> Output` from [contracts.py](../eval_platform/contracts.py). Prepare resolves fixed source identities or creates an index. Execute receives a copy of the typed case and returns structured values, ranked document/page keys, authenticated citations, tool records and optional usage. A deployment decides the set of registered adapters during code review.

Keep the source lookup under a bounded parser and confirm expected checksums. Record timings with `trace.span(operation)`. Set input and output sizes using byte or item counts. Leave unavailable usage fields unset. Persist case identifiers, approved source anchors and numeric validation facts only. Judge text and original passages stay outside SQLite exports.

QA matching and agent task/tool metrics are reusable primitives tested on explicitly synthetic fixtures. They are not presented as benchmark results for a real agent. Adding another real task requires a reviewed adapter, locked labels and task-appropriate gates. The initial runtime registry exposes only the two evaluated adapters.

The optional [judge contract](../eval_platform/judge.py) accepts an explicitly injected provider callable plus a versioned rubric. It verifies typed correctness, faithfulness and relevance scores and allowed evidence IDs. Invalid selections are marked unavailable. Deterministic results are returned separately for comparison. No external judge or paid language API was configured or exercised.
