from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pytest

import main


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_webhooks.db"
    monkeypatch.setattr(main, "DB_PATH", db_file)
    main.init_db()
    yield


def test_idempotency():
    ok_response = MagicMock()
    ok_response.status_code = 200

    with patch("main.httpx.post", return_value=ok_response) as mock_post:
        with TestClient(main.app) as client:
            payload = {
                "id": "evt_123",
                "type": "lead.created",
                "payload": [{"name": "Alice"}],
            }

            first = client.post("/events", json=payload)
            assert first.status_code == 202
            assert first.json()["duplicate"] is False

            second = client.post("/events", json=payload)
            assert second.status_code == 200
            assert second.json()["duplicate"] is True

            event = client.get("/events/evt_123")
            assert event.status_code == 200
            assert event.json()["status"] == "delivered"
            assert event.json()["attempt_count"] == 1

            stats = client.get("/stats")
            assert stats.status_code == 200
            assert stats.json() == {"pending": 0, "delivered": 1, "failed": 0}

        # Duplicate event must not trigger a second webhook delivery
        assert mock_post.call_count == 1


def test_retry_logic_exhausts_attempts_and_marks_failed():
    fail_response = MagicMock()
    fail_response.status_code = 500

    with (
        patch("main.httpx.post", return_value=fail_response) as mock_post,
        patch("main.time.sleep") as mock_sleep,
    ):
        with TestClient(main.app) as client:
            resp = client.post(
                "/events",
                json={
                    "id": "evt_retry_500",
                    "type": "lead.created",
                    "payload": {"email": "bob@example.com"},
                },
            )
            assert resp.status_code == 202

            event_resp = client.get("/events/evt_retry_500")
            assert event_resp.status_code == 200
            data = event_resp.json()
            assert data["attempt_count"] == 5
            assert data["status"] == "failed"
            assert data["last_error"] == "HTTP 500"

            stats = client.get("/stats")
            assert stats.status_code == 200
            assert stats.json() == {"pending": 0, "delivered": 0, "failed": 1}

        assert mock_post.call_count == 5
        assert mock_sleep.call_count == 4


def test_validation_rejects_bad_body():
    with TestClient(main.app) as client:
        resp = client.post(
            "/events",
            json={"id": "", "type": "lead.created", "payload": []},
        )
        assert resp.status_code == 422

        missing_resp = client.get("/events/nonexistent_id")
        assert missing_resp.status_code == 404


def test_failed_events_summary(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")

    with TestClient(main.app) as client:
        empty_resp = client.get("/events/failed/summary")
        assert empty_resp.status_code == 200
        assert empty_resp.json() == {"summary": "No failed events to summarize."}

        with main.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO events (id, type, payload, status, attempt_count, last_error, created_at, updated_at)
                VALUES (?, ?, ?, 'failed', 5, ?, ?, ?)
                """,
                (
                    "evt_fail_1",
                    "lead.created",
                    "{}",
                    "HTTP 500",
                    "2026-12-07T00:00:00+00:00",
                    "2026-12-07T00:00:00+00:00",
                ),
            )
            conn.commit()

        mock_completion = MagicMock()
        mock_completion.choices = [
            MagicMock(
                message=MagicMock(
                    content="One lead.created webhook failed after 5 attempts due to HTTP 500."
                )
            )
        ]
        mock_groq_client = MagicMock()
        mock_groq_client.chat.completions.create.return_value = mock_completion

        with patch("main.groq.Groq", return_value=mock_groq_client) as mock_groq_cls:
            summary_resp = client.get("/events/failed/summary")
            assert summary_resp.status_code == 200
            body = summary_resp.json()
            assert "summary" in body
            assert "HTTP 500" in body["summary"]
            mock_groq_cls.assert_called_once_with(api_key="test-groq-key")
            mock_groq_client.chat.completions.create.assert_called_once()


