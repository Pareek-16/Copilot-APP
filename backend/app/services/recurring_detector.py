"""Recurring Payment Pattern Detection Engine.

Detects repeated merchant patterns and estimates next payment dates clearly labelled as predictions.
Never asserts a subscription is active solely from repeated transactions.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import mean, stdev
from typing import Any

from app.services.transaction_processor import normalize_merchant_key, parse_indian_date


def _classify_interval(avg_days: float) -> tuple[str, int] | None:
    if 5 <= avg_days <= 9:
        return "weekly", 7
    if 12 <= avg_days <= 17:
        return "biweekly", 14
    if 25 <= avg_days <= 36:
        return "monthly", 30
    if 82 <= avg_days <= 98:
        return "quarterly", 90
    if 350 <= avg_days <= 380:
        return "yearly", 365
    return None


def detect_recurring_patterns(
    transactions: list[dict[str, Any]],
    existing_records: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Detect recurring payment candidates from stored debit transactions."""
    existing_by_merchant = {
        r["merchant_normalized"]: r for r in (existing_records or [])
    }

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in transactions:
        if t.get("txn_type") != "debit":
            continue
        m_norm = str(t.get("merchant_normalized") or normalize_merchant_key(t.get("merchant", "")))
        if m_norm == "unknown":
            continue
        grouped[m_norm].append(t)

    detected: list[dict[str, Any]] = []
    for m_norm, txns in grouped.items():
        if len(txns) < 2:
            continue

        # Sort chronologically and collapse same-day entries for interval detection
        txns_sorted = sorted(txns, key=lambda x: x["txn_date"])
        by_day: list[tuple[date, float, dict[str, Any]]] = []
        for t in txns_sorted:
            d = parse_indian_date(t["txn_date"])
            amt = float(t["amount"])
            if by_day and by_day[-1][0] == d:
                continue
            by_day.append((d, amt, t))

        if len(by_day) < 2:
            continue

        intervals = [(by_day[i][0] - by_day[i - 1][0]).days for i in range(1, len(by_day))]
        avg_interval = mean(intervals)
        freq_info = _classify_interval(avg_interval)
        if not freq_info:
            continue

        freq_label, nominal_days = freq_info
        amounts = [x[1] for x in by_day]
        avg_amt = mean(amounts)
        if avg_amt <= 0:
            continue
        amt_cv = (stdev(amounts) / avg_amt) if len(amounts) >= 2 else 0.0

        # Allow slight bill variation for utilities (e.g. electricity) vs strict subscriptions
        latest_cat = str(by_day[-1][2].get("category", "Other"))
        max_cv = 0.25 if latest_cat in {"Utilities", "Rent"} else 0.14
        if amt_cv > max_cv:
            continue

        interval_jitter = (stdev(intervals) / max(1.0, avg_interval)) if len(intervals) >= 2 else 0.08
        confidence = max(0.5, min(0.98, 0.72 + min(len(by_day), 5) * 0.04 - amt_cv * 0.5 - interval_jitter * 0.2))

        last_date = by_day[-1][0]
        estimated_next = last_date + timedelta(days=round(avg_interval) if len(intervals) >= 2 else nominal_days)

        prev = existing_by_merchant.get(m_norm)
        status = prev["status"] if prev else "detected"

        detected.append(
            {
                "merchant": str(by_day[-1][2].get("merchant", m_norm.title())),
                "merchant_normalized": m_norm,
                "category": latest_cat,
                "expected_amount": round(avg_amt, 2),
                "frequency": freq_label,
                "last_payment_date": last_date.isoformat(),
                "estimated_next_date": estimated_next.isoformat(),
                "confidence": round(confidence, 3),
                "status": status,
                "occurrence_count": len(by_day),
            }
        )

    detected.sort(key=lambda r: (r["status"] == "dismissed", -r["expected_amount"]))
    return detected
