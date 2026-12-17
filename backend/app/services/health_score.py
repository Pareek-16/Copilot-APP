"""Explainable Financial Health Score (0-100) Engine.

Does not fabricate a score when minimum required inputs are missing.
Explicitly states this is an educational financial health indicator, not a credit score.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean, stdev
from typing import Any

from app.services.financial_engine import filter_df_by_range, transactions_to_df


def compute_financial_health_score(
    transactions: list[dict[str, Any]],
    budgets: list[dict[str, Any]],
    recurring_payments: list[dict[str, Any]],
    goals: list[dict[str, Any]],
    monthly_summaries: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute an explainable 0-100 financial health score with factor breakdown and missing-input checks."""
    df = transactions_to_df(transactions)
    today = date.today()
    month_start = today.replace(day=1)
    cur_df = filter_df_by_range(df, month_start, today)

    missing_inputs: list[str] = []
    if len(transactions) < 5:
        missing_inputs.append("At least 5 recorded transactions are needed to evaluate spending habits.")
    has_income = (not df.empty) and float(df.loc[df["txn_type"] == "credit", "amount"].sum()) > 0
    if not has_income:
        missing_inputs.append("Income/credit transactions are needed to assess income-to-expenditure balance.")
    if not budgets:
        missing_inputs.append("At least 1 monthly category budget is needed to measure budget adherence.")

    disclaimer = (
        "Educational personal finance indicator derived from your recorded UPI transactions, budgets, and goals. "
        "It is not a credit score, credit bureau rating, or regulated financial advice."
    )

    if len(transactions) < 5 or not has_income:
        return {
            "sufficient_data": False,
            "overall_score": None,
            "rating_band": "Insufficient Data",
            "missing_inputs": missing_inputs,
            "factors": [],
            "recommendations": [
                "Import a bank/UPI CSV statement with both debit and credit entries.",
                "Set monthly category budgets on the Budgets page.",
                "Add at least one savings goal to track long-term progress.",
            ],
            "history": [],
            "disclaimer": disclaimer,
        }

    # Evaluate across last 30 days or current month (whichever has richer data)
    eval_start = today - timedelta(days=30)
    eval_df = filter_df_by_range(df, eval_start, today)
    if eval_df.empty:
        eval_df = df

    income = float(eval_df.loc[eval_df["txn_type"] == "credit", "amount"].sum())
    expenses = float(eval_df.loc[eval_df["txn_type"] == "debit", "amount"].sum())
    if income == 0:
        # Use overall average monthly income if last 30d had no salary yet
        n_months = max(1, df["month_key"].nunique())
        income = float(df.loc[df["txn_type"] == "credit", "amount"].sum()) / n_months
        expenses = float(df.loc[df["txn_type"] == "debit", "amount"].sum()) / n_months

    # Factor 1: Income & Expenditure Balance (max 25 pts)
    savings_rate = ((income - expenses) / income) if income > 0 else -0.5
    if savings_rate >= 0.30:
        f_balance = 25.0
    elif savings_rate >= 0.20:
        f_balance = 21.0
    elif savings_rate >= 0.10:
        f_balance = 16.0
    elif savings_rate >= 0.0:
        f_balance = 11.0
    else:
        f_balance = max(2.0, 10.0 + savings_rate * 20)

    # Factor 2: Budget Adherence (max 25 pts)
    cur_deb = cur_df[cur_df["txn_type"] == "debit"] if not cur_df.empty else cur_df
    cat_spend = cur_deb.groupby("category")["amount"].sum().to_dict() if not cur_deb.empty else {}
    if budgets:
        adherence_scores: list[float] = []
        for b in budgets:
            limit = float(b["monthly_limit"])
            spent = float(cat_spend.get(b["category"], 0.0))
            ratio = spent / limit if limit > 0 else 1.0
            if ratio <= 0.85:
                adherence_scores.append(1.0)
            elif ratio <= 1.0:
                adherence_scores.append(0.75)
            else:
                adherence_scores.append(max(0.1, 1.0 - (ratio - 1.0)))
        f_budget = round(mean(adherence_scores) * 25.0, 1)
    else:
        f_budget = 12.5  # Neutral partial baseline if user hasn't set budgets yet

    # Factor 3: Spending Consistency (max 20 pts) - lower CV of daily spend is better
    deb_all = eval_df[eval_df["txn_type"] == "debit"]
    if not deb_all.empty and len(deb_all) >= 4:
        daily_sums = deb_all.groupby("txn_date")["amount"].sum().tolist()
        avg_d = mean(daily_sums)
        cv_d = (stdev(daily_sums) / avg_d) if (len(daily_sums) >= 2 and avg_d > 0) else 0.5
        f_consistency = round(max(4.0, min(20.0, 20.0 - cv_d * 8.0)), 1)
    else:
        f_consistency = 12.0

    # Factor 4: Recurring Expense Burden (max 15 pts) - recurring / income <= 45% is healthy
    active_rec = [r for r in recurring_payments if r.get("status") != "dismissed"]
    monthly_rec = sum(
        float(r["expected_amount"])
        for r in active_rec
        if r.get("frequency") == "monthly"
    )
    rec_ratio = (monthly_rec / income) if income > 0 else 0.5
    if rec_ratio <= 0.30:
        f_recurring = 15.0
    elif rec_ratio <= 0.45:
        f_recurring = 12.0
    elif rec_ratio <= 0.60:
        f_recurring = 8.0
    else:
        f_recurring = 4.0

    # Factor 5: Savings Goal Progress (max 15 pts)
    active_goals = [g for g in goals if g.get("status") != "paused"]
    if active_goals:
        progress_ratios = [
            min(1.0, float(g.get("current_amount", 0)) / max(1.0, float(g["target_amount"])))
            for g in active_goals
        ]
        f_goals = round(5.0 + mean(progress_ratios) * 10.0, 1)
    else:
        missing_inputs.append("No active savings goals configured; goal factor uses baseline 5/15.")
        f_goals = 5.0

    overall = round(min(100.0, f_balance + f_budget + f_consistency + f_recurring + f_goals), 1)
    band = "Strong" if overall >= 80 else ("Stable" if overall >= 65 else ("Needs Attention" if overall >= 45 else "At Risk"))

    factors = [
        {
            "name": "Income & Expenditure Balance",
            "score": round(f_balance, 1),
            "max_score": 25,
            "metric": f"{round(savings_rate * 100, 1)}% savings rate",
            "explanation": f"Income ₹{income:,.0f} vs Expenses ₹{expenses:,.0f} over the evaluation window.",
        },
        {
            "name": "Budget Adherence",
            "score": round(f_budget, 1),
            "max_score": 25,
            "metric": f"{len(budgets)} tracked budget(s)" if budgets else "No budgets set",
            "explanation": "Measures how closely current category spend stays within your monthly limits.",
        },
        {
            "name": "Spending Consistency",
            "score": round(f_consistency, 1),
            "max_score": 20,
            "metric": f"{len(deb_all)} debit txns",
            "explanation": "Evaluates day-to-day variance in outflow to spot erratic spending spikes.",
        },
        {
            "name": "Recurring Expense Burden",
            "score": round(f_recurring, 1),
            "max_score": 15,
            "metric": f"{round(rec_ratio * 100, 1)}% of income",
            "explanation": f"Monthly recurring commitments (~₹{monthly_rec:,.0f}) relative to monthly income.",
        },
        {
            "name": "Savings Goal Progress",
            "score": round(f_goals, 1),
            "max_score": 15,
            "metric": f"{len(active_goals)} active goal(s)",
            "explanation": "Tracks cumulative progress toward your user-defined financial targets.",
        },
    ]

    recommendations: list[str] = []
    if savings_rate < 0.20:
        recommendations.append("Aim to lift your monthly savings rate above 20% by trimming top discretionary categories.")
    if budgets and f_budget < 18:
        recommendations.append("One or more category budgets are strained; review Predictive Forecasts to curb daily spend.")
    if rec_ratio > 0.45:
        recommendations.append("Fixed/recurring obligations exceed 45% of income; audit unused subscriptions.")
    if not active_goals:
        recommendations.append("Create a concrete emergency fund or savings goal in Settings/Dashboard to build momentum.")
    if not recommendations:
        recommendations.append("Your financial rhythm is well balanced; consider channeling surplus savings into your top goal.")

    history = [
        {"month": ms["month_key"], "score": ms["health_score"]}
        for ms in sorted(monthly_summaries or [], key=lambda x: x["month_key"])
        if ms.get("health_score") is not None
    ]

    return {
        "sufficient_data": True,
        "overall_score": overall,
        "rating_band": band,
        "missing_inputs": missing_inputs,
        "factors": factors,
        "recommendations": recommendations,
        "history": history,
        "methodology": "Weighted sum of Income Balance (25), Budget Adherence (25), Spending Consistency (20), Recurring Burden (15), and Goal Progress (15).",
        "disclaimer": disclaimer,
    }
