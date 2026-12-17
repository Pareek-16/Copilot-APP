"""Deterministic Pandas/Python Financial Calculation & Insight Engine."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

import pandas as pd


def resolve_date_range(
    preset: str = "this_month",
    start_date: date | None = None,
    end_date: date | None = None,
    today: date | None = None,
) -> tuple[date, date, str]:
    """Resolve UI date presets into exact inclusive (start, end, label) bounds."""
    ref = today or date.today()
    if preset == "this_week":
        start = ref - timedelta(days=ref.weekday())
        return start, ref, "This Week"
    if preset == "last_month":
        first_this = ref.replace(day=1)
        end = first_this - timedelta(days=1)
        start = end.replace(day=1)
        return start, end, "Last Month"
    if preset == "last_3_months":
        month = ref.month - 2
        year = ref.year
        if month <= 0:
            month += 12
            year -= 1
        start = date(year, month, 1)
        return start, ref, "Last 3 Months"
    if preset == "custom" and start_date and end_date:
        if start_date > end_date:
            start_date, end_date = end_date, start_date
        return start_date, end_date, f"{start_date.isoformat()} to {end_date.isoformat()}"
    return ref.replace(day=1), ref, "This Month"


def transactions_to_df(transactions: list[dict[str, Any]]) -> pd.DataFrame:
    if not transactions:
        return pd.DataFrame(
            columns=[
                "id",
                "txn_date",
                "merchant",
                "merchant_normalized",
                "amount",
                "txn_type",
                "category",
                "is_recurring",
                "is_anomaly",
                "is_potential_duplicate",
            ]
        )
    df = pd.DataFrame(transactions)
    df["txn_date_dt"] = pd.to_datetime(df["txn_date"]).dt.date
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    df["month_key"] = pd.to_datetime(df["txn_date"]).dt.strftime("%Y-%m")
    return df


def filter_df_by_range(df: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    if df.empty:
        return df
    mask = (df["txn_date_dt"] >= start) & (df["txn_date_dt"] <= end)
    return df.loc[mask].copy()


def compute_dashboard_analytics(
    transactions: list[dict[str, Any]],
    budgets: list[dict[str, Any]],
    recurring_payments: list[dict[str, Any]],
    preset: str = "this_month",
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """Compute all dashboard KPIs, charts, budget utilization, and data-backed insights."""
    today = date.today()
    range_start, range_end, range_label = resolve_date_range(preset, start_date, end_date, today)
    df = transactions_to_df(transactions)
    scoped_df = filter_df_by_range(df, range_start, range_end)

    if scoped_df.empty:
        total_income = 0.0
        total_expenses = 0.0
        txn_count = 0
    else:
        total_income = round(float(scoped_df.loc[scoped_df["txn_type"] == "credit", "amount"].sum()), 2)
        total_expenses = round(float(scoped_df.loc[scoped_df["txn_type"] == "debit", "amount"].sum()), 2)
        txn_count = int(len(scoped_df))

    has_sufficient_savings_data = total_income > 0 and txn_count >= 2
    savings_estimate = round(total_income - total_expenses, 2) if has_sufficient_savings_data else None

    active_month_start = today.replace(day=1)
    active_month_df = filter_df_by_range(df, active_month_start, today)
    month_debits = (
        active_month_df[active_month_df["txn_type"] == "debit"]
        if not active_month_df.empty
        else pd.DataFrame(columns=["category", "amount"])
    )
    month_cat_spend = month_debits.groupby("category")["amount"].sum().to_dict() if not month_debits.empty else {}

    total_budget_limit = round(sum(float(b["monthly_limit"]) for b in budgets), 2)
    total_budgeted_spent = round(sum(float(month_cat_spend.get(b["category"], 0.0)) for b in budgets), 2)
    remaining_budget = round(total_budget_limit - total_budgeted_spent, 2) if total_budget_limit > 0 else None

    budget_utilization: list[dict[str, Any]] = []
    for b in budgets:
        cat = b["category"]
        limit = float(b["monthly_limit"])
        spent = round(float(month_cat_spend.get(cat, 0.0)), 2)
        pct = round((spent / limit) * 100, 1) if limit > 0 else 0.0
        budget_utilization.append(
            {
                "id": b["id"],
                "category": cat,
                "monthly_limit": limit,
                "spent": spent,
                "remaining": round(limit - spent, 2),
                "utilization_pct": pct,
                "alert_threshold_pct": int(b.get("alert_threshold_pct", 80)),
                "status": "exceeded" if pct >= 100 else ("warning" if pct >= int(b.get("alert_threshold_pct", 80)) else "healthy"),
            }
        )
    budget_utilization.sort(key=lambda x: x["utilization_pct"], reverse=True)

    category_expenses: list[dict[str, Any]] = []
    if not scoped_df.empty:
        deb = scoped_df[scoped_df["txn_type"] == "debit"]
        if not deb.empty:
            grouped = deb.groupby("category")["amount"].agg(["sum", "count"]).reset_index()
            grouped = grouped.sort_values(by="sum", ascending=False)
            for _, row in grouped.iterrows():
                amt = round(float(row["sum"]), 2)
                share = round((amt / total_expenses) * 100, 1) if total_expenses > 0 else 0.0
                category_expenses.append(
                    {
                        "category": str(row["category"]),
                        "amount": amt,
                        "count": int(row["count"]),
                        "share_pct": share,
                    }
                )

    monthly_trends: list[dict[str, Any]] = []
    if not df.empty:
        pivot = (
            df.groupby(["month_key", "txn_type"])["amount"]
            .sum()
            .unstack(fill_value=0.0)
            .reset_index()
            .sort_values("month_key")
        )
        for _, row in pivot.tail(6).iterrows():
            inc = round(float(row.get("credit", 0.0)), 2)
            exp = round(float(row.get("debit", 0.0)), 2)
            monthly_trends.append(
                {
                    "month": str(row["month_key"]),
                    "income": inc,
                    "expenses": exp,
                    "savings": round(inc - exp, 2),
                }
            )

    daily_expenditure: list[dict[str, Any]] = []
    if not scoped_df.empty:
        deb = scoped_df[scoped_df["txn_type"] == "debit"]
        if not deb.empty:
            daily_grouped = deb.groupby("txn_date")["amount"].sum().reset_index().sort_values("txn_date")
            for _, row in daily_grouped.iterrows():
                daily_expenditure.append(
                    {"date": str(row["txn_date"]), "amount": round(float(row["amount"]), 2)}
                )

    top_merchants: list[dict[str, Any]] = []
    if not scoped_df.empty:
        deb = scoped_df[scoped_df["txn_type"] == "debit"]
        if not deb.empty:
            m_grouped = deb.groupby("merchant")["amount"].agg(["sum", "count"]).reset_index().sort_values("sum", ascending=False)
            for _, row in m_grouped.head(8).iterrows():
                top_merchants.append(
                    {
                        "merchant": str(row["merchant"]),
                        "amount": round(float(row["sum"]), 2),
                        "count": int(row["count"]),
                    }
                )

    insights = generate_data_backed_insights(df, budgets, recurring_payments, today)

    return {
        "date_range": {
            "preset": preset,
            "start_date": range_start.isoformat(),
            "end_date": range_end.isoformat(),
            "label": range_label,
        },
        "summary": {
            "total_income": total_income,
            "total_expenses": total_expenses,
            "remaining_budget": remaining_budget,
            "total_budget_limit": total_budget_limit,
            "savings_estimate": savings_estimate,
            "has_sufficient_savings_data": has_sufficient_savings_data,
            "transaction_count": txn_count,
            "average_expense": round(total_expenses / max(1, int((scoped_df["txn_type"] == "debit").sum())), 2)
            if not scoped_df.empty and (scoped_df["txn_type"] == "debit").sum() > 0
            else 0.0,
        },
        "charts": {
            "income_vs_expenses": [
                {"name": "Income", "amount": total_income},
                {"name": "Expenses", "amount": total_expenses},
            ],
            "monthly_trends": monthly_trends,
            "category_expenses": category_expenses,
            "daily_expenditure": daily_expenditure,
            "budget_utilization": budget_utilization,
            "top_merchants": top_merchants,
        },
        "insights": insights,
    }


def generate_data_backed_insights(
    df: pd.DataFrame,
    budgets: list[dict[str, Any]],
    recurring_payments: list[dict[str, Any]],
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Generate factual insights strictly from stored transaction, budget, and recurring records."""
    ref = today or date.today()
    insights: list[dict[str, Any]] = []
    if df.empty:
        return insights

    cur_start = ref.replace(day=1)
    prev_end = cur_start - timedelta(days=1)
    prev_start = prev_end.replace(day=1)

    cur_deb = df[(df["txn_date_dt"] >= cur_start) & (df["txn_date_dt"] <= ref) & (df["txn_type"] == "debit")]
    prev_deb = df[(df["txn_date_dt"] >= prev_start) & (df["txn_date_dt"] <= prev_end) & (df["txn_type"] == "debit")]

    if not cur_deb.empty and not prev_deb.empty:
        cur_cats = cur_deb.groupby("category")["amount"].sum().to_dict()
        prev_cats = prev_deb.groupby("category")["amount"].sum().to_dict()
        biggest_jump: tuple[str, float, float, float] | None = None
        for cat, c_amt in cur_cats.items():
            p_amt = float(prev_cats.get(cat, 0.0))
            if p_amt >= 250 and c_amt > p_amt:
                pct = ((c_amt - p_amt) / p_amt) * 100
                if pct >= 12 and (biggest_jump is None or (c_amt - p_amt) > (biggest_jump[1] - biggest_jump[2])):
                    biggest_jump = (str(cat), float(c_amt), p_amt, round(pct, 1))
        if biggest_jump:
            cat, c_amt, p_amt, pct = biggest_jump
            insights.append(
                {
                    "insight_type": "category_change",
                    "title": f"{cat} spending increased by {pct:.0f}%",
                    "summary": f"You spent ₹{c_amt:,.0f} on {cat} so far this month compared to ₹{p_amt:,.0f} last month.",
                    "metric_value": round(c_amt, 2),
                    "delta_pct": pct,
                    "severity": "warning" if pct >= 25 else "info",
                }
            )

    cur_cat_map = cur_deb.groupby("category")["amount"].sum().to_dict() if not cur_deb.empty else {}
    for b in budgets:
        cat = b["category"]
        limit = float(b["monthly_limit"])
        spent = float(cur_cat_map.get(cat, 0.0))
        if limit > 0 and spent > limit:
            over = spent - limit
            insights.append(
                {
                    "insight_type": "budget_exceeded",
                    "title": f"{cat} budget exceeded by ₹{over:,.0f}",
                    "summary": f"Current {cat} spend is ₹{spent:,.0f} against a monthly budget of ₹{limit:,.0f}.",
                    "metric_value": round(spent, 2),
                    "delta_pct": round(((spent - limit) / limit) * 100, 1),
                    "severity": "critical",
                }
            )
            break

    active_rec = [r for r in recurring_payments if r.get("status") != "dismissed"]
    if active_rec:
        est_monthly = sum(float(r.get("expected_amount", 0)) for r in active_rec if r.get("frequency") == "monthly")
        insights.append(
            {
                "insight_type": "recurring_summary",
                "title": f"{len(active_rec)} recurring payment patterns detected",
                "summary": f"Estimated monthly recurring commitment is ₹{est_monthly:,.0f} across detected merchants. Review on Recurring Payments.",
                "metric_value": round(est_monthly, 2),
                "delta_pct": None,
                "severity": "info",
            }
        )

    if not cur_deb.empty:
        days_elapsed = max(1, ref.day)
        days_in_month = monthrange(ref.year, ref.month)[1]
        cur_total = float(cur_deb["amount"].sum())
        projected = round((cur_total / days_elapsed) * days_in_month, 0)
        insights.append(
            {
                "insight_type": "projected_spend",
                "title": f"Projected monthly expenditure is ₹{projected:,.0f}",
                "summary": f"Based on ₹{cur_total:,.0f} spent over {days_elapsed} days (₹{cur_total / days_elapsed:,.0f}/day avg).",
                "metric_value": projected,
                "delta_pct": None,
                "severity": "info",
            }
        )

    return insights
