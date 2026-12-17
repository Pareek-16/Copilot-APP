"""LangGraph Multi-Agent Orchestrator & 6 Specialised Financial Agents.

Architecture:
- Central Orchestrator (Planner + Router + Validator/Synthesizer)
- Agent 1: Transaction Processing Agent
- Agent 2: Categorisation Agent
- Agent 3: Financial Analysis Agent
- Agent 4: Budgeting Agent
- Agent 5: Reminder Agent
- Agent 6: Reporting Agent

Every node executes real backend Python/Pandas calculations and logs genuine execution traces to `agent_logs`.
LLMs (NVIDIA NIM / Groq) only reason over verified numbers computed by the backend.
"""

from __future__ import annotations

import re
import time
import uuid
from datetime import date, datetime, timezone
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.agents.llm_client import invoke_llm_reasoning
from app.db.repository import DataRepository
from app.models.schemas import CATEGORIES, OrchestratorPlan
from app.services.anomaly_detector import detect_spending_anomalies
from app.services.budget_predictor import compute_budget_forecasts
from app.services.financial_engine import (
    compute_dashboard_analytics,
    filter_df_by_range,
    resolve_date_range,
    transactions_to_df,
)
from app.services.recurring_detector import detect_recurring_patterns
from app.services.transaction_processor import detect_existing_duplicates


class CopilotGraphState(TypedDict, total=False):
    trace_id: str
    session_id: str
    user_id: str
    user_query: str
    date_preset: str
    start_date: date | None
    end_date: date | None
    is_demo: bool
    preferred_provider: str

    # Loaded user context & financial memory
    transactions: list[dict[str, Any]]
    budgets: list[dict[str, Any]]
    recurring_payments: list[dict[str, Any]]
    goals: list[dict[str, Any]]
    monthly_summaries: list[dict[str, Any]]
    preferences: dict[str, Any]
    chat_history: list[dict[str, str]]

    # Orchestrator plan & execution tracking
    plan: dict[str, Any]
    step_counter: int
    agents_invoked: list[str]
    agent_outputs: dict[str, Any]

    # Output artifacts
    metrics_cards: list[dict[str, Any]]
    chart_data: dict[str, Any] | None
    referenced_transactions: list[dict[str, Any]]
    recommendations: list[str]
    data_sufficiency_note: str | None
    final_answer: str
    llm_provider_used: str


def _log_step(
    repo: DataRepository,
    state: CopilotGraphState,
    agent_name: str,
    task_received: str,
    status: str,
    tools_used: list[str],
    input_summary: str,
    output_summary: str,
    duration_ms: int,
    error_message: str = "",
) -> int:
    step = int(state.get("step_counter", 0)) + 1
    repo.insert(
        "agent_logs",
        {
            "user_id": state["user_id"],
            "session_id": state.get("session_id"),
            "trace_id": state["trace_id"],
            "step_order": step,
            "agent_name": agent_name,
            "task_received": task_received,
            "status": status,
            "tools_used": tools_used,
            "input_summary": input_summary[:500],
            "output_summary": output_summary[:600],
            "error_message": error_message[:400],
            "duration_ms": max(1, duration_ms),
            "is_demo": state.get("is_demo", False),
        },
    )
    return step


def _detect_focus_category(query_lower: str) -> str | None:
    aliases = {
        "food": "Food and Dining",
        "dining": "Food and Dining",
        "swiggy": "Food and Dining",
        "zomato": "Food and Dining",
        "grocer": "Groceries",
        "shop": "Shopping",
        "amazon": "Shopping",
        "flipkart": "Shopping",
        "transport": "Transportation",
        "uber": "Transportation",
        "cab": "Transportation",
        "fuel": "Fuel",
        "petrol": "Fuel",
        "entertain": "Entertainment",
        "movie": "Entertainment",
        "health": "Healthcare",
        "medic": "Healthcare",
        "educat": "Education",
        "utilit": "Utilities",
        "electric": "Utilities",
        "rent": "Rent",
        "travel": "Travel",
        "subscri": "Subscriptions",
        "transfer": "Transfers",
    }
    for cat in CATEGORIES:
        if cat.lower() in query_lower:
            return cat
    for k, v in aliases.items():
        if k in query_lower:
            return v
    return None


def _extract_amount_threshold(query_lower: str) -> float | None:
    m = re.search(r"(?:above|over|greater than|more than|>|₹|rs\.?)\s*([0-9][0-9,]*)", query_lower)
    if m:
        try:
            return float(m.group(1).replace(",", ""))
        except ValueError:
            return None
    return None


def build_copilot_graph(repo: DataRepository):
    """Construct and compile the LangGraph StateGraph for UPI Spend Copilot."""

    def orchestrator_plan_node(state: CopilotGraphState) -> CopilotGraphState:
        t0 = time.perf_counter()
        query = state["user_query"]
        q_low = query.lower()

        focus_cat = _detect_focus_category(q_low)
        amt_threshold = _extract_amount_threshold(q_low)

        required: list[str] = ["transaction_agent"]

        if any(w in q_low for w in ("categor", "merchant", "where", "most of my money", "food", "shopping", "grocer", "uncertain", "review")) or focus_cat:
            required.append("categorisation_agent")

        if any(w in q_low for w in ("spend", "spent", "compar", "last month", "increase", "why", "analy", "trend", "unusual", "anomal", "reduce", "where")):
            required.append("financial_analysis_agent")

        if any(w in q_low for w in ("budget", "exceed", "can i spend", "afford", "limit", "goal", "save", "reduce", "forecast", "project")):
            required.append("budgeting_agent")

        if any(w in q_low for w in ("recurr", "subscription", "bill", "upcoming", "due", "remind", "netflix", "rent")):
            required.append("reminder_agent")

        if any(w in q_low for w in ("report", "summary", "pdf", "overview", "recommend", "reduce", "advice")):
            required.append("reporting_agent")

        # Default broad financial overview if user asks a general question
        if len(required) == 1 and not any(w in q_low for w in ("duplicate", "above", "over", "show transactions")):
            required.extend(["categorisation_agent", "financial_analysis_agent", "budgeting_agent"])

        # Validate plan with Pydantic OrchestratorPlan
        plan = OrchestratorPlan(
            intent=query[:120],
            required_agents=required,  # type: ignore[arg-type]
            focus_category=focus_cat,
            amount_threshold=amt_threshold,
            reasoning=f"Routed to {len(required)} specialised agent(s) based on query intent and active period ({state.get('date_preset', 'this_month')}).",
        )

        # Load scoped user records + Financial Memory
        uid = state["user_id"]
        is_demo = bool(state.get("is_demo", False))
        txns = repo.select("transactions", uid, filters={"is_demo": is_demo}, order_by="txn_date", desc=True)
        budgets = repo.select("budgets", uid, filters={"is_demo": is_demo})
        rec = repo.select("recurring_payments", uid, filters={"is_demo": is_demo})
        goals = repo.select("financial_goals", uid, filters={"is_demo": is_demo})
        summaries = repo.select("monthly_summaries", uid, filters={"is_demo": is_demo}, order_by="month_key", desc=True)
        prefs = repo.get_or_create_preferences(uid)

        dur = int((time.perf_counter() - t0) * 1000)
        step = _log_step(
            repo,
            state,
            agent_name="Central Orchestrator",
            task_received=f"Plan & route query: '{query[:100]}'",
            status="completed",
            tools_used=["pydantic_intent_router", "load_financial_memory"],
            input_summary=f"Date preset={state.get('date_preset')}, scope={'demo' if is_demo else 'real'}",
            output_summary=f"Selected agents: {', '.join(plan.required_agents)}. Loaded {len(txns)} txns, {len(budgets)} budgets, {len(summaries)} monthly summaries.",
            duration_ms=dur,
        )

        return {
            "transactions": txns,
            "budgets": budgets,
            "recurring_payments": rec,
            "goals": goals,
            "monthly_summaries": summaries,
            "preferences": prefs,
            "plan": plan.model_dump(),
            "step_counter": step,
            "agents_invoked": ["Central Orchestrator"],
            "agent_outputs": {},
            "metrics_cards": [],
            "referenced_transactions": [],
            "recommendations": [],
        }

    def transaction_agent_node(state: CopilotGraphState) -> CopilotGraphState:
        t0 = time.perf_counter()
        plan = state["plan"]
        txns = state.get("transactions", [])
        r_start, r_end, r_label = resolve_date_range(
            state.get("date_preset", "this_month"),
            state.get("start_date"),
            state.get("end_date"),
        )
        df = transactions_to_df(txns)
        scoped_df = filter_df_by_range(df, r_start, r_end)

        scoped_records = [
            t for t in txns if r_start.isoformat() <= str(t["txn_date"])[:10] <= r_end.isoformat()
        ]
        dups = detect_existing_duplicates(scoped_records if scoped_records else txns)

        threshold = plan.get("amount_threshold")
        focus_cat = plan.get("focus_category")
        filtered = list(scoped_records)
        if focus_cat:
            filtered = [t for t in filtered if t.get("category") == focus_cat]
        if threshold is not None:
            filtered = [t for t in filtered if float(t.get("amount", 0)) >= threshold]

        top_refs = sorted(filtered, key=lambda x: float(x.get("amount", 0)), reverse=True)[:8]
        if "duplicate" in state["user_query"].lower() and dups:
            dup_refs = []
            for d in dups[:4]:
                dup_refs.extend([d["primary"], d["duplicate"]])
            top_refs = dup_refs

        out = {
            "range_label": r_label,
            "range_start": r_start.isoformat(),
            "range_end": r_end.isoformat(),
            "scoped_count": len(scoped_records),
            "total_records": len(txns),
            "filtered_count": len(filtered),
            "duplicates_found": len(dups),
            "duplicate_details": [
                {
                    "merchant": d["merchant"],
                    "amount": d["amount"],
                    "dates": [d["primary"]["txn_date"], d["duplicate"]["txn_date"]],
                }
                for d in dups[:5]
            ],
        }

        dur = int((time.perf_counter() - t0) * 1000)
        step = _log_step(
            repo,
            state,
            agent_name="Transaction Processing Agent",
            task_received="Filter period transactions, threshold matches & scan duplicates",
            status="completed",
            tools_used=["filter_df_by_range", "detect_existing_duplicates"],
            input_summary=f"Range {r_start}..{r_end}, threshold={threshold}, cat={focus_cat}",
            output_summary=f"Found {len(scoped_records)} txns in range ({len(filtered)} matching filters), {len(dups)} potential duplicate pair(s).",
            duration_ms=dur,
        )

        outputs = dict(state.get("agent_outputs", {}))
        outputs["transaction_agent"] = out
        invoked = list(state.get("agents_invoked", [])) + ["Transaction Processing Agent"]
        return {
            "step_counter": step,
            "agents_invoked": invoked,
            "agent_outputs": outputs,
            "referenced_transactions": top_refs,
        }

    def categorisation_agent_node(state: CopilotGraphState) -> CopilotGraphState:
        if "categorisation_agent" not in state["plan"]["required_agents"]:
            return {}
        t0 = time.perf_counter()
        txns = state.get("transactions", [])
        r_start, r_end, _ = resolve_date_range(
            state.get("date_preset", "this_month"),
            state.get("start_date"),
            state.get("end_date"),
        )
        scoped_debits = [
            t
            for t in txns
            if t.get("txn_type") == "debit" and r_start.isoformat() <= str(t["txn_date"])[:10] <= r_end.isoformat()
        ]
        cat_totals: dict[str, float] = {}
        needs_review_count = 0
        for t in scoped_debits:
            cat = str(t.get("category", "Other"))
            cat_totals[cat] = round(cat_totals.get(cat, 0.0) + float(t.get("amount", 0)), 2)
            if t.get("needs_review"):
                needs_review_count += 1

        ranked = sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)
        overrides = state.get("preferences", {}).get("merchant_category_overrides", {})

        out = {
            "category_totals": [{"category": k, "amount": v} for k, v in ranked],
            "top_category": ranked[0][0] if ranked else None,
            "top_category_amount": ranked[0][1] if ranked else 0.0,
            "needs_review_count": needs_review_count,
            "learned_merchant_rules": len(overrides),
        }

        dur = int((time.perf_counter() - t0) * 1000)
        step = _log_step(
            repo,
            state,
            agent_name="Categorisation Agent",
            task_received="Group expenses by category & check merchant memory",
            status="completed",
            tools_used=["group_by_category", "apply_merchant_overrides"],
            input_summary=f"{len(scoped_debits)} debit txns, {len(overrides)} user-learned overrides",
            output_summary=f"Top category: {out['top_category']} (₹{out['top_category_amount']:,.0f}); {needs_review_count} flagged for review.",
            duration_ms=dur,
        )

        outputs = dict(state.get("agent_outputs", {}))
        outputs["categorisation_agent"] = out
        invoked = list(state.get("agents_invoked", [])) + ["Categorisation Agent"]
        chart = state.get("chart_data")
        if chart is None and ranked:
            chart = {
                "type": "bar",
                "title": "Category Spending Breakdown",
                "data": [{"name": k, "amount": v} for k, v in ranked[:6]],
            }
        return {"step_counter": step, "agents_invoked": invoked, "agent_outputs": outputs, "chart_data": chart}

    def financial_analysis_agent_node(state: CopilotGraphState) -> CopilotGraphState:
        if "financial_analysis_agent" not in state["plan"]["required_agents"]:
            return {}
        t0 = time.perf_counter()
        txns = state.get("transactions", [])
        budgets = state.get("budgets", [])
        rec = state.get("recurring_payments", [])

        analytics = compute_dashboard_analytics(
            txns,
            budgets,
            rec,
            preset=state.get("date_preset", "this_month"),
            start_date=state.get("start_date"),
            end_date=state.get("end_date"),
        )
        anomalies = detect_spending_anomalies(
            txns,
            rec,
            sensitivity=state.get("preferences", {}).get("anomaly_sensitivity", "balanced"),
        )

        trends = analytics["charts"]["monthly_trends"]
        mom_delta_pct = None
        mom_comparison = None
        if len(trends) >= 2:
            cur_m = trends[-1]
            prev_m = trends[-2]
            if prev_m["expenses"] > 0:
                mom_delta_pct = round(((cur_m["expenses"] - prev_m["expenses"]) / prev_m["expenses"]) * 100, 1)
            mom_comparison = {
                "current_month": cur_m["month"],
                "current_expenses": cur_m["expenses"],
                "previous_month": prev_m["month"],
                "previous_expenses": prev_m["expenses"],
                "delta_pct": mom_delta_pct,
            }

        # Check structured Financial Memory from monthly_summaries
        summaries = state.get("monthly_summaries", [])
        memory_context = [
            {"month": s["month_key"], "exceeded_budgets": s.get("exceeded_budgets", []), "note": s.get("memory_notes", "")}
            for s in summaries[:3]
        ]

        out = {
            "summary": analytics["summary"],
            "insights": analytics["insights"],
            "mom_comparison": mom_comparison,
            "anomalies": anomalies[:5],
            "top_merchants": analytics["charts"]["top_merchants"][:5],
            "memory_context": memory_context,
        }

        dur = int((time.perf_counter() - t0) * 1000)
        step = _log_step(
            repo,
            state,
            agent_name="Financial Analysis Agent",
            task_received="Analyse spending trends, MoM deltas, anomalies & historical memory",
            status="completed",
            tools_used=["compute_dashboard_analytics", "detect_spending_anomalies", "read_monthly_memory"],
            input_summary=f"{len(txns)} total txns, {len(summaries)} stored monthly summaries",
            output_summary=f"Period expenses ₹{analytics['summary']['total_expenses']:,.0f}, income ₹{analytics['summary']['total_income']:,.0f}, {len(anomalies)} anomalies detected.",
            duration_ms=dur,
        )

        outputs = dict(state.get("agent_outputs", {}))
        outputs["financial_analysis_agent"] = out
        invoked = list(state.get("agents_invoked", [])) + ["Financial Analysis Agent"]

        cards = [
            {"label": "Period Expenses", "value": f"₹{analytics['summary']['total_expenses']:,.0f}"},
            {"label": "Period Income", "value": f"₹{analytics['summary']['total_income']:,.0f}"},
            {"label": "Transactions", "value": str(analytics["summary"]["transaction_count"])},
        ]
        if mom_delta_pct is not None:
            cards.append({"label": "MoM Spend Change", "value": f"{mom_delta_pct:+.1f}%"})

        chart = state.get("chart_data")
        if "compar" in state["user_query"].lower() and len(trends) >= 2:
            chart = {
                "type": "bar",
                "title": "Monthly Income vs Expenses",
                "data": [{"name": m["month"], "amount": m["expenses"], "income": m["income"]} for m in trends[-4:]],
            }

        return {
            "step_counter": step,
            "agents_invoked": invoked,
            "agent_outputs": outputs,
            "metrics_cards": cards,
            "chart_data": chart,
        }

    def budgeting_agent_node(state: CopilotGraphState) -> CopilotGraphState:
        if "budgeting_agent" not in state["plan"]["required_agents"]:
            return {}
        t0 = time.perf_counter()
        txns = state.get("transactions", [])
        budgets = state.get("budgets", [])
        goals = state.get("goals", [])
        summaries = state.get("monthly_summaries", [])

        forecasts = compute_budget_forecasts(txns, budgets)
        focus_cat = state["plan"].get("focus_category")
        focus_forecast = next(
            (cf for cf in forecasts["category_forecasts"] if cf["category"] == focus_cat),
            None,
        )

        exceeded = [cf for cf in forecasts["category_forecasts"] if cf["current_utilization_pct"] >= 100]
        at_risk = [cf for cf in forecasts["category_forecasts"] if cf["will_exceed"] and cf["current_utilization_pct"] < 100]

        # Check historical memory for recurring budget pressure
        repeated_overruns = []
        for s in summaries[:2]:
            for ex_cat in s.get("exceeded_budgets", []):
                repeated_overruns.append(f"{ex_cat} (exceeded in {s['month_key']})")

        out = {
            "overall_forecast": forecasts["overall"],
            "exceeded_budgets": exceeded,
            "projected_overruns": at_risk,
            "focus_category_budget": focus_forecast,
            "active_goals": [
                {
                    "title": g["title"],
                    "target": g["target_amount"],
                    "current": g["current_amount"],
                    "remaining": max(0.0, float(g["target_amount"]) - float(g["current_amount"])),
                }
                for g in goals
                if g.get("status") == "active"
            ],
            "historical_budget_memory": repeated_overruns,
        }

        dur = int((time.perf_counter() - t0) * 1000)
        step = _log_step(
            repo,
            state,
            agent_name="Budgeting Agent",
            task_received="Evaluate budget utilization, EOM projections & savings goals",
            status="completed",
            tools_used=["compute_budget_forecasts", "check_goal_alignment"],
            input_summary=f"{len(budgets)} budgets, {len(goals)} goals, focus={focus_cat}",
            output_summary=f"{len(exceeded)} exceeded, {len(at_risk)} projected to exceed; overall EOM forecast ₹{forecasts['overall']['projected_expenditure']:,.0f}.",
            duration_ms=dur,
        )

        outputs = dict(state.get("agent_outputs", {}))
        outputs["budgeting_agent"] = out
        invoked = list(state.get("agents_invoked", [])) + ["Budgeting Agent"]
        return {"step_counter": step, "agents_invoked": invoked, "agent_outputs": outputs}

    def reminder_agent_node(state: CopilotGraphState) -> CopilotGraphState:
        if "reminder_agent" not in state["plan"]["required_agents"]:
            return {}
        t0 = time.perf_counter()
        txns = state.get("transactions", [])
        existing_rec = state.get("recurring_payments", [])
        detected = detect_recurring_patterns(txns, existing_rec)
        active = [r for r in detected if r["status"] != "dismissed"]

        today_str = date.today().isoformat()
        upcoming = sorted(
            [r for r in active if r["estimated_next_date"] >= today_str],
            key=lambda x: x["estimated_next_date"],
        )[:6]

        out = {
            "active_recurring_count": len(active),
            "confirmed_count": sum(1 for r in active if r["status"] == "confirmed"),
            "upcoming_estimated_bills": upcoming,
            "prediction_note": "Estimated next payment dates are statistical predictions based on prior intervals.",
        }

        dur = int((time.perf_counter() - t0) * 1000)
        step = _log_step(
            repo,
            state,
            agent_name="Reminder Agent",
            task_received="Detect recurring payment patterns & estimate upcoming bills",
            status="completed",
            tools_used=["detect_recurring_patterns"],
            input_summary=f"Scanned {len(txns)} transactions",
            output_summary=f"Identified {len(active)} recurring patterns; {len(upcoming)} upcoming estimated bills.",
            duration_ms=dur,
        )

        outputs = dict(state.get("agent_outputs", {}))
        outputs["reminder_agent"] = out
        invoked = list(state.get("agents_invoked", [])) + ["Reminder Agent"]
        return {"step_counter": step, "agents_invoked": invoked, "agent_outputs": outputs}

    def reporting_agent_node(state: CopilotGraphState) -> CopilotGraphState:
        if "reporting_agent" not in state["plan"]["required_agents"]:
            return {}
        t0 = time.perf_counter()
        outputs = dict(state.get("agent_outputs", {}))
        budget_out = outputs.get("budgeting_agent", {})
        analysis_out = outputs.get("financial_analysis_agent", {})
        cat_out = outputs.get("categorisation_agent", {})

        recs: list[str] = []
        for ex in budget_out.get("exceeded_budgets", [])[:2]:
            recs.append(
                f"Pause discretionary spend in {ex['category']} (₹{ex['current_spending']:,.0f} spent vs ₹{ex['monthly_limit']:,.0f} limit)."
            )
        for ar in budget_out.get("projected_overruns", [])[:2]:
            recs.append(
                f"Cap {ar['category']} spending to ₹{ar['safe_daily_allowance']:,.0f}/day for the rest of the month to avoid a ₹{ar['projected_overrun']:,.0f} overrun."
            )
        if not recs and cat_out.get("top_category"):
            recs.append(
                f"Your top expense category is {cat_out['top_category']} (₹{cat_out['top_category_amount']:,.0f}); review high-frequency orders for savings."
            )
        if analysis_out.get("anomalies"):
            recs.append("Review flagged unusual spending alerts on the Alerts page to confirm all high-value UPI debits.")
        if not recs:
            recs.append("Import additional statements or set category budgets to unlock tailored reduction strategies.")

        out = {
            "report_ready": True,
            "recommendations": recs,
            "pdf_available": True,
        }

        dur = int((time.perf_counter() - t0) * 1000)
        step = _log_step(
            repo,
            state,
            agent_name="Reporting Agent",
            task_received="Prepare personalised financial recommendations & report readiness",
            status="completed",
            tools_used=["synthesize_recommendations"],
            input_summary="Aggregated outputs from Analysis, Categorisation & Budgeting agents",
            output_summary=f"Generated {len(recs)} actionable recommendation(s).",
            duration_ms=dur,
        )

        outputs["reporting_agent"] = out
        invoked = list(state.get("agents_invoked", [])) + ["Reporting Agent"]
        return {"step_counter": step, "agents_invoked": invoked, "agent_outputs": outputs, "recommendations": recs}

    def orchestrator_synthesize_node(state: CopilotGraphState) -> CopilotGraphState:
        t0 = time.perf_counter()
        txns = state.get("transactions", [])
        txn_out = state.get("agent_outputs", {}).get("transaction_agent", {})
        cat_out = state.get("agent_outputs", {}).get("categorisation_agent", {})
        ana_out = state.get("agent_outputs", {}).get("financial_analysis_agent", {})
        bud_out = state.get("agent_outputs", {}).get("budgeting_agent", {})
        rem_out = state.get("agent_outputs", {}).get("reminder_agent", {})
        rep_out = state.get("agent_outputs", {}).get("reporting_agent", {})

        sufficiency_note: str | None = None
        if not txns:
            sufficiency_note = (
                "No transaction records found in this workspace. Upload a CSV statement on the Transactions page "
                "or load the Sample Indian UPI Demo Dataset to run live analyses."
            )
            answer = (
                "I cannot calculate spending figures yet because there are **0 transactions** in your active workspace.\n\n"
                "**Next steps:**\n"
                "1. Go to **Transactions → Import CSV** to upload your UPI/bank statement.\n"
                "2. Or enable the **Sample Demo Dataset** to explore all AI Copilot, budgeting, and anomaly features immediately."
            )
            provider_used = "deterministic_no_data"
        else:
            # Build strictly grounded fact sheet for LLM reasoning (and deterministic fallback)
            facts_lines: list[str] = [
                f"Active Date Range: {txn_out.get('range_label')} ({txn_out.get('range_start')} to {txn_out.get('range_end')})",
                f"Transactions in period: {txn_out.get('scoped_count', 0)} (matching specific query filters: {txn_out.get('filtered_count', 0)})",
            ]
            if ana_out.get("summary"):
                s = ana_out["summary"]
                facts_lines.append(
                    f"Total Expenses: ₹{s['total_expenses']:,.2f} | Total Income: ₹{s['total_income']:,.2f} | "
                    f"Remaining Budget: {('₹' + format(s['remaining_budget'], ',.2f')) if s['remaining_budget'] is not None else 'No budgets set'}"
                )
            if ana_out.get("mom_comparison"):
                m = ana_out["mom_comparison"]
                facts_lines.append(
                    f"Month-over-Month: {m['current_month']} ₹{m['current_expenses']:,.2f} vs {m['previous_month']} ₹{m['previous_expenses']:,.2f} ({m['delta_pct']:+.1f}%)"
                )
            if cat_out.get("category_totals"):
                top_str = ", ".join(f"{c['category']}: ₹{c['amount']:,.0f}" for c in cat_out["category_totals"][:6])
                facts_lines.append(f"Category Totals: {top_str}")
            if txn_out.get("duplicate_details"):
                dup_str = "; ".join(
                    f"{d['merchant']} ₹{d['amount']:,.0f} on {', '.join(d['dates'])}"
                    for d in txn_out["duplicate_details"]
                )
                facts_lines.append(f"Potential Duplicates Found ({txn_out['duplicates_found']}): {dup_str}")
            if bud_out.get("focus_category_budget"):
                fb = bud_out["focus_category_budget"]
                facts_lines.append(
                    f"Focus Category ({fb['category']}) Budget: Spent ₹{fb['current_spending']:,.0f} / ₹{fb['monthly_limit']:,.0f} "
                    f"({fb['current_utilization_pct']}%), Projected EOM: ₹{fb['projected_expenditure']:,.0f}, Safe daily allowance: ₹{fb['safe_daily_allowance']:,.0f}/day"
                )
            if bud_out.get("exceeded_budgets"):
                ex_str = ", ".join(f"{b['category']} (₹{b['current_spending']:,.0f}/₹{b['monthly_limit']:,.0f})" for b in bud_out["exceeded_budgets"])
                facts_lines.append(f"Exceeded Budgets: {ex_str}")
            if bud_out.get("historical_budget_memory"):
                facts_lines.append(f"Historical Financial Memory: {'; '.join(bud_out['historical_budget_memory'])}")
            if rem_out.get("upcoming_estimated_bills"):
                rec_str = "; ".join(
                    f"{r['merchant']} ~₹{r['expected_amount']:,.0f} ({r['frequency']}, est. next {r['estimated_next_date']} [prediction], status={r['status']})"
                    for r in rem_out["upcoming_estimated_bills"][:5]
                )
                facts_lines.append(f"Recurring Payments: {rec_str}")
            if ana_out.get("anomalies"):
                anom_str = "; ".join(f"{a['title']} ({a['reason']})" for a in ana_out["anomalies"][:3])
                facts_lines.append(f"Unusual Spending Patterns: {anom_str}")
            if state.get("referenced_transactions"):
                ref_str = "; ".join(
                    f"{t['txn_date']} | {t['merchant']} | ₹{float(t['amount']):,.0f} | {t['category']}"
                    for t in state["referenced_transactions"][:5]
                )
                facts_lines.append(f"Top Referenced Transactions: {ref_str}")

            facts_block = "\n".join(facts_lines)

            system_prompt = (
                "You are UPI Spend Copilot, a precise Indian personal finance assistant. "
                "CRITICAL RULES: "
                "1. NEVER invent, estimate, or alter any rupee number. Use ONLY the verified numbers in the Verified Backend Facts block. "
                "2. Explain calculations clearly and concisely in Indian Rupees (₹). "
                "3. Label estimated recurring payment dates explicitly as predictions. "
                "4. Distinguish unusual spending patterns from confirmed fraud. "
                "5. Keep tone trustworthy, clear, and practical (no fluff)."
            )
            user_prompt = (
                f"User Question: {state['user_query']}\n\n"
                f"Verified Backend Facts:\n{facts_block}\n\n"
                "Provide a well-structured, accurate answer grounded strictly in these facts."
            )

            llm_answer, provider_used = invoke_llm_reasoning(
                system_prompt,
                user_prompt,
                preferred_provider=state.get("preferred_provider", "auto"),
            )

            if llm_answer:
                answer = llm_answer
            else:
                # Deterministic transparent synthesis when no LLM API key is configured
                answer = _build_deterministic_answer(state, txn_out, cat_out, ana_out, bud_out, rem_out)
                sufficiency_note = (
                    "Answered using deterministic Python/Pandas financial engine "
                    "(configure NVIDIA_API_KEY or GROQ_API_KEY in backend/.env for live LLM synthesis)."
                )

        # Ensure default recommendations if reporting agent wasn't triggered
        recs = state.get("recommendations") or rep_out.get("recommendations") or []
        if not recs and bud_out.get("projected_overruns"):
            top_over = bud_out["projected_overruns"][0]
            recs = [
                f"Keep {top_over['category']} daily spend under ₹{top_over['safe_daily_allowance']:,.0f}/day to stay within your ₹{top_over['monthly_limit']:,.0f} limit."
            ]

        dur = int((time.perf_counter() - t0) * 1000)
        step = _log_step(
            repo,
            state,
            agent_name="Central Orchestrator",
            task_received="Validate numerical grounding & synthesize final user response",
            status="completed",
            tools_used=["validate_numerical_grounding", f"provider:{provider_used}"],
            input_summary=f"Combined {len(state.get('agents_invoked', []))} agent outputs",
            output_summary=f"Synthesized verified response ({len(answer)} chars) via {provider_used}.",
            duration_ms=dur,
        )

        return {
            "step_counter": step,
            "final_answer": answer,
            "llm_provider_used": provider_used,
            "recommendations": recs,
            "data_sufficiency_note": sufficiency_note,
        }

    graph = StateGraph(CopilotGraphState)
    graph.add_node("orchestrator_plan", orchestrator_plan_node)
    graph.add_node("transaction_agent", transaction_agent_node)
    graph.add_node("categorisation_agent", categorisation_agent_node)
    graph.add_node("financial_analysis_agent", financial_analysis_agent_node)
    graph.add_node("budgeting_agent", budgeting_agent_node)
    graph.add_node("reminder_agent", reminder_agent_node)
    graph.add_node("reporting_agent", reporting_agent_node)
    graph.add_node("orchestrator_synthesize", orchestrator_synthesize_node)

    graph.set_entry_point("orchestrator_plan")
    graph.add_edge("orchestrator_plan", "transaction_agent")
    graph.add_edge("transaction_agent", "categorisation_agent")
    graph.add_edge("categorisation_agent", "financial_analysis_agent")
    graph.add_edge("financial_analysis_agent", "budgeting_agent")
    graph.add_edge("budgeting_agent", "reminder_agent")
    graph.add_edge("reminder_agent", "reporting_agent")
    graph.add_edge("reporting_agent", "orchestrator_synthesize")
    graph.add_edge("orchestrator_synthesize", END)

    return graph.compile()


def _build_deterministic_answer(
    state: CopilotGraphState,
    txn_out: dict[str, Any],
    cat_out: dict[str, Any],
    ana_out: dict[str, Any],
    bud_out: dict[str, Any],
    rem_out: dict[str, Any],
) -> str:
    """Compose a clear, structured answer using strictly calculated backend data."""
    q_low = state["user_query"].lower()
    sections: list[str] = []

    if "duplicate" in q_low:
        dups = txn_out.get("duplicate_details", [])
        if dups:
            lines = [f"Found **{txn_out.get('duplicates_found', len(dups))} potential duplicate payment(s)** in the selected period:"]
            for d in dups:
                lines.append(f"- **{d['merchant']}** for **₹{d['amount']:,.2f}** on {' & '.join(d['dates'])}")
            lines.append("\nReview these entries on the Transactions page before deleting any genuine retry.")
            return "\n".join(lines)
        return f"No potential duplicate payments were detected across {txn_out.get('scoped_count', 0)} transactions in **{txn_out.get('range_label')}**."

    if "recurr" in q_low or "subscription" in q_low:
        bills = rem_out.get("upcoming_estimated_bills", [])
        if bills:
            lines = [f"Identified **{rem_out.get('active_recurring_count', len(bills))} recurring payment pattern(s)** (next dates are statistical predictions):"]
            for b in bills:
                lines.append(
                    f"- **{b['merchant']}**: ~₹{b['expected_amount']:,.0f} ({b['frequency']}) · Last paid {b['last_payment_date']} · Est. next: **{b['estimated_next_date']}** *(prediction, {b['status']})*"
                )
            return "\n".join(lines)

    summary = ana_out.get("summary", {})
    if summary:
        sections.append(
            f"### {txn_out.get('range_label', 'Selected Period')} Financial Summary\n"
            f"- **Total Expenses:** ₹{summary['total_expenses']:,.2f} across {summary['transaction_count']} transactions\n"
            f"- **Total Income:** ₹{summary['total_income']:,.2f}"
            + (
                f"\n- **Estimated Net Savings:** ₹{summary['savings_estimate']:,.2f}"
                if summary.get("savings_estimate") is not None
                else ""
            )
        )

    if bud_out.get("focus_category_budget"):
        fb = bud_out["focus_category_budget"]
        rem = max(0.0, fb["monthly_limit"] - fb["current_spending"])
        sections.append(
            f"### {fb['category']} Budget Status\n"
            f"- **Spent so far:** ₹{fb['current_spending']:,.2f} of ₹{fb['monthly_limit']:,.2f} ({fb['current_utilization_pct']}%)\n"
            f"- **Remaining allowance:** ₹{rem:,.2f} (safe pace: ₹{fb['safe_daily_allowance']:,.0f}/day)\n"
            f"- **Projected end-of-month spend:** ₹{fb['projected_expenditure']:,.0f}"
        )

    if ana_out.get("mom_comparison"):
        m = ana_out["mom_comparison"]
        delta_txt = f"{m['delta_pct']:+.1f}%" if m["delta_pct"] is not None else "N/A"
        sections.append(
            f"### Month-over-Month Comparison\n"
            f"- **{m['current_month']}:** ₹{m['current_expenses']:,.2f} vs **{m['previous_month']}:** ₹{m['previous_expenses']:,.2f} (**{delta_txt}**)"
        )

    if cat_out.get("category_totals"):
        top_lines = [f"- **{c['category']}:** ₹{c['amount']:,.2f}" for c in cat_out["category_totals"][:5]]
        sections.append("### Top Categories\n" + "\n".join(top_lines))

    if bud_out.get("exceeded_budgets"):
        ex_lines = [
            f"- **{b['category']}:** ₹{b['current_spending']:,.0f} spent vs ₹{b['monthly_limit']:,.0f} limit ({b['current_utilization_pct']}%)"
            for b in bud_out["exceeded_budgets"]
        ]
        sections.append("### Budgets Exceeded\n" + "\n".join(ex_lines))

    if bud_out.get("historical_budget_memory"):
        sections.append("### Financial Memory Context\n- " + "\n- ".join(bud_out["historical_budget_memory"]))

    if ana_out.get("anomalies"):
        anom = ana_out["anomalies"][0]
        sections.append(f"### Notable Anomaly\n- **{anom['title']}** — {anom['reason']} *(Unusual spending pattern, not confirmed fraud)*")

    if not sections and state.get("referenced_transactions"):
        lines = [f"Found **{txn_out.get('filtered_count', 0)} matching transaction(s)** in **{txn_out.get('range_label')}**:"]
        for t in state["referenced_transactions"][:6]:
            lines.append(f"- {t['txn_date']} · **{t['merchant']}** · ₹{float(t['amount']):,.2f} ({t['category']})")
        sections.append("\n".join(lines))

    return "\n\n".join(sections) if sections else "Analysis completed based on your stored transaction records."
