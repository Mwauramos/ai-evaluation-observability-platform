# Reproduce the evaluation

From the repository directory on Windows PowerShell:

```powershell
py -3.14 -m venv .venv
& .venv/Scripts/python.exe -m pip install -r requirements-dev.txt
& .venv/Scripts/python.exe -m pip check
& .venv/Scripts/python.exe -m pytest -q
& .venv/Scripts/python.exe -m eval_platform init
```

Activate the virtual environment or substitute its interpreter in the remaining commands.

## Source-backed runs

Use the [published RAG repository](https://github.com/Mwauramos/enterprise-document-intelligence-rag) at `c87b82c485f95bb026801ea75ce2f6a678b2bdfe`. The adapter checks the frozen implementation file hashes before importing it. The finance repository is unnecessary for either run.

```powershell
python -m evaluation.acquire rag .eval/rag-pdfs
python -m evaluation.acquire usgs .eval/usgs
python -m evaluation.build_usgs --verify
$env:EVAL_RAG_SOURCE = 'C:/path/to/enterprise-document-intelligence-rag'
$env:EVAL_RAG_PDFS = (Resolve-Path '.eval/rag-pdfs').Path
$env:EVAL_RAG_VAULT = '.eval/rag'
python -m eval_platform run document-rag --baseline hist-win
python -m eval_platform run usgs-quakeml
python -m eval_platform list
```

Supply verified private copies under the same filenames if a publisher changes bytes. The acquisition command refuses changed files. USGS catalog selections can change as reviewed events are revised, so the checksum-pinned copies are necessary for exact regeneration. The delivered labels, source manifests and permitted reports are sufficient to inspect prior outcomes without acquiring sources. `EVAL_USGS_CACHE` selects an alternative private directory. `EVAL_DB` selects the SQLite run store. The platform can also use the original, final-corpus RAG vault through `EVAL_RAG_VAULT`.

## Dashboard and API

```text
python -m uvicorn eval_platform.api:create_app --factory --host 127.0.0.1 --port 8080 --no-access-log
```

Open `http://127.0.0.1:8080/`. Open `/docs` for the interactive API. `POST /runs` requires a trusted local Bearer token configured as `EVAL_ADMIN_TOKEN`; the request body contains a bundled application ID, optional baseline run ID and observation budget in milliseconds. Poll `GET /runs/{id}` and use its cases, metrics, report and trace subroutes. `PUT /gates/{task}/{metric}` stores threshold overrides, which future runs snapshot. Set `EVAL_REPLAY=1` for an aggregate-only, read-only preview without SQLite or source files. The preview registration endpoint cannot write even if a token is set.

Use `--scenario retrieval`, `citation`, `schema` or `execution` with the matching CLI adapter to produce labelled negative controls. The execution control exits with status 2 by design.

## Docker

```text
docker build -t zenik-eval:dev .
docker run --rm zenik-eval:dev python -m pytest -q -p no:cacheprovider
docker run --rm zenik-eval:dev python -m pip check
docker run --rm -e EVAL_REPLAY=1 -p 127.0.0.1:8080:8080 zenik-eval:dev
```

For real execution, mount private sources read-only at `/rag-source`, `/rag-pdfs` and `/usgs`. Set the corresponding environment variables and write the new vault into a container-owned named volume mounted at `/vault`. Use `hist-linux` for the RAG baseline on Docker. The volume owner is UID 10001. The container runs locally without using paid infrastructure.

Audit locked runtime packages using `python -m pip_audit -r requirements.txt --no-deps --disable-pip --strict --progress-spinner off` after installing pip-audit separately. Optional Playwright verification is implemented in [browser_check.py](../evaluation/browser_check.py).
