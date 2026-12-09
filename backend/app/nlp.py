from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import get_settings

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

TAG_KEYWORDS = {
    "investor": "investor",
    "vc": "investor",
    "angel": "investor",
    "client": "client",
    "lead": "lead",
    "prospect": "lead",
    "shopify": "shopify",
    "saas": "saas",
    "ai": "ai",
    "design": "design",
    "agency": "agency",
    "founder": "founder",
    "ceo": "founder",
    "cto": "engineering",
    "conference": "conference",
    "meetup": "meetup",
    "coffee": "networking",
    "referral": "referral",
    "partner": "partnership",
    "partnership": "partnership",
    "podcast": "media",
    "hiring": "hiring",
    "freelance": "freelance",
}


def _next_weekday(now: datetime, target_weekday: int, force_next_week: bool = False) -> datetime:
    days_ahead = (target_weekday - now.weekday()) % 7
    if days_ahead == 0 or force_next_week:
        days_ahead = days_ahead + 7 if days_ahead < 7 else days_ahead
        if days_ahead > 7 and not force_next_week:
            days_ahead -= 7
    return (now + timedelta(days=days_ahead)).replace(hour=9, minute=0, second=0, microsecond=0)


def _extract_due_date(text: str, now: datetime) -> str:
    lower = text.lower()

    if re.search(r"\btoday\b|\btonight\b|\bthis afternoon\b", lower):
        due = now.replace(hour=17, minute=0, second=0, microsecond=0)
        if due <= now:
            due = now + timedelta(hours=2)
        return due.replace(microsecond=0).isoformat()

    if re.search(r"\btomorrow\b", lower):
        return (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0).isoformat()

    m_days = re.search(r"\bin\s+(\d+)\s+days?\b", lower)
    if m_days:
        days = max(1, min(int(m_days.group(1)), 180))
        return (now + timedelta(days=days)).replace(hour=9, minute=0, second=0, microsecond=0).isoformat()

    m_weeks = re.search(r"\bin\s+(\d+)\s+weeks?\b", lower)
    if m_weeks:
        weeks = max(1, min(int(m_weeks.group(1)), 52))
        return (now + timedelta(weeks=weeks)).replace(hour=9, minute=0, second=0, microsecond=0).isoformat()

    m_wd = re.search(
        r"\b(next|this|on)?\s*(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        lower,
    )
    if m_wd:
        modifier = m_wd.group(1) or ""
        wd = WEEKDAYS[m_wd.group(2)]
        due = _next_weekday(now, wd, force_next_week=(modifier == "next"))
        return due.isoformat()

    if re.search(r"\bnext\s+week\b", lower):
        return (now + timedelta(days=7)).replace(hour=9, minute=0, second=0, microsecond=0).isoformat()

    if re.search(r"\bnext\s+month\b", lower):
        return (now + timedelta(days=30)).replace(hour=9, minute=0, second=0, microsecond=0).isoformat()

    # Default: 2 days from now at 09:00 UTC
    return (now + timedelta(days=2)).replace(hour=9, minute=0, second=0, microsecond=0).isoformat()


def _extract_name(text: str) -> str:
    patterns = [
        r"(?i:met|spoke(?:\s+with|\s+to)?|talked(?:\s+with|\s+to)?|called|chatted\s+with|coffee\s+with|lunch\s+with|dinner\s+with|meeting\s+with|call\s+with|follow(?:ed)?\s+up\s+with|emailed|texted|messaged|introduced\s+to)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
        r"(?i:with|to)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?i:from|at|who|about|on|,)",
        r"^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?i:from|at|is|runs|wants|needs)",
    ]
    stopwords = {
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
        "Today", "Tomorrow", "Next", "This", "Just", "Remind", "Send", "Follow",
    }
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            candidate = match.group(1).strip()
            parts = [p for p in candidate.split() if p not in stopwords]
            if parts:
                return " ".join(parts)
    return "New Contact"


def _extract_company_and_role(text: str) -> tuple[str, str]:
    company = ""
    role = ""

    role_patterns = [
        r"\b(founder|co-founder|ceo|cto|cfo|vp\s+of\s+[a-z]+|head\s+of\s+[a-z]+|director\s+of\s+[a-z]+|product\s+manager|designer|developer|engineer|consultant|recruiter|investor|partner)\b"
    ]
    for rp in role_patterns:
        m = re.search(rp, text, flags=re.IGNORECASE)
        if m:
            role = m.group(1).strip().title()
            if role.lower() in {"ceo", "cto", "cfo"}:
                role = role.upper()
            break

    company_patterns = [
        r"(?:from|at|founded|runs|running)\s+(?:a\s+|an\s+|the\s+)?([A-Z][A-Za-z0-9&\.\-]*(?:\s+[A-Z][A-Za-z0-9&\.\-]*)?)",
    ]
    ignored_places = {
        "Conference", "Meetup", "Event", "Coffee", "Lunch", "Dinner", "Monday",
        "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    }
    for cp in company_patterns:
        m = re.search(cp, text)
        if m:
            cand = m.group(1).strip().rstrip(".,")
            if cand and cand not in ignored_places:
                company = cand
                break

    return company, role


def _extract_action_title(text: str, contact_name: str) -> str:
    patterns = [
        r"remind\s+me\s+to\s+([^.;!\n]+)",
        r"follow\s+up\s+(?:with\s+[A-Za-z\s]+?\s+)?(?:to|about|with)\s+([^.;!\n]+)",
        r"(?:need\s+to|should|gotta|must|will)\s+(send|share|email|call|text|schedule|book|intro|introduce|deliver|pitch|quote)\s+([^.;!\n]+)",
        r"(send|share|email|call|text|schedule)\s+([^.;!\n]+)",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            phrase = " ".join(g.strip() for g in m.groups() if g).strip()
            # Trim trailing relative date phrases for a cleaner task title
            phrase = re.sub(
                r"\b(?:by|on|before)?\s*(?:today|tomorrow|next\s+\w+|this\s+\w+|in\s+\d+\s+(?:days?|weeks?))\b\s*$",
                "",
                phrase,
                flags=re.IGNORECASE,
            ).strip(" ,.-")
            if len(phrase) >= 4:
                return phrase[0].upper() + phrase[1:]
    return f"Follow up with {contact_name}"


def _extract_channel(text: str) -> str:
    lower = text.lower()
    if "whatsapp" in lower:
        return "whatsapp"
    if "linkedin" in lower:
        return "linkedin"
    if re.search(r"\b(text|sms)\b", lower):
        return "sms"
    if re.search(r"\b(call|phone|ring)\b", lower):
        return "call"
    return "email"


def _extract_warmth_and_priority(text: str) -> tuple[str, str]:
    lower = text.lower()
    hot_signals = ("urgent", "asap", "ready", "proposal", "quote", "pricing", "budget", "interested", "deal", "contract", "demo")
    cold_signals = ("not right now", "maybe later", "cold", "next quarter", "no rush", "pass")
    if any(s in lower for s in hot_signals):
        return "hot", "high"
    if any(s in lower for s in cold_signals):
        return "cold", "low"
    return "warm", "medium"


def _build_draft(contact_name: str, company: str, action_title: str, transcript: str) -> tuple[str, str]:
    first_name = contact_name.split()[0] if contact_name and contact_name != "New Contact" else "there"
    subject = f"Great connecting, {first_name} — {action_title[:60]}"
    if company:
        intro = f"Hi {first_name},\n\nIt was great connecting with you and learning more about what you're building at {company}."
    else:
        intro = f"Hi {first_name},\n\nIt was great connecting with you recently!"

    action_lower = action_title[0].lower() + action_title[1:] if action_title else "follow up"
    body = (
        f"{intro}\n\n"
        f"As promised, I'm following up to {action_lower}. "
        f"Let me know a good time to connect or if you need anything else on my end.\n\n"
        f"Best regards,"
    )
    return subject, body


def parse_transcript_local(transcript: str, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    clean_text = " ".join(transcript.strip().split())

    name = _extract_name(clean_text)
    company, role = _extract_company_and_role(clean_text)

    email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", clean_text)
    email = email_match.group(0) if email_match else ""

    phone_match = re.search(r"(\+?\d[\d\s\-\(\)]{7,}\d)", clean_text)
    phone = phone_match.group(1).strip() if phone_match else ""

    lower = clean_text.lower()
    tags = sorted({tag for kw, tag in TAG_KEYWORDS.items() if re.search(rf"\b{re.escape(kw)}\b", lower)})

    warmth, priority = _extract_warmth_and_priority(clean_text)
    due_at = _extract_due_date(clean_text, now)
    action_title = _extract_action_title(clean_text, name)
    channel = _extract_channel(clean_text)
    draft_subject, draft_message = _build_draft(name, company, action_title, clean_text)

    return {
        "provider": "local_nlp",
        "contact": {
            "name": name,
            "company": company,
            "role": role,
            "email": email,
            "phone": phone,
            "tags": tags,
            "warmth": warmth,
            "notes": clean_text,
        },
        "interaction": {
            "channel": "voice_note",
            "summary": clean_text[:280],
            "raw_transcript": clean_text,
        },
        "followup": {
            "title": action_title,
            "due_at": due_at,
            "priority": priority,
            "channel": channel,
            "draft_subject": draft_subject,
            "draft_message": draft_message,
        },
    }


async def _parse_with_openai(transcript: str, now: datetime, api_key: str, model: str) -> dict[str, Any] | None:
    system_prompt = (
        f"You are an AI assistant for a Voice-to-Action Personal CRM. Current UTC time is {now.isoformat()}.\n"
        "Extract structured CRM data from the user's voice note transcript and return ONLY valid JSON with keys:\n"
        "contact: {name, company, role, email, phone, tags (string[]), warmth ('hot'|'warm'|'cold'), notes}\n"
        "interaction: {channel: 'voice_note', summary, raw_transcript}\n"
        "followup: {title, due_at (ISO-8601 UTC), priority ('high'|'medium'|'low'), channel ('email'|'sms'|'whatsapp'|'call'|'linkedin'), draft_subject, draft_message}"
    )
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": transcript},
                ],
                "temperature": 0.2,
            },
        )
        if resp.status_code != 200:
            return None
        content = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        parsed["provider"] = f"openai:{model}"
        return parsed


async def transcribe_audio_if_configured(audio_bytes: bytes, filename: str) -> str | None:
    settings = get_settings()
    if not settings.openai_api_key:
        return None
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
            data={"model": "whisper-1"},
            files={"file": (filename or "voice_note.m4a", audio_bytes, "audio/m4a")},
        )
        if resp.status_code == 200:
            return resp.json().get("text", "").strip()
    return None


async def parse_voice_transcript(transcript: str) -> dict[str, Any]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    if settings.openai_api_key:
        try:
            ai_result = await _parse_with_openai(
                transcript, now, settings.openai_api_key, settings.openai_model
            )
            if ai_result and "contact" in ai_result and "followup" in ai_result:
                return ai_result
        except Exception:
            pass
    return parse_transcript_local(transcript, now=now)
