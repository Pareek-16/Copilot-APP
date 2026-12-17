"""Predictive Budget Intelligence Engine."""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from typing import Any

from app.services.financial_engine import filter_df_by_range, transactions_to_df


def compute_budget_forecasts(
    transactions: list[dict[str, Any]],
    budgets: list[dict[str, Any]],
    today: date | None = None,
) -> dict[str, Any]:
    """Calculate current spend, avg daily expenditure, remaining days, projected EOM spend, and forecast chart data."""
    ref = today or date.today()
    days_in_month = monthrange(ref.year, ref.month)[1]
    days_elapsed = max(1, ref.day)
    remaining_days = max(0, days_in_month - days_elapsed)

    df = transactions_to_df(transactions)
    month_start = ref.replace(day=1)
    cur_df = filter_df_by_range(df, month_start, ref)
    cur_debits = cur_df[cur_df["txn_type"] == "debit"] if not cur_df.empty else cur_df

    # Historical months available for uncertainty & pacing disclosure
    hist_months = 0
    if not df.empty:
        cur_month_key = ref.strftime("%Y-%m")
        hist_months = int(df.loc[df["month_key"] != cur_month_key, "month_key"].nunique())

    uncertainty_level = "high" if days_elapsed < 5 or hist_months == 0 else ("moderate" if hist_months == 1 or days_elapsed < 12 else "low")
    uncertainty_note = (
        f"Forecast based on {days_elapsed} elapsed days in {ref.strftime('%B %Y')} and {hist_months} prior month(s) of history. "
        + (
            "Early-month or limited-history projections carry higher variance."
            if uncertainty_level != "low"
            else "Multi-month history provides a stable pacing baseline."
        )
    )

    total_spent = round(float(cur_debits["amount"].sum()), 2) if not cur_debits.empty else 0.0
    overall_avg_daily = round(total_spent / days_elapsed, 2)
    overall_projected = round(total_spent + overall_avg_daily * remaining_days, 2)
    total_budget_limit = round(sum(float(b["monthly_limit"]) for b in budgets), 2)

    # Category-level forecasts
    cat_spend = cur_debits.groupby("category")["amount"].sum().to_dict() if not cur_debits.empty else {}
    category_forecasts: list[dict[str, Any]] = []
    for b in budgets:
        cat = b["category"]
        limit = float(b["monthly_limit"])
        spent = round(float(cat_spend.get(cat, 0.0)), 2)
        avg_daily = round(spent / days_elapsed, 2)
        projected = round(spent + avg_daily * remaining_days, 2)
        current_util = round((spent / limit) * 100, 1) if limit > 0 else 0.0
        projected_util = round((projected / limit) * 100, 1) if limit > 0 else 0.0
        will_exceed = projected > limit
        overrun_amount = round(max(0.0, projected - limit), 2)
        safe_daily_allowance = round(max(0.0, (limit - spent) / max(1, remaining_days)), 2) if remaining_days > 0 else 0.0

        warning_msg = None
        if spent > limit:
            warning_msg = f"You have already exceeded your ₹{limit:,.0f} {cat} budget by ₹{spent - limit:,.0f}."
        elif will_exceed:
            warning_msg = (
                f"At ₹{avg_daily:,.0f}/day, projected {cat} spend is ₹{projected:,.0f} — "
                f"you may exceed your ₹{limit:,.0f} budget by ₹{overrun_amount:,.0f}."
            )

        category_forecasts.append(
            {
                "id": b["id"],
                "category": cat,
                "monthly_limit": limit,
                "current_spending": spent,
                "avg_daily_expenditure": avg_daily,
                "projected_expenditure": projected,
                "current_utilization_pct": current_util,
                "projected_utilization_pct": projected_util,
                "will_exceed": will_exceed,
                "projected_overrun": overrun_amount,
                "safe_daily_allowance": safe_daily_allowance,
                "alert_threshold_pct": int(b.get("alert_threshold_pct", 80)),
                "warning_message": warning_msg,
            }
        )

    category_forecasts.sort(key=lambda x: x["projected_utilization_pct"], reverse=True)

    # Daily cumulative forecast curve for chart: day 1..days_in_month
    daily_map: dict[int, float] = {}
    if not cur_debits.empty:
        for _, row in cur_debits.iterrows():
            d_day = row["txn_date_dt"].day
            daily_map[d_day] = daily_map.get(d_day, 0.0) + float(row["amount"])

    forecast_series: list[dict[str, Any]] = []
    cum_actual = 0.0
    for day_num in range(1, days_in_month + 1):
        if day_num <= days_elapsed:
            cum_actual += daily_map.get(day_num, 0.0)
            actual_val: float | None = round(cum_actual, 2)
            projected_val: float | None = round(cum_actual, 2) if day_num == days_elapsed else None
        else:
            actual_val = None
            projected_val = round(total_spent + overall_avg_daily * (day_num - days_elapsed), 2)
        forecast_series.append(
            {
                "day": f"Day {day_num}",
                "day_num": day_num,
                "actual_cumulative": actual_val,
                "projected_cumulative": projected_val,
                "budget_limit": total_budget_limit if total_budget_limit > 0 else None,
            }
        )

    return {
        "month_label": ref.strftime("%B %Y"),
        "days_elapsed": days_elapsed,
        "remaining_days": remaining_days,
        "days_in_month": days_in_month,
        "overall": {
            "current_spending": total_spent,
            "avg_daily_expenditure": overall_avg_daily,
            "projected_expenditure": overall_projected,
            "total_budget_limit": total_budget_limit,
            "expected_utilization_pct": round((overall_projected / total_budget_limit) * 100, 1)
            if total_budget_limit > 0
            else None,
        },
        "uncertainty": {
            "level": uncertainty_level,
            "historical_months": hist_months,
            "disclosure": uncertainty_note,
        },
        "category_forecasts": category_forecasts,
        "forecast_series": forecast_series,
    }
