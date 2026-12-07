from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import sqlite3
import threading
import time
from typing import Any

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import JSONResponse
import groq
import httpx
from pydantic import BaseModel, Field

ROOT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ROOT_ENV_PATH)

DB_PATH = Path(__file__).resolve().parent / "webhooks.db"
WEBHOOK_URL = "https://httpbin.org/status/200,500,503"
MAX_ATTEMPTS = 5
BASE_BACKOFF_SECONDS = 0.5
GROQ_MODEL = "openai/gpt-oss-120b"

app = FastAPI(title="Webhook Ingestion Service")


class EventIn(BaseModel):
    id: str = Field(..., min_length=1, description="Unique event identifier")
    type: str = Field(..., min_length=1, description="Event type name")
    payload: dict[str, Any] | list[Any] = Field(..., description="JSON payload")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                payload TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempt_count INTEGER NOT NULL DEFAULT 0,
                last_error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def forward_event(event_id: str) -> None:
    """Deliver an event to WEBHOOK_URL with exponential backoff and jitter."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, type, payload, status FROM events WHERE id = ?",
            (event_id,),
        ).fetchone()

    if row is None or row["status"] != "pending":
        return

    body = {
        "id": row["id"],
        "type": row["type"],
        "payload": json.loads(row["payload"]),
    }

    last_error: str | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = httpx.post(WEBHOOK_URL, json=body, timeout=10.0)
            if 200 <= response.status_code < 300:
                with get_connection() as conn:
                    conn.execute(
                        """
                        UPDATE events
                        SET status = 'delivered',
                            attempt_count = ?,
                            last_error = NULL,
                            updated_at = ?
                        WHERE id = ?
                        """,
                        (attempt, _utc_now(), event_id),
                    )
                    conn.commit()
                return

            last_error = f"HTTP {response.status_code}"
        except Exception as exc:
            last_error = str(exc)

        with get_connection() as conn:
            conn.execute(
                """
                UPDATE events
                SET attempt_count = ?,
                    last_error = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (attempt, last_error, _utc_now(), event_id),
            )
            conn.commit()

        if attempt < MAX_ATTEMPTS:
            delay = BASE_BACKOFF_SECONDS * (2 ** (attempt - 1)) + random.uniform(0, 0.25)
            time.sleep(delay)

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE events
            SET status = 'failed',
                attempt_count = ?,
                last_error = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (MAX_ATTEMPTS, last_error, _utc_now(), event_id),
        )
        conn.commit()


@app.on_event("startup")
def startup_recovery() -> None:
    """Initialize database and re-enqueue any pending events on startup."""
    init_db()
    with get_connection() as conn:
        pending_rows = conn.execute(
            "SELECT id FROM events WHERE status = 'pending'"
        ).fetchall()

    for row in pending_rows:
        thread = threading.Thread(
            target=forward_event, args=(row["id"],), daemon=True
        )
        thread.start()


@app.post("/events")
def ingest_event(event: EventIn, background_tasks: BackgroundTasks) -> JSONResponse:
    init_db()
    now = _utc_now()
    payload_json = json.dumps(event.payload)

    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO events (id, type, payload, status, attempt_count, last_error, created_at, updated_at)
                VALUES (?, ?, ?, 'pending', 0, NULL, ?, ?)
                """,
                (event.id, event.type, payload_json, now, now),
            )
            conn.commit()
    except sqlite3.IntegrityError:
        with get_connection() as conn:
            existing = conn.execute(
                "SELECT status FROM events WHERE id = ?", (event.id,)
            ).fetchone()
        existing_status = existing["status"] if existing else "unknown"
        return JSONResponse(
            status_code=200,
            content={
                "id": event.id,
                "status": existing_status,
                "duplicate": True,
                "message": "Duplicate event ignored",
            },
        )

    background_tasks.add_task(forward_event, event.id)
    return JSONResponse(
        status_code=202,
        content={
            "id": event.id,
            "status": "pending",
            "duplicate": False,
        },
    )


@app.get("/events/failed/summary")
def get_failed_events_summary() -> dict[str, str]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, type, last_error
            FROM events
            WHERE status = 'failed'
            ORDER BY updated_at DESC, rowid DESC
            LIMIT 20
            """
        ).fetchall()

    if not rows:
        return {"summary": "No failed events to summarize."}

    failures = [
        {"id": row["id"], "type": row["type"], "last_error": row["last_error"]}
        for row in rows
    ]

    load_dotenv(ROOT_ENV_PATH)
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="GROQ_API_KEY is not configured in environment or .env file.",
        )

    try:
        client = groq.Groq(api_key=api_key)
        completion = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an experienced Site Reliability Engineer (SRE). "
                        "Summarize the following webhook delivery failures in plain "
                        "English in 2-3 concise sentences."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(failures),
                },
            ],
        )
        summary = (completion.choices[0].message.content or "").strip()
        if not summary:
            raise ValueError("Empty summary returned by Groq API.")
        return {"summary": summary}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate failure summary: {exc}",
        ) from exc


@app.get("/events/{event_id}")
def get_event(event_id: str) -> dict[str, Any]:
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, type, payload, status, attempt_count, last_error, created_at, updated_at
            FROM events
            WHERE id = ?
            """,
            (event_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Event not found")

    return {
        "id": row["id"],
        "type": row["type"],
        "payload": json.loads(row["payload"]),
        "status": row["status"],
        "attempt_count": row["attempt_count"],
        "last_error": row["last_error"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@app.get("/stats")
def get_stats() -> dict[str, int]:
    init_db()
    counts = {"pending": 0, "delivered": 0, "failed": 0}
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM events GROUP BY status"
        ).fetchall()

    for row in rows:
        if row["status"] in counts:
            counts[row["status"]] = row["cnt"]

    return counts

