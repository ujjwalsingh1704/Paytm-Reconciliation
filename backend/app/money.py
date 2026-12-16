"""Integer paise only. 1 INR = 100 paise. No binary floating point."""

from datetime import date, timedelta


def prepaid_parts(gross: int, fee_bps: int, gst_percent: int) -> tuple[int, int, int]:
    fee = gross * fee_bps // 10000
    gst = fee * gst_percent // 100
    return fee, gst, gross - fee - gst


def cod_parts(collected: int, fee_bps: int, fixed_fee: int, gst_percent: int) -> tuple[int, int, int]:
    fee = collected * fee_bps // 10000 + fixed_fee
    gst = fee * gst_percent // 100
    return fee, gst, collected - fee - gst


def parse_iso(value: str) -> date:
    year, month, day = value.split("-")
    return date(int(year), int(month), int(day))


def iso(value: date) -> str:
    return value.isoformat()


def shift(value: str, days: int) -> str:
    return iso(parse_iso(value) + timedelta(days=days))
