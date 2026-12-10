# Run the project

Use PowerShell from the repository root. The application environment was tested on Python 3.14.6. Model evaluation also has a separate optional environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m workflow.quality data/raw --report docs/quality.md
.\.venv\Scripts\python.exe -m workflow.analytics data/raw artifacts/olist.duckdb
.\.venv\Scripts\python.exe -m workflow.evaluate rules --output docs/evaluation/rules.json
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address 127.0.0.1
```

The six dashboard sections cover orders, delivery and reviews, quality checks, model comparisons, individual errors, and a review-workload simulation. Use the state selector for the business views. The quality report and model comparisons reflect their full respective datasets.

Run the local API in a separate terminal. Open the Swagger interface at http://127.0.0.1:8000/docs. API tickets must include an order ID and a caller-supplied fulfillment status. The application treats this status as supplied context.

```powershell
.\.venv\Scripts\python.exe -m uvicorn workflow.api:app --host 127.0.0.1 --port 8000
```

Submit a synthetic ticket with POST /tickets. Example body:

```json
{"ticket_id":"demo-1","order_id":"SIM10","text":"I received a broken lamp.","status":"delivered"}
```

GET /reviews lists pending tickets; POST /reviews/demo-1 with `{"outcome":"approved"}` or `{"outcome":"rejected"}` records the decision. SQLite persists reviews under artifacts/. Repeating the same submission or decision is supported. Conflicting reuse returns HTTP 409. No endpoint sends messages to customers or changes orders.

## Model experiments

Use an environment containing PyTorch and Transformers (versions in requirements-model.txt). Model-only evaluation was executed with Python 3.10.20, CPU PyTorch 2.9.1 and Transformers 4.57.6. The following commands use that environment's python. Download the model once.

```powershell
python -m pip install -r requirements-model.txt
python -c "from huggingface_hub import snapshot_download; snapshot_download('google/flan-t5-small',revision='0fc9ddf78a1e988dac52e2dac162b0ede4fd74ab',allow_patterns=['config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','model.safetensors'],local_dir='artifacts/flan-t5-small')"
$env:USE_TF='0'
python -m workflow.evaluate basic --output docs/evaluation/basic.json
python -m workflow.evaluate enhanced --output docs/evaluation/enhanced.json
```

Weights SHA-256 observed locally: `495fa51e204676f1a857a9fc13c4c89f3f5ba9f480b898cebca02add25e6d749`. The rule API is the default. To serve model predictions install both sets of dependencies in a compatible environment and set WORKFLOW_CLASSIFIER to basic or enhanced before launching Uvicorn. WORKFLOW_MODEL optionally overrides the local model directory.

## Container and CI

The Dockerfile builds an API image. In a Docker-enabled environment:

```powershell
docker build -t workflow-api .
docker run --rm -p 127.0.0.1:8000:8000 -v workflow-data:/app/artifacts workflow-api
```

The GitHub Actions workflow builds a synthetic warehouse and runs pytest. Local testing uses the same entry points. The app and review queue are designed for a local demonstration.

For the M10–M13 workspaces, local storage, frozen benchmark evaluation and QA receipt commands, see the [V2 operating guide](v2_operations.md).
