"""Pydantic data models for SmartDesk AI.

Keep field names and types in sync with that 
document; it is the source of truth for entity shape.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, EmailStr, Field


class Category(str, Enum):
    IT = "IT"
    HR = "HR"


class Priority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class Intent(str, Enum):
    KB_QUERY = "kb_query"
    TICKET_CREATION = "ticket_creation"
    TICKET_STATUS = "ticket_status"


class AuditAction(str, Enum):
    KB_ANSWER = "kb_answer"
    TICKET_CREATED = "ticket_created"
    TICKET_STATUS_LOOKUP = "ticket_status_lookup"
    ESCALATION = "escalation"


class Employee(BaseModel):
    """`email` MUST be well-formed and match ORG_EMAIL_DOMAIN."""

    email: EmailStr
    verified: bool = False
    verified_at: datetime | None = None


class VerificationCode(BaseModel):
    """A one-time code confirming ownership of `email`."""

    code_hash: str
    email: EmailStr
    created_at: datetime
    expires_at: datetime
    used: bool = False
    attempt_count: int = 0


class KnowledgeBaseArticle(BaseModel):
    """Approved IT/HR reference content used as the source for answered questions."""

    id: str
    title: str
    body: str
    category: Category
    subcategory: str | None = None
    last_updated: date


class SupportTicket(BaseModel):
    """Mirrors a Jira issue."""

    jira_key: str | None = None
    requester_email: EmailStr
    category: Category
    summary: str
    description: str
    priority: Priority
    status: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ConversationTurn(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class Conversation(BaseModel):
    session_id: str
    employee_email: EmailStr | None = None
    turns: list[ConversationTurn] = Field(default_factory=list)
    active_intent: Intent | None = None


class ConversationMemorySummary(BaseModel):
    """Long-term, cross-session context per employee."""

    employee_email: EmailStr
    summary: str
    updated_at: datetime


class SemanticCacheEntry(BaseModel):
    """Cached answer for a previously-asked, semantically similar question."""

    query_embedding: list[float]
    answer: str
    sources: list[str]
    category: Category
    created_at: datetime


class AuditLogEntry(BaseModel):
    """Immutable record of every action the agent takes."""

    timestamp: datetime
    requesting_email: str
    action: AuditAction
    target: str
    outcome: str
