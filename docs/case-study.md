# Proposed ZENIK.AI case study

## AI Evaluation & Observability Platform

I converted a single-workflow LLMOps prototype into a benchmark-driven evaluation workspace for document RAG and structured extraction. It preserves benchmark versions and shows the chain from a per-case source anchor through measured quality, operation timing and release decisions.

The RAG adapter re-executed the approved frozen implementation on 63 source-based questions. It reproduced 92.2% Recall@5 and 12/12 correct abstentions on Windows and Docker. Fully correct answers were 41/51 and 43/51 respectively. The second adapter extracted ten fields from 44 public USGS QuakeML records and matched 440/440 independently extracted CSV reference fields. The two formats come from the same catalog. No human reviewers or paid model judges participated.

The case study should include the [overview](../visuals/overview.png), [RAG scorecard](../visuals/quality.png), [structured scorecard](../visuals/quality-structured.png), [execution trace](../visuals/traces.png) and [regression investigation](../visuals/failures.png). Link to the [architecture](architecture.md) and [technical results](../reports/validation.md). State that cross-edition RAG reasoning remains incomplete and the SEC-backed financial evaluation could not be reproduced due to HTTP 403.

A restricted locally runnable replay shows reviewed aggregate evaluation history. It omits traces, source files and remote execution. Portfolio publication remains pending approval.
