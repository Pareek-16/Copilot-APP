"""Unified Data Repository supporting Supabase PostgreSQL (primary) and SQLite (local fallback).

Every query strictly enforces user_id scoping and separates real user data from demo sample data (`is_demo`).
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from app.core.config import Settings, get_settings
from app.models.schemas import CATEGORIES


CATEGORY_DEFAULTS = [
    ("Food and Dining", "food-and-dining", "#C56B4E", "utensils", False),
    ("Groceries", "groceries", "#527C5A", "shopping-basket", False),
    ("Shopping", "shopping", "#8F5B4A", "shopping-bag", False),
    ("Transportation", "transportation", "#4A6B61", "car", False),
    ("Fuel", "fuel", "#7D6E52", "fuel", False),
    ("Entertainment", "entertainment", "#A66E5E", "film", False),
    ("Healthcare", "healthcare", "#3E6E66", "heart-pulse", False),
    ("Education", "education", "#495D70", "graduation-cap", False),
    ("Utilities", "utilities", "#6C7A6B", "zap", False),
    ("Rent", "rent", "#193B32", "home", False),
    ("Travel", "travel", "#5C7682", "plane", False),
    ("Subscriptions", "subscriptions", "#8C6D46", "repeat", False),
    ("Transfers", "transfers", "#7F847D", "arrow-left-right", False),
    ("Income", "income", "#527C5A", "wallet", True),
    ("Other", "other", "#9B9A93", "tag", False),
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LocalSQLiteStore:
    """Persistent SQLite database mirroring all 13 Supabase PostgreSQL tables."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS local_auth_users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    full_name TEXT NOT NULL DEFAULT '',
                    phone_hint TEXT DEFAULT '',
                    monthly_income_target REAL DEFAULT 0,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    avatar_initials TEXT DEFAULT 'UP',
                    onboarding_completed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS categories (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    name TEXT NOT NULL,
                    slug TEXT NOT NULL,
                    color TEXT NOT NULL DEFAULT '#193B32',
                    icon TEXT NOT NULL DEFAULT 'tag',
                    is_income INTEGER NOT NULL DEFAULT 0,
                    is_system INTEGER NOT NULL DEFAULT 0,
                    keywords TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    txn_date TEXT NOT NULL,
                    txn_timestamp TEXT,
                    description TEXT NOT NULL,
                    raw_description TEXT NOT NULL DEFAULT '',
                    merchant TEXT NOT NULL DEFAULT 'Unknown Merchant',
                    merchant_normalized TEXT NOT NULL DEFAULT 'unknown',
                    amount REAL NOT NULL,
                    txn_type TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'Other',
                    category_id TEXT,
                    payment_mode TEXT NOT NULL DEFAULT 'UPI',
                    upi_ref TEXT DEFAULT '',
                    confidence_score REAL NOT NULL DEFAULT 1.0,
                    needs_review INTEGER NOT NULL DEFAULT 0,
                    is_potential_duplicate INTEGER NOT NULL DEFAULT 0,
                    duplicate_of TEXT,
                    is_recurring INTEGER NOT NULL DEFAULT 0,
                    is_anomaly INTEGER NOT NULL DEFAULT 0,
                    anomaly_reason TEXT DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'manual',
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    notes TEXT DEFAULT '',
                    import_batch_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_txn_user_date ON transactions(user_id, txn_date DESC);
                CREATE INDEX IF NOT EXISTS idx_txn_user_demo ON transactions(user_id, is_demo);

                CREATE TABLE IF NOT EXISTS budgets (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    monthly_limit REAL NOT NULL,
                    alert_threshold_pct INTEGER NOT NULL DEFAULT 80,
                    month_key TEXT NOT NULL DEFAULT 'default',
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(user_id, category, month_key, is_demo)
                );

                CREATE TABLE IF NOT EXISTS recurring_payments (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    merchant TEXT NOT NULL,
                    merchant_normalized TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'Subscriptions',
                    expected_amount REAL NOT NULL,
                    frequency TEXT NOT NULL,
                    last_payment_date TEXT NOT NULL,
                    estimated_next_date TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 0.75,
                    status TEXT NOT NULL DEFAULT 'detected',
                    occurrence_count INTEGER NOT NULL DEFAULT 2,
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(user_id, merchant_normalized, is_demo)
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    alert_type TEXT NOT NULL,
                    severity TEXT NOT NULL DEFAULT 'medium',
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    historical_comparison TEXT DEFAULT '',
                    recommended_action TEXT DEFAULT '',
                    related_transaction_id TEXT,
                    related_category TEXT DEFAULT '',
                    is_read INTEGER NOT NULL DEFAULT 0,
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS financial_insights (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    insight_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    metric_value REAL,
                    delta_pct REAL,
                    period_label TEXT NOT NULL DEFAULT 'this_month',
                    severity TEXT NOT NULL DEFAULT 'info',
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS agent_logs (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    session_id TEXT,
                    trace_id TEXT NOT NULL,
                    step_order INTEGER NOT NULL DEFAULT 1,
                    agent_name TEXT NOT NULL,
                    task_received TEXT NOT NULL,
                    status TEXT NOT NULL,
                    tools_used TEXT NOT NULL DEFAULT '[]',
                    input_summary TEXT NOT NULL DEFAULT '',
                    output_summary TEXT NOT NULL DEFAULT '',
                    error_message TEXT DEFAULT '',
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_preferences (
                    id TEXT PRIMARY KEY,
                    user_id TEXT UNIQUE NOT NULL,
                    budget_alert_pct INTEGER NOT NULL DEFAULT 80,
                    anomaly_sensitivity TEXT NOT NULL DEFAULT 'balanced',
                    notify_budget_alerts INTEGER NOT NULL DEFAULT 1,
                    notify_anomalies INTEGER NOT NULL DEFAULT 1,
                    notify_recurring INTEGER NOT NULL DEFAULT 1,
                    notify_monthly_reports INTEGER NOT NULL DEFAULT 1,
                    preferred_categories TEXT NOT NULL DEFAULT '[]',
                    merchant_category_overrides TEXT NOT NULL DEFAULT '{}',
                    risk_notes TEXT DEFAULT '',
                    llm_provider_preference TEXT NOT NULL DEFAULT 'auto',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS financial_goals (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    target_amount REAL NOT NULL,
                    current_amount REAL NOT NULL DEFAULT 0,
                    target_date TEXT,
                    priority TEXT NOT NULL DEFAULT 'medium',
                    status TEXT NOT NULL DEFAULT 'active',
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS monthly_summaries (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    month_key TEXT NOT NULL,
                    total_income REAL NOT NULL DEFAULT 0,
                    total_expenses REAL NOT NULL DEFAULT 0,
                    net_savings REAL NOT NULL DEFAULT 0,
                    transaction_count INTEGER NOT NULL DEFAULT 0,
                    category_breakdown TEXT NOT NULL DEFAULT '{}',
                    exceeded_budgets TEXT NOT NULL DEFAULT '[]',
                    health_score REAL,
                    memory_notes TEXT DEFAULT '',
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(user_id, month_key, is_demo)
                );

                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL DEFAULT 'Financial Copilot Session',
                    date_scope TEXT NOT NULL DEFAULT 'this_month',
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    structured_payload TEXT NOT NULL DEFAULT '{}',
                    trace_id TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )
            existing = conn.execute("SELECT COUNT(*) AS cnt FROM categories WHERE is_system = 1").fetchone()
            if existing and existing["cnt"] == 0:
                now = _utc_now()
                for name, slug, color, icon, is_income in CATEGORY_DEFAULTS:
                    conn.execute(
                        """
                        INSERT INTO categories (id, user_id, name, slug, color, icon, is_income, is_system, keywords, created_at)
                        VALUES (?, NULL, ?, ?, ?, ?, ?, 1, '[]', ?)
                        """,
                        (str(uuid.uuid4()), name, slug, color, icon, 1 if is_income else 0, now),
                    )


class DataRepository:
    """Unified CRUD interface routing to Supabase PostgreSQL when configured, else LocalSQLiteStore."""

    BOOL_FIELDS = {
        "onboarding_completed",
        "is_income",
        "is_system",
        "needs_review",
        "is_potential_duplicate",
        "is_recurring",
        "is_anomaly",
        "is_demo",
        "is_read",
        "notify_budget_alerts",
        "notify_anomalies",
        "notify_recurring",
        "notify_monthly_reports",
    }
    JSON_FIELDS = {
        "keywords",
        "tools_used",
        "preferred_categories",
        "merchant_category_overrides",
        "category_breakdown",
        "exceeded_budgets",
        "structured_payload",
    }

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.use_supabase = self.settings.supabase_enabled
        self._supabase = None
        self._sqlite = None
        if self.use_supabase:
            from supabase import create_client

            self._supabase = create_client(self.settings.supabase_url, self.settings.supabase_service_role_key)
        else:
            self._sqlite = LocalSQLiteStore(str(self.settings.resolved_db_path))

    @property
    def backend_mode(self) -> str:
        return "supabase_postgresql" if self.use_supabase else "sqlite_local_fallback"

    def _normalize_row(self, row: dict[str, Any]) -> dict[str, Any]:
        out = dict(row)
        for key in self.BOOL_FIELDS:
            if key in out and out[key] is not None:
                out[key] = bool(out[key])
        for key in self.JSON_FIELDS:
            if key in out and isinstance(out[key], str):
                try:
                    out[key] = json.loads(out[key])
                except json.JSONDecodeError:
                    pass
        return out

    def _serialize_sqlite(self, data: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in data.items():
            if k in self.BOOL_FIELDS and isinstance(v, bool):
                out[k] = 1 if v else 0
            elif k in self.JSON_FIELDS and not isinstance(v, str):
                out[k] = json.dumps(v)
            else:
                out[k] = v
        return out

    # ---------- Local Auth Helpers ----------
    def create_local_user(self, email: str, password_hash: str, full_name: str) -> dict[str, Any]:
        assert self._sqlite is not None
        user_id = str(uuid.uuid4())
        now = _utc_now()
        initials = "".join([part[0] for part in full_name.split()[:2]]).upper() or email[:2].upper()
        with self._sqlite.connect() as conn:
            conn.execute(
                "INSERT INTO local_auth_users (id, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (user_id, email.lower(), password_hash, now),
            )
            conn.execute(
                """
                INSERT INTO profiles (id, email, full_name, avatar_initials, onboarding_completed, created_at, updated_at)
                VALUES (?, ?, ?, ?, 0, ?, ?)
                """,
                (user_id, email.lower(), full_name, initials, now, now),
            )
            conn.execute(
                """
                INSERT INTO user_preferences (id, user_id, updated_at)
                VALUES (?, ?, ?)
                """,
                (str(uuid.uuid4()), user_id, now),
            )
        return {"id": user_id, "email": email.lower(), "full_name": full_name}

    def get_local_user_by_email(self, email: str) -> dict[str, Any] | None:
        assert self._sqlite is not None
        with self._sqlite.connect() as conn:
            row = conn.execute(
                "SELECT * FROM local_auth_users WHERE LOWER(email) = LOWER(?)",
                (email,),
            ).fetchone()
            return dict(row) if row else None

    # ---------- Generic Scoped Helpers ----------
    def select(
        self,
        table: str,
        user_id: str,
        filters: dict[str, Any] | None = None,
        order_by: str | None = None,
        desc: bool = True,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        filters = filters or {}
        if self.use_supabase:
            assert self._supabase is not None
            col_user = "id" if table == "profiles" else "user_id"
            q = self._supabase.table(table).select("*").eq(col_user, user_id)
            for k, v in filters.items():
                q = q.eq(k, v)
            if order_by:
                q = q.order(order_by, desc=desc)
            if limit:
                q = q.limit(limit)
            resp = q.execute()
            return [self._normalize_row(r) for r in (resp.data or [])]

        assert self._sqlite is not None
        col_user = "id" if table == "profiles" else "user_id"
        clauses = [f"{col_user} = ?"]
        params: list[Any] = [user_id]
        for k, v in filters.items():
            val = (1 if v else 0) if (k in self.BOOL_FIELDS and isinstance(v, bool)) else v
            clauses.append(f"{k} = ?")
            params.append(val)
        sql = f"SELECT * FROM {table} WHERE {' AND '.join(clauses)}"
        if order_by:
            sql += f" ORDER BY {order_by} {'DESC' if desc else 'ASC'}"
        if limit:
            sql += f" LIMIT {int(limit)}"
        with self._sqlite.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._normalize_row(dict(r)) for r in rows]

    def insert(self, table: str, record: dict[str, Any]) -> dict[str, Any]:
        payload = dict(record)
        if "id" not in payload:
            payload["id"] = str(uuid.uuid4())
        now = _utc_now()
        if "created_at" not in payload and table != "user_preferences":
            payload["created_at"] = now
        if table in {
            "profiles",
            "transactions",
            "budgets",
            "recurring_payments",
            "user_preferences",
            "financial_goals",
            "monthly_summaries",
            "chat_sessions",
        } and "updated_at" not in payload:
            payload["updated_at"] = now

        if self.use_supabase:
            assert self._supabase is not None
            resp = self._supabase.table(table).insert(payload).execute()
            return self._normalize_row(resp.data[0]) if resp.data else self._normalize_row(payload)

        assert self._sqlite is not None
        s_payload = self._serialize_sqlite(payload)
        cols = ", ".join(s_payload.keys())
        placeholders = ", ".join(["?"] * len(s_payload))
        with self._sqlite.connect() as conn:
            conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({placeholders})", list(s_payload.values()))
        return self._normalize_row(payload)

    def insert_many(self, table: str, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not records:
            return []
        now = _utc_now()
        prepared: list[dict[str, Any]] = []
        for rec in records:
            item = dict(rec)
            item.setdefault("id", str(uuid.uuid4()))
            if table != "user_preferences":
                item.setdefault("created_at", now)
            if table in {"transactions", "budgets", "recurring_payments", "financial_goals", "monthly_summaries"}:
                item.setdefault("updated_at", now)
            prepared.append(item)

        if self.use_supabase:
            assert self._supabase is not None
            resp = self._supabase.table(table).insert(prepared).execute()
            return [self._normalize_row(r) for r in (resp.data or prepared)]

        assert self._sqlite is not None
        with self._sqlite.connect() as conn:
            for item in prepared:
                s_item = self._serialize_sqlite(item)
                cols = ", ".join(s_item.keys())
                placeholders = ", ".join(["?"] * len(s_item))
                conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({placeholders})", list(s_item.values()))
        return [self._normalize_row(r) for r in prepared]

    def update(self, table: str, user_id: str, row_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        if table in {
            "profiles",
            "transactions",
            "budgets",
            "recurring_payments",
            "user_preferences",
            "financial_goals",
            "monthly_summaries",
            "chat_sessions",
        }:
            payload["updated_at"] = _utc_now()
        col_user = "id" if table == "profiles" else "user_id"

        if self.use_supabase:
            assert self._supabase is not None
            resp = (
                self._supabase.table(table)
                .update(payload)
                .eq("id", row_id)
                .eq(col_user, user_id)
                .execute()
            )
            return self._normalize_row(resp.data[0]) if resp.data else None

        assert self._sqlite is not None
        s_payload = self._serialize_sqlite(payload)
        assignments = ", ".join([f"{k} = ?" for k in s_payload.keys()])
        with self._sqlite.connect() as conn:
            conn.execute(
                f"UPDATE {table} SET {assignments} WHERE id = ? AND {col_user} = ?",
                [*s_payload.values(), row_id, user_id],
            )
            row = conn.execute(
                f"SELECT * FROM {table} WHERE id = ? AND {col_user} = ?",
                (row_id, user_id),
            ).fetchone()
            return self._normalize_row(dict(row)) if row else None

    def delete(self, table: str, user_id: str, row_id: str) -> bool:
        col_user = "id" if table == "profiles" else "user_id"
        if self.use_supabase:
            assert self._supabase is not None
            resp = self._supabase.table(table).delete().eq("id", row_id).eq(col_user, user_id).execute()
            return bool(resp.data)

        assert self._sqlite is not None
        with self._sqlite.connect() as conn:
            cur = conn.execute(f"DELETE FROM {table} WHERE id = ? AND {col_user} = ?", (row_id, user_id))
            return cur.rowcount > 0

    def delete_where(self, table: str, user_id: str, filters: dict[str, Any]) -> int:
        if self.use_supabase:
            assert self._supabase is not None
            q = self._supabase.table(table).delete().eq("user_id", user_id)
            for k, v in filters.items():
                q = q.eq(k, v)
            resp = q.execute()
            return len(resp.data or [])

        assert self._sqlite is not None
        clauses = ["user_id = ?"]
        params: list[Any] = [user_id]
        for k, v in filters.items():
            val = (1 if v else 0) if (k in self.BOOL_FIELDS and isinstance(v, bool)) else v
            clauses.append(f"{k} = ?")
            params.append(val)
        with self._sqlite.connect() as conn:
            cur = conn.execute(f"DELETE FROM {table} WHERE {' AND '.join(clauses)}", params)
            return cur.rowcount

    # ---------- Domain Specific Helpers ----------
    def get_categories(self, user_id: str) -> list[dict[str, Any]]:
        if self.use_supabase:
            assert self._supabase is not None
            resp = self._supabase.table("categories").select("*").or_(f"is_system.eq.true,user_id.eq.{user_id}").execute()
            rows = [self._normalize_row(r) for r in (resp.data or [])]
            return rows or [{"name": c, "slug": c.lower().replace(" ", "-"), "color": "#193B32"} for c in CATEGORIES]

        assert self._sqlite is not None
        with self._sqlite.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM categories WHERE is_system = 1 OR user_id = ? ORDER BY name ASC",
                (user_id,),
            ).fetchall()
            return [self._normalize_row(dict(r)) for r in rows]

    def get_or_create_profile(self, user_id: str, email: str = "", full_name: str = "") -> dict[str, Any]:
        rows = self.select("profiles", user_id)
        if rows:
            return rows[0]
        name = full_name or (email.split("@")[0] if email else "User")
        initials = "".join([p[0] for p in name.split()[:2]]).upper() or "UP"
        return self.insert(
            "profiles",
            {
                "id": user_id,
                "email": email or f"{user_id}@local.upi",
                "full_name": name,
                "avatar_initials": initials,
                "currency": "INR",
                "onboarding_completed": False,
            },
        )

    def get_or_create_preferences(self, user_id: str) -> dict[str, Any]:
        rows = self.select("user_preferences", user_id)
        if rows:
            return rows[0]
        return self.insert(
            "user_preferences",
            {
                "user_id": user_id,
                "budget_alert_pct": 80,
                "anomaly_sensitivity": "balanced",
                "notify_budget_alerts": True,
                "notify_anomalies": True,
                "notify_recurring": True,
                "notify_monthly_reports": True,
                "preferred_categories": [],
                "merchant_category_overrides": {},
                "risk_notes": "",
                "llm_provider_preference": "auto",
            },
        )

    def upsert_budget(
        self,
        user_id: str,
        category: str,
        monthly_limit: float,
        alert_threshold_pct: int,
        month_key: str,
        is_demo: bool,
    ) -> dict[str, Any]:
        existing = self.select(
            "budgets",
            user_id,
            filters={"category": category, "month_key": month_key, "is_demo": is_demo},
        )
        if existing:
            updated = self.update(
                "budgets",
                user_id,
                existing[0]["id"],
                {"monthly_limit": monthly_limit, "alert_threshold_pct": alert_threshold_pct},
            )
            assert updated is not None
            return updated
        return self.insert(
            "budgets",
            {
                "user_id": user_id,
                "category": category,
                "monthly_limit": monthly_limit,
                "alert_threshold_pct": alert_threshold_pct,
                "month_key": month_key,
                "is_demo": is_demo,
            },
        )


def get_repository() -> DataRepository:
    return DataRepository(get_settings())
