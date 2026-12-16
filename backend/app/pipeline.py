import csv
import io
import json
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.database import scoped_query
from app.models import BankTransaction, Batch, ImportJob, Order, Refund, SourceFile

_UTR_RE = re.compile(r"\b(?:HDFC[RN]\d{8,}|UTR[A-Z0-9]{6,}|(?:NEFT|IMPS|RTGS)[-/]?[A-Z0-9]{6,})\b", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_DMY_DATE_RE = re.compile(r"\b(\d{2})[/-](\d{2})[/-](20\d{2})\b")


def rupees_to_paise(value: str) -> int:
    cleaned = value.replace(",", "").replace("₹", "").replace("INR", "").strip()
    if not cleaned:
        raise InvalidOperation("empty amount")
    amount = Decimal(cleaned)
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _rows_from_csv(raw: bytes) -> list[dict[str, str]]:
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("The file has no header row.")
    return [{(key or "").strip().lower(): (value or "").strip() for key, value in row.items()} for row in reader]


def _rows_from_xlsx(path: Path) -> list[dict[str, str]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook.active
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        raise ValueError("The spreadsheet is empty.")
    headers = [str(cell or "").strip().lower() for cell in rows[0]]
    parsed = []
    for row in rows[1:]:
        if not any(row):
            continue
        parsed.append({headers[index]: str(cell or "").strip() for index, cell in enumerate(row) if index < len(headers)})
    return parsed


def _pick(row: dict, *names: str) -> str:
    for name in names:
        if row.get(name):
            return row[name]
    return ""


def preview_import(raw: bytes, suffix: str) -> tuple[list[str], list[dict[str, str]]]:
    if suffix == ".csv":
        rows = _rows_from_csv(raw)
    elif suffix in {".xlsx", ".xlsm"}:
        with io.BytesIO(raw) as stream:
            workbook = load_workbook(stream, read_only=True, data_only=True)
            sheet = workbook.active
            values = list(sheet.iter_rows(values_only=True))
        if not values:
            raise ValueError("The spreadsheet is empty.")
        headers = [str(cell or "").strip().lower() for cell in values[0]]
        rows = [
            {headers[index]: str(cell or "").strip() for index, cell in enumerate(row) if index < len(headers)}
            for row in values[1:]
            if any(row)
        ]
    else:
        raise ValueError("Column mapping is available for CSV and Excel order files.")
    headers = list(rows[0].keys()) if rows else []
    return headers, rows[:5]


def process_import(db: Session, job: ImportJob, stored: SourceFile) -> None:
    job.status = "processing"
    db.commit()
    path = Path(stored.stored_path)
    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            rows = _rows_from_csv(path.read_bytes())
            detected = "csv"
        elif suffix in {".xlsx", ".xlsm"}:
            rows = _rows_from_xlsx(path)
            detected = "excel"
        elif suffix == ".pdf":
            _process_pdf(db, job, path)
            return
        else:
            job.status = "failed"
            job.message = "Upload a CSV, Excel, or text-based PDF statement."
            db.commit()
            return
        job.detected_source = detected
        job.rows_read = len(rows)
        try:
            mapping = json.loads(job.mapping_json or "{}")
        except (TypeError, json.JSONDecodeError):
            mapping = {}
        for row in rows:
            for target, source in mapping.items():
                if isinstance(source, str) and source in row:
                    row[target] = row[source]
        missing_cols = _missing_required_headers(job.import_type, rows, mapping)
        if missing_cols:
            job.status = "failed"
            job.message = f"Missing required columns for {job.import_type}: {', '.join(missing_cols)}. Review the column mapping and try again."
            db.commit()
            return
        if job.import_type == "bank":
            _process_bank_rows(db, job, stored, rows)
            return
        if job.import_type == "settlements":
            _process_settlement_rows(db, job, rows)
            return
        if job.import_type == "refunds":
            _process_refund_rows(db, job, rows)
            return
        saved = 0
        duplicates = 0
        errors: list[str] = []
        for index, row in enumerate(rows, start=2):
            order_number = _pick(row, "order_number", "order id", "order_id")
            amount = _pick(row, "amount", "gross", "gross_amount", "order_amount")
            payment_type = _pick(row, "payment_type", "payment type", "type").lower() or "prepaid"
            if payment_type in {"online", "prepaid"}:
                payment_type = "prepaid"
            elif payment_type == "cod":
                payment_type = "cod"
            else:
                errors.append(f"Row {index}: payment type must be prepaid or cod.")
                continue
            if not order_number or not amount:
                errors.append(f"Row {index}: order number and amount are required.")
                continue
            exists = (
                db.query(Order)
                .filter(Order.org_id == job.org_id, Order.order_number == order_number)
                .first()
            )
            if exists:
                duplicates += 1
                errors.append(f"Row {index}: {order_number} is already imported and was skipped.")
                continue
            try:
                gross = rupees_to_paise(amount)
            except (InvalidOperation, ValueError):
                errors.append(f"Row {index}: amount '{amount}' is not a valid rupee value.")
                continue
            try:
                raw_order_date = _pick(row, "order_date", "date")
                if not raw_order_date:
                    raise ValueError("An order date is required.")
                order_date = _normalized_date(raw_order_date)
            except ValueError:
                errors.append(f"Row {index}: use YYYY-MM-DD for dates.")
                continue
            db.add(
                Order(
                    org_id=job.org_id,
                    order_number=order_number,
                    order_date=order_date[:10],
                    city=_pick(row, "city"),
                    sku=_pick(row, "sku", "product"),
                    payment_type=payment_type,
                    provider=_pick(row, "provider", "gateway") or "manual",
                    courier=_pick(row, "courier"),
                    awb=_pick(row, "awb", "awb_number"),
                    payment_id=_pick(row, "payment_id"),
                    gross_paise=gross,
                    fulfillment=_pick(row, "fulfillment") or "delivered",
                    source_file=stored.filename,
                    source_row=str(index),
                )
            )
            saved += 1
        job.rows_saved = saved
        if saved == 0 and rows and duplicates == len(rows):
            job.status = "completed"
            job.message = f"No new records. All {duplicates} identifiable orders from this file were already imported."
        elif saved == 0:
            job.status = "failed"
            job.message = "Nothing was imported. " + " ".join(errors[:6])
        elif errors:
            job.status = "partially_completed"
            job.message = " ".join(errors[:8])
        else:
            job.status = "completed"
            job.message = f"Imported {saved} orders. They stay unmatched until a settlement or remittance batch includes them."
        db.commit()
        if saved > 0:
            from app.matching import detect_data_gaps

            detect_data_gaps(db, job.org_id)
    except Exception as exc:  # noqa: BLE001 — surface a plain message, never a stack trace
        job.status = "failed"
        job.message = f"The file could not be read. {exc.__class__.__name__}: check the header row and try again."
        db.commit()


def _missing_required_headers(import_type: str, rows: list[dict[str, str]], mapping: dict) -> list[str]:
    if not rows:
        return []
    available = set(rows[0].keys()) | set(mapping.keys())
    if import_type == "orders":
        aliases = {
            "order_number": ("order_number", "order id", "order_id", "name", "order"),
            "amount": ("amount", "gross", "gross_amount", "order_amount", "total"),
        }
    elif import_type == "settlements":
        aliases = {
            "batch_code": ("batch_code", "settlement id", "settlement_id", "payout id", "payout reference"),
            "net_amount": ("net_amount", "net", "settlement amount", "payout amount", "amount"),
            "flow": ("flow", "payment type", "channel", "cod/prepaid"),
        }
    elif import_type == "bank":
        aliases = {
            "amount": ("amount", "credit", "credit amount", "transaction amount"),
            "txn_date": ("txn_date", "transaction date", "date", "value date"),
        }
    elif import_type == "refunds":
        aliases = {
            "refund_code": ("refund_code", "refund id", "refund_id", "refund"),
            "order_number": ("order_number", "order id", "order_id", "order"),
            "amount": ("amount", "refund amount", "refund_amount"),
            "refund_date": ("refund_date", "date", "created_at"),
        }
    else:
        return []
    return [field for field, keys in aliases.items() if not any(k in available for k in keys)]


def _normalized_date(value: str, fallback: date | None = None) -> str:
    raw = (value or "").strip()
    if raw:
        try:
            return date.fromisoformat(raw[:10]).isoformat()
        except ValueError as exc:
            raise ValueError("Use YYYY-MM-DD for dates.") from exc
    return (fallback or date.today()).isoformat()


def _process_bank_rows(db: Session, job: ImportJob, stored: SourceFile, rows: list[dict[str, str]]) -> None:
    saved = 0
    errors: list[str] = []
    for index, row in enumerate(rows, start=2):
        raw_amount = _pick(row, "amount", "credit", "credit amount", "transaction amount")
        try:
            amount = rupees_to_paise(raw_amount)
        except (InvalidOperation, ValueError):
            errors.append(f"Row {index}: amount is missing or is not a valid rupee value.")
            continue
        if amount == 0:
            errors.append(f"Row {index}: zero-value bank entries were skipped.")
            continue
        direction_value = _pick(row, "direction").strip().lower()
        direction = "debit" if amount < 0 or direction_value in {"debit", "dr", "withdrawal"} else "credit"
        utr = _pick(row, "utr")
        if utr and db.query(BankTransaction).filter(BankTransaction.org_id == job.org_id, BankTransaction.utr == utr).first():
            errors.append(f"Row {index}: bank reference {utr} is already imported and was skipped.")
            continue
        try:
            raw_txn_date = _pick(row, "txn_date", "date")
            if not raw_txn_date:
                raise ValueError("A transaction date is required.")
            txn_date = _normalized_date(raw_txn_date)
        except ValueError:
            errors.append(f"Row {index}: use YYYY-MM-DD for transaction dates.")
            continue
        db.add(BankTransaction(
            org_id=job.org_id,
            txn_date=txn_date,
            amount_paise=abs(amount),
            utr=utr,
            description=_pick(row, "description") or "Imported bank statement entry",
            bank_name=_pick(row, "bank_name") or "Unspecified bank",
            direction=direction,
            match_rule="UNMATCHED",
            confidence=65 if utr else 40,
            review_status="needs_review",
            source_file=stored.filename,
            confirmed=False,
        ))
        saved += 1
    job.detected_source = "bank"
    job.rows_read = len(rows)
    job.rows_saved = saved
    job.needs_review = saved > 0
    job.status = "completed" if saved and not errors else "partially_completed" if saved else "failed"
    entry_word = "entry" if saved == 1 else "entries"
    job.message = (f"Imported {saved} bank {entry_word}. They are excluded from reconciliation totals until reviewed." if saved else "No bank entries were imported. ") + (" " + " ".join(errors[:5]) if errors else "")
    db.commit()
    if saved > 0:
        from app.engine import reconcile_org
        from app.matching import detect_data_gaps, run_matching_tiers

        run_matching_tiers(db, job.org_id)
        reconcile_org(db, job.org_id)
        detect_data_gaps(db, job.org_id)


def _process_settlement_rows(db: Session, job: ImportJob, rows: list[dict[str, str]]) -> None:
    saved = 0
    errors: list[str] = []
    batches: dict[str, Batch] = {}
    existing_codes = {
        code for (code,) in db.query(Batch.batch_code).filter(Batch.org_id == job.org_id).all()
    }
    for index, row in enumerate(rows, start=2):
        code = _pick(row, "batch_code")
        amount_raw = _pick(row, "net_amount", "amount")
        flow_raw = _pick(row, "flow").lower()
        flow = "cod" if "cod" in flow_raw or "cash on delivery" in flow_raw else "prepaid" if any(value in flow_raw for value in ("prepaid", "online", "card", "upi")) else ""
        if not code or not amount_raw or not flow:
            errors.append(f"Row {index}: batch reference, net amount, and COD or prepaid flow are required.")
            continue
        if code in existing_codes and code not in batches:
            errors.append(f"Row {index}: batch {code} is already imported and was skipped.")
            continue
        try:
            net = rupees_to_paise(amount_raw)
            fees_raw = _pick(row, "fees")
            extra_raw = _pick(row, "deductions")
            fees = rupees_to_paise(fees_raw) if fees_raw else 0
            extra = rupees_to_paise(extra_raw) if extra_raw else 0
        except (InvalidOperation, ValueError):
            errors.append(f"Row {index}: net amount, fees, or deductions are not valid rupee values.")
            continue
        try:
            raw_batch_day = _pick(row, "batch_date")
            if not raw_batch_day:
                raise ValueError("A settlement date is required.")
            batch_day = _normalized_date(raw_batch_day)
            due_day = _normalized_date(_pick(row, "due_date"), date.fromisoformat(batch_day) + timedelta(days=3))
        except ValueError:
            errors.append(f"Row {index}: use YYYY-MM-DD for settlement and due dates.")
            continue
        batch = batches.get(code)
        if batch is None:
            batch = Batch(
                org_id=job.org_id,
                batch_code=code,
                flow=flow,
                provider=_pick(row, "provider") or "manual",
                batch_date=batch_day,
                due_date=due_day,
                utr=_pick(row, "utr"),
                source_net_paise=0,
                source_fee_paise=0,
                source_extra_paise=0,
            )
            db.add(batch)
            db.flush()
            batches[code] = batch
        elif batch.flow != flow:
            errors.append(f"Row {index}: {code} has inconsistent COD/prepaid values; this row was skipped.")
            continue
        batch.source_net_paise += net
        batch.source_fee_paise += fees
        batch.source_extra_paise += extra
        batch.utr = batch.utr or _pick(row, "utr")
        order_number = _pick(row, "order_number", "order id", "order_id")
        if order_number:
            order = db.query(Order).filter(Order.org_id == job.org_id, Order.order_number == order_number).one_or_none()
            if order is None:
                errors.append(f"Row {index}: order {order_number} was not found, so it was not linked to {code}.")
            elif order.batch_id and order.batch_id != batch.id:
                errors.append(f"Row {index}: order {order_number} is already linked to another batch.")
            else:
                order.batch_id = batch.id
        saved += 1
    job.detected_source = "settlement"
    job.rows_read = len(rows)
    job.rows_saved = saved
    job.status = "completed" if saved and not errors else "partially_completed" if saved else "failed"
    batch_word = "batch" if len(batches) == 1 else "batches"
    job.message = (f"Imported {len(batches)} settlement {batch_word} from {saved} rows. Order links were added where an order number was provided; bank credits still need review." if saved else "No settlement batches were imported. ") + (" " + " ".join(errors[:5]) if errors else "")
    db.commit()
    if saved > 0:
        from app.engine import reconcile_org
        from app.matching import detect_data_gaps, run_matching_tiers

        run_matching_tiers(db, job.org_id)
        reconcile_org(db, job.org_id)
        detect_data_gaps(db, job.org_id)


def _process_refund_rows(db: Session, job: ImportJob, rows: list[dict[str, str]]) -> None:
    saved = 0
    errors: list[str] = []
    existing_codes = {
        code for (code,) in scoped_query(db, Refund, job.org_id).with_entities(Refund.refund_code).all()
    }
    for index, row in enumerate(rows, start=2):
        code = _pick(row, "refund_code", "refund id", "refund_id", "refund")
        order_number = _pick(row, "order_number", "order id", "order_id", "order")
        amount_raw = _pick(row, "amount", "refund amount", "refund_amount")
        date_raw = _pick(row, "refund_date", "date", "created_at")
        if not code or not order_number or not amount_raw or not date_raw:
            errors.append(f"Row {index}: refund code, order number, amount, and date are required.")
            continue
        if code in existing_codes:
            errors.append(f"Row {index}: refund {code} was already imported and skipped.")
            continue
        try:
            amount = rupees_to_paise(amount_raw)
            expected_raw = _pick(row, "expected_amount", "expected")
            expected = rupees_to_paise(expected_raw) if expected_raw else amount
            r_date = _normalized_date(date_raw)
        except (InvalidOperation, ValueError):
            errors.append(f"Row {index}: invalid refund amount or YYYY-MM-DD date.")
            continue
        payment_type = (_pick(row, "payment_type", "flow", "channel") or "prepaid").lower()
        if payment_type not in {"prepaid", "cod"}:
            payment_type = "prepaid"
        db.add(
            Refund(
                org_id=job.org_id,
                refund_code=code,
                order_number=order_number,
                provider=_pick(row, "provider", "gateway") or "manual",
                payment_type=payment_type,
                refund_date=r_date,
                amount_paise=abs(amount),
                expected_paise=abs(expected),
                return_status=_pick(row, "return_status") or "not_received",
                payment_status=_pick(row, "payment_status") or "completed",
                city=_pick(row, "city"),
                courier=_pick(row, "courier"),
                note=_pick(row, "note"),
            )
        )
        existing_codes.add(code)
        saved += 1
    job.detected_source = "refunds"
    job.rows_read = len(rows)
    job.rows_saved = saved
    job.status = "completed" if saved and not errors else "partially_completed" if saved else "failed"
    job.message = (f"Imported {saved} refund record(s) and checked for anomalies." if saved else "No refund records were imported.") + (" " + " ".join(errors[:5]) if errors else "")
    db.commit()
    if saved > 0:
        from app.matching import detect_refund_anomalies

        detect_refund_anomalies(db, job.org_id)


def _extract_pdf_date(line: str) -> str:
    iso_match = _ISO_DATE_RE.search(line)
    if iso_match:
        return iso_match.group(1)
    dmy_match = _DMY_DATE_RE.search(line)
    if dmy_match:
        dd, mm, yyyy = dmy_match.groups()
        try:
            return date(int(yyyy), int(mm), int(dd)).isoformat()
        except ValueError:
            pass
    return date.today().isoformat()


def _ocr_pdf_pages(path: Path) -> list[str]:
    """Optional OCR fallback when a PDF has no embedded text layer."""
    try:
        from pdf2image import convert_from_path  # type: ignore[import-not-found]
        import pytesseract  # type: ignore[import-not-found]
    except ImportError:
        return []
    try:
        images = convert_from_path(str(path), first_page=1, last_page=10)
        return [pytesseract.image_to_string(img) for img in images]
    except Exception:  # noqa: BLE001 — treat OCR failure as unverified/needs manual CSV
        return []


def _process_pdf(db: Session, job: ImportJob, path: Path) -> None:
    reader = PdfReader(str(path))
    candidates = 0
    page_texts = [page.extract_text() or "" for page in reader.pages]
    used_ocr = False
    if not any(text.strip() for text in page_texts):
        ocr_texts = _ocr_pdf_pages(path)
        if not any(text.strip() for text in ocr_texts):
            job.needs_review = True
            job.status = "validation_required"
            job.message = "Scanned PDF has no text layer and OCR is unavailable. Export a CSV/Excel statement from your bank so figures remain verified."
            db.commit()
            return
        page_texts = ocr_texts
        used_ocr = True

    for page_number, text in enumerate(page_texts, start=1):
        for line in text.splitlines():
            if "₹" not in line and "INR" not in line.upper() and "CR" not in line.upper():
                continue
            tokens = line.replace("₹", " ").replace(",", "")
            amount = None
            for token in tokens.split():
                try:
                    value = Decimal(token)
                except InvalidOperation:
                    continue
                if value > 0:
                    amount = value
            if amount is None:
                continue
            utr_match = _UTR_RE.search(line)
            utr = utr_match.group(0).upper() if utr_match else ""
            extracted_date = _extract_pdf_date(line)
            has_explicit_date = bool(_ISO_DATE_RE.search(line) or _DMY_DATE_RE.search(line))
            confidence = 70 if (utr and has_explicit_date) else 45 if has_explicit_date else 35
            if used_ocr:
                confidence = max(25, confidence - 15)
            db.add(
                BankTransaction(
                    org_id=job.org_id,
                    txn_date=extracted_date,
                    amount_paise=int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)),
                    utr=utr,
                    description=line.strip()[:240],
                    match_rule="UNMATCHED",
                    confidence=confidence,
                    review_status="needs_review",
                    source_file=f"{path.name}#p{page_number}",
                    confirmed=False,
                )
            )
            candidates += 1
            if candidates >= 25:
                break
    job.rows_read = candidates
    job.rows_saved = candidates
    job.detected_source = "pdf_ocr" if used_ocr else "pdf"
    job.needs_review = True
    job.status = "validation_required" if candidates else "failed"
    job.message = (
        f"Extracted {candidates} candidate credit lines with page provenance and confidence scores. They remain excluded from totals until you confirm them."
        if candidates
        else "No credit lines were found. The PDF was not posted into reconciliation."
    )
    db.commit()
