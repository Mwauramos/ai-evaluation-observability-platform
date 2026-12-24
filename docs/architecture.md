# Evaluation platform architecture

```mermaid
flowchart LR
  A[SHA-256-locked benchmarks and manifests] --> B[Versioned benchmark registry]
  B --> C[Evaluation runner]
  C --> D[Released RAG query engine]
  C --> E[USGS QuakeML extractor]
  D --> F[Typed adapter output]
  E --> F
  F --> G[Deterministic metrics and quality gates]
  F --> H[Redacted trace spans]
  I[Released RAG aggregates and case outcomes] --> J[SQLite experiment store]
  G --> J
  H --> J
  J --> K[FastAPI and seven-view dashboard]
  J --> L[JSON and CSV]
  I --> M[Separate aggregate-only replay]
```

Adapters are registered in code. HTTP callers can select known applications and benchmarks through typed requests. Request bodies are limited to 8 KiB. A single worker owns the launch slot. The API reports a measured after-the-fact timeout if an in-process adapter exceeds its budget. It does not interrupt blocked Python code or claim sandbox isolation. Bundled adapters use local verified files at execution time.

The runner records closed-value status and error categories, byte or item counts, known token usage, and trace parent IDs. RAG ranking uses the frozen dense/SVD mode with IDF-weighted term coverage. The rerank subspan sums measured candidate coverage calls, with no invented start timestamp. Offline answer construction has a separate measured span. The aggregate replay reads packaged published results and exposes no run writes or per-case traces.
