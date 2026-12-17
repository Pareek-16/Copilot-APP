"""Complete FastAPI REST endpoints for UPI Spend Copilot."""

from __future__ import annotations

import json
import time
import uuid
from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response

from app.agents.graph import build_copilot_graph
from app.core.config import Settings, get_settings
from app.core.security import (
    assert_no_sensitive_financial_credentials,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db.repository import DataRepository, get_repository
from app.models.schemas import (
    CATEGORIES,
    AuthResponse,
    BudgetUpsert,
    CopilotQueryRequest,
    CsvColumnMapping,
    CsvImportCommitRequest,
    DataScope,
    DatePreset,
    GoalCreate,
    GoalUpdate,
    LoginRequest,
    PreferencesUpdate,
    ProfileUpdate,
    RegisterRequest,
    TransactionCreate,
    TransactionUpdate,
    WhatIfRequest,
)
from app.services.anomaly_detector import detect_spending_anomalies
from app.services.budget_predictor import compute_budget_forecasts
from app.services.demo_data import seed_demo_workspace
from app.services.financial_engine import compute_dashboard_analytics
from app.services.health_score import compute_financial_health_score
from app.services.pdf_report import generate_monthly_pdf_report
from app.services.recurring_detector import detect_recurring_patterns
from app.services.simulator import simulate_what_if
from app.services.transaction_processor import (
    categorize_transaction,
    extract_merchant_from_description,
    inspect_csv_upload,
    normalize_merchant_key,
    process_csv_with_mapping,
)

router = APIRouter(prefix="/api")


def _is_demo(scope: DataScope) -> bool:
    return scope == "demo"


def _sync_alerts_for_user(repo: DataRepository, user_id: str, is_demo: bool) -> list[dict[str, Any]]:
    """Generate/refresh data-backed alerts (budgets, anomalies, upcoming recurring) without duplicates."""
    txns = repo.select("transactions", user_id, filters={"is_demo": is_demo}, order_by="txn_date", desc=True)
    budgets = repo.select("budgets", user_id, filters={"is_demo": is_demo})
    rec = repo.select("recurring_payments", user_id, filters={"is_demo": is_demo})
    prefs = repo.get_or_create_preferences(user_id)
    existing_alerts = repo.select("alerts", user_id, filters={"is_demo": is_demo}, order_by="created_at", desc=True)
    existing_titles = {a["title"] for a in existing_alerts}

    new_alerts: list[dict[str, Any]] = []

    # 1. Anomaly & duplicate alerts
    if prefs.get("notify_anomalies", True):
        anomalies = detect_spending_anomalies(txns, rec, sensitivity=prefs.get("anomaly_sensitivity", "balanced"))
        for a in anomalies:
            if a["title"] not in existing_titles:
                new_alerts.append({"user_id": user_id, **a, "is_read": False, "is_demo": is_demo})
                existing_titles.add(a["title"])

    # 2. Budget threshold & exceeded alerts
    if prefs.get("notify_budget_alerts", True) and budgets:
        forecasts = compute_budget_forecasts(txns, budgets)
        for cf in forecasts["category_forecasts"]:
            if cf["current_utilization_pct"] >= 100:
                title = f"{cf['category']} budget exceeded ({cf['current_utilization_pct']}%)"
                if title not in existing_titles:
                    new_alerts.append(
                        {
                            "user_id": user_id,
                            "alert_type": "budget_exceeded",
                            "severity": "high",
                            "title": title,
                            "message": f"Spent ₹{cf['current_spending']:,.0f} against your ₹{cf['monthly_limit']:,.0f} monthly limit.",
                            "reason": "Current monthly category spending has crossed 100% of the set budget.",
                            "historical_comparison": f"Projected EOM spend at current pace: ₹{cf['projected_expenditure']:,.0f}.",
                            "recommended_action": f"Pause non-essential {cf['category']} expenses for the rest of the month.",
                            "related_category": cf["category"],
                            "is_read": False,
                            "is_demo": is_demo,
                        }
                    )
                    existing_titles.add(title)
            elif cf["current_utilization_pct"] >= cf["alert_threshold_pct"]:
                title = f"{cf['category']} budget approaching limit ({cf['current_utilization_pct']}%)"
                if title not in existing_titles:
                    new_alerts.append(
                        {
                            "user_id": user_id,
                            "alert_type": "budget_approaching",
                            "severity": "medium",
                            "title": title,
                            "message": f"Used ₹{cf['current_spending']:,.0f} of ₹{cf['monthly_limit']:,.0f}.",
                            "reason": f"Crossed your {cf['alert_threshold_pct']}% alert threshold.",
                            "historical_comparison": f"Safe daily pace remaining: ₹{cf['safe_daily_allowance']:,.0f}/day.",
                            "recommended_action": "Slow daily spend in this category to stay under budget.",
                            "related_category": cf["category"],
                            "is_read": False,
                            "is_demo": is_demo,
                        }
                    )
                    existing_titles.add(title)

    # 3. Upcoming recurring payment reminders (within 7 days)
    if prefs.get("notify_recurring", True) and rec:
        today = date.today()
        for r in rec:
            if r.get("status") == "dismissed":
                continue
            try:
                est_date = date.fromisoformat(str(r["estimated_next_date"])[:10])
                days_away = (est_date - today).days
                if 0 <= days_away <= 7:
                    title = f"Upcoming predicted bill: {r['merchant']} (~₹{float(r['expected_amount']):,.0f})"
                    if title not in existing_titles:
                        new_alerts.append(
                            {
                                "user_id": user_id,
                                "alert_type": "upcoming_recurring",
                                "severity": "low",
                                "title": title,
                                "message": f"Estimated next payment date is {est_date.isoformat()} (in {days_away} day(s)). This is a prediction.",
                                "reason": f"Detected {r['frequency']} payment pattern across {r['occurrence_count']} prior transactions.",
                                "historical_comparison": f"Last paid on {r['last_payment_date']}.",
                                "recommended_action": "Ensure sufficient UPI balance or dismiss if you cancelled this service.",
                                "related_category": r.get("category", "Subscriptions"),
                                "is_read": False,
                                "is_demo": is_demo,
                            }
                        )
                        existing_titles.add(title)
            except Exception:
                continue

    if new_alerts:
        repo.insert_many("alerts", new_alerts)

    return repo.select("alerts", user_id, filters={"is_demo": is_demo}, order_by="created_at", desc=True)


# ---------- System Status ----------
@router.get("/system/status")
def system_status(
    settings: Settings = Depends(get_settings),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "database_mode": repo.backend_mode,
        "llm_provider": settings.active_llm_provider,
        "supabase_configured": settings.supabase_enabled,
        "categories": CATEGORIES,
        "safety_policy": {
            "collects_upi_pin": False,
            "collects_otp": False,
            "initiates_payments": False,
            "demo_data_isolated": True,
        },
    }


# ---------- Auth ----------
@router.post("/auth/register", response_model=AuthResponse)
def register(
    payload: RegisterRequest,
    settings: Settings = Depends(get_settings),
    repo: DataRepository = Depends(get_repository),
) -> AuthResponse:
    assert_no_sensitive_financial_credentials(payload.full_name)
    if repo.use_supabase:
        assert repo._supabase is not None
        try:
            res = repo._supabase.auth.sign_up(
                {
                    "email": payload.email,
                    "password": payload.password,
                    "options": {"data": {"full_name": payload.full_name}},
                }
            )
            if not res.user:
                raise HTTPException(status_code=400, detail="Registration failed")
            uid = str(res.user.id)
            profile = repo.get_or_create_profile(uid, payload.email, payload.full_name)
            repo.get_or_create_preferences(uid)
            token = res.session.access_token if res.session else create_access_token(uid, payload.email, settings)
            return AuthResponse(access_token=token, user=profile, backend_mode=repo.backend_mode)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Supabase registration error: {exc}") from exc

    existing = repo.get_local_user_by_email(payload.email)
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    pw_hash = hash_password(payload.password)
    user = repo.create_local_user(payload.email, pw_hash, payload.full_name)
    profile = repo.get_or_create_profile(user["id"], user["email"], user["full_name"])
    token = create_access_token(user["id"], user["email"], settings)
    return AuthResponse(access_token=token, user=profile, backend_mode=repo.backend_mode)


@router.post("/auth/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    settings: Settings = Depends(get_settings),
    repo: DataRepository = Depends(get_repository),
) -> AuthResponse:
    if repo.use_supabase:
        assert repo._supabase is not None
        try:
            res = repo._supabase.auth.sign_in_with_password({"email": payload.email, "password": payload.password})
            if not res.user or not res.session:
                raise HTTPException(status_code=401, detail="Invalid email or password")
            uid = str(res.user.id)
            profile = repo.get_or_create_profile(uid, payload.email)
            repo.get_or_create_preferences(uid)
            return AuthResponse(access_token=res.session.access_token, user=profile, backend_mode=repo.backend_mode)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=401, detail="Invalid email or password") from exc

    user = repo.get_local_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    profile = repo.get_or_create_profile(user["id"], user["email"])
    repo.get_or_create_preferences(user["id"])
    token = create_access_token(user["id"], user["email"], settings)
    return AuthResponse(access_token=token, user=profile, backend_mode=repo.backend_mode)


@router.get("/auth/me")
def get_me(
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    profile = repo.get_or_create_profile(uid, current_user.get("email", ""))
    prefs = repo.get_or_create_preferences(uid)
    return {"user": profile, "preferences": prefs, "backend_mode": repo.backend_mode}


# ---------- Profile, Preferences & Goals ----------
@router.put("/profile")
def update_profile(
    payload: ProfileUpdate,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    repo.get_or_create_profile(uid, current_user.get("email", ""))
    updates = payload.model_dump(exclude_none=True)
    if "full_name" in updates:
        assert_no_sensitive_financial_credentials(updates["full_name"])
        updates["avatar_initials"] = "".join([p[0] for p in updates["full_name"].split()[:2]]).upper() or "UP"
    updated = repo.update("profiles", uid, uid, updates)
    return {"user": updated}


@router.put("/preferences")
def update_preferences(
    payload: PreferencesUpdate,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    prefs = repo.get_or_create_preferences(uid)
    updates = payload.model_dump(exclude_none=True)
    updated = repo.update("user_preferences", uid, prefs["id"], updates)
    return {"preferences": updated}


@router.get("/goals")
def list_goals(
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    goals = repo.select("financial_goals", current_user["user_id"], filters={"is_demo": _is_demo(data_scope)}, order_by="created_at", desc=True)
    return {"goals": goals}


@router.post("/goals", status_code=201)
def create_goal(
    payload: GoalCreate,
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    goal = repo.insert(
        "financial_goals",
        {
            "user_id": current_user["user_id"],
            "title": payload.title,
            "target_amount": payload.target_amount,
            "current_amount": payload.current_amount,
            "target_date": payload.target_date.isoformat() if payload.target_date else None,
            "priority": payload.priority,
            "status": "active",
            "is_demo": _is_demo(data_scope),
        },
    )
    return {"goal": goal}


@router.put("/goals/{goal_id}")
def update_goal(
    goal_id: str,
    payload: GoalUpdate,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    updates = payload.model_dump(exclude_none=True)
    if "target_date" in updates and updates["target_date"] is not None:
        updates["target_date"] = updates["target_date"].isoformat()
    updated = repo.update("financial_goals", current_user["user_id"], goal_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Goal not found")
    return {"goal": updated}


@router.delete("/goals/{goal_id}")
def delete_goal(
    goal_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, bool]:
    ok = repo.delete("financial_goals", current_user["user_id"], goal_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Goal not found")
    return {"deleted": True}


# ---------- Demo Data Isolation ----------
@router.post("/demo/seed")
def seed_demo(
    force: bool = Query(default=False),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    return seed_demo_workspace(repo, current_user["user_id"], force_reset=force)


@router.delete("/demo/clear")
def clear_demo(
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    deleted = 0
    for tbl in ("transactions", "budgets", "recurring_payments", "alerts", "financial_insights", "financial_goals", "monthly_summaries", "agent_logs", "chat_sessions"):
        deleted += repo.delete_where(tbl, uid, {"is_demo": True})
    return {"cleared": True, "records_removed": deleted}


# ---------- Dashboard ----------
@router.get("/dashboard")
def get_dashboard(
    date_preset: DatePreset = Query(default="this_month"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    is_demo = _is_demo(data_scope)
    txns = repo.select("transactions", uid, filters={"is_demo": is_demo}, order_by="txn_date", desc=True)
    budgets = repo.select("budgets", uid, filters={"is_demo": is_demo})
    rec = repo.select("recurring_payments", uid, filters={"is_demo": is_demo})
    goals = repo.select("financial_goals", uid, filters={"is_demo": is_demo})

    analytics = compute_dashboard_analytics(txns, budgets, rec, preset=date_preset, start_date=start_date, end_date=end_date)
    forecasts = compute_budget_forecasts(txns, budgets)
    analytics["forecasts_overview"] = forecasts["overall"]
    analytics["goals"] = goals
    analytics["data_scope"] = data_scope
    return analytics


# ---------- Transactions & CSV Import ----------
@router.get("/transactions")
def list_transactions(
    data_scope: DataScope = Query(default="real"),
    search: str = Query(default=""),
    category: str = Query(default=""),
    txn_type: str = Query(default=""),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    min_amount: float | None = Query(default=None),
    max_amount: float | None = Query(default=None),
    duplicates_only: bool = Query(default=False),
    needs_review_only: bool = Query(default=False),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    rows = repo.select("transactions", current_user["user_id"], filters={"is_demo": _is_demo(data_scope)}, order_by="txn_date", desc=True)
    filtered: list[dict[str, Any]] = []
    q = search.strip().lower()
    for r in rows:
        if q and q not in str(r.get("merchant", "")).lower() and q not in str(r.get("description", "")).lower():
            continue
        if category and r.get("category") != category:
            continue
        if txn_type and r.get("txn_type") != txn_type:
            continue
        if start_date and str(r.get("txn_date", ""))[:10] < start_date.isoformat():
            continue
        if end_date and str(r.get("txn_date", ""))[:10] > end_date.isoformat():
            continue
        amt = float(r.get("amount", 0))
        if min_amount is not None and amt < min_amount:
            continue
        if max_amount is not None and amt > max_amount:
            continue
        if duplicates_only and not r.get("is_potential_duplicate"):
            continue
        if needs_review_only and not r.get("needs_review"):
            continue
        filtered.append(r)

    return {"transactions": filtered, "total_count": len(filtered), "data_scope": data_scope}


@router.post("/transactions", status_code=201)
def create_transaction(
    payload: TransactionCreate,
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    assert_no_sensitive_financial_credentials(f"{payload.description} {payload.notes}")
    uid = current_user["user_id"]
    is_demo = _is_demo(data_scope) or payload.is_demo
    prefs = repo.get_or_create_preferences(uid)
    overrides = prefs.get("merchant_category_overrides", {})

    merchant = payload.merchant.strip() if payload.merchant else extract_merchant_from_description(payload.description)
    m_norm = normalize_merchant_key(merchant)
    if payload.category:
        cat, conf, review = payload.category, 1.0, False
    else:
        cat, conf, review = categorize_transaction(payload.description, merchant, payload.txn_type, overrides)

    rec = repo.insert(
        "transactions",
        {
            "user_id": uid,
            "txn_date": payload.txn_date.isoformat(),
            "description": payload.description,
            "raw_description": payload.description,
            "merchant": merchant,
            "merchant_normalized": m_norm,
            "amount": round(payload.amount, 2),
            "txn_type": payload.txn_type,
            "category": cat,
            "payment_mode": payload.payment_mode,
            "upi_ref": payload.upi_ref,
            "confidence_score": conf,
            "needs_review": review,
            "is_potential_duplicate": False,
            "source": "demo" if is_demo else "manual",
            "is_demo": is_demo,
            "notes": payload.notes,
        },
    )
    return {"transaction": rec}


@router.put("/transactions/{txn_id}")
def update_transaction(
    txn_id: str,
    payload: TransactionUpdate,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    existing_list = repo.select("transactions", uid, filters={"id": txn_id})
    if not existing_list:
        raise HTTPException(status_code=404, detail="Transaction not found")
    existing = existing_list[0]

    updates = payload.model_dump(exclude_none=True, exclude={"learn_merchant_category"})
    if "txn_date" in updates:
        updates["txn_date"] = updates["txn_date"].isoformat()
    if "merchant" in updates:
        updates["merchant_normalized"] = normalize_merchant_key(updates["merchant"])
    if "category" in updates:
        updates["needs_review"] = False
        updates["confidence_score"] = 1.0
        # Financial Memory: learn merchant -> category correction!
        if payload.learn_merchant_category:
            prefs = repo.get_or_create_preferences(uid)
            overrides = dict(prefs.get("merchant_category_overrides", {}))
            m_key = updates.get("merchant_normalized") or existing.get("merchant_normalized")
            if m_key:
                overrides[m_key] = updates["category"]
                repo.update("user_preferences", uid, prefs["id"], {"merchant_category_overrides": overrides})

    updated = repo.update("transactions", uid, txn_id, updates)
    return {"transaction": updated}


@router.delete("/transactions/{txn_id}")
def delete_transaction(
    txn_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, bool]:
    ok = repo.delete("transactions", current_user["user_id"], txn_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return {"deleted": True}


@router.post("/transactions/csv/inspect")
async def csv_inspect(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv bank/UPI statement files are supported.")
    raw = await file.read()
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="CSV file exceeds 5 MB limit.")
    try:
        columns, sample_rows, mapping = inspect_csv_upload(raw)
        return {
            "filename": file.filename,
            "columns": columns,
            "sample_rows": sample_rows,
            "suggested_mapping": mapping.model_dump(),
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/transactions/csv/preview")
async def csv_preview(
    file: UploadFile = File(...),
    mapping_json: str = Form(...),
    data_scope: DataScope = Form(default="real"),
    settings: Settings = Depends(get_settings),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    raw = await file.read()
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="CSV file exceeds 5 MB limit.")

    try:
        mapping = CsvColumnMapping(**json.loads(mapping_json))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid column mapping: {exc}") from exc

    is_demo = _is_demo(data_scope)
    existing = repo.select("transactions", uid, filters={"is_demo": is_demo})
    prefs = repo.get_or_create_preferences(uid)
    overrides = prefs.get("merchant_category_overrides", {})

    t0 = time.perf_counter()
    preview_rows, errors = process_csv_with_mapping(raw, mapping, existing, overrides)
    dur = int((time.perf_counter() - t0) * 1000)

    trace_id = f"csv-{uuid.uuid4().hex[:10]}"
    repo.insert(
        "agent_logs",
        {
            "user_id": uid,
            "trace_id": trace_id,
            "step_order": 1,
            "agent_name": "Transaction Processing Agent",
            "task_received": f"Parse & preview CSV '{file.filename}'",
            "status": "completed",
            "tools_used": ["pandas_read_csv", "normalize_indian_dates_amounts", "duplicate_detector"],
            "input_summary": f"Mapped date={mapping.date_col}, desc={mapping.description_col}",
            "output_summary": f"Parsed {len(preview_rows)} valid rows, {sum(1 for r in preview_rows if r.is_potential_duplicate)} potential duplicates flagged, {len(errors)} row errors.",
            "duration_ms": max(1, dur),
            "is_demo": is_demo,
        },
    )

    return {
        "trace_id": trace_id,
        "rows": [r.model_dump() for r in preview_rows],
        "errors": errors,
        "summary": {
            "total_parsed": len(preview_rows),
            "potential_duplicates": sum(1 for r in preview_rows if r.is_potential_duplicate),
            "needs_review": sum(1 for r in preview_rows if r.needs_review),
            "error_count": len(errors),
        },
    }


@router.post("/transactions/csv/commit")
def csv_commit(
    payload: CsvImportCommitRequest,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    selected = [r for r in payload.rows if r.include]
    if not selected:
        raise HTTPException(status_code=400, detail="No rows selected for import.")

    batch_id = str(uuid.uuid4())
    t0 = time.perf_counter()
    records = [
        {
            "user_id": uid,
            "txn_date": r.txn_date.isoformat(),
            "description": r.description,
            "raw_description": r.raw_description,
            "merchant": r.merchant,
            "merchant_normalized": r.merchant_normalized,
            "amount": round(r.amount, 2),
            "txn_type": r.txn_type,
            "category": r.category,
            "payment_mode": "UPI",
            "upi_ref": r.upi_ref,
            "confidence_score": r.confidence_score,
            "needs_review": r.needs_review,
            "is_potential_duplicate": r.is_potential_duplicate,
            "source": "demo" if payload.is_demo else "csv",
            "is_demo": payload.is_demo,
            "import_batch_id": batch_id,
        }
        for r in selected
    ]
    repo.insert_many("transactions", records)

    # Refresh recurring detection on newly stored transactions
    all_txns = repo.select("transactions", uid, filters={"is_demo": payload.is_demo}, order_by="txn_date", desc=True)
    existing_rec = repo.select("recurring_payments", uid, filters={"is_demo": payload.is_demo})
    detected_rec = detect_recurring_patterns(all_txns, existing_rec)
    existing_rec_map = {r["merchant_normalized"]: r for r in existing_rec}
    for rp in detected_rec:
        if rp["merchant_normalized"] in existing_rec_map:
            repo.update("recurring_payments", uid, existing_rec_map[rp["merchant_normalized"]]["id"], rp)
        else:
            repo.insert("recurring_payments", {"user_id": uid, **rp, "is_demo": payload.is_demo})

    _sync_alerts_for_user(repo, uid, payload.is_demo)
    dur = int((time.perf_counter() - t0) * 1000)

    trace_id = f"import-{batch_id[:8]}"
    repo.insert(
        "agent_logs",
        {
            "user_id": uid,
            "trace_id": trace_id,
            "step_order": 1,
            "agent_name": "Categorisation Agent",
            "task_received": f"Commit {len(records)} imported transactions & refresh patterns",
            "status": "completed",
            "tools_used": ["store_transactions", "detect_recurring_patterns", "sync_alerts"],
            "input_summary": f"Batch {batch_id[:8]} ({len(records)} rows)",
            "output_summary": f"Imported {len(records)} transactions; synced {len(detected_rec)} recurring candidates.",
            "duration_ms": max(1, dur),
            "is_demo": payload.is_demo,
        },
    )

    return {"imported_count": len(records), "batch_id": batch_id, "trace_id": trace_id}


# ---------- Budgets & Predictive Intelligence ----------
@router.get("/budgets")
def list_budgets(
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    is_demo = _is_demo(data_scope)
    budgets = repo.select("budgets", uid, filters={"is_demo": is_demo})
    txns = repo.select("transactions", uid, filters={"is_demo": is_demo}, order_by="txn_date", desc=True)
    forecasts = compute_budget_forecasts(txns, budgets)
    return {"budgets": budgets, "forecasts": forecasts, "data_scope": data_scope}


@router.post("/budgets")
def upsert_budget(
    payload: BudgetUpsert,
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    is_demo = _is_demo(data_scope) or payload.is_demo
    budget = repo.upsert_budget(
        current_user["user_id"],
        payload.category,
        payload.monthly_limit,
        payload.alert_threshold_pct,
        payload.month_key,
        is_demo,
    )
    return {"budget": budget}


@router.delete("/budgets/{budget_id}")
def delete_budget(
    budget_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, bool]:
    ok = repo.delete("budgets", current_user["user_id"], budget_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Budget not found")
    return {"deleted": True}


# ---------- Recurring Payments ----------
@router.get("/recurring")
def list_recurring(
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    is_demo = _is_demo(data_scope)
    rows = repo.select("recurring_payments", uid, filters={"is_demo": is_demo}, order_by="expected_amount", desc=True)
    return {"recurring_payments": rows, "data_scope": data_scope}


@router.post("/recurring/scan")
def scan_recurring(
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    is_demo = _is_demo(data_scope)
    txns = repo.select("transactions", uid, filters={"is_demo": is_demo}, order_by="txn_date", desc=True)
    existing = repo.select("recurring_payments", uid, filters={"is_demo": is_demo})
    existing_map = {r["merchant_normalized"]: r for r in existing}
    t0 = time.perf_counter()
    detected = detect_recurring_patterns(txns, existing)
    for rp in detected:
        if rp["merchant_normalized"] in existing_map:
            repo.update("recurring_payments", uid, existing_map[rp["merchant_normalized"]]["id"], rp)
        else:
            repo.insert("recurring_payments", {"user_id": uid, **rp, "is_demo": is_demo})
    dur = int((time.perf_counter() - t0) * 1000)
    repo.insert(
        "agent_logs",
        {
            "user_id": uid,
            "trace_id": f"rec-{uuid.uuid4().hex[:8]}",
            "step_order": 1,
            "agent_name": "Reminder Agent",
            "task_received": "Scan transaction history for recurring payment patterns",
            "status": "completed",
            "tools_used": ["detect_recurring_patterns"],
            "input_summary": f"Evaluated {len(txns)} transactions",
            "output_summary": f"Detected {len(detected)} recurring payment candidate(s).",
            "duration_ms": max(1, dur),
            "is_demo": is_demo,
        },
    )
    rows = repo.select("recurring_payments", uid, filters={"is_demo": is_demo}, order_by="expected_amount", desc=True)
    return {"recurring_payments": rows}


@router.patch("/recurring/{recurring_id}")
def update_recurring_status(
    recurring_id: str,
    status_val: str = Query(alias="status"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    if status_val not in {"detected", "confirmed", "dismissed"}:
        raise HTTPException(status_code=400, detail="Status must be detected, confirmed, or dismissed")
    updated = repo.update("recurring_payments", current_user["user_id"], recurring_id, {"status": status_val})
    if not updated:
        raise HTTPException(status_code=404, detail="Recurring record not found")
    return {"recurring_payment": updated}


# ---------- Alerts & Anomaly Detection ----------
@router.get("/alerts")
def list_alerts(
    data_scope: DataScope = Query(default="real"),
    refresh: bool = Query(default=False),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    is_demo = _is_demo(data_scope)
    if refresh:
        alerts = _sync_alerts_for_user(repo, uid, is_demo)
    else:
        alerts = repo.select("alerts", uid, filters={"is_demo": is_demo}, order_by="created_at", desc=True)
        if not alerts:
            alerts = _sync_alerts_for_user(repo, uid, is_demo)
    unread_count = sum(1 for a in alerts if not a.get("is_read"))
    return {"alerts": alerts, "unread_count": unread_count, "data_scope": data_scope}


@router.patch("/alerts/{alert_id}/read")
def mark_alert_read(
    alert_id: str,
    is_read: bool = Query(default=True),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    updated = repo.update("alerts", current_user["user_id"], alert_id, {"is_read": is_read})
    if not updated:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"alert": updated}


@router.post("/alerts/mark-all-read")
def mark_all_alerts_read(
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    alerts = repo.select("alerts", uid, filters={"is_demo": _is_demo(data_scope)})
    for a in alerts:
        if not a.get("is_read"):
            repo.update("alerts", uid, a["id"], {"is_read": True})
    return {"updated": True}


# ---------- What-If Simulator ----------
@router.post("/simulator/what-if")
def run_what_if(
    payload: WhatIfRequest,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    is_demo = _is_demo(payload.data_scope)
    txns = repo.select("transactions", uid, filters={"is_demo": is_demo}, order_by="txn_date", desc=True)
    budgets = repo.select("budgets", uid, filters={"is_demo": is_demo})
    return simulate_what_if(
        txns,
        budgets,
        amount=payload.amount,
        category=payload.category,
        description=payload.description,
        is_recurring_monthly=payload.is_recurring_monthly,
    )


# ---------- Financial Health Score ----------
@router.get("/health-score")
def get_health_score(
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    is_demo = _is_demo(data_scope)
    txns = repo.select("transactions", uid, filters={"is_demo": is_demo}, order_by="txn_date", desc=True)
    budgets = repo.select("budgets", uid, filters={"is_demo": is_demo})
    rec = repo.select("recurring_payments", uid, filters={"is_demo": is_demo})
    goals = repo.select("financial_goals", uid, filters={"is_demo": is_demo})
    summaries = repo.select("monthly_summaries", uid, filters={"is_demo": is_demo}, order_by="month_key", desc=True)
    return compute_financial_health_score(txns, budgets, rec, goals, summaries)


# ---------- Reports (JSON Preview + Downloadable PDF) ----------
@router.get("/reports/monthly")
def get_monthly_report_data(
    date_preset: DatePreset = Query(default="this_month"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    uid = current_user["user_id"]
    is_demo = _is_demo(data_scope)
    txns = repo.select("transactions", uid, filters={"is_demo": is_demo}, order_by="txn_date", desc=True)
    budgets = repo.select("budgets", uid, filters={"is_demo": is_demo})
    rec = repo.select("recurring_payments", uid, filters={"is_demo": is_demo})
    analytics = compute_dashboard_analytics(txns, budgets, rec, preset=date_preset, start_date=start_date, end_date=end_date)
    anomalies = detect_spending_anomalies(txns, rec)
    health = compute_financial_health_score(txns, budgets, rec, repo.select("financial_goals", uid, filters={"is_demo": is_demo}))
    return {
        "analytics": analytics,
        "anomalies": anomalies[:8],
        "recurring_payments": rec,
        "recommendations": health.get("recommendations", []),
    }


@router.get("/reports/monthly/pdf")
def download_monthly_pdf(
    date_preset: DatePreset = Query(default="this_month"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> Response:
    uid = current_user["user_id"]
    is_demo = _is_demo(data_scope)
    profile = repo.get_or_create_profile(uid, current_user.get("email", ""))
    txns = repo.select("transactions", uid, filters={"is_demo": is_demo}, order_by="txn_date", desc=True)
    budgets = repo.select("budgets", uid, filters={"is_demo": is_demo})
    rec = repo.select("recurring_payments", uid, filters={"is_demo": is_demo})
    goals = repo.select("financial_goals", uid, filters={"is_demo": is_demo})

    t0 = time.perf_counter()
    analytics = compute_dashboard_analytics(txns, budgets, rec, preset=date_preset, start_date=start_date, end_date=end_date)
    anomalies = detect_spending_anomalies(txns, rec)
    health = compute_financial_health_score(txns, budgets, rec, goals)
    pdf_bytes = generate_monthly_pdf_report(
        user_name=profile.get("full_name") or profile.get("email", "User"),
        month_label=analytics["date_range"]["label"],
        analytics=analytics,
        anomalies=anomalies,
        recurring=rec,
        recommendations=health.get("recommendations", []),
        is_demo=is_demo,
    )
    dur = int((time.perf_counter() - t0) * 1000)

    repo.insert(
        "agent_logs",
        {
            "user_id": uid,
            "trace_id": f"pdf-{uuid.uuid4().hex[:8]}",
            "step_order": 1,
            "agent_name": "Reporting Agent",
            "task_received": f"Generate downloadable PDF report ({analytics['date_range']['label']})",
            "status": "completed",
            "tools_used": ["compute_dashboard_analytics", "reportlab_pdf_builder"],
            "input_summary": f"{len(txns)} transactions, scope={'demo' if is_demo else 'real'}",
            "output_summary": f"Generated PDF report ({len(pdf_bytes)} bytes).",
            "duration_ms": max(1, dur),
            "is_demo": is_demo,
        },
    )

    filename = f"upi-spend-copilot-{date_preset}-{date.today().isoformat()}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------- AI Financial Copilot & Multi-Agent LangGraph Execution ----------
@router.get("/copilot/sessions")
def list_copilot_sessions(
    data_scope: DataScope = Query(default="real"),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    sessions = repo.select("chat_sessions", current_user["user_id"], filters={"is_demo": _is_demo(data_scope)}, order_by="updated_at", desc=True)
    return {"sessions": sessions}


@router.get("/copilot/sessions/{session_id}/messages")
def get_session_messages(
    session_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    msgs = repo.select("chat_messages", current_user["user_id"], filters={"session_id": session_id}, order_by="created_at", desc=False)
    return {"messages": msgs}


@router.post("/copilot/query")
def query_copilot(
    payload: CopilotQueryRequest,
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    assert_no_sensitive_financial_credentials(payload.message)
    uid = current_user["user_id"]
    is_demo = _is_demo(payload.data_scope)
    prefs = repo.get_or_create_preferences(uid)

    session_id = payload.session_id
    if not session_id:
        session = repo.insert(
            "chat_sessions",
            {
                "user_id": uid,
                "title": payload.message[:60],
                "date_scope": payload.date_preset,
                "is_demo": is_demo,
            },
        )
        session_id = session["id"]
    else:
        existing_sessions = repo.select("chat_sessions", uid, filters={"id": session_id})
        if not existing_sessions:
            raise HTTPException(status_code=404, detail="Chat session not found")

    # Save user message
    repo.insert(
        "chat_messages",
        {
            "session_id": session_id,
            "user_id": uid,
            "role": "user",
            "content": payload.message,
            "structured_payload": {},
            "trace_id": "",
        },
    )

    trace_id = f"trace-{uuid.uuid4().hex[:12]}"
    graph = build_copilot_graph(repo)
    result_state = graph.invoke(
        {
            "trace_id": trace_id,
            "session_id": session_id,
            "user_id": uid,
            "user_query": payload.message,
            "date_preset": payload.date_preset,
            "start_date": payload.start_date,
            "end_date": payload.end_date,
            "is_demo": is_demo,
            "preferred_provider": prefs.get("llm_provider_preference", "auto"),
        }
    )

    structured_out = {
        "trace_id": trace_id,
        "session_id": session_id,
        "answer": result_state["final_answer"],
        "llm_provider_used": result_state.get("llm_provider_used", "deterministic_fallback"),
        "agents_invoked": result_state.get("agents_invoked", []),
        "metrics_cards": result_state.get("metrics_cards", []),
        "chart_data": result_state.get("chart_data"),
        "referenced_transactions": result_state.get("referenced_transactions", []),
        "recommendations": result_state.get("recommendations", []),
        "data_sufficiency_note": result_state.get("data_sufficiency_note"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    repo.insert(
        "chat_messages",
        {
            "session_id": session_id,
            "user_id": uid,
            "role": "assistant",
            "content": result_state["final_answer"],
            "structured_payload": structured_out,
            "trace_id": trace_id,
        },
    )
    repo.update("chat_sessions", uid, session_id, {"date_scope": payload.date_preset})

    return structured_out


# ---------- Agent Activity Monitor ----------
@router.get("/agents/logs")
def get_agent_logs(
    data_scope: DataScope | None = Query(default=None),
    trace_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: dict[str, str] = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, Any]:
    filters: dict[str, Any] = {}
    if data_scope is not None:
        filters["is_demo"] = _is_demo(data_scope)
    if trace_id:
        filters["trace_id"] = trace_id
    logs = repo.select("agent_logs", current_user["user_id"], filters=filters, order_by="created_at", desc=True, limit=limit)
    return {"logs": logs}
