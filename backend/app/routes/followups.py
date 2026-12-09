from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.auth import get_current_user
from app.database import get_connection, serialize_followup, utc_now_iso
from app.schemas import FollowUpCreate, FollowUpUpdate, SnoozeRequest

router = APIRouter(prefix="/api/followups", tags=["followups"])


@router.get("")
def list_followups(
    status_filter: str = Query(default="", alias="status"),
    current_user: dict = Depends(get_current_user),
):
    sql = """
        SELECT f.*, c.name AS contact_name, c.email AS contact_email, c.phone AS contact_phone
        FROM followups f
        LEFT JOIN contacts c ON f.contact_id = c.id
        WHERE f.user_id = ?
    """
    params: list = [current_user["id"]]
    if status_filter in {"pending", "completed", "snoozed"}:
        sql += " AND f.status = ?"
        params.append(status_filter)

    sql += " ORDER BY CASE WHEN f.status = 'completed' THEN 1 ELSE 0 END, f.due_at ASC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"items": [serialize_followup(r) for r in rows]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_followup(payload: FollowUpCreate, current_user: dict = Depends(get_current_user)):
    now = utc_now_iso()
    with get_connection() as conn:
        if payload.contact_id is not None:
            exists = conn.execute(
                "SELECT id FROM contacts WHERE id = ? AND user_id = ?",
                (payload.contact_id, current_user["id"]),
            ).fetchone()
            if not exists:
                raise HTTPException(status_code=404, detail="Referenced contact not found")

        cur = conn.execute(
            """
            INSERT INTO followups (
                user_id, contact_id, title, due_at, priority, status,
                draft_subject, draft_message, channel, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?)
            """,
            (
                current_user["id"],
                payload.contact_id,
                payload.title.strip(),
                payload.due_at,
                payload.priority,
                payload.draft_subject.strip(),
                payload.draft_message.strip(),
                payload.channel,
                now,
                now,
            ),
        )
        row = conn.execute(
            """
            SELECT f.*, c.name AS contact_name, c.email AS contact_email, c.phone AS contact_phone
            FROM followups f
            LEFT JOIN contacts c ON f.contact_id = c.id
            WHERE f.id = ?
            """,
            (cur.lastrowid,),
        ).fetchone()
    return serialize_followup(row)


@router.patch("/{followup_id}")
def update_followup(
    followup_id: int,
    payload: FollowUpUpdate,
    current_user: dict = Depends(get_current_user),
):
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT * FROM followups WHERE id = ? AND user_id = ?",
            (followup_id, current_user["id"]),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Follow-up not found")

        updates = payload.model_dump(exclude_unset=True)
        if updates:
            updates["updated_at"] = utc_now_iso()
            if updates.get("status") == "completed":
                updates["completed_at"] = updates["updated_at"]
            set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
            values = list(updates.values()) + [followup_id, current_user["id"]]
            conn.execute(
                f"UPDATE followups SET {set_clause} WHERE id = ? AND user_id = ?",
                values,
            )

        row = conn.execute(
            """
            SELECT f.*, c.name AS contact_name, c.email AS contact_email, c.phone AS contact_phone
            FROM followups f
            LEFT JOIN contacts c ON f.contact_id = c.id
            WHERE f.id = ?
            """,
            (followup_id,),
        ).fetchone()
    return serialize_followup(row)


@router.post("/{followup_id}/complete")
def complete_followup(followup_id: int, current_user: dict = Depends(get_current_user)):
    now = utc_now_iso()
    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE followups
            SET status = 'completed', completed_at = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (now, now, followup_id, current_user["id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Follow-up not found")
        row = conn.execute(
            """
            SELECT f.*, c.name AS contact_name, c.email AS contact_email, c.phone AS contact_phone
            FROM followups f
            LEFT JOIN contacts c ON f.contact_id = c.id
            WHERE f.id = ?
            """,
            (followup_id,),
        ).fetchone()
    return serialize_followup(row)


@router.post("/{followup_id}/snooze")
def snooze_followup(
    followup_id: int,
    payload: SnoozeRequest,
    current_user: dict = Depends(get_current_user),
):
    now = datetime.now(timezone.utc)
    new_due = (now + timedelta(days=payload.days)).replace(hour=9, minute=0, second=0, microsecond=0).isoformat()
    now_iso = now.replace(microsecond=0).isoformat()

    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE followups
            SET due_at = ?, status = 'pending', updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (new_due, now_iso, followup_id, current_user["id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Follow-up not found")
        row = conn.execute(
            """
            SELECT f.*, c.name AS contact_name, c.email AS contact_email, c.phone AS contact_phone
            FROM followups f
            LEFT JOIN contacts c ON f.contact_id = c.id
            WHERE f.id = ?
            """,
            (followup_id,),
        ).fetchone()
    return serialize_followup(row)


@router.get("/{followup_id}/calendar.ics")
def export_calendar_ics(followup_id: int, current_user: dict = Depends(get_current_user)):
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT f.*, c.name AS contact_name
            FROM followups f
            LEFT JOIN contacts c ON f.contact_id = c.id
            WHERE f.id = ? AND f.user_id = ?
            """,
            (followup_id, current_user["id"]),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Follow-up not found")

    try:
        dt = datetime.fromisoformat(row["due_at"].replace("Z", "+00:00"))
    except ValueError:
        dt = datetime.now(timezone.utc) + timedelta(days=1)

    dt_start = dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dt_end = (dt.astimezone(timezone.utc) + timedelta(minutes=30)).strftime("%Y%m%dT%H%M%SZ")
    summary = row["title"].replace("\n", " ")
    desc = (row["draft_message"] or "").replace("\n", "\\n")

    ics = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//EchoCRM//Voice-to-Action Personal CRM//EN\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:echocrm-followup-{row['id']}@echocrm.app\r\n"
        f"DTSTART:{dt_start}\r\n"
        f"DTEND:{dt_end}\r\n"
        f"SUMMARY:EchoCRM: {summary}\r\n"
        f"DESCRIPTION:{desc}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    return Response(
        content=ics,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="followup-{followup_id}.ics"'},
    )


@router.delete("/{followup_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_followup(followup_id: int, current_user: dict = Depends(get_current_user)):
    with get_connection() as conn:
        cur = conn.execute(
            "DELETE FROM followups WHERE id = ? AND user_id = ?",
            (followup_id, current_user["id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Follow-up not found")
