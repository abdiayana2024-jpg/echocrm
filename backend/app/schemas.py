from typing import Literal
from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    created_at: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Contacts ---
WarmthLevel = Literal["hot", "warm", "cold"]


class ContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    company: str = ""
    role: str = ""
    email: str = ""
    phone: str = ""
    tags: list[str] = Field(default_factory=list)
    warmth: WarmthLevel = "warm"
    notes: str = ""


class ContactUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    company: str | None = None
    role: str | None = None
    email: str | None = None
    phone: str | None = None
    tags: list[str] | None = None
    warmth: WarmthLevel | None = None
    notes: str | None = None


class InteractionCreate(BaseModel):
    channel: str = "voice_note"
    summary: str = Field(min_length=1, max_length=2000)
    raw_transcript: str = ""


# --- Follow-ups ---
PriorityLevel = Literal["high", "medium", "low"]
FollowUpStatus = Literal["pending", "completed", "snoozed"]
ChannelType = Literal["email", "sms", "whatsapp", "call", "linkedin"]


class FollowUpCreate(BaseModel):
    contact_id: int | None = None
    title: str = Field(min_length=1, max_length=300)
    due_at: str
    priority: PriorityLevel = "medium"
    draft_subject: str = ""
    draft_message: str = ""
    channel: ChannelType = "email"


class FollowUpUpdate(BaseModel):
    title: str | None = None
    due_at: str | None = None
    priority: PriorityLevel | None = None
    status: FollowUpStatus | None = None
    draft_subject: str | None = None
    draft_message: str | None = None
    channel: ChannelType | None = None


class SnoozeRequest(BaseModel):
    days: int = Field(default=2, ge=1, le=90)


# --- Voice-to-Action ---
class VoiceTextRequest(BaseModel):
    transcript: str = Field(min_length=3, max_length=4000)
    auto_save: bool = True
