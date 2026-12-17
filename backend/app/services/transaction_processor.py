"""Pandas-powered UPI Transaction Processing, Normalization, Merchant Extraction & Duplicate Detection Engine."""

from __future__ import annotations

import io
import re
from datetime import date, datetime
from difflib import SequenceMatcher
from typing import Any

import pandas as pd
from dateutil import parser as date_parser

from app.core.security import assert_no_sensitive_financial_credentials, sanitize_csv_cell
from app.models.schemas import CATEGORIES, CsvColumnMapping, CsvPreviewRow

# Known Indian UPI & merchant patterns -> (Normalized Display Name, Category)
MERCHANT_KNOWLEDGE_BASE: dict[str, tuple[str, str]] = {
    "swiggy": ("Swiggy", "Food and Dining"),
    "zomato": ("Zomato", "Food and Dining"),
    "eatsure": ("EatSure", "Food and Dining"),
    "dominos": ("Domino's Pizza", "Food and Dining"),
    "starbucks": ("Starbucks", "Food and Dining"),
    "chai point": ("Chai Point", "Food and Dining"),
    "haldiram": ("Haldiram's", "Food and Dining"),
    "blinkit": ("Blinkit", "Groceries"),
    "zepto": ("Zepto", "Groceries"),
    "bigbasket": ("BigBasket", "Groceries"),
    "instamart": ("Swiggy Instamart", "Groceries"),
    "dmart": ("DMart", "Groceries"),
    "reliance fresh": ("Reliance Fresh", "Groceries"),
    "kirana": ("Local Kirana Store", "Groceries"),
    "more supermarket": ("More Supermarket", "Groceries"),
    "amazon": ("Amazon India", "Shopping"),
    "flipkart": ("Flipkart", "Shopping"),
    "myntra": ("Myntra", "Shopping"),
    "nykaa": ("Nykaa", "Shopping"),
    "meesho": ("Meesho", "Shopping"),
    "croma": ("Croma", "Shopping"),
    "decathlon": ("Decathlon", "Shopping"),
    "uber": ("Uber", "Transportation"),
    "ola": ("Ola Cabs", "Transportation"),
    "rapido": ("Rapido", "Transportation"),
    "namma yatri": ("Namma Yatri", "Transportation"),
    "metro": ("Metro Rail", "Transportation"),
    "irctc": ("IRCTC", "Travel"),
    "makemytrip": ("MakeMyTrip", "Travel"),
    "goibibo": ("Goibibo", "Travel"),
    "indigo": ("IndiGo Airlines", "Travel"),
    "redbus": ("redBus", "Travel"),
    "indianoil": ("IndianOil", "Fuel"),
    "iocl": ("IndianOil", "Fuel"),
    "bharat petroleum": ("Bharat Petroleum", "Fuel"),
    "bpcl": ("Bharat Petroleum", "Fuel"),
    "hpcl": ("HP Petrol", "Fuel"),
    "shell": ("Shell Fuel", "Fuel"),
    "netflix": ("Netflix", "Subscriptions"),
    "spotify": ("Spotify", "Subscriptions"),
    "hotstar": ("Disney+ Hotstar", "Subscriptions"),
    "youtube": ("YouTube Premium", "Subscriptions"),
    "prime video": ("Amazon Prime", "Subscriptions"),
    "icloud": ("Apple iCloud", "Subscriptions"),
    "bookmyshow": ("BookMyShow", "Entertainment"),
    "pvr": ("PVR Cinemas", "Entertainment"),
    "inox": ("INOX Movies", "Entertainment"),
    "apollo": ("Apollo Pharmacy", "Healthcare"),
    "pharmeasy": ("PharmEasy", "Healthcare"),
    "1mg": ("Tata 1mg", "Healthcare"),
    "practo": ("Practo", "Healthcare"),
    "medplus": ("MedPlus", "Healthcare"),
    "udemy": ("Udemy", "Education"),
    "coursera": ("Coursera", "Education"),
    "upgrad": ("upGrad", "Education"),
    "tuition": ("Tuition & Learning", "Education"),
    "jio": ("Jio Telecom", "Utilities"),
    "airtel": ("Airtel", "Utilities"),
    "vi ": ("Vi Telecom", "Utilities"),
    "bescom": ("BESCOM Electricity", "Utilities"),
    "tata power": ("Tata Power", "Utilities"),
    "adani electricity": ("Adani Electricity", "Utilities"),
    "mahavitaran": ("MSEDCL Electricity", "Utilities"),
    "indane": ("Indane Gas", "Utilities"),
    "bharatgas": ("Bharat Gas", "Utilities"),
    "act fibernet": ("ACT Fibernet", "Utilities"),
    "rent": ("Monthly Rent", "Rent"),
    "landlord": ("Landlord Rent", "Rent"),
    "nobroker": ("NoBroker Rent", "Rent"),
    "salary": ("Employer Salary", "Income"),
    "payroll": ("Payroll Credit", "Income"),
    "stipend": ("Stipend", "Income"),
    "dividend": ("Dividend Credit", "Income"),
    "refund": ("Merchant Refund", "Income"),
    "cashback": ("Cashback Reward", "Income"),
}

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "Food and Dining": ["restaurant", "cafe", "bakery", "biryani", "food", "dining", "coffee", "tiffin", "hotel", "dhaba"],
    "Groceries": ["grocery", "groceries", "supermarket", "vegetables", "fruits", "dairy", "milk", "provision", "mart"],
    "Shopping": ["store", "apparel", "fashion", "electronics", "mall", "retail", "footwear", "lifestyle"],
    "Transportation": ["cab", "auto", "rickshaw", "taxi", "bus", "commute", "toll", "fastag", "parking"],
    "Fuel": ["petrol", "diesel", "fuel", "pump", "cng", "ev charging"],
    "Entertainment": ["movie", "cinema", "gaming", "concert", "event", "club", "theatre"],
    "Healthcare": ["hospital", "clinic", "pharmacy", "medical", "diagnostic", "lab", "doctor", "dental"],
    "Education": ["school", "college", "university", "course", "books", "stationery", "exam", "coaching"],
    "Utilities": ["electricity", "water", "gas", "broadband", "wifi", "recharge", "mobile", "bill", "power", "dth"],
    "Rent": ["rent", "lease", "maintenance", "society", "flat"],
    "Travel": ["flight", "train", "airline", "hotel booking", "resort", "trip", "luggage", "visa"],
    "Subscriptions": ["subscription", "membership", "saas", "plan", "streaming", "cloud"],
    "Transfers": ["transfer", "neft", "imps", "p2p", "friend", "family", "self", "upi/p2p"],
    "Income": ["salary", "freelance", "consulting", "interest", "bonus", "reimbursement", "payout"],
}

COLUMN_ALIASES: dict[str, list[str]] = {
    "date_col": ["date", "txn date", "transaction date", "value date", "posted date", "timestamp", "txn_date"],
    "description_col": ["description", "narration", "particulars", "remarks", "details", "memo", "transaction details"],
    "amount_col": ["amount", "txn amount", "transaction amount", "value", "inr"],
    "debit_col": ["debit", "withdrawal", "withdrawal amt", "dr", "debit amount", "outflow"],
    "credit_col": ["credit", "deposit", "deposit amt", "cr", "credit amount", "inflow"],
    "type_col": ["type", "txn type", "dr/cr", "cr/dr", "direction"],
    "merchant_col": ["merchant", "payee", "beneficiary", "counterparty"],
    "upi_ref_col": ["upi ref", "utr", "reference", "ref no", "chq/ref no", "rrn", "txn id"],
}


def normalize_merchant_key(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", name.lower()).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned or "unknown"


def extract_merchant_from_description(description: str) -> str:
    """Extract clean merchant name from raw Indian UPI bank narration strings."""
    raw = (description or "").strip()
    if not raw:
        return "Unknown Merchant"

    lower = raw.lower()
    for key, (display_name, _) in MERCHANT_KNOWLEDGE_BASE.items():
        if key in lower:
            return display_name

    if "/" in raw:
        parts = [p.strip() for p in raw.split("/") if p.strip()]
        ignored = {"upi", "dr", "cr", "imps", "neft", "rtgs", "pay", "p2m", "p2p", "sbi", "hdfc", "icici", "axis", "kotak"}
        candidates: list[str] = []
        for part in parts:
            p_low = part.lower()
            if p_low in ignored:
                continue
            if re.fullmatch(r"\d{6,}", part):
                continue
            if "@" in part:
                handle_prefix = part.split("@", 1)[0]
                if len(handle_prefix) >= 3 and not handle_prefix.isdigit():
                    candidates.append(handle_prefix)
                continue
            if re.search(r"[a-zA-Z]{2,}", part):
                candidates.append(part)
        if candidates:
            best = re.sub(r"[-_]+", " ", candidates[0]).strip()
            return best.title()[:60]

    if "-" in raw:
        parts = [p.strip() for p in raw.split("-") if p.strip()]
        for part in parts:
            if part.upper() in {"UPI", "IMPS", "NEFT", "POS", "ATM"} or part.isdigit() or "@" in part:
                continue
            if len(part) >= 3:
                return re.sub(r"\s+", " ", part).title()[:60]

    cleaned = re.sub(r"\b(upi|imps|neft|rtgs|ref|utr|txn)\b", "", raw, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b\d{6,}\b", "", cleaned)
    cleaned = re.sub(r"[^a-zA-Z0-9\s&.]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return (cleaned.title()[:60] if cleaned else "Unknown Merchant")


def categorize_transaction(
    description: str,
    merchant: str,
    txn_type: str,
    user_overrides: dict[str, str] | None = None,
) -> tuple[str, float, bool]:
    """Return (category, confidence_score, needs_review)."""
    if txn_type == "credit":
        combined = f"{merchant} {description}".lower()
        if any(k in combined for k in ("salary", "payroll", "stipend", "freelance", "dividend", "interest", "refund", "cashback")):
            return "Income", 0.96, False
        if "transfer" in combined or "friend" in combined:
            return "Transfers", 0.78, False
        return "Income", 0.85, False

    m_key = normalize_merchant_key(merchant)
    if user_overrides:
        if m_key in user_overrides and user_overrides[m_key] in CATEGORIES:
            return user_overrides[m_key], 0.99, False
        for k, cat in user_overrides.items():
            if k and k in m_key and cat in CATEGORIES:
                return cat, 0.95, False

    combined = f"{merchant} {description}".lower()
    for kb_key, (_, kb_cat) in MERCHANT_KNOWLEDGE_BASE.items():
        if kb_key in combined:
            return kb_cat, 0.94, False

    for cat, keywords in CATEGORY_KEYWORDS.items():
        if cat == "Income":
            continue
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw)}\b", combined):
                return cat, 0.82, False

    if "upi" in combined and ("@" in combined or "p2p" in combined):
        return "Transfers", 0.62, True

    return "Other", 0.45, True


def parse_indian_date(value: Any) -> date:
    """Parse DD/MM/YYYY, DD-MM-YYYY, YYYY-MM-DD, DD MMM YYYY cleanly."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value).strip()
    if not text or text.lower() in {"nan", "nat", "none"}:
        raise ValueError("Missing transaction date")
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y", "%Y-%m-%d", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    return date_parser.parse(text, dayfirst=True).date()


def parse_indian_amount(value: Any) -> float | None:
    """Parse ₹1,20,450.75, (500.00), INR 450, etc. Returns signed float or None."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "-", "--", "nil"}:
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]
    if text.lower().endswith("dr"):
        negative = True
        text = text[:-2]
    elif text.lower().endswith("cr"):
        text = text[:-2]
    text = re.sub(r"[₹,\s]|INR|Rs\.?", "", text, flags=re.IGNORECASE)
    if not text:
        return None
    val = float(text)
    return -abs(val) if negative else val


def infer_column_mapping(columns: list[str]) -> CsvColumnMapping:
    """Auto-detect best column mapping from arbitrary CSV header names."""
    lower_map = {col.strip().lower(): col for col in columns}

    def pick(field: str) -> str | None:
        aliases = COLUMN_ALIASES[field]
        for alias in aliases:
            if alias in lower_map:
                return lower_map[alias]
        for alias in aliases:
            for low_col, orig in lower_map.items():
                if alias in low_col:
                    return orig
        return None

    date_col = pick("date_col") or columns[0]
    desc_col = pick("description_col") or (columns[1] if len(columns) > 1 else columns[0])
    return CsvColumnMapping(
        date_col=date_col,
        description_col=desc_col,
        amount_col=pick("amount_col"),
        debit_col=pick("debit_col"),
        credit_col=pick("credit_col"),
        type_col=pick("type_col"),
        merchant_col=pick("merchant_col"),
        upi_ref_col=pick("upi_ref_col"),
    )


def inspect_csv_upload(raw_bytes: bytes) -> tuple[list[str], list[dict[str, Any]], CsvColumnMapping]:
    """Read CSV bytes into Pandas, return headers, sample rows, and inferred mapping."""
    if not raw_bytes:
        raise ValueError("Uploaded CSV file is empty.")
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    assert_no_sensitive_financial_credentials(text[:5000])
    df = pd.read_csv(io.StringIO(text), dtype=str).fillna("")
    if df.empty:
        raise ValueError("CSV file contains no transaction rows.")
    columns = [str(c) for c in df.columns.tolist()]
    mapping = infer_column_mapping(columns)
    sample_rows = df.head(5).to_dict(orient="records")
    return columns, sample_rows, mapping


def process_csv_with_mapping(
    raw_bytes: bytes,
    mapping: CsvColumnMapping,
    existing_transactions: list[dict[str, Any]],
    user_overrides: dict[str, str] | None = None,
) -> tuple[list[CsvPreviewRow], list[str]]:
    """Use Pandas to normalize, extract merchants, categorize, and flag suspected duplicates."""
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    df = pd.read_csv(io.StringIO(text), dtype=str).fillna("")
    errors: list[str] = []
    preview_rows: list[CsvPreviewRow] = []

    existing_index: list[tuple[date, float, str]] = []
    for ex in existing_transactions:
        try:
            ex_date = parse_indian_date(ex["txn_date"])
            existing_index.append((ex_date, round(float(ex["amount"]), 2), str(ex.get("merchant_normalized", ""))))
        except Exception:
            continue

    seen_in_batch: list[tuple[date, float, str, int]] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 1
        try:
            txn_date = parse_indian_date(row.get(mapping.date_col, ""))
            raw_desc = sanitize_csv_cell(row.get(mapping.description_col, ""))
            if not raw_desc:
                errors.append(f"Row {row_num}: Missing description.")
                continue

            txn_type = "debit"
            amount_val: float | None = None

            if mapping.debit_col and mapping.credit_col:
                debit_val = parse_indian_amount(row.get(mapping.debit_col))
                credit_val = parse_indian_amount(row.get(mapping.credit_col))
                if credit_val and abs(credit_val) > 0:
                    amount_val = abs(credit_val)
                    txn_type = "credit"
                elif debit_val and abs(debit_val) > 0:
                    amount_val = abs(debit_val)
                    txn_type = "debit"
            if amount_val is None and mapping.amount_col:
                parsed_amt = parse_indian_amount(row.get(mapping.amount_col))
                if parsed_amt is not None:
                    if parsed_amt < 0:
                        txn_type = "debit"
                    elif mapping.type_col and mapping.type_col in row:
                        t_raw = str(row.get(mapping.type_col, "")).strip().lower()
                        txn_type = "credit" if t_raw in {"cr", "credit", "income", "deposit", "in"} else "debit"
                    else:
                        txn_type = "credit" if "salary" in raw_desc.lower() or "cr" in raw_desc.lower().split() else "debit"
                    amount_val = abs(parsed_amt)

            if amount_val is None or amount_val <= 0:
                errors.append(f"Row {row_num}: Could not parse a positive transaction amount.")
                continue

            if mapping.type_col and mapping.type_col in row:
                t_raw = str(row.get(mapping.type_col, "")).strip().lower()
                if t_raw in {"cr", "credit", "income", "deposit"}:
                    txn_type = "credit"
                elif t_raw in {"dr", "debit", "expense", "withdrawal"}:
                    txn_type = "debit"

            merchant = ""
            if mapping.merchant_col and row.get(mapping.merchant_col):
                merchant = sanitize_csv_cell(row.get(mapping.merchant_col))
            if not merchant:
                merchant = extract_merchant_from_description(raw_desc)
            merchant_norm = normalize_merchant_key(merchant)

            upi_ref = ""
            if mapping.upi_ref_col and row.get(mapping.upi_ref_col):
                upi_ref = sanitize_csv_cell(row.get(mapping.upi_ref_col))[:80]

            category, conf, needs_review = categorize_transaction(raw_desc, merchant, txn_type, user_overrides)

            is_dup = False
            dup_reason = ""
            rounded_amt = round(amount_val, 2)

            for ex_date, ex_amt, ex_merch in existing_index:
                if abs((txn_date - ex_date).days) <= 1 and abs(rounded_amt - ex_amt) < 0.01:
                    sim = SequenceMatcher(None, merchant_norm, ex_merch).ratio()
                    if sim >= 0.72 or merchant_norm == ex_merch:
                        is_dup = True
                        dup_reason = f"Matches existing transaction on {ex_date.isoformat()} for ₹{ex_amt:,.2f} ({merchant})"
                        break

            if not is_dup:
                for b_date, b_amt, b_merch, b_row in seen_in_batch:
                    if abs((txn_date - b_date).days) <= 1 and abs(rounded_amt - b_amt) < 0.01:
                        sim = SequenceMatcher(None, merchant_norm, b_merch).ratio()
                        if sim >= 0.72 or merchant_norm == b_merch:
                            is_dup = True
                            dup_reason = f"Duplicate of CSV row #{b_row} on {b_date.isoformat()} for ₹{b_amt:,.2f}"
                            break

            seen_in_batch.append((txn_date, rounded_amt, merchant_norm, row_num))

            preview_rows.append(
                CsvPreviewRow(
                    row_index=row_num,
                    txn_date=txn_date,
                    description=raw_desc[:250],
                    raw_description=raw_desc[:400],
                    merchant=merchant,
                    merchant_normalized=merchant_norm,
                    amount=rounded_amt,
                    txn_type=txn_type,  # type: ignore[arg-type]
                    category=category,
                    confidence_score=round(conf, 3),
                    needs_review=needs_review,
                    is_potential_duplicate=is_dup,
                    duplicate_reason=dup_reason,
                    upi_ref=upi_ref,
                    include=True,
                )
            )
        except Exception as exc:
            errors.append(f"Row {row_num}: {exc}")

    return preview_rows, errors


def detect_existing_duplicates(transactions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Scan stored transactions to detect potential duplicates within 24 hours with same amount and similar merchant."""
    sorted_txns = sorted(transactions, key=lambda t: (t["txn_date"], float(t["amount"])))
    duplicates: list[dict[str, Any]] = []
    for i in range(len(sorted_txns)):
        t1 = sorted_txns[i]
        d1 = parse_indian_date(t1["txn_date"])
        a1 = round(float(t1["amount"]), 2)
        m1 = str(t1.get("merchant_normalized") or normalize_merchant_key(t1.get("merchant", "")))
        for j in range(i + 1, len(sorted_txns)):
            t2 = sorted_txns[j]
            d2 = parse_indian_date(t2["txn_date"])
            if (d2 - d1).days > 1:
                break
            a2 = round(float(t2["amount"]), 2)
            if abs(a1 - a2) < 0.01 and t1["txn_type"] == t2["txn_type"]:
                m2 = str(t2.get("merchant_normalized") or normalize_merchant_key(t2.get("merchant", "")))
                if m1 == m2 or SequenceMatcher(None, m1, m2).ratio() >= 0.75:
                    duplicates.append(
                        {
                            "primary": t1,
                            "duplicate": t2,
                            "amount": a1,
                            "merchant": t1.get("merchant"),
                            "days_apart": (d2 - d1).days,
                        }
                    )
    return duplicates
