from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends

from app.auth import get_current_user
from app.database import get_connection, serialize_contact, serialize_followup

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
def get_dashboard_summary(current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    now = datetime.now(timezone.utc)
    now_iso = now.replace(microsecond=0).isoformat()
    end_of_today = now.replace(hour=23, minute=59, second=59, microsecond=0).isoformat()
    week_ago = (now - timedelta(days=7)).replace(microsecond=0).isoformat()

    with get_connection() as conn:
        total_contacts = conn.execute(
            "SELECT COUNT(*) FROM contacts WHERE user_id = ?", (uid,)
        ).fetchone()[0]
        hot_contacts = conn.execute(
            "SELECT COUNT(*) FROM contacts WHERE user_id = ? AND warmth = 'hot'", (uid,)
        ).fetchone()[0]
        pending_followups = conn.execute(
            "SELECT COUNT(*) FROM followups WHERE user_id = ? AND status = 'pending'", (uid,)
        ).fetchone()[0]
        completed_this_week = conn.execute(
            "SELECT COUNT(*) FROM followups WHERE user_id = ? AND status = 'completed' AND completed_at >= ?",
            (uid, week_ago),
        ).fetchone()[0]
        overdue_count = conn.execute(
            "SELECT COUNT(*) FROM followups WHERE user_id = ? AND status = 'pending' AND due_at < ?",
            (uid, now_iso),
        ).fetchone()[0]

        due_soon = conn.execute(
            """
            SELECT f.*, c.name AS contact_name, c.email AS contact_email, c.phone AS contact_phone
            FROM followups f
            LEFT JOIN contacts c ON f.contact_id = c.id
            WHERE f.user_id = ? AND f.status = 'pending'
            ORDER BY f.due_at ASC
            LIMIT 5
            """,
            (uid,),
        ).fetchall()

        recent_contacts = conn.execute(
            """
            SELECT * FROM contacts
            WHERE user_id = ?
            ORDER BY updated_at DESC
            LIMIT 5
            """,
            (uid,),
        ).fetchall()

    return {
        "stats": {
            "total_contacts": total_contacts,
            "hot_contacts": hot_contacts,
            "pending_followups": pending_followups,
            "overdue_followups": overdue_count,
            "completed_this_week": completed_this_week,
            "due_today_cutoff": end_of_today,
        },
        "upcoming_followups": [serialize_followup(r) for r in due_soon],
        "recent_contacts": [serialize_contact(r) for r in recent_contacts],
    }
