# Public release and evaluation evidence

| Mode | Meaning |
| --- | --- |
| Historical import | Reconciled published case results, with no application execution during the import |
| New execution | The adapter ran against pinned inputs and the scorer evaluated its actual outputs |
| Fault injection | Labelled negative controls used to check gate detection |
| Recorded execution | An earlier real run shown as a read-only aggregate in the public dashboard |

The [RAG adapter](../eval_platform/adapters.py) verifies the pinned upstream application code and invokes its search and offline answer selection. The release verification reran all 63 locked cases on Windows after reconciling 20 historical configurations. It reproduced 47/51 source-page Recall@5, 41/51 fully correct answers, 46/46 correct emitted citations and 12/12 correct abstentions. [Full denominators and results](../reports/validation.md)

The optional judge and agent metrics are fixture-tested only. No model judge or live agent orchestration contributed to the measured application results. Timing reflects the local evaluation loop. The public demonstration serves precomputed aggregates, benchmark summaries and aggregate report downloads without a run endpoint, document uploads, case drill-down, private traces or external API access.

The release contains source code, locked benchmarks, published RAG artifacts, derived USGS labels and reviewed images. The repository does not distribute original RAG documents, extracted full text, private indexes or traces. Kenya DHS source credit and links are included in the benchmark manifests. USGS credit and rights are documented with the [reference procedure](usgs-evaluation.md). No separate open-source license is granted for the project code. Runtime dependencies retain their upstream licences.

The dependency workflow checks package consistency and queries the Python advisory database for the pinned runtime versions. This audit covers the Python runtime lock at scan time. The base container OS and optional service SDKs are outside its scope. The release scanner verifies the allowlisted paths, Markdown references and credential and local-path patterns. Reproduce the public dashboard with `python -m evaluation.build_static_replay ./public-demo`.

