"""API checks. Uses questions that finish without calling the chat model."""
import psycopg
import pytest
from fastapi.testclient import TestClient

from agent_09_policy_assistant.api import app
from agent_09_policy_assistant.ingest import DATABASE_URL

client = TestClient(app)
HEADERS = {"X-User-Id": "test-user-1", "X-User-Role": "staff"}


@pytest.fixture(autouse=True)
def clean_test_rows():
    yield
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("DELETE FROM audit_log WHERE user_id = 'test-user-1'")


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_missing_headers_rejected():
    r = client.post("/ask", json={"question": "What are the fire rules?"})
    assert r.status_code == 401


def test_unknown_role_rejected():
    r = client.post(
        "/ask",
        json={"question": "What are the fire rules?"},
        headers={"X-User-Id": "test-user-1", "X-User-Role": "admin"},
    )
    assert r.status_code == 403


def test_too_short_question_rejected():
    r = client.post("/ask", json={"question": "hi"}, headers=HEADERS)
    assert r.status_code == 422


def test_unanswerable_question_is_logged():
    r = client.post(
        "/ask",
        json={"question": "What is the organ donation procedure?"},
        headers=HEADERS,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["result"]["answer_type"] == "abstain"
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT user_id, user_role, answer_type FROM audit_log WHERE id = %s",
            (body["audit_id"],),
        ).fetchone()
    assert row == ("test-user-1", "staff", "abstain")


def test_conflicting_policies_reported_through_api():
    r = client.post("/ask", json={"question": "What are the visiting hours?"},
                    headers=HEADERS)
    assert r.status_code == 200
    reason = r.json()["result"]["reason"]
    assert "SOP-008" in reason and "SOP-009" in reason