from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.database import Base


def nid(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def coerce_date(value: date | datetime | str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value.strip()[:10])
    raise ValueError(f"Unsupported date value: {value!r}")


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("org"))
    name: Mapped[str] = mapped_column(String(200))
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    date_format: Mapped[str] = mapped_column(String(32), default="dd MMM yyyy")
    onboarding_step: Mapped[int] = mapped_column(Integer, default=0)
    onboarding_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    monthly_orders: Mapped[str] = mapped_column(String(40), default="")
    cod_share: Mapped[str] = mapped_column(String(40), default="")
    platforms: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("usr"))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(200))
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verify_token: Mapped[str | None] = mapped_column(String(80), nullable=True)
    verify_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reset_token: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reset_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Membership(Base):
    __tablename__ = "organization_members"
    __table_args__ = (UniqueConstraint("org_id", "user_id"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("mem"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(32), default="owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    user: Mapped[User] = relationship()


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("src"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    provider: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(32), default="disconnected")
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    read_only: Mapped[bool] = mapped_column(Boolean, default=True)
    credentials_ciphertext: Mapped[str | None] = mapped_column(Text, nullable=True)
    credentials_hint: Mapped[str] = mapped_column(String(32), default="")


class SourceFile(Base):
    __tablename__ = "source_files"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("file"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(500))
    content_type: Mapped[str] = mapped_column(String(120), default="text/csv")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    file_hash: Mapped[str] = mapped_column(String(64), default="", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ColumnMappingTemplate(Base):
    __tablename__ = "column_mappings"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("map"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    import_type: Mapped[str] = mapped_column(String(24))
    provider_hint: Mapped[str] = mapped_column(String(40), default="default")
    version: Mapped[int] = mapped_column(Integer, default=1)
    mapping_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ImportJob(Base):
    __tablename__ = "import_jobs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("job"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    file_id: Mapped[str | None] = mapped_column(ForeignKey("source_files.id"), nullable=True)
    import_type: Mapped[str] = mapped_column(String(24), default="orders")
    status: Mapped[str] = mapped_column(String(40), default="queued")
    detected_source: Mapped[str] = mapped_column(String(80), default="")
    mapping_json: Mapped[str] = mapped_column(Text, default="{}")
    message: Mapped[str] = mapped_column(Text, default="")
    rows_read: Mapped[int] = mapped_column(Integer, default=0)
    rows_saved: Mapped[int] = mapped_column(Integer, default=0)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (Index("ix_orders_org_batch", "org_id", "batch_id"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ord"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("batches.id"), nullable=True, index=True)
    order_number: Mapped[str] = mapped_column(String(64), index=True)
    order_date: Mapped[date] = mapped_column(Date, index=True)
    city: Mapped[str] = mapped_column(String(80), default="")
    sku: Mapped[str] = mapped_column(String(160), default="")
    payment_type: Mapped[str] = mapped_column(String(16))
    provider: Mapped[str] = mapped_column(String(40))
    courier: Mapped[str] = mapped_column(String(40), default="")
    awb: Mapped[str] = mapped_column(String(64), default="", index=True)
    payment_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    gross_paise: Mapped[int] = mapped_column(BigInteger)
    fee_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    gst_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    expected_net_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    issue_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    reason: Mapped[str] = mapped_column(String(64), default="")
    fulfillment: Mapped[str] = mapped_column(String(32), default="delivered")
    source_file: Mapped[str] = mapped_column(String(200), default="demo-seed")
    source_row: Mapped[str] = mapped_column(String(40), default="")

    @validates("order_date")
    def _validate_order_date(self, _key: str, value: date | datetime | str) -> date:
        return coerce_date(value)


class Batch(Base):
    __tablename__ = "batches"
    __table_args__ = (Index("ix_batches_org_date", "org_id", "batch_date"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("bat"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    batch_code: Mapped[str] = mapped_column(String(64), index=True)
    flow: Mapped[str] = mapped_column(String(16))
    provider: Mapped[str] = mapped_column(String(40), index=True)
    batch_date: Mapped[date] = mapped_column(Date, index=True)
    due_date: Mapped[date] = mapped_column(Date)
    utr: Mapped[str] = mapped_column(String(64), default="", index=True)
    source_net_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    source_fee_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    source_extra_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    missing_data: Mapped[bool] = mapped_column(Boolean, default=False)
    missing_note: Mapped[str] = mapped_column(Text, default="")
    legitimate: Mapped[bool] = mapped_column(Boolean, default=False)
    orders: Mapped[list[Order]] = relationship(foreign_keys=[Order.batch_id], viewonly=True)

    @validates("batch_date", "due_date")
    def _validate_dates(self, _key: str, value: date | datetime | str) -> date:
        return coerce_date(value)


class BankTransaction(Base):
    __tablename__ = "bank_transactions"
    __table_args__ = (Index("ix_bank_org_batch", "org_id", "batch_id"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("bnk"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("batches.id"), nullable=True, index=True)
    txn_date: Mapped[date] = mapped_column(Date, index=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    utr: Mapped[str] = mapped_column(String(64), default="", index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    bank_name: Mapped[str] = mapped_column(String(80), default="HDFC Bank")
    direction: Mapped[str] = mapped_column(String(16), default="credit")
    match_rule: Mapped[str] = mapped_column(String(48), default="UNMATCHED")
    confidence: Mapped[int] = mapped_column(Integer, default=0)
    suggested_provider: Mapped[str] = mapped_column(String(40), default="")
    review_status: Mapped[str] = mapped_column(String(32), default="unreviewed")
    source_file: Mapped[str] = mapped_column(String(200), default="demo-seed")
    confirmed: Mapped[bool] = mapped_column(Boolean, default=True)

    @validates("txn_date")
    def _validate_txn_date(self, _key: str, value: date | datetime | str) -> date:
        return coerce_date(value)


class Refund(Base):
    __tablename__ = "refunds"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ref"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    refund_code: Mapped[str] = mapped_column(String(64), index=True)
    order_number: Mapped[str] = mapped_column(String(64), index=True)
    provider: Mapped[str] = mapped_column(String(40))
    payment_type: Mapped[str] = mapped_column(String(16))
    refund_date: Mapped[date] = mapped_column(Date)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    expected_paise: Mapped[int] = mapped_column(BigInteger)
    return_status: Mapped[str] = mapped_column(String(40), default="not_received")
    payment_status: Mapped[str] = mapped_column(String(32), default="completed")
    issue: Mapped[str] = mapped_column(String(48), default="")
    city: Mapped[str] = mapped_column(String(80), default="")
    courier: Mapped[str] = mapped_column(String(40), default="")
    note: Mapped[str] = mapped_column(Text, default="")

    @validates("refund_date")
    def _validate_refund_date(self, _key: str, value: date | datetime | str) -> date:
        return coerce_date(value)


class RecoveryCase(Base):
    __tablename__ = "recovery_cases"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("case"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    case_code: Mapped[str] = mapped_column(String(64), index=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("batches.id"), nullable=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    issue_type: Mapped[str] = mapped_column(String(64))
    counterparty: Mapped[str] = mapped_column(String(80))
    deadline: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(40), default="found")
    owner_name: Mapped[str] = mapped_column(String(120), default="Unassigned")
    order_numbers: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[str] = mapped_column(Text, default="[]")
    draft: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    approved_for_send: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    @validates("deadline")
    def _validate_deadline(self, _key: str, value: date | datetime | str) -> date:
        return coerce_date(value)


class RecoveryEvent(Base):
    __tablename__ = "recovery_events"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("evt"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("recovery_cases.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    actor: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(Text)


class RateCard(Base):
    __tablename__ = "rate_cards"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rate"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    provider: Mapped[str] = mapped_column(String(40))
    label: Mapped[str] = mapped_column(String(120))
    fee_bps: Mapped[int] = mapped_column(Integer, default=0)
    fixed_fee_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    gst_percent: Mapped[int] = mapped_column(Integer, default=18)
    settlement_days: Mapped[int] = mapped_column(Integer, default=3)
    effective_from: Mapped[date] = mapped_column(Date)
    version: Mapped[int] = mapped_column(Integer, default=1)

    @validates("effective_from")
    def _validate_effective_from(self, _key: str, value: date | datetime | str) -> date:
        return coerce_date(value)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ntf"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    href: Mapped[str] = mapped_column(String(200), default="/app")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    read: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("aud"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    actor: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(40))
    action: Mapped[str] = mapped_column(String(64))
    summary: Mapped[str] = mapped_column(Text)
    reference: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SavedFilter(Base):
    __tablename__ = "saved_filters"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("flt"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(120))
    payload: Mapped[str] = mapped_column(Text, default="{}")


class ReportSchedule(Base):
    __tablename__ = "report_schedules"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rptsch"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    report_id: Mapped[str] = mapped_column(String(40))
    cadence: Mapped[str] = mapped_column(String(16))
    date_range: Mapped[str] = mapped_column(String(32), default="last_30_days")
    recipients: Mapped[str] = mapped_column(Text, default="[]")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    next_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[str] = mapped_column(String(24), default="scheduled")
    last_delivery_status: Mapped[str] = mapped_column(String(32), default="not_configured")
    last_export_path: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DataGap(Base):
    __tablename__ = "data_gaps"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("gap"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    severity: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(200))
    impact: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)


class ContactRequest(Base):
    __tablename__ = "contact_requests"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("lead"))
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(255))
    company: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("msg"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    payload: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("key"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    key_prefix: Mapped[str] = mapped_column(String(20))
    key_hash: Mapped[str] = mapped_column(String(128))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"
    __table_args__ = (UniqueConstraint("org_id", "user_id"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("npref"))
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    email_delays: Mapped[bool] = mapped_column(Boolean, default=True)
    email_failed_imports: Mapped[bool] = mapped_column(Boolean, default=True)
    email_deadlines: Mapped[bool] = mapped_column(Boolean, default=True)
    email_reports: Mapped[bool] = mapped_column(Boolean, default=True)
