"""Read-only Financial What-If Simulator.

Never executes real transactions or mutates stored financial records.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.services.financial_engine import filter_df_by_range, transactions_to_df


def simulate_what_if(
    transactions: list[dict[str, Any]],
    budgets: list[dict[str, Any]],
    amount: float,
    category: str,
    description: str,
    is_recurring_monthly: bool = False,
) -> dict[str, Any]:
    """Simulate the financial impact of a hypothetical expense on budgets and remaining funds."""
    today = date.today()
    month_start = today.replace(day=1)
    df = transactions_to_df(transactions)
    cur_df = filter_df_by_range(df, month_start, today)

    cur_income = round(float(cur_df.loc[cur_df["txn_type"] == "credit", "amount"].sum()), 2) if not cur_df.empty else 0.0
    cur_expenses = round(float(cur_df.loc[cur_df["txn_type"] == "debit", "amount"].sum()), 2) if not cur_df.empty else 0.0

    cur_cat_spent = 0.0
    if not cur_df.empty:
        cur_cat_spent = round(
            float(cur_df.loc[(cur_df["txn_type"] == "debit") & (cur_df["category"] == category), "amount"].sum()),
            2,
        )

    cat_budget_obj = next((b for b in budgets if b["category"] == category), None)
    cat_budget_limit = float(cat_budget_obj["monthly_limit"]) if cat_budget_obj else None

    new_cat_spent = round(cur_cat_spent + amount, 2)
    new_total_expenses = round(cur_expenses + amount, 2)
    total_budget_limit = round(sum(float(b["monthly_limit"]) for b in budgets), 2)

    cur_cat_util = round((cur_cat_spent / cat_budget_limit) * 100, 1) if cat_budget_limit else None
    new_cat_util = round((new_cat_spent / cat_budget_limit) * 100, 1) if cat_budget_limit else None
    exceeds_cat_budget = bool(cat_budget_limit is not None and new_cat_spent > cat_budget_limit)

    cur_net_funds = round(cur_income - cur_expenses, 2) if cur_income > 0 else None
    new_net_funds = round(cur_income - new_total_expenses, 2) if cur_income > 0 else None

    cur_overall_budget_util = round((cur_expenses / total_budget_limit) * 100, 1) if total_budget_limit > 0 else None
    new_overall_budget_util = round((new_total_expenses / total_budget_limit) * 100, 1) if total_budget_limit > 0 else None

    annualized_impact = round(amount * 12, 2) if is_recurring_monthly else round(amount, 2)

    if exceeds_cat_budget and cat_budget_limit is not None:
        over_by = round(new_cat_spent - cat_budget_limit, 2)
        verdict = f"Exceeds your ₹{cat_budget_limit:,.0f} {category} budget by ₹{over_by:,.0f}."
        risk_level = "high"
    elif new_cat_util is not None and new_cat_util >= 80:
        verdict = f"Pushes {category} budget utilization to {new_cat_util}% (approaching limit)."
        risk_level = "medium"
    elif cur_net_funds is not None and new_net_funds is not None and new_net_funds < 0:
        verdict = f"Turns your current monthly net cashflow negative (₹{new_net_funds:,.0f})."
        risk_level = "high"
    else:
        verdict = f"Fits within your current {category} allocation."
        risk_level = "low"

    return {
        "simulation_only": True,
        "scenario": {
            "description": description,
            "category": category,
            "hypothetical_amount": round(amount, 2),
            "is_recurring_monthly": is_recurring_monthly,
            "annualized_impact": annualized_impact,
        },
        "before": {
            "category_spent": cur_cat_spent,
            "category_budget": cat_budget_limit,
            "category_utilization_pct": cur_cat_util,
            "total_expenses": cur_expenses,
            "total_income": cur_income,
            "remaining_funds": cur_net_funds,
            "overall_budget_utilization_pct": cur_overall_budget_util,
        },
        "after": {
            "category_spent": new_cat_spent,
            "category_budget": cat_budget_limit,
            "category_utilization_pct": new_cat_util,
            "total_expenses": new_total_expenses,
            "total_income": cur_income,
            "remaining_funds": new_net_funds,
            "overall_budget_utilization_pct": new_overall_budget_util,
        },
        "exceeds_category_budget": exceeds_cat_budget,
        "risk_level": risk_level,
        "verdict": verdict,
        "comparison_chart": [
            {"label": f"{category} (Before)", "spent": cur_cat_spent, "budget": cat_budget_limit or 0},
            {"label": f"{category} (Simulated)", "spent": new_cat_spent, "budget": cat_budget_limit or 0},
        ],
    }
