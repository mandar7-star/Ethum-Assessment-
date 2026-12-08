# Task 4: Webhook Ingestion Service

## How to Run (Step-by-Step)

### Step 1: Install dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Configure environment (for Bonus Endpoint)
Copy `.env.example` to `.env` in the root folder and add your `GROQ_API_KEY`.

### Step 3: Start the FastAPI server
```bash
uvicorn task4.main:app --reload
```
*(Leave this running and open a new PowerShell terminal tab for Steps 4–10.)*

### Step 4: Send the first event (Happy Path)
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events" -Method Post -ContentType "application/json" -Body '{"id": "evt_demo_1", "type": "lead.created", "payload": {"name": "test"}}'
```
*(Expected response: `status: "pending"`, `duplicate: False`)*

### Step 5: Send the exact same event again (Idempotency Check)
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events" -Method Post -ContentType "application/json" -Body '{"id": "evt_demo_1", "type": "lead.created", "payload": {"name": "test"}}'
```
*(Expected response: `duplicate: True` — blocked by the database)*

### Step 6: Check the overall stats
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/stats" -Method Get
```
*(Shows the first event was delivered.)*

### Step 7: Force a failure to test retries
Temporarily change `WEBHOOK_URL` in `task4/main.py` to `"https://httpbin.org/status/500"` and save, then send a new event:
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events" -Method Post -ContentType "application/json" -Body '{"id": "evt_fail_1", "type": "critical.error", "payload": {}}'
```
*(Wait ~15 seconds for the 5 retry attempts with exponential backoff to exhaust.)*

### Step 8: Check the failed event details
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events/evt_fail_1" -Method Get
```
*(Expected: `status: "failed"` after 5 attempts, with last error `HTTP 500`.)*

### Step 9: Generate the Groq LLM summary (Bonus Endpoint)
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/events/failed/summary" -Method Get
```
*(Afterward, change `WEBHOOK_URL` in `task4/main.py` back to `"https://httpbin.org/status/200,500,503"` and save.)*

### Step 10: Run Automated Tests
```bash
python -m pytest task4/test_main.py -v
```

## API Endpoints
- `POST /events`: Accepts an event and returns quickly. Stores in SQLite.
- `GET /events/{id}`: Returns the event status, attempt count, and last error.
- `GET /stats`: Returns counts by status (pending, delivered, failed).
- `GET /events/failed/summary`: (Bonus) Uses an LLM to summarize the last 20 failures.

## 3 Things I would change before running this in production
1. **Database:** SQLite is excellent for a single-server demo, but it locks under concurrent writes. I would migrate to **PostgreSQL** to handle high throughput and concurrent idempotency checks properly.
2. **Worker Queue:** FastAPI's in-process `BackgroundTasks` will drop pending tasks if the server restarts mid-execution. I would use **Celery with Redis** so retries and backoffs are handled by a dedicated, persistent worker cluster.
3. **Observability & Security:** I would add structured logging to track retry attempts and use HMAC signature verification to ensure incoming webhooks are genuinely from the provider, preventing malicious payloads.

## Bonus Task (LLM Summary)
For the `GET /events/failed/summary` endpoint, I used the **Groq API** (model: `openai/gpt-oss-120b`) to generate plain English summaries of the last 20 failed events. The API key is stored in a `.env` file and excluded from version control.