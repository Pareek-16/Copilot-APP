"""Realistic 4-Month Indian UPI Demo Dataset Generator.

Clearly tagged with `is_demo=True` and `source='demo'` so it never mixes with real user-imported data.
Dates are anchored dynamically relative to today's date so every date preset (This Week, This Month,
Last Month, Last 3 Months) always displays meaningful, realistic financial data.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from app.db.repository import DataRepository
from app.services.anomaly_detector import detect_spending_anomalies
from app.services.recurring_detector import detect_recurring_patterns
from app.services.transaction_processor import normalize_merchant_key


def _clamp_day(year: int, month: int, day: int) -> date:
    from calendar import monthrange

    last_day = monthrange(year, month)[1]
    return date(year, month, min(day, last_day))


def _shift_month(ref: date, months_back: int) -> tuple[int, int]:
    m = ref.month - months_back
    y = ref.year
    while m <= 0:
        m += 12
        y -= 1
    return y, m


def seed_demo_workspace(repo: DataRepository, user_id: str, force_reset: bool = False) -> dict[str, Any]:
    """Seed an isolated Indian UPI demo dataset for the given user."""
    existing = repo.select("transactions", user_id, filters={"is_demo": True}, limit=1)
    if existing and not force_reset:
        return {"seeded": False, "message": "Demo dataset already present."}

    if force_reset:
        for tbl in ("transactions", "budgets", "recurring_payments", "alerts", "financial_insights", "financial_goals", "monthly_summaries"):
            repo.delete_where(tbl, user_id, {"is_demo": True})

    today = date.today()
    txns: list[dict[str, Any]] = []

    def add_txn(
        d: date,
        merchant: str,
        desc: str,
        amount: float,
        txn_type: str,
        category: str,
        upi_ref: str = "",
        is_dup: bool = False,
        is_anom: bool = False,
        anom_reason: str = "",
    ) -> None:
        if d > today:
            d = today
        txns.append(
            {
                "id": str(uuid.uuid4()),
                "user_id": user_id,
                "txn_date": d.isoformat(),
                "description": desc,
                "raw_description": desc,
                "merchant": merchant,
                "merchant_normalized": normalize_merchant_key(merchant),
                "amount": round(amount, 2),
                "txn_type": txn_type,
                "category": category,
                "payment_mode": "UPI" if txn_type == "debit" else "NEFT/UPI",
                "upi_ref": upi_ref or f"UTR{uuid.uuid4().hex[:10].upper()}",
                "confidence_score": 0.96,
                "needs_review": False,
                "is_potential_duplicate": is_dup,
                "is_recurring": category in {"Rent", "Subscriptions", "Utilities"} and merchant in {"Landlord Rent", "Netflix", "Spotify", "Jio Telecom", "Airtel", "BESCOM Electricity"},
                "is_anomaly": is_anom,
                "anomaly_reason": anom_reason,
                "source": "demo",
                "is_demo": True,
                "notes": "Sample Demo Transaction",
            }
        )

    # Generate 3 full prior months + current month up to today
    for back in (3, 2, 1):
        y, m = _shift_month(today, back)
        add_txn(_clamp_day(y, m, 1), "Employer Salary", "NEFT/HDFC/TECHVERSE INDIA SALARY CREDIT", 78000.0, "credit", "Income")
        add_txn(_clamp_day(y, m, 3), "Landlord Rent", "UPI/DR/RENT/RAMESH SHARMA/rent@okhdfcbank", 18500.0, "debit", "Rent")
        add_txn(_clamp_day(y, m, 5), "BESCOM Electricity", "UPI/DR/BESCOM POWER BILL/bescom@okicici", 1420.0 + back * 45, "debit", "Utilities")
        add_txn(_clamp_day(y, m, 7), "Jio Telecom", "UPI/DR/JIO PREPAID RECHARGE/jio@paytm", 666.0, "debit", "Utilities")
        add_txn(_clamp_day(y, m, 9), "Airtel", "UPI/DR/AIRTEL XSTREAM FIBER/airtel@okaxis", 799.0, "debit", "Utilities")
        add_txn(_clamp_day(y, m, 10), "Netflix", "UPI/DR/NETFLIX INDIA/netflix@okicici", 649.0, "debit", "Subscriptions")
        add_txn(_clamp_day(y, m, 12), "Spotify", "UPI/DR/SPOTIFY INDIA/spotify@okaxis", 119.0, "debit", "Subscriptions")
        add_txn(_clamp_day(y, m, 4), "DMart", "UPI/DR/DMART HYPERMARKET/dmart@okicici", 2650.0 + back * 120, "debit", "Groceries")
        add_txn(_clamp_day(y, m, 15), "Blinkit", "UPI/DR/BLINKIT GROCERY/blinkit@okhdfcbank", 680.0 + back * 40, "debit", "Groceries")
        add_txn(_clamp_day(y, m, 22), "Local Kirana Store", "UPI/DR/SRI LAKSHMI KIRANA STORE/kirana@ybl", 540.0, "debit", "Groceries")
        add_txn(_clamp_day(y, m, 6), "Swiggy", "UPI/DR/SWIGGY FOOD ORDER/swiggy@okicici", 420.0 + back * 30, "debit", "Food and Dining")
        add_txn(_clamp_day(y, m, 14), "Zomato", "UPI/DR/ZOMATO MEDIA/zomato@paytm", 590.0, "debit", "Food and Dining")
        add_txn(_clamp_day(y, m, 21), "Swiggy", "UPI/DR/SWIGGY INSTA DINING/swiggy@okicici", 480.0, "debit", "Food and Dining")
        add_txn(_clamp_day(y, m, 26), "Chai Point", "UPI/DR/CHAI POINT CAFE/chaipoint@okaxis", 240.0, "debit", "Food and Dining")
        add_txn(_clamp_day(y, m, 8), "Uber", "UPI/DR/UBER INDIA SYSTEMS/uber@okaxis", 340.0, "debit", "Transportation")
        add_txn(_clamp_day(y, m, 17), "Rapido", "UPI/DR/RAPIDO BIKE TAXI/rapido@ybl", 145.0, "debit", "Transportation")
        add_txn(_clamp_day(y, m, 19), "IndianOil", "UPI/DR/IOCL FUEL STATION/indianoil@okicici", 1500.0, "debit", "Fuel")
        add_txn(_clamp_day(y, m, 18), "Amazon India", "UPI/DR/AMAZON RETAIL/amazon@okicici", 1850.0, "debit", "Shopping")
        add_txn(_clamp_day(y, m, 24), "Apollo Pharmacy", "UPI/DR/APOLLO PHARMACY/apollo@okhdfcbank", 460.0, "debit", "Healthcare")
        # Plant Entertainment budget exceedance in last month (back == 1) for Financial Memory!
        if back == 1:
            add_txn(_clamp_day(y, m, 20), "BookMyShow", "UPI/DR/BOOKMYSHOW IMAX TICKETS/bms@okicici", 1850.0, "debit", "Entertainment")
            add_txn(_clamp_day(y, m, 25), "PVR Cinemas", "UPI/DR/PVR ICON CONCERT NIGHT/pvr@paytm", 1400.0, "debit", "Entertainment")
            add_txn(_clamp_day(y, m, 16), "Freelance Design Payout", "UPI/CR/DESIGN CONSULTING/client@okaxis", 9500.0, "credit", "Income")
        else:
            add_txn(_clamp_day(y, m, 20), "BookMyShow", "UPI/DR/BOOKMYSHOW TICKETS/bms@okicici", 750.0, "debit", "Entertainment")

    # Current Month up to today (ensuring rich data for "This week" & "This month")
    cur_y, cur_m = today.year, today.month
    add_txn(_clamp_day(cur_y, cur_m, 1), "Employer Salary", "NEFT/HDFC/TECHVERSE INDIA SALARY CREDIT", 78000.0, "credit", "Income")
    if today.day >= 3:
        add_txn(_clamp_day(cur_y, cur_m, 3), "Landlord Rent", "UPI/DR/RENT/RAMESH SHARMA/rent@okhdfcbank", 18500.0, "debit", "Rent")
    if today.day >= 5:
        add_txn(_clamp_day(cur_y, cur_m, 5), "BESCOM Electricity", "UPI/DR/BESCOM POWER BILL/bescom@okicici", 1890.0, "debit", "Utilities")
    if today.day >= 7:
        add_txn(_clamp_day(cur_y, cur_m, 7), "Jio Telecom", "UPI/DR/JIO PREPAID RECHARGE/jio@paytm", 666.0, "debit", "Utilities")
    if today.day >= 9:
        add_txn(_clamp_day(cur_y, cur_m, 9), "Airtel", "UPI/DR/AIRTEL XSTREAM FIBER/airtel@okaxis", 799.0, "debit", "Utilities")
    if today.day >= 10:
        add_txn(_clamp_day(cur_y, cur_m, 10), "Netflix", "UPI/DR/NETFLIX INDIA/netflix@okicici", 649.0, "debit", "Subscriptions")
    if today.day >= 12:
        add_txn(_clamp_day(cur_y, cur_m, 12), "Spotify", "UPI/DR/SPOTIFY INDIA/spotify@okaxis", 119.0, "debit", "Subscriptions")

    # Ensure recent transactions in "this week" (last 0..4 days)
    d_recent_4 = max(_clamp_day(cur_y, cur_m, 1), today - timedelta(days=4))
    d_recent_3 = max(_clamp_day(cur_y, cur_m, 1), today - timedelta(days=3))
    d_recent_2 = max(_clamp_day(cur_y, cur_m, 1), today - timedelta(days=2))
    d_recent_1 = max(_clamp_day(cur_y, cur_m, 1), today - timedelta(days=1))

    add_txn(d_recent_4, "DMart", "UPI/DR/DMART HYPERMARKET/dmart@okicici", 2950.0, "debit", "Groceries")
    add_txn(d_recent_3, "Blinkit", "UPI/DR/BLINKIT EXPRESS/blinkit@okhdfcbank", 740.0, "debit", "Groceries")
    add_txn(d_recent_3, "Zomato", "UPI/DR/ZOMATO GOLD ORDER/zomato@paytm", 860.0, "debit", "Food and Dining")
    add_txn(d_recent_2, "Swiggy", "UPI/DR/SWIGGY DINNER/swiggy@okicici", 485.0, "debit", "Food and Dining")
    # Intentional potential duplicate on same day
    add_txn(d_recent_2, "Swiggy", "UPI/DR/SWIGGY DINNER RETRY/swiggy@okicici", 485.0, "debit", "Food and Dining", is_dup=True)
    add_txn(d_recent_2, "Uber", "UPI/DR/UBER PREMIER RIDE/uber@okaxis", 410.0, "debit", "Transportation")
    add_txn(d_recent_1, "IndianOil", "UPI/DR/IOCL FUEL PUMP/indianoil@okicici", 1650.0, "debit", "Fuel")
    add_txn(d_recent_1, "BookMyShow", "UPI/DR/BOOKMYSHOW WEEKEND/bms@okicici", 2150.0, "debit", "Entertainment")
    # Intentional Shopping budget overrun + anomaly spike
    add_txn(
        today,
        "Flipkart",
        "UPI/DR/FLIPKART ELECTRONICS SALE/flipkart@okaxis",
        11800.0,
        "debit",
        "Shopping",
        is_anom=True,
        anom_reason="6x higher than historical Shopping average",
    )
    add_txn(today, "Zomato", "UPI/DR/ZOMATO LUNCH/zomato@paytm", 690.0, "debit", "Food and Dining")
    add_txn(today, "Rapido", "UPI/DR/RAPIDO COMMUTE/rapido@ybl", 125.0, "debit", "Transportation")

    repo.insert_many("transactions", txns)

    # Seed realistic Budgets
    demo_budgets = [
        ("Food and Dining", 3500.0, 80),
        ("Groceries", 4500.0, 80),
        ("Shopping", 5000.0, 80),
        ("Transportation", 2000.0, 80),
        ("Entertainment", 2500.0, 80),
        ("Utilities", 4000.0, 85),
        ("Rent", 19000.0, 95),
        ("Subscriptions", 1200.0, 90),
    ]
    for cat, lim, pct in demo_budgets:
        repo.upsert_budget(user_id, cat, lim, pct, "default", True)

    # Seed Financial Goals
    repo.insert_many(
        "financial_goals",
        [
            {
                "user_id": user_id,
                "title": "6-Month Emergency Reserve",
                "target_amount": 300000.0,
                "current_amount": 165000.0,
                "target_date": (today + timedelta(days=240)).isoformat(),
                "priority": "high",
                "status": "active",
                "is_demo": True,
            },
            {
                "user_id": user_id,
                "title": "Kerala Monsoon Trip Fund",
                "target_amount": 45000.0,
                "current_amount": 28000.0,
                "target_date": (today + timedelta(days=120)).isoformat(),
                "priority": "medium",
                "status": "active",
                "is_demo": True,
            },
        ],
    )

    # Seed Monthly Summaries (Financial Memory!)
    for back, hs, exceeded, note in [
        (3, 79.0, [], "Balanced spending with 52% savings rate."),
        (2, 81.5, [], "Controlled dining and shopping expenses."),
        (1, 71.0, ["Entertainment"], "Exceeded Entertainment budget (₹3,250 vs ₹2,500) due to weekend events."),
    ]:
        y, m = _shift_month(today, back)
        mk = f"{y:04d}-{m:02d}"
        m_txns = [t for t in txns if t["txn_date"].startswith(mk)]
        inc = sum(t["amount"] for t in m_txns if t["txn_type"] == "credit")
        exp = sum(t["amount"] for t in m_txns if t["txn_type"] == "debit")
        cat_map: dict[str, float] = {}
        for t in m_txns:
            if t["txn_type"] == "debit":
                cat_map[t["category"]] = round(cat_map.get(t["category"], 0.0) + t["amount"], 2)
        repo.insert(
            "monthly_summaries",
            {
                "user_id": user_id,
                "month_key": mk,
                "total_income": round(inc, 2),
                "total_expenses": round(exp, 2),
                "net_savings": round(inc - exp, 2),
                "transaction_count": len(m_txns),
                "category_breakdown": cat_map,
                "exceeded_budgets": exceeded,
                "health_score": hs,
                "memory_notes": note,
                "is_demo": True,
            },
        )

    # Run recurring & anomaly detection so tables are populated with real derived intelligence
    rec_patterns = detect_recurring_patterns(txns)
    rec_records = []
    for rp in rec_patterns:
        rec_records.append(
            {
                "user_id": user_id,
                **rp,
                "status": "confirmed" if rp["merchant"] in {"Landlord Rent", "Netflix", "Jio Telecom"} else "detected",
                "is_demo": True,
            }
        )
    if rec_records:
        repo.insert_many("recurring_payments", rec_records)

    anomalies = detect_spending_anomalies(txns, rec_records, sensitivity="balanced")
    if anomalies:
        repo.insert_many(
            "alerts",
            [{"user_id": user_id, **a, "is_read": False, "is_demo": True} for a in anomalies],
        )

    return {"seeded": True, "transactions_count": len(txns), "recurring_count": len(rec_records), "alerts_count": len(anomalies)}
