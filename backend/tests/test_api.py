import os
import tempfile
from fastapi.testclient import TestClient

# Configure isolated temporary SQLite DB before importing app
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_PATH"] = _tmp_db.name
os.environ["JWT_SECRET"] = "test-secret-key-for-pytest"
os.environ["OPENAI_API_KEY"] = ""

from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402

init_db()
client = TestClient(app)


def _auth_headers(email: str = "founder@echocrm.app", password: str = "secret123") -> dict:
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": "Alex Founder", "password": password},
    )
    if reg.status_code == 201:
        token = reg.json()["access_token"]
    else:
        login = client.post("/api/auth/login", json={"email": email, "password": password})
        assert login.status_code == 200
        token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "echocrm-api"


def test_auth_register_login_and_me():
    headers = _auth_headers("alice@echocrm.app")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@echocrm.app"


def test_voice_to_action_end_to_end():
    headers = _auth_headers("voice@echocrm.app")
    transcript = (
        "Met Sarah Chen at the SaaS conference, she is the CTO at Horizon Labs. "
        "Her email is sarah@horizon.io and she is very interested in pricing. "
        "Remind me to send the proposal deck next Tuesday."
    )
    resp = client.post(
        "/api/voice/process",
        headers=headers,
        json={"transcript": transcript, "auto_save": True},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["saved"] is True
    assert data["contact_created"] is True
    assert data["contact"]["name"] == "Sarah Chen"
    assert data["contact"]["email"] == "sarah@horizon.io"
    assert data["contact"]["warmth"] == "hot"
    assert "saas" in data["contact"]["tags"]
    assert "conference" in data["contact"]["tags"]
    assert "proposal deck" in data["followup"]["title"].lower()
    assert "Sarah" in data["followup"]["draft_message"]

    # Second voice note for same contact should update existing contact, not duplicate
    resp2 = client.post(
        "/api/voice/process",
        headers=headers,
        json={
            "transcript": "Spoke with Sarah Chen again on WhatsApp, remind me to schedule a demo tomorrow.",
            "auto_save": True,
        },
    )
    assert resp2.status_code == 201
    assert resp2.json()["contact_created"] is False
    assert resp2.json()["contact"]["id"] == data["contact"]["id"]
    assert resp2.json()["followup"]["channel"] == "whatsapp"


def test_contacts_followups_snooze_complete_and_ics():
    headers = _auth_headers("crm@echocrm.app")

    c = client.post(
        "/api/contacts",
        headers=headers,
        json={
            "name": "Marcus Reid",
            "company": "Studio Nova",
            "role": "Founder",
            "email": "marcus@studionova.co",
            "tags": ["design", "client"],
            "warmth": "hot",
        },
    )
    assert c.status_code == 201
    contact_id = c.json()["id"]

    # Create follow-up
    f = client.post(
        "/api/followups",
        headers=headers,
        json={
            "contact_id": contact_id,
            "title": "Send Q4 redesign quote",
            "due_at": "2026-12-15T09:00:00+00:00",
            "priority": "high",
            "draft_subject": "Q4 Redesign Quote",
            "draft_message": "Hi Marcus, attaching our quote!",
        },
    )
    assert f.status_code == 201
    fid = f.json()["id"]

    # Calendar .ics export
    ics = client.get(f"/api/followups/{fid}/calendar.ics", headers=headers)
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text
    assert "Send Q4 redesign quote" in ics.text

    # Snooze
    snoozed = client.post(f"/api/followups/{fid}/snooze", headers=headers, json={"days": 3})
    assert snoozed.status_code == 200
    assert snoozed.json()["status"] == "pending"

    # Complete
    completed = client.post(f"/api/followups/{fid}/complete", headers=headers)
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"

    # Dashboard summary
    dash = client.get("/api/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    stats = dash.json()["stats"]
    assert stats["total_contacts"] == 1
    assert stats["hot_contacts"] == 1
    assert stats["completed_this_week"] >= 1
