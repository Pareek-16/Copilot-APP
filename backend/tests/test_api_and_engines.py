"""End-to-end backend test suite for UPI Spend Copilot."""

from __future__ import annotations

import io
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import app


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_copilot.db"
    test_settings = Settings(
        LOCAL_DB_PATH=str(db_file),
        LOCAL_JWT_SECRET="test-secret-key-for-upi-spend-copilot-123456",
        SUPABASE_URL="",
        SUPABASE_SERVICE_ROLE_KEY="",
        NVIDIA_API_KEY="",
        GROQ_API_KEY="",
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    # Override module-level settings where imported directly
    import app.db.repository as repo_mod

    orig_get_repo = repo_mod.get_repository
    repo_mod.get_repository = lambda: repo_mod.DataRepository(test_settings)
    app.dependency_overrides[orig_get_repo] = lambda: repo_mod.DataRepository(test_settings)

    with TestClient(app) as tc:
        yield tc

    app.dependency_overrides.clear()
    repo_mod.get_repository = orig_get_repo


def _auth_headers(client: TestClient, email: str = "ananya@example.in") -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "Ananya Rao"},
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_auth_and_credential_safety(client: TestClient):
    headers = _auth_headers(client)
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "ananya@example.in"

    # Rejects sensitive credentials like UPI PIN or OTP
    bad_txn = client.post(
        "/api/transactions",
        headers=headers,
        json={
            "txn_date": date.today().isoformat(),
            "description": "My UPI PIN is 1234",
            "amount": 500,
            "txn_type": "debit",
        },
    )
    assert bad_txn.status_code == 400


def test_csv_flexible_mapping_duplicates_and_import(client: TestClient):
    headers = _auth_headers(client, "csvuser@example.in")
    today = date.today()
    csv_content = (
        "Txn Date,Narration,Withdrawal Amt,Deposit Amt,UTR\n"
        f"{today.strftime('%d/%m/%Y')},UPI/DR/SWIGGY FOOD ORDER/swiggy@okicici,485.00,,UTR1001\n"
        f"{today.strftime('%d/%m/%Y')},UPI/DR/SWIGGY RETRY/swiggy@okicici,485.00,,UTR1002\n"
        f"{today.strftime('%d/%m/%Y')},NEFT/ACME TECH SALARY,,85000.00,UTR1003\n"
    ).encode("utf-8")

    # 1. Inspect
    inspect_res = client.post(
        "/api/transactions/csv/inspect",
        headers=headers,
        files={"file": ("statement.csv", io.BytesIO(csv_content), "text/csv")},
    )
    assert inspect_res.status_code == 200, inspect_res.text
    mapping = inspect_res.json()["suggested_mapping"]
    assert mapping["date_col"] == "Txn Date"
    assert mapping["debit_col"] == "Withdrawal Amt"

    # 2. Preview
    import json

    preview_res = client.post(
        "/api/transactions/csv/preview",
        headers=headers,
        files={"file": ("statement.csv", io.BytesIO(csv_content), "text/csv")},
        data={"mapping_json": json.dumps(mapping), "data_scope": "real"},
    )
    assert preview_res.status_code == 200, preview_res.text
    p_data = preview_res.json()
    assert p_data["summary"]["total_parsed"] == 3
    assert p_data["summary"]["potential_duplicates"] == 1  # Second Swiggy 485 flagged, not auto-discarded!
    assert p_data["rows"][0]["category"] == "Food and Dining"
    assert p_data["rows"][2]["txn_type"] == "credit"

    # 3. Commit
    commit_res = client.post(
        "/api/transactions/csv/commit",
        headers=headers,
        json={"rows": p_data["rows"], "is_demo": False},
    )
    assert commit_res.status_code == 200
    assert commit_res.json()["imported_count"] == 3


def test_demo_isolation_analytics_agents_and_pdf(client: TestClient):
    headers = _auth_headers(client, "demo@example.in")

    # Real workspace should start empty
    real_dash = client.get("/api/dashboard?data_scope=real", headers=headers)
    assert real_dash.status_code == 200
    assert real_dash.json()["summary"]["transaction_count"] == 0

    # Seed isolated demo dataset
    seed_res = client.post("/api/demo/seed", headers=headers)
    assert seed_res.status_code == 200
    assert seed_res.json()["seeded"] is True

    # Real workspace MUST remain empty (strict isolation)
    real_txns = client.get("/api/transactions?data_scope=real", headers=headers)
    assert real_txns.json()["total_count"] == 0

    # Demo workspace has rich data
    demo_dash = client.get("/api/dashboard?date_preset=this_month&data_scope=demo", headers=headers)
    assert demo_dash.status_code == 200
    d_json = demo_dash.json()
    assert d_json["summary"]["transaction_count"] > 5
    assert d_json["summary"]["total_expenses"] > 0
    assert len(d_json["insights"]) >= 1

    # Predictive budgets
    bud_res = client.get("/api/budgets?data_scope=demo", headers=headers)
    assert bud_res.status_code == 200
    assert len(bud_res.json()["forecasts"]["category_forecasts"]) >= 5

    # What-If Simulator (read-only)
    sim_res = client.post(
        "/api/simulator/what-if",
        headers=headers,
        json={"amount": 5000, "category": "Shopping", "description": "New headphones", "data_scope": "demo"},
    )
    assert sim_res.status_code == 200
    assert sim_res.json()["simulation_only"] is True
    assert sim_res.json()["exceeds_category_budget"] is True

    # Health score
    hs_res = client.get("/api/health-score?data_scope=demo", headers=headers)
    assert hs_res.status_code == 200
    assert hs_res.json()["sufficient_data"] is True
    assert 0 <= hs_res.json()["overall_score"] <= 100

    # LangGraph Multi-Agent Copilot Query
    chat_res = client.post(
        "/api/copilot/query",
        headers=headers,
        json={
            "message": "How much did I spend on food and am I exceeding my budget?",
            "date_preset": "this_month",
            "data_scope": "demo",
        },
    )
    assert chat_res.status_code == 200, chat_res.text
    c_json = chat_res.json()
    assert "Central Orchestrator" in c_json["agents_invoked"]
    assert "Budgeting Agent" in c_json["agents_invoked"]
    assert len(c_json["answer"]) > 30

    # Agent Activity Monitor shows real execution logs for that trace_id
    logs_res = client.get(f"/api/agents/logs?trace_id={c_json['trace_id']}", headers=headers)
    assert logs_res.status_code == 200
    logs = logs_res.json()["logs"]
    assert len(logs) >= 4

    # Monthly PDF Report generation
    pdf_res = client.get("/api/reports/monthly/pdf?date_preset=this_month&data_scope=demo", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"
