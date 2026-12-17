"""Pydantic v2 data contracts for API endpoints, CSV ingestion, analytics, and multi-agent outputs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


CATEGORIES = [
    "Food and Dining",
    "Groceries",
    "Shopping",
    "Transportation",
    "Fuel",
    "Entertainment",
    "Healthcare",
    "Education",
    "Utilities",
    "Rent",
    "Travel",
    "Subscriptions",
    "Transfers",
    "Income",
    "Other",
]

DataScope = Literal["real", "demo"]
DatePreset = Literal["this_week", "this_month", "last_month", "last_3_months", "custom"]


# ---------- Auth & Profile ----------
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]
    backend_mode: str


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone_hint: str | None = Field(default=None, max_length=32)
    monthly_income_target: float | None = Field(default=None, ge=0)


class PreferencesUpdate(BaseModel):
    budget_alert_pct: int | None = Field(default=None, ge=10, le=100)
    anomaly_sensitivity: Literal["conservative", "balanced", "sensitive"] | None = None
    notify_budget_alerts: bool | None = None
    notify_anomalies: bool | None = None
    notify_recurring: bool | None = None
    notify_monthly_reports: bool | None = None
    preferred_categories: list[str] | None = None
    risk_notes: str | None = Field(default=None, max_length=1000)
    llm_provider_preference: Literal["auto", "nvidia", "groq"] | None = None


class GoalCreate(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    target_amount: float = Field(gt=0)
    current_amount: float = Field(default=0, ge=0)
    target_date: date | None = None
    priority: Literal["low", "medium", "high"] = "medium"


class GoalUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=120)
    target_amount: float | None = Field(default=None, gt=0)
    current_amount: float | None = Field(default=None, ge=0)
    target_date: date | None = None
    priority: Literal["low", "medium", "high"] | None = None
    status: Literal["active", "completed", "paused"] | None = None


# ---------- Transactions & CSV Import ----------
class TransactionCreate(BaseModel):
    txn_date: date
    description: str = Field(min_length=1, max_length=500)
    merchant: str | None = Field(default=None, max_length=120)
    amount: float = Field(gt=0)
    txn_type: Literal["debit", "credit"]
    category: str | None = None
    payment_mode: str = Field(default="UPI", max_length=40)
    upi_ref: str = Field(default="", max_length=80)
    notes: str = Field(default="", max_length=500)
    is_demo: bool = False

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str | None) -> str | None:
        if v is not None and v not in CATEGORIES:
            raise ValueError(f"Category must be one of {CATEGORIES}")
        return v


class TransactionUpdate(BaseModel):
    txn_date: date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=500)
    merchant: str | None = Field(default=None, max_length=120)
    amount: float | None = Field(default=None, gt=0)
    txn_type: Literal["debit", "credit"] | None = None
    category: str | None = None
    notes: str | None = Field(default=None, max_length=500)
    learn_merchant_category: bool = True

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str | None) -> str | None:
        if v is not None and v not in CATEGORIES:
            raise ValueError(f"Category must be one of {CATEGORIES}")
        return v


class CsvColumnMapping(BaseModel):
    date_col: str
    description_col: str
    amount_col: str | None = None
    debit_col: str | None = None
    credit_col: str | None = None
    type_col: str | None = None
    merchant_col: str | None = None
    upi_ref_col: str | None = None


class CsvPreviewRow(BaseModel):
    row_index: int
    txn_date: date
    description: str
    raw_description: str
    merchant: str
    merchant_normalized: str
    amount: float
    txn_type: Literal["debit", "credit"]
    category: str
    confidence_score: float
    needs_review: bool
    is_potential_duplicate: bool
    duplicate_reason: str = ""
    upi_ref: str = ""
    include: bool = True


class CsvImportCommitRequest(BaseModel):
    rows: list[CsvPreviewRow]
    is_demo: bool = False


# ---------- Budgets ----------
class BudgetUpsert(BaseModel):
    category: str
    monthly_limit: float = Field(gt=0)
    alert_threshold_pct: int = Field(default=80, ge=10, le=100)
    month_key: str = "default"
    is_demo: bool = False

    @field_validator("category")
    @classmethod
    def validate_cat(cls, v: str) -> str:
        if v not in CATEGORIES or v == "Income":
            raise ValueError("Invalid expense budget category")
        return v


# ---------- What-If Simulator ----------
class WhatIfRequest(BaseModel):
    amount: float = Field(gt=0)
    category: str
    description: str = Field(default="Hypothetical UPI Expense", max_length=200)
    is_recurring_monthly: bool = False
    data_scope: DataScope = "real"

    @field_validator("category")
    @classmethod
    def validate_cat(cls, v: str) -> str:
        if v not in CATEGORIES or v == "Income":
            raise ValueError("Invalid simulation category")
        return v


# ---------- AI Copilot & Multi-Agent Structured Outputs ----------
class CopilotQueryRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None
    date_preset: DatePreset = "this_month"
    start_date: date | None = None
    end_date: date | None = None
    data_scope: DataScope = "real"


class OrchestratorPlan(BaseModel):
    """Structured output schema for Central Orchestrator intent & agent routing."""

    intent: str
    required_agents: list[
        Literal[
            "transaction_agent",
            "categorisation_agent",
            "financial_analysis_agent",
            "budgeting_agent",
            "reminder_agent",
            "reporting_agent",
        ]
    ]
    focus_category: str | None = None
    amount_threshold: float | None = None
    reasoning: str


class AgentResponsePayload(BaseModel):
    """Validated final response returned by the Central Orchestrator."""

    trace_id: str
    session_id: str
    answer: str
    llm_provider_used: str
    agents_invoked: list[str]
    metrics_cards: list[dict[str, Any]] = Field(default_factory=list)
    chart_data: dict[str, Any] | None = None
    referenced_transactions: list[dict[str, Any]] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    data_sufficiency_note: str | None = None
    created_at: datetime
