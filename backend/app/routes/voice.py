import json
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.auth import get_current_user
from app.database import (
    get_connection,
    serialize_contact,
    serialize_followup,
    serialize_interaction,
    utc_now_iso,
)
from app.nlp import parse_voice_transcript, transcribe_audio_if_configured
from app.schemas import VoiceTextRequest

router = APIRouter(prefix="/api/voice", tags=["voice"])


def _persist_parsed_voice_note(user_id: int, parsed: dict) -> dict:
    now = utc_now_iso()
    c_data = parsed["contact"]
    i_data = parsed["interaction"]
    f_data = parsed["followup"]

    with get_connection() as conn:
        # Match existing contact by case-insensitive name (unless generic "New Contact")
        existing = None
        if c_data["name"].strip().lower() != "new contact":
            existing = conn.execute(
                "SELECT * FROM contacts WHERE user_id = ? AND LOWER(name) = LOWER(?)",
                (user_id, c_data["name"].strip()),
            ).fetchone()

        if existing:
            contact_id = existing["id"]
            old_tags = json.loads(existing["tags"] or "[]")
            merged_tags = sorted(set(old_tags) | set(c_data.get("tags") or []))
            merged_notes = (
                f"{existing['notes']}\n\n[{now[:10]}] {c_data.get('notes', '')}".strip()
                if existing["notes"]
                else c_data.get("notes", "")
            )
            conn.execute(
                """
                UPDATE contacts
                SET company = COALESCE(NULLIF(?, ''), company),
                    role = COALESCE(NULLIF(?, ''), role),
                    email = COALESCE(NULLIF(?, ''), email),
                    phone = COALESCE(NULLIF(?, ''), phone),
                    tags = ?,
                    warmth = ?,
                    notes = ?,
                    last_contacted_at = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    c_data.get("company", ""),
                    c_data.get("role", ""),
                    c_data.get("email", ""),
                    c_data.get("phone", ""),
                    json.dumps(merged_tags),
                    c_data.get("warmth", existing["warmth"]),
                    merged_notes,
                    now,
                    now,
                    contact_id,
                ),
            )
            contact_created = False
        else:
            cur = conn.execute(
                """
                INSERT INTO contacts (
                    user_id, name, company, role, email, phone, tags, warmth, notes,
                    last_contacted_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    c_data["name"].strip(),
                    c_data.get("company", ""),
                    c_data.get("role", ""),
                    c_data.get("email", ""),
                    c_data.get("phone", ""),
                    json.dumps(c_data.get("tags") or []),
                    c_data.get("warmth", "warm"),
                    c_data.get("notes", ""),
                    now,
                    now,
                    now,
                ),
            )
            contact_id = cur.lastrowid
            contact_created = True

        i_cur = conn.execute(
            """
            INSERT INTO interactions (user_id, contact_id, channel, summary, raw_transcript, occurred_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                contact_id,
                i_data.get("channel", "voice_note"),
                i_data.get("summary", ""),
                i_data.get("raw_transcript", ""),
                now,
                now,
            ),
        )

        f_cur = conn.execute(
            """
            INSERT INTO followups (
                user_id, contact_id, title, due_at, priority, status,
                draft_subject, draft_message, channel, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                contact_id,
                f_data["title"],
                f_data["due_at"],
                f_data.get("priority", "medium"),
                f_data.get("draft_subject", ""),
                f_data.get("draft_message", ""),
                f_data.get("channel", "email"),
                now,
                now,
            ),
        )

        contact_row = conn.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()
        interaction_row = conn.execute("SELECT * FROM interactions WHERE id = ?", (i_cur.lastrowid,)).fetchone()
        followup_row = conn.execute(
            """
            SELECT f.*, c.name AS contact_name, c.email AS contact_email, c.phone AS contact_phone
            FROM followups f
            LEFT JOIN contacts c ON f.contact_id = c.id
            WHERE f.id = ?
            """,
            (f_cur.lastrowid,),
        ).fetchone()

    return {
        "provider": parsed.get("provider", "local_nlp"),
        "contact_created": contact_created,
        "contact": serialize_contact(contact_row),
        "interaction": serialize_interaction(interaction_row),
        "followup": serialize_followup(followup_row),
    }


@router.post("/process", status_code=status.HTTP_201_CREATED)
async def process_voice_transcript(
    payload: VoiceTextRequest,
    current_user: dict = Depends(get_current_user),
):
    parsed = await parse_voice_transcript(payload.transcript)
    if not payload.auto_save:
        return {"saved": False, "parsed": parsed}
    result = _persist_parsed_voice_note(current_user["id"], parsed)
    return {"saved": True, **result}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def process_voice_audio(
    audio: UploadFile = File(...),
    fallback_transcript: str = Form(default=""),
    current_user: dict = Depends(get_current_user),
):
    audio_bytes = await audio.read()
    transcript = await transcribe_audio_if_configured(audio_bytes, audio.filename or "note.m4a")
    if not transcript:
        transcript = fallback_transcript.strip()
    if not transcript:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio uploaded, but no transcription provider (OPENAI_API_KEY) is configured and no fallback_transcript was provided.",
        )

    parsed = await parse_voice_transcript(transcript)
    result = _persist_parsed_voice_note(current_user["id"], parsed)
    return {"saved": True, "transcript": transcript, **result}
