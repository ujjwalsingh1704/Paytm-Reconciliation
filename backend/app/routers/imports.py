import hashlib

from fastapi import APIRouter, Form

from app.route_support import *



router = APIRouter(tags=["Data sources and imports"])


class RazorpayCredentialsIn(BaseModel):
    keyId: str = Field(min_length=8, max_length=120)
    keySecret: str = Field(min_length=8, max_length=200)

IMPORT_FIELDS = {
    "orders": {
        "order_number": ("order_number", "order id", "order_id", "name", "order"),
        "amount": ("amount", "gross", "gross_amount", "order_amount", "total"),
        "payment_type": ("payment_type", "payment type", "type", "payment method"),
        "order_date": ("order_date", "date", "created at", "created_at"),
        "city": ("city", "shipping city"),
        "sku": ("sku", "product", "product name"),
        "provider": ("provider", "gateway", "payment gateway"),
        "courier": ("courier", "shipping provider"),
        "awb": ("awb", "awb_number", "tracking number"),
        "payment_id": ("payment_id", "transaction id", "payment reference"),
        "fulfillment": ("fulfillment", "fulfillment status", "delivery status"),
    },
    "settlements": {
        "batch_code": ("batch_code", "settlement id", "settlement_id", "payout id", "payout reference"),
        "order_number": ("order_number", "order id", "order_id", "order reference"),
        "net_amount": ("net_amount", "net", "settlement amount", "payout amount", "amount"),
        "flow": ("flow", "payment type", "channel", "cod/prepaid"),
        "provider": ("provider", "gateway", "payment provider"),
        "batch_date": ("batch_date", "settlement date", "payout date", "date"),
        "due_date": ("due_date", "expected date", "due date"),
        "utr": ("utr", "utr number", "bank reference"),
        "fees": ("fees", "fee", "total fees", "charges"),
        "deductions": ("deductions", "adjustments", "other deductions"),
    },
    "bank": {
        "txn_date": ("txn_date", "transaction date", "date", "value date"),
        "amount": ("amount", "credit", "credit amount", "transaction amount"),
        "description": ("description", "narration", "details", "remarks"),
        "utr": ("utr", "utr number", "reference", "transaction id"),
        "bank_name": ("bank_name", "bank", "account"),
        "direction": ("direction", "type", "dr/cr", "debit/credit"),
    },
    "refunds": {
        "refund_code": ("refund_code", "refund id", "refund_id", "refund"),
        "order_number": ("order_number", "order id", "order_id", "order"),
        "amount": ("amount", "refund amount", "refund_amount"),
        "expected_amount": ("expected_amount", "expected"),
        "provider": ("provider", "gateway"),
        "payment_type": ("payment_type", "flow", "channel"),
        "refund_date": ("refund_date", "date", "created_at"),
        "return_status": ("return_status", "return status"),
        "payment_status": ("payment_status", "payment status", "status"),
        "city": ("city",),
        "courier": ("courier",),
        "note": ("note", "notes", "reason"),
    },
}


@router.post("/uploads/preview")
async def preview_upload(
    file: UploadFile = File(...),
    kind: str = Form(default="orders"),
    ctx: Context = Depends(WRITE_FINANCE),
    db: Session = Depends(get_db),
):
    raw = await file.read(settings.max_upload_mb * 1_000_000 + 1)
    if len(raw) > settings.max_upload_mb * 1_000_000:
        raise HTTPException(status_code=413, detail=f"Files larger than {settings.max_upload_mb} MB are not accepted.")
    name = (file.filename or "upload.csv").replace("\\", "/").split("/")[-1]
    suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    try:
        from app.pipeline import preview_import

        headers, rows = preview_import(raw, suffix)
    except Exception as exc:  # noqa: BLE001 — parser errors are presented without implementation details
        raise HTTPException(status_code=400, detail="We couldn’t preview this file. Check that it is a CSV or Excel file with a header row.") from exc
    if kind not in IMPORT_FIELDS:
        raise HTTPException(status_code=400, detail="Choose orders, settlements, bank transactions, or refunds.")
    suggestions = {}
    for field, aliases in IMPORT_FIELDS[kind].items():
        suggestions[field] = next((header for header in headers if header in aliases), "")
    saved_version = 0
    latest_map = (
        scoped_query(db, ColumnMappingTemplate, ctx.org.id)
        .filter(ColumnMappingTemplate.import_type == kind)
        .order_by(ColumnMappingTemplate.version.desc())
        .first()
    )
    if latest_map is not None:
        saved_version = latest_map.version
        try:
            saved_dict = json.loads(latest_map.mapping_json or "{}")
            for field, col in saved_dict.items():
                if field in IMPORT_FIELDS[kind] and isinstance(col, str) and col in headers:
                    suggestions[field] = col
        except (TypeError, json.JSONDecodeError):
            pass
    return {"filename": name, "headers": headers, "sample": rows, "suggestedMapping": suggestions, "savedMappingVersion": saved_version}



def _compute_document_coverage(db: Session, org_id: str) -> dict:
    orders_count = scoped_query(db, Order, org_id).count()
    prepaid_batches = scoped_query(db, Batch, org_id).filter(Batch.flow == "prepaid").count()
    cod_batches = scoped_query(db, Batch, org_id).filter(Batch.flow == "cod").count()
    bank_count = scoped_query(db, BankTransaction, org_id).filter(BankTransaction.direction == "credit").count()
    refunds_count = scoped_query(db, Refund, org_id).count()

    has_orders = orders_count > 0
    has_gateway = prepaid_batches > 0
    has_courier = cod_batches > 0
    has_bank = bank_count > 0
    legs_present = sum([has_orders, has_gateway, has_courier, has_bank])

    if has_orders and has_gateway and has_courier and has_bank:
        mode = "4-way"
        label = "4-Way Verification Active (Orders ↔ Gateway ↔ Courier COD ↔ Bank)"
    elif has_orders and (has_gateway or has_courier) and has_bank:
        mode = "3-way"
        label = (
            "3-Way Prepaid Verification Active (Orders ↔ Gateway ↔ Bank)"
            if has_gateway
            else "3-Way COD Verification Active (Orders ↔ Courier ↔ Bank)"
        )
    elif legs_present >= 2:
        mode = "2-way"
        missing = []
        if not has_orders:
            missing.append("Store Orders")
        if not (has_gateway or has_courier):
            missing.append("Settlements / Remittances")
        if not has_bank:
            missing.append("Bank Statement")
        label = f"2-Way Partial Comparison — upload {', '.join(missing)} for full verification"
    else:
        mode = "incomplete"
        label = "Waiting for documents — upload Orders, Settlements/Remittances, and Bank Statement"

    return {
        "comparisonMode": mode,
        "comparisonLabel": label,
        "legs": {
            "orders": {"present": has_orders, "count": orders_count},
            "gatewaySettlements": {"present": has_gateway, "count": prepaid_batches},
            "courierRemittances": {"present": has_courier, "count": cod_batches},
            "bankStatement": {"present": has_bank, "count": bank_count},
            "refunds": {"present": refunds_count > 0, "count": refunds_count},
        },
    }


def _detect_kind_from_file(filename: str, headers: list[str]) -> str:
    lowered = filename.lower()
    hset = {h.strip().lower() for h in headers}
    if "refund" in lowered or {"refund_code", "refund id", "refund_id"} & hset:
        return "refunds"
    if any(word in lowered for word in ("bank", "statement", "hdfc", "icici", "sbi")) or (
        {"txn_date", "transaction date", "narration"} & hset and not ({"batch_code", "settlement id"} & hset)
    ):
        return "bank"
    if any(word in lowered for word in ("settlement", "payout", "remittance")) or (
        {"batch_code", "settlement id", "settlement_id", "payout id", "net_amount"} & hset
    ):
        return "settlements"
    return "orders"


@router.get("/data-sources")
def data_sources(ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    rows = scoped_query(db, DataSource, ctx.org.id).all()
    if not rows:
        for provider in ("shopify", "razorpay", "cashfree", "shiprocket", "delhivery"):
            row = DataSource(org_id=ctx.org.id, provider=provider, status="disconnected")
            db.add(row)
            rows.append(row)
        db.commit()
    jobs = scoped_query(db, ImportJob, ctx.org.id).order_by(ImportJob.created_at.desc()).limit(20).all()
    gaps = scoped_query(db, DataGap, ctx.org.id).all()
    return {
        "coverage": _compute_document_coverage(db, ctx.org.id),
        "providers": [
            {
                "id": row.id,
                "provider": row.provider,
                "status": row.status,
                "lastSyncAt": row.last_sync_at.isoformat() if row.last_sync_at else None,
                "lastSuccessAt": row.last_success_at.isoformat() if row.last_success_at else None,
                "lastError": row.last_error,
                "readOnly": row.read_only,
                "credentialsHint": row.credentials_hint,
            }
            for row in rows
        ],
        "jobs": [
            {
                "id": job.id,
                "status": job.status,
                "importType": job.import_type,
                "message": job.message,
                "rowsRead": job.rows_read,
                "rowsSaved": job.rows_saved,
                "detectedSource": job.detected_source,
                "needsReview": job.needs_review,
                "progressPercent": 100 if job.status in {"completed", "partially_completed", "failed", "validation_required"} else 50 if job.status == "processing" else 15,
                "createdAt": job.created_at.isoformat() if job.created_at else None,
            }
            for job in jobs
        ],
        "gaps": [{"id": gap.id, "severity": gap.severity, "title": gap.title, "impact": gap.impact, "action": gap.action} for gap in gaps],
    }

@router.post("/data-sources/{provider}/sync", dependencies=[Depends(rate_limit("provider-sync", 10, 3600))])
def sync_source(provider: str, ctx: Context = Depends(WRITE_ADMIN), db: Session = Depends(get_db)):
    row = scoped_query(db, DataSource, ctx.org.id).filter(DataSource.provider == provider).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="That provider is not in this workspace.")
    if provider != "razorpay":
        raise HTTPException(status_code=501, detail="Live sync for this provider is not configured. File imports are available.")
    if not row.credentials_ciphertext:
        raise HTTPException(status_code=409, detail="Connect a Razorpay account before syncing.")
    if settings.async_imports:
        from app.tasks import run_razorpay_sync

        row.status = "syncing"
        row.last_error = None
        db.commit()
        try:
            task = run_razorpay_sync.delay(ctx.org.id, row.id)
        except Exception as exc:  # noqa: BLE001 — report queue failure without provider details
            row.status = "connected"
            row.last_error = "The sync worker is unavailable. Try again shortly."
            db.commit()
            raise HTTPException(status_code=503, detail=row.last_error) from exc
        return {"ok": True, "status": "queued", "jobId": task.id}
    from app.credentials import decrypt_credentials
    from app.integrations.razorpay import RazorpayAPIError, sync_settlements

    try:
        credentials = json.loads(decrypt_credentials(row.credentials_ciphertext))
        result = sync_settlements(db, row, credentials["keyId"], credentials["keySecret"])
        return {"ok": True, "status": row.status, **result}
    except (RuntimeError, RazorpayAPIError, KeyError, json.JSONDecodeError) as exc:
        row.status = "error"
        row.last_error = str(exc) if isinstance(exc, RazorpayAPIError) else "The saved Razorpay credentials are unavailable. Reconnect the account."
        db.commit()
        raise HTTPException(status_code=502, detail=row.last_error) from exc

@router.post("/data-sources/{provider}/connect", dependencies=[Depends(rate_limit("provider-connect", 5, 3600))])
def connect_source(provider: str, body: RazorpayCredentialsIn | None = None, ctx: Context = Depends(WRITE_ADMIN), db: Session = Depends(get_db)):
    if provider != "razorpay":
        raise HTTPException(status_code=501, detail="Live authorization for this provider is not configured. File imports are available.")
    if body is None:
        raise HTTPException(status_code=400, detail="Enter a Razorpay API key ID and key secret to connect.")
    key_id = body.keyId.strip()
    key_secret = body.keySecret.strip()
    if not key_id.startswith(("rzp_test_", "rzp_live_")):
        raise HTTPException(status_code=400, detail="The Razorpay key ID should begin with rzp_test_ or rzp_live_.")
    from app.credentials import encrypt_credentials
    from app.integrations.razorpay import RazorpayAPIError, validate_credentials

    try:
        mode = validate_credentials(key_id, key_secret)
        encrypted = encrypt_credentials(json.dumps({"keyId": key_id, "keySecret": key_secret}, separators=(",", ":")))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RazorpayAPIError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    row = scoped_query(db, DataSource, ctx.org.id).filter(DataSource.provider == provider).one_or_none()
    if row is None:
        row = DataSource(org_id=ctx.org.id, provider=provider)
        db.add(row)
    row.credentials_ciphertext = encrypted
    row.credentials_hint = mode
    row.status = "connected"
    row.last_error = None
    audit(db, ctx, "PROVIDER_CONNECTED", f"Connected Razorpay in {mode} mode.", row.id)
    db.commit()
    return {"ok": True, "provider": "razorpay", "status": row.status, "mode": mode}

@router.post("/uploads")
async def upload(file: UploadFile = File(...), mapping: str = Form(default="{}"), kind: str = Form(default="orders"), ctx: Context = Depends(WRITE_FINANCE), db: Session = Depends(get_db)):
    raw = await file.read(settings.max_upload_mb * 1_000_000 + 1)
    if len(raw) > settings.max_upload_mb * 1_000_000:
        raise HTTPException(status_code=413, detail=f"Files larger than {settings.max_upload_mb} MB are not accepted.")
    name = (file.filename or "upload.csv").replace("\\", "/").split("/")[-1]
    suffix = "." + name.split(".")[-1].lower() if "." in name else ""
    if suffix not in {".csv", ".xlsx", ".xlsm", ".pdf"}:
        raise HTTPException(status_code=400, detail="Upload a CSV, Excel, or PDF file.")
    try:
        column_mapping = json.loads(mapping)
    except (TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail="The column mapping is invalid. Please review it and try again.") from exc
    if kind not in IMPORT_FIELDS:
        raise HTTPException(status_code=400, detail="Choose orders, settlements, bank transactions, or refunds.")
    if not isinstance(column_mapping, dict) or any(key not in IMPORT_FIELDS[kind] or not isinstance(value, str) for key, value in column_mapping.items()):
        raise HTTPException(status_code=400, detail="The column mapping contains unsupported fields.")
    file_hash = hashlib.sha256(raw).hexdigest()
    existing_file = (
        scoped_query(db, SourceFile, ctx.org.id)
        .filter(SourceFile.file_hash == file_hash)
        .order_by(SourceFile.created_at.desc())
        .first()
    )
    if existing_file is not None:
        existing_job = (
            scoped_query(db, ImportJob, ctx.org.id)
            .filter(
                ImportJob.file_id == existing_file.id,
                ImportJob.import_type == kind,
                ImportJob.status.in_(("completed", "validation_required")),
            )
            .order_by(ImportJob.created_at.desc())
            .first()
        )
        if existing_job is not None:
            return {
                "jobId": existing_job.id,
                "status": existing_job.status,
                "message": "This exact file was already imported. No duplicate records were created.",
                "rowsSaved": 0,
                "duplicateFile": True,
                "needsReview": existing_job.needs_review,
            }

    if column_mapping:
        latest_map = (
            scoped_query(db, ColumnMappingTemplate, ctx.org.id)
            .filter(ColumnMappingTemplate.import_type == kind)
            .order_by(ColumnMappingTemplate.version.desc())
            .first()
        )
        next_version = (latest_map.version + 1) if latest_map else 1
        db.add(
            ColumnMappingTemplate(
                org_id=ctx.org.id,
                import_type=kind,
                version=next_version,
                mapping_json=json.dumps(column_mapping),
            )
        )

    target = STORAGE / f"{ctx.org.id}_{secrets.token_hex(4)}_{name}"
    target.write_bytes(raw)
    stored = SourceFile(
        org_id=ctx.org.id,
        filename=name,
        stored_path=str(target),
        size_bytes=len(raw),
        content_type=file.content_type or "",
        file_hash=file_hash,
    )
    db.add(stored)
    db.flush()
    job = ImportJob(org_id=ctx.org.id, file_id=stored.id, status="queued", mapping_json=json.dumps(column_mapping), import_type=kind)
    db.add(job)
    db.commit()
    if settings.async_imports:
        from app.tasks import run_import

        run_import.delay(job.id, ctx.org.id, ctx.user.name, ctx.role)
        return {"jobId": job.id, "status": job.status, "message": "Upload received and queued for processing.", "rowsSaved": 0, "needsReview": False}
    from app.import_runner import execute_import

    job = execute_import(db, job.id, ctx.user.name, ctx.role)
    return {"jobId": job.id, "status": job.status, "message": job.message, "rowsSaved": job.rows_saved, "needsReview": job.needs_review}


@router.post("/uploads/batch")
async def upload_batch(
    files: list[UploadFile] = File(...),
    kinds: str = Form(default="[]"),
    confirmExactUtr: bool = Form(default=False),
    ctx: Context = Depends(WRITE_FINANCE),
    db: Session = Depends(get_db),
):
    from app.engine import reconcile_org
    from app.matching import detect_data_gaps, detect_refund_anomalies, run_matching_tiers
    from app.pipeline import preview_import, process_import

    if not files:
        raise HTTPException(status_code=400, detail="Select at least one file to upload.")
    try:
        kind_overrides = json.loads(kinds)
        if not isinstance(kind_overrides, list):
            kind_overrides = []
    except (TypeError, json.JSONDecodeError):
        kind_overrides = []

    staged: list[tuple[int, str, str, bytes]] = []
    order_priority = {"orders": 0, "refunds": 1, "settlements": 2, "bank": 3}

    for idx, file in enumerate(files):
        raw = await file.read(settings.max_upload_mb * 1_000_000 + 1)
        if len(raw) > settings.max_upload_mb * 1_000_000:
            raise HTTPException(status_code=413, detail=f"{file.filename} exceeds {settings.max_upload_mb} MB.")
        name = (file.filename or f"upload-{idx}.csv").replace("\\", "/").split("/")[-1]
        suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if suffix not in {".csv", ".xlsx", ".xlsm", ".pdf"}:
            raise HTTPException(status_code=400, detail=f"{name}: upload CSV, Excel, or PDF files.")
        override = kind_overrides[idx] if idx < len(kind_overrides) and isinstance(kind_overrides[idx], str) else ""
        if override in IMPORT_FIELDS:
            kind = override
        elif suffix == ".pdf":
            kind = "bank"
        else:
            try:
                headers, _sample = preview_import(raw, suffix)
            except Exception:  # noqa: BLE001
                headers = []
            kind = _detect_kind_from_file(name, headers)
        staged.append((order_priority.get(kind, 9), kind, name, raw))

    staged.sort(key=lambda item: item[0])
    results: list[dict] = []

    for _prio, kind, name, raw in staged:
        file_hash = hashlib.sha256(raw).hexdigest()
        existing_file = (
            scoped_query(db, SourceFile, ctx.org.id)
            .filter(SourceFile.file_hash == file_hash)
            .order_by(SourceFile.created_at.desc())
            .first()
        )
        if existing_file is not None:
            existing_job = (
                scoped_query(db, ImportJob, ctx.org.id)
                .filter(
                    ImportJob.file_id == existing_file.id,
                    ImportJob.import_type == kind,
                    ImportJob.status.in_(("completed", "validation_required")),
                )
                .first()
            )
            if existing_job is not None:
                results.append(
                    {
                        "filename": name,
                        "kind": kind,
                        "jobId": existing_job.id,
                        "status": existing_job.status,
                        "rowsSaved": 0,
                        "duplicateFile": True,
                        "message": "Already imported (skipped duplicate).",
                    }
                )
                continue

        target = STORAGE / f"{ctx.org.id}_{secrets.token_hex(4)}_{name}"
        target.write_bytes(raw)
        stored = SourceFile(
            org_id=ctx.org.id,
            filename=name,
            stored_path=str(target),
            size_bytes=len(raw),
            content_type="text/csv",
            file_hash=file_hash,
        )
        db.add(stored)
        db.flush()
        job = ImportJob(org_id=ctx.org.id, file_id=stored.id, status="queued", mapping_json="{}", import_type=kind)
        db.add(job)
        db.commit()
        process_import(db, job, stored)
        results.append(
            {
                "filename": name,
                "kind": kind,
                "jobId": job.id,
                "status": job.status,
                "rowsSaved": job.rows_saved,
                "duplicateFile": False,
                "message": job.message,
            }
        )

    if confirmExactUtr:
        batch_utrs = {b.utr for b in scoped_query(db, Batch, ctx.org.id).all() if b.utr}
        for txn in scoped_query(db, BankTransaction, ctx.org.id).filter(BankTransaction.confirmed.is_(False)).all():
            if txn.utr and txn.utr in batch_utrs:
                txn.confirmed = True
        db.commit()

    match_res = run_matching_tiers(db, ctx.org.id)
    batches_compared = reconcile_org(db, ctx.org.id, recompute_all=True)
    refunds_flagged = detect_refund_anomalies(db, ctx.org.id)
    detect_data_gaps(db, ctx.org.id)
    summaries = batch_summaries(db, ctx.org.id)
    discrepancies = sum(1 for item in summaries if item["status"] in {"confirmed_discrepancy", "partly_matched", "delayed"})
    cases_total = scoped_query(db, RecoveryCase, ctx.org.id).count()
    coverage = _compute_document_coverage(db, ctx.org.id)
    audit(db, ctx, "BATCH_UPLOAD_COMPARED", f"Uploaded {len(staged)} document(s); mode={coverage['comparisonMode']}, {batches_compared} batches compared.", ctx.org.id)
    db.commit()

    return {
        "ok": True,
        "results": results,
        "coverage": coverage,
        "comparison": {
            "comparisonMode": coverage["comparisonMode"],
            "batchesCompared": batches_compared,
            "discrepanciesFound": discrepancies,
            "recoveryCasesTotal": cases_total,
            "refundsFlagged": refunds_flagged,
            "bankAutoLinked": match_res["autoLinked"],
            "bankCandidates": match_res["candidates"],
        },
    }


@router.get("/samples/{sample_name}")
def download_sample_csv(sample_name: str):
    from pathlib import Path
    from fastapi.responses import FileResponse

    allowed = {"orders.csv", "settlements.csv", "bank_statement.csv", "refunds.csv"}
    if sample_name not in allowed:
        raise HTTPException(status_code=404, detail="Sample file not found.")
    path = Path(__file__).resolve().parents[2] / "samples" / sample_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Sample file is missing.")
    return FileResponse(path, media_type="text/csv", filename=sample_name)


@router.post("/workspace/load-sample")
def load_sample_dataset(ctx: Context = Depends(WRITE_FINANCE), db: Session = Depends(get_db)):
    from pathlib import Path
    from app.engine import reconcile_org
    from app.matching import detect_data_gaps, detect_refund_anomalies, run_matching_tiers
    from app.pipeline import process_import

    samples_dir = Path(__file__).resolve().parents[2] / "samples"
    if not scoped_query(db, RateCard, ctx.org.id).first():
        for provider, label, bps, fixed, days in (
            ("razorpay", "Razorpay MDR", 200, 0, 2),
            ("cashfree", "Cashfree MDR", 190, 0, 2),
            ("delhivery", "Delhivery COD", 150, 4000, 5),
            ("shiprocket", "Shiprocket COD", 180, 3500, 5),
        ):
            db.add(
                RateCard(
                    org_id=ctx.org.id,
                    provider=provider,
                    label=label,
                    fee_bps=bps,
                    fixed_fee_paise=fixed,
                    gst_percent=18,
                    settlement_days=days,
                    effective_from="2026-04-01",
                )
            )
        db.commit()

    imported_files = 0
    for kind, filename in (
        ("orders", "orders.csv"),
        ("settlements", "settlements.csv"),
        ("bank", "bank_statement.csv"),
        ("refunds", "refunds.csv"),
    ):
        src_path = samples_dir / filename
        if not src_path.is_file():
            continue
        raw = src_path.read_bytes()
        file_hash = hashlib.sha256(raw).hexdigest()
        if scoped_query(db, SourceFile, ctx.org.id).filter(SourceFile.file_hash == file_hash).first():
            continue
        target = STORAGE / f"{ctx.org.id}_{secrets.token_hex(4)}_{filename}"
        target.write_bytes(raw)
        stored = SourceFile(
            org_id=ctx.org.id,
            filename=filename,
            stored_path=str(target),
            size_bytes=len(raw),
            content_type="text/csv",
            file_hash=file_hash,
        )
        db.add(stored)
        db.flush()
        job = ImportJob(org_id=ctx.org.id, file_id=stored.id, status="queued", mapping_json="{}", import_type=kind)
        db.add(job)
        db.commit()
        process_import(db, job, stored)
        imported_files += 1

    # Confirm bank credits whose UTR matches an imported batch so Tier-1 comparison runs immediately,
    # while leaving unlinked bank credits in Match review for human confirmation.
    batch_utrs = {
        b.utr for b in scoped_query(db, Batch, ctx.org.id).all() if b.utr
    }
    for txn in scoped_query(db, BankTransaction, ctx.org.id).all():
        if txn.utr and txn.utr in batch_utrs:
            txn.confirmed = True
    db.commit()

    run_matching_tiers(db, ctx.org.id)
    batches_count = reconcile_org(db, ctx.org.id, recompute_all=True)
    refunds_flagged = detect_refund_anomalies(db, ctx.org.id)
    detect_data_gaps(db, ctx.org.id)
    audit(db, ctx, "SAMPLE_DATA_LOADED", f"Loaded sample D2C dataset ({imported_files} files, {batches_count} batches).", ctx.org.id)
    db.commit()
    return {
        "ok": True,
        "filesImported": imported_files,
        "batchesCompared": batches_count,
        "refundsFlagged": refunds_flagged,
    }
