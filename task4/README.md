# Task 4: Webhook Ingestion Service

## How to Run
1. Ensure dependencies are installed: `pip install -r requirements.txt`
2. Start the FastAPI server: `uvicorn task4.main:app --reload`
3. Run tests: `python -m pytest task4/test_main.py -v`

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