from fastapi import APIRouter
from fastapi.responses import FileResponse, StreamingResponse

from app.route_support import *

router = APIRouter(tags=["Reports"])


@router.get("/reports/schedules")
def list_report_schedules(
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    query = scoped_query(db, ReportSchedule, ctx.org.id)
    total = query.count()
    schedules = (
        query.order_by(ReportSchedule.created_at.desc(), ReportSchedule.id)
        .offset((page - 1) * pageSize)
        .limit(pageSize)
        .all()
    )
    return paginated_envelope([_schedule_payload(item) for item in schedules], total, page, pageSize)


def _schedule_payload(item: ReportSchedule) -> dict:
    return {
        "id": item.id,
        "reportId": item.report_id,
        "cadence": item.cadence,
        "dateRange": item.date_range,
        "recipients": json.loads(item.recipients or "[]"),
        "active": item.active,
        "nextRunAt": item.next_run_at.isoformat(),
        "lastRunAt": item.last_run_at.isoformat() if item.last_run_at else None,
        "lastStatus": item.last_status,
        "lastDeliveryStatus": item.last_delivery_status,
        "hasExport": bool(item.last_export_path),
    }


@router.post("/reports/schedules")
def create_report_schedule(body: ReportScheduleIn, ctx: Context = Depends(WRITE_FINANCE), db: Session = Depends(get_db)):
    valid_reports = {"weekly", "reconciliation", "cod", "prepaid", "refunds", "recovery", "deductions", "unmatched"}
    if body.reportId not in valid_reports:
        raise HTTPException(status_code=400, detail="Choose a report from the report catalog.")
    if body.cadence not in {"weekly", "monthly"}:
        raise HTTPException(status_code=400, detail="Choose weekly or monthly delivery.")
    if body.dateRange not in {"last_7_days", "last_30_days", "last_90_days", "previous_month"}:
        raise HTTPException(status_code=400, detail="Choose a supported scheduled date range.")
    from app.reporting import next_report_run

    item = ReportSchedule(
        org_id=ctx.org.id,
        created_by=ctx.user.id,
        report_id=body.reportId,
        cadence=body.cadence,
        date_range=body.dateRange,
        recipients=json.dumps(body.recipients),
        next_run_at=next_report_run(body.cadence),
    )
    db.add(item)
    audit(db, ctx, "REPORT_SCHEDULE_CREATED", f"Scheduled {body.reportId} {body.cadence}.", item.id)
    db.commit()
    return _schedule_payload(item)


@router.delete("/reports/schedules/{schedule_id}")
def cancel_report_schedule(schedule_id: str, ctx: Context = Depends(WRITE_FINANCE), db: Session = Depends(get_db)):
    item = get_owned_or_404(db, ReportSchedule, schedule_id, ctx.org.id, "That report schedule is not in this workspace.")
    item.active = False
    audit(db, ctx, "REPORT_SCHEDULE_CANCELLED", f"Cancelled {item.report_id} schedule.", item.id)
    db.commit()
    return {"ok": True}


@router.get("/reports/schedules/{schedule_id}/download")
def download_scheduled_report(schedule_id: str, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    item = get_owned_or_404(db, ReportSchedule, schedule_id, ctx.org.id, "No scheduled report export is available yet.")
    if not item.last_export_path:
        raise HTTPException(status_code=404, detail="No scheduled report export is available yet.")
    from pathlib import Path

    path = Path(item.last_export_path).resolve()
    if path.parent != STORAGE.resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="The scheduled report file is no longer available.")
    audit(db, ctx, "DATA_EXPORT", f"Downloaded scheduled {item.report_id} report.", item.id)
    db.commit()
    return FileResponse(path, media_type="text/csv", filename=f"{item.report_id}-{item.last_run_at:%Y%m%d}.csv")


def _safe_export_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


@router.get("/reports")
def reports(
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    catalog = [
        ("weekly", "Weekly financial summary"),
        ("reconciliation", "Monthly reconciliation"),
        ("cod", "COD reconciliation"),
        ("prepaid", "Prepaid settlement report"),
        ("refunds", "Refund report"),
        ("recovery", "Recovery report"),
        ("deductions", "Provider deduction report"),
        ("unmatched", "Unmatched bank credits"),
    ]
    items = [{"id": key, "name": label} for key, label in catalog]
    start = (page - 1) * pageSize
    return paginated_envelope(items[start : start + pageSize], len(items), page, pageSize)


@router.get("/reports/{report_id}")
def report_preview(
    report_id: str,
    start: str | None = None,
    end: str | None = None,
    page: int = Query(1, ge=1),
    pageSize: int = Query(100, ge=1, le=200),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    rows = _filter_report_range(_report_rows(db, ctx.org.id, report_id), start, end)
    offset = (page - 1) * pageSize
    paged_rows = rows[offset : offset + pageSize]
    return {
        "id": report_id,
        "columns": list(rows[0].keys()) if rows else [],
        "rows": paged_rows,
        "items": paged_rows,
        "total": len(rows),
        "page": page,
        "pageSize": pageSize,
        "hasMore": page * pageSize < len(rows),
    }


@router.get("/reports/{report_id}/export")
def report_export(report_id: str, start: str | None = None, end: str | None = None, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    import csv
    import io

    rows = _filter_report_range(_report_rows(db, ctx.org.id, report_id), start, end)
    buffer = io.StringIO()
    if rows:
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows({key: _safe_export_cell(value) for key, value in row.items()} for row in rows)
    audit(db, ctx, "DATA_EXPORT", f"Exported {report_id}.", report_id)
    db.commit()
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{report_id}.csv"'},
    )


@router.get("/reports/{report_id}/export.xlsx")
def report_export_excel(report_id: str, start: str | None = None, end: str | None = None, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    from io import BytesIO
    from openpyxl import Workbook

    rows = _filter_report_range(_report_rows(db, ctx.org.id, report_id), start, end)
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(title=report_id[:31])
    if rows:
        columns = list(rows[0].keys())
        sheet.append(columns)
        for row in rows:
            sheet.append([_safe_export_cell(row.get(column)) for column in columns])
    else:
        sheet.append(["No data in selected date range"])
    buffer = BytesIO()
    workbook.save(buffer)
    audit(db, ctx, "DATA_EXPORT", f"Exported {report_id} to Excel.", report_id)
    db.commit()
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{report_id}.xlsx"'},
    )
