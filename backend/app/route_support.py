import json
import re
import secrets
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.database import STORAGE, get_db, get_owned_or_404, scoped_query
from app.engine import bank_view, batch_summaries, batch_summary_page, batch_view, classify_batch, reconcile_org
from app.models import (
    ApiKey,
    AssistantMessage,
    AuditLog,
    BankTransaction,
    Batch,
    ColumnMappingTemplate,
    ContactRequest,
    DataGap,
    DataSource,
    ImportJob,
    Membership,
    Notification,
    NotificationPreference,
    Order,
    Organization,
    RateCard,
    RecoveryCase,
    RecoveryEvent,
    Refund,
    ReportSchedule,
    SavedFilter,
    SourceFile,
    User,
)
from app.ratelimit import rate_limit
from app.security import Context, get_context, hash_password, make_token, require, verify_password
from app.settings import settings

WRITE_FINANCE = require("owner", "finance", "admin")
WRITE_RECOVERY = require("owner", "finance")
WRITE_ADMIN = require("owner", "admin")


class SignupIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: str
    password: str = Field(min_length=8, max_length=200)
    businessName: str = Field(min_length=2, max_length=200)


class LoginIn(BaseModel):
    email: str
    password: str
    mfaCode: str | None = None


class ForgotIn(BaseModel):
    email: str = Field(max_length=255)


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=100)
    password: str = Field(min_length=8, max_length=200)


class ContactIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: str = Field(max_length=255)
    company: str = Field(min_length=2, max_length=200)
    message: str = Field(min_length=10, max_length=4000)


class OnboardingIn(BaseModel):
    step: int = Field(ge=0, le=4)
    complete: bool = False
    monthlyOrders: str = ""
    codShare: str = ""
    platforms: list[str] = Field(default_factory=list)
    businessName: str = ""


class OrgPatch(BaseModel):
    name: str | None = None
    timezone: str | None = None
    currency: str | None = None
    dateFormat: str | None = None


class InviteIn(BaseModel):
    name: str
    email: str
    role: str


class NoteIn(BaseModel):
    note: str = Field(min_length=1)


class StatusIn(BaseModel):
    status: str


class DraftIn(BaseModel):
    draft: str


class LinkIn(BaseModel):
    batchId: str


class AskIn(BaseModel):
    message: str = Field(min_length=2)
    contextId: str | None = None


class FilterIn(BaseModel):
    name: str
    payload: dict


class ReportScheduleIn(BaseModel):
    reportId: str
    cadence: str
    dateRange: str = "last_30_days"
    recipients: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("recipients")
    @classmethod
    def validate_recipients(cls, recipients: list[str]) -> list[str]:
        cleaned = [value.strip().lower() for value in recipients if value.strip()]
        if any(not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value) for value in cleaned):
            raise ValueError("Enter valid email addresses for report recipients.")
        return list(dict.fromkeys(cleaned))


class RateIn(BaseModel):
    provider: str
    label: str
    feeBps: int
    fixedFeePaise: int
    gstPercent: int
    settlementDays: int
    effectiveFrom: str


class MfaVerifyIn(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


class ApiKeyIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class NotificationPrefsIn(BaseModel):
    emailDelays: bool = True
    emailFailedImports: bool = True
    emailDeadlines: bool = True
    emailReports: bool = True


def paginated_envelope(items: list, total: int, page: int, page_size: int, **extra) -> dict:
    return {
        "items": items,
        "total": total,
        "page": page,
        "pageSize": page_size,
        "hasMore": page * page_size < total,
        **extra,
    }


def iso_date(value: date | str | None) -> str:
    if value is None:
        return ""
    return value.isoformat() if isinstance(value, date) else str(value)


def audit(db: Session, ctx: Context, action: str, summary: str, reference: str = "") -> None:
    db.add(
        AuditLog(
            org_id=ctx.org.id,
            actor=ctx.user.name,
            role=ctx.role,
            action=action,
            summary=summary,
            reference=reference,
        )
    )


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Enter a valid work email.")
    return email


def user_payload(user: User, member: Membership, org: Organization, token: str | None = None) -> dict:
    return {
        "token": token,
        "user": {"id": user.id, "name": user.name, "email": user.email, "mfaEnabled": user.mfa_enabled},
        "role": member.role,
        "organization": {
            "id": org.id,
            "name": org.name,
            "timezone": org.timezone,
            "currency": org.currency,
            "dateFormat": org.date_format,
            "onboardingComplete": org.onboarding_complete,
            "onboardingStep": org.onboarding_step,
        },
    }


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        "rt_session",
        token,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        max_age=settings.jwt_ttl_minutes * 60,
        path="/api/v1",
    )


def _parse_range(start: str | None, end: str | None) -> tuple[str, str]:
    today = date.today()
    finish = end or today.isoformat()
    begin = start or (today - timedelta(days=90)).isoformat()
    return begin, finish


def _batch_rows(db: Session, org_id: str) -> list[dict]:
    return batch_summaries(db, org_id)


def _case_summary(item: RecoveryCase) -> dict:
    return {
        "id": item.id,
        "caseCode": item.case_code,
        "amountPaise": item.amount_paise,
        "issueType": item.issue_type,
        "counterparty": item.counterparty,
        "deadline": iso_date(item.deadline),
        "status": item.status,
        "owner": item.owner_name,
        "orderNumbers": item.order_numbers,
        "batchId": item.batch_id,
    }


def _own_case(db: Session, ctx: Context, case_id: str) -> RecoveryCase:
    return get_owned_or_404(db, RecoveryCase, case_id, ctx.org.id, "That case is not in this workspace.")


ALLOWED_STATUS = {
    "found",
    "ready_for_review",
    "approved",
    "submitted",
    "awaiting_response",
    "recovered",
    "rejected",
    "written_off",
    "more_information",
    "not_yet_due",
    "legitimate_variance",
    "under_review",
}


def _report_rows(db: Session, org_id: str, report_id: str) -> list[dict]:
    from app.present import inr

    if report_id in {"weekly", "reconciliation", "cod", "prepaid", "deductions"}:
        rows = _batch_rows(db, org_id)
        if report_id == "cod":
            rows = [row for row in rows if row["flow"] == "cod"]
        if report_id == "prepaid":
            rows = [row for row in rows if row["flow"] == "prepaid"]
        return [
            {
                "batch": row["batchCode"],
                "provider": row["provider"],
                "date": row["batchDate"],
                "expected": inr(row["expectedPaise"]),
                "source_reported": inr(row["sourcePaise"]),
                "bank": inr(row["bankPaise"]),
                "difference": inr(row["expectedVsBankPaise"]),
                "status": row["status"],
            }
            for row in rows
        ]
    if report_id == "refunds":
        return [
            {
                "refund": item.refund_code,
                "order": item.order_number,
                "date": iso_date(item.refund_date),
                "amount": inr(item.amount_paise),
                "issue": item.issue or "none",
                "status": item.payment_status,
            }
            for item in scoped_query(db, Refund, org_id).all()
        ]
    if report_id == "recovery":
        return [
            {
                "case": item.case_code,
                "date": iso_date(item.deadline),
                "amount": inr(item.amount_paise),
                "status": item.status,
                "counterparty": item.counterparty,
            }
            for item in scoped_query(db, RecoveryCase, org_id).all()
        ]
    if report_id == "unmatched":
        return [
            {
                "date": iso_date(item.txn_date),
                "amount": inr(item.amount_paise),
                "utr": item.utr,
                "description": item.description,
                "confidence": item.confidence,
            }
            for item in scoped_query(db, BankTransaction, org_id).filter(BankTransaction.batch_id.is_(None)).all()
        ]
    raise HTTPException(status_code=404, detail="Unknown report.")


def _filter_report_range(rows: list[dict], start: str | None, end: str | None) -> list[dict]:
    if not start and not end:
        return rows
    return [
        row for row in rows
        if row.get("date") and (not start or row["date"] >= start) and (not end or row["date"] <= end)
    ]


__all__ = [name for name in globals() if not name.startswith("_")] + [
    "_parse_range",
    "_batch_rows",
    "_case_summary",
    "_own_case",
    "_report_rows",
    "_filter_report_range",
]
