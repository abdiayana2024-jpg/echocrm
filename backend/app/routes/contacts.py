import json
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_user
from app.database import (
    get_connection,
    serialize_contact,
    serialize_followup,
    serialize_interaction,
    utc_now_iso,
)
from app.schemas import ContactCreate, ContactUpdate, InteractionCreate

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


@router.get("")
def list_contacts(
    q: str = Query(default="", description="Search by name, company, role, or notes"),
    warmth: str = Query(default=""),
    tag: str = Query(default=""),
    current_user: dict = Depends(get_current_user),
):
    sql = "SELECT * FROM contacts WHERE user_id = ?"
    params: list = [current_user["id"]]

    if warmth in {"hot", "warm", "cold"}:
        sql += " AND warmth = ?"
        params.append(warmth)

    if q.strip():
        like = f"%{q.strip().lower()}%"
        sql += " AND (LOWER(name) LIKE ? OR LOWER(company) LIKE ? OR LOWER(role) LIKE ? OR LOWER(notes) LIKE ?)"
        params.extend([like, like, like, like])

    if tag.strip():
        sql += " AND LOWER(tags) LIKE ?"
        params.append(f'%"{tag.strip().lower()}"%')

    sql += " ORDER BY COALESCE(last_contacted_at, updated_at) DESC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()

    return {"items": [serialize_contact(r) for r in rows]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_contact(payload: ContactCreate, current_user: dict = Depends(get_current_user)):
    now = utc_now_iso()
    clean_tags = sorted({t.strip().lower() for t in payload.tags if t.strip()})
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO contacts (
                user_id, name, company, role, email, phone, tags, warmth, notes,
                last_contacted_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                current_user["id"],
                payload.name.strip(),
                payload.company.strip(),
                payload.role.strip(),
                payload.email.strip(),
                payload.phone.strip(),
                json.dumps(clean_tags),
                payload.warmth,
                payload.notes.strip(),
                now,
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM contacts WHERE id = ?", (cur.lastrowid,)).fetchone()
    return serialize_contact(row)


@router.get("/{contact_id}")
def get_contact_detail(contact_id: int, current_user: dict = Depends(get_current_user)):
    with get_connection() as conn:
        contact_row = conn.execute(
            "SELECT * FROM contacts WHERE id = ? AND user_id = ?",
            (contact_id, current_user["id"]),
        ).fetchone()
        if not contact_row:
            raise HTTPException(status_code=404, detail="Contact not found")

        interactions = conn.execute(
            "SELECT * FROM interactions WHERE contact_id = ? AND user_id = ? ORDER BY occurred_at DESC",
            (contact_id, current_user["id"]),
        ).fetchall()

        followups = conn.execute(
            """
            SELECT f.*, c.name AS contact_name, c.email AS contact_email, c.phone AS contact_phone
            FROM followups f
            LEFT JOIN contacts c ON f.contact_id = c.id
            WHERE f.contact_id = ? AND f.user_id = ?
            ORDER BY f.due_at ASC
            """,
            (contact_id, current_user["id"]),
        ).fetchall()

    return {
        "contact": serialize_contact(contact_row),
        "interactions": [serialize_interaction(r) for r in interactions],
        "followups": [serialize_followup(r) for r in followups],
    }


@router.patch("/{contact_id}")
def update_contact(
    contact_id: int,
    payload: ContactUpdate,
    current_user: dict = Depends(get_current_user),
):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM contacts WHERE id = ? AND user_id = ?",
            (contact_id, current_user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Contact not found")

        updates = payload.model_dump(exclude_unset=True)
        if "tags" in updates and updates["tags"] is not None:
            updates["tags"] = json.dumps(sorted({t.strip().lower() for t in updates["tags"] if t.strip()}))

        if updates:
            updates["updated_at"] = utc_now_iso()
            set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
            values = list(updates.values()) + [contact_id, current_user["id"]]
            conn.execute(
                f"UPDATE contacts SET {set_clause} WHERE id = ? AND user_id = ?",
                values,
            )

        updated = conn.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()
    return serialize_contact(updated)


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(contact_id: int, current_user: dict = Depends(get_current_user)):
    with get_connection() as conn:
        cur = conn.execute(
            "DELETE FROM contacts WHERE id = ? AND user_id = ?",
            (contact_id, current_user["id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Contact not found")


@router.post("/{contact_id}/interactions", status_code=status.HTTP_201_CREATED)
def add_interaction(
    contact_id: int,
    payload: InteractionCreate,
    current_user: dict = Depends(get_current_user),
):
    now = utc_now_iso()
    with get_connection() as conn:
        exists = conn.execute(
            "SELECT id FROM contacts WHERE id = ? AND user_id = ?",
            (contact_id, current_user["id"]),
        ).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Contact not found")

        cur = conn.execute(
            """
            INSERT INTO interactions (user_id, contact_id, channel, summary, raw_transcript, occurred_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                current_user["id"],
                contact_id,
                payload.channel,
                payload.summary.strip(),
                payload.raw_transcript.strip(),
                now,
                now,
            ),
        )
        conn.execute(
            "UPDATE contacts SET last_contacted_at = ?, updated_at = ? WHERE id = ?",
            (now, now, contact_id),
        )
        row = conn.execute("SELECT * FROM interactions WHERE id = ?", (cur.lastrowid,)).fetchone()
    return serialize_interaction(row)
