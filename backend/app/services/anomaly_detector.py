"""Explainable Statistical Spending Anomaly & Pattern Detection Engine.

Distinguishes unusual spending patterns from confirmed fraud.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean, stdev
from typing import Any

import pandas as pd

from app.services.financial_engine import transactions_to_df
from app.services.transaction_processor import detect_existing_duplicates


SENSITIVITY_Z = {
    "conservative": 2.4,
    "balanced": 1.85,
    "sensitive": 1.4,
}


def detect_spending_anomalies(
    transactions: list[dict[str, Any]],
    recurring_payments: list[dict[str, Any]],
    sensitivity: str = "balanced",
) -> list[dict[str, Any]]:
    """Run explainable anomaly detection over stored transactions.

    Returns structured alerts with pattern, reason, historical comparison, severity, and recommended action.
    """
    if not transactions:
        return []

    z_threshold = SENSITIVITY_Z.get(sensitivity, 1.85)
    df = transactions_to_df(transactions)
    debits = df[df["txn_type"] == "debit"].copy()
    if debits.empty:
        return []

    alerts: list[dict[str, Any]] = []
    today = date.today()
    cur_start = today.replace(day=1)
    prev_end = cur_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=90)

    # 1. Unusually large individual expenses (category z-score + IQR fallback)
    for cat, group in debits.groupby("category"):
        amounts = group["amount"].tolist()
        if len(amounts) < 4:
            continue
        avg_amt = mean(amounts)
        sd_amt = stdev(amounts) if len(amounts) >= 2 else 0.0
        q1 = float(group["amount"].quantile(0.25))
        q3 = float(group["amount"].quantile(0.75))
        iqr_fence = q3 + 1.5 * (q3 - q1)
        stat_fence = max(avg_amt + z_threshold * sd_amt, iqr_fence) if sd_amt > 0 else avg_amt * 2.5

        for _, row in group.iterrows():
            amt = float(row["amount"])
            if amt > stat_fence and amt >= 1000 and amt >= avg_amt * 1.65:
                ratio = round(amt / max(avg_amt, 1.0), 1)
                severity = "high" if amt >= avg_amt * 3.0 or amt >= 10000 else "medium"
                alerts.append(
                    {
                        "alert_type": "unusual_spending",
                        "severity": severity,
                        "title": f"Unusually large {cat} expense: ₹{amt:,.0f} at {row['merchant']}",
                        "message": (
                            f"Unusual spending pattern detected (not confirmed fraud): ₹{amt:,.2f} paid to "
                            f"{row['merchant']} on {row['txn_date']}."
                        ),
                        "reason": (
                            f"Transaction is {ratio}x higher than your historical {cat} average "
                            f"(₹{avg_amt:,.0f}) and exceeds the statistical threshold (₹{stat_fence:,.0f})."
                        ),
                        "historical_comparison": f"{cat} historical mean: ₹{avg_amt:,.0f} across {len(amounts)} transactions.",
                        "recommended_action": "Verify this merchant charge was intentional and update your budget if it was a planned purchase.",
                        "related_transaction_id": row["id"],
                        "related_category": str(cat),
                    }
                )

    # 2. Sudden MoM increases in category spending
    cur_deb = debits[(debits["txn_date_dt"] >= cur_start) & (debits["txn_date_dt"] <= today)]
    hist_deb = debits[(debits["txn_date_dt"] >= prev_start) & (debits["txn_date_dt"] <= prev_end)]
    if not cur_deb.empty and not hist_deb.empty:
        hist_months = max(1, hist_deb["month_key"].nunique())
        hist_cat_monthly = (hist_deb.groupby("category")["amount"].sum() / hist_months).to_dict()
        cur_cat = cur_deb.groupby("category")["amount"].sum().to_dict()
        for cat, c_amt in cur_cat.items():
            h_avg = float(hist_cat_monthly.get(cat, 0.0))
            if h_avg >= 400 and c_amt > h_avg * 1.45 and (c_amt - h_avg) >= 750:
                pct_jump = round(((c_amt - h_avg) / h_avg) * 100, 1)
                alerts.append(
                    {
                        "alert_type": "spending_change",
                        "severity": "high" if pct_jump >= 75 else "medium",
                        "title": f"Spike in {cat} spending (+{pct_jump:.0f}% vs 3-month avg)",
                        "message": f"{cat} spending has reached ₹{c_amt:,.0f} this month, significantly above your recent monthly norm.",
                        "reason": f"Current month total exceeds your {hist_months}-month average of ₹{h_avg:,.0f} by ₹{c_amt - h_avg:,.0f}.",
                        "historical_comparison": f"Prior {hist_months}-month monthly average: ₹{h_avg:,.0f}.",
                        "recommended_action": f"Review recent {cat} UPI payments and pause discretionary spend in this category.",
                        "related_transaction_id": None,
                        "related_category": str(cat),
                    }
                )

    # 3. Unexpected first-time high-value merchant transactions
    if not cur_deb.empty and not hist_deb.empty:
        known_merchants = set(hist_deb["merchant_normalized"].tolist())
        overall_median = float(debits["amount"].median()) if not debits.empty else 500.0
        for _, row in cur_deb.iterrows():
            m_norm = str(row["merchant_normalized"])
            amt = float(row["amount"])
            if m_norm not in known_merchants and amt >= max(3000.0, overall_median * 3.5):
                alerts.append(
                    {
                        "alert_type": "unusual_spending",
                        "severity": "medium",
                        "title": f"First-time high-value payment to {row['merchant']}",
                        "message": f"New merchant {row['merchant']} charged ₹{amt:,.0f} on {row['txn_date']} (unusual pattern — not confirmed fraud).",
                        "reason": "Merchant has no prior payment history in your account and exceeds 3.5x your median transaction size.",
                        "historical_comparison": f"Median UPI transaction amount: ₹{overall_median:,.0f}.",
                        "recommended_action": "Confirm you recognize this payee and verify the UPI reference if unexpected.",
                        "related_transaction_id": row["id"],
                        "related_category": str(row["category"]),
                    }
                )

    # 4. Potential repeated / duplicate transactions
    dups = detect_existing_duplicates(transactions)
    for dup in dups:
        t1 = dup["primary"]
        t2 = dup["duplicate"]
        alerts.append(
            {
                "alert_type": "potential_duplicate",
                "severity": "medium",
                "title": f"Possible duplicate UPI payment: ₹{dup['amount']:,.0f} to {dup['merchant']}",
                "message": (
                    f"Two matching ₹{dup['amount']:,.2f} transactions to {dup['merchant']} occurred "
                    f"on {t1['txn_date']} and {t2['txn_date']}."
                ),
                "reason": "Identical amount and matching merchant within 24 hours.",
                "historical_comparison": f"Transactions #{t1['id'][:8]} and #{t2['id'][:8]} share amount and merchant.",
                "recommended_action": "Check your bank/UPI app statement to confirm whether a refund is due or delete the duplicate entry.",
                "related_transaction_id": t2["id"],
                "related_category": str(t2.get("category", "Other")),
            }
        )

    # 5. Unusual recurring payment amount changes (>15% variance)
    rec_map = {r["merchant_normalized"]: r for r in recurring_payments if r.get("status") != "dismissed"}
    if not cur_deb.empty and rec_map:
        for _, row in cur_deb.iterrows():
            m_norm = str(row["merchant_normalized"])
            if m_norm in rec_map:
                expected = float(rec_map[m_norm]["expected_amount"])
                actual = float(row["amount"])
                if expected > 0 and abs(actual - expected) / expected >= 0.15 and abs(actual - expected) >= 50:
                    diff_pct = round(((actual - expected) / expected) * 100, 1)
                    direction = "higher" if actual > expected else "lower"
                    alerts.append(
                        {
                            "alert_type": "unusual_spending",
                            "severity": "medium",
                            "title": f"Recurring bill change at {row['merchant']} ({diff_pct:+.1f}%)",
                            "message": f"You paid ₹{actual:,.0f} vs your usual recurring amount of ₹{expected:,.0f}.",
                            "reason": f"Payment is {abs(diff_pct):.1f}% {direction} than the historical recurring expectation.",
                            "historical_comparison": f"Historical recurring amount: ₹{expected:,.0f} ({rec_map[m_norm]['frequency']}).",
                            "recommended_action": "Check whether your plan tariff changed, late fees applied, or usage spiked.",
                            "related_transaction_id": row["id"],
                            "related_category": str(row["category"]),
                        }
                    )

    # Deduplicate alerts by title
    deduped: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    for a in alerts:
        if a["title"] not in seen_titles:
            seen_titles.add(a["title"])
            deduped.append(a)
    return deduped
