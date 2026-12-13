"""
privacy_engine.py
------------------
Core logic for the AI-Powered Customer Data Privacy Audit Tool.

Pipeline (called in this order from app.py):
    1. normalize_columns   - map messy/varied column names to a standard schema
    2. detect_sensitive_data - flag PII / financial risk in the RAW data
    3. anonymize_data      - mask/generalize the sensitive fields
    4. apply_risk_scoring  - score privacy risk based on what was detected
    5. apply_compliance    - verify masking actually happened + consent exists
"""

import pandas as pd
import re

EMAIL_REGEX = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
# Matches common phone formats: +91 98765 43210, (555) 123-4567, 555-123-4567, etc.
PHONE_REGEX = r"(\+?\d{1,3}[-.\s]?)?(\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]?\d{3,4}"


# =========================
# HELPER: FIND COLUMN BY PATTERN
# =========================
def find_column(df, keywords):
    """Return the first column whose name contains any of the given keywords."""
    for col in df.columns:
        for key in keywords:
            if key.lower() in col.lower():
                return col
    return None


# =========================
# NORMALIZE COLUMNS SAFELY
# =========================
def normalize_columns(df):
    """Rename common variants of PII column names to a standard schema."""
    df = df.copy()

    email_col = find_column(df, ["email"])
    name_col = find_column(df, ["name"])
    income_col = find_column(df, ["income", "salary"])
    credit_col = find_column(df, ["credit"])
    consent_col = find_column(df, ["consent", "marketing", "opt"])
    phone_col = find_column(df, ["phone", "mobile", "contact_number"])

    column_map = {}

    if email_col:
        column_map[email_col] = "email"
    if name_col:
        column_map[name_col] = "name"
    if income_col:
        column_map[income_col] = "income"
    if credit_col:
        column_map[credit_col] = "credit_score"
    if consent_col:
        column_map[consent_col] = "marketing_opt_in"
    if phone_col:
        column_map[phone_col] = "phone"

    df = df.rename(columns=column_map)

    return df


# =========================
# SENSITIVE DATA DETECTION
# =========================
def detect_sensitive_data(df):
    """Flag rows containing detectable PII / financial risk, on the RAW data."""
    df = df.copy()

    # EMAIL DETECTION
    if "email" in df.columns:
        df["email_detected"] = df["email"].astype(str).apply(
            lambda x: bool(re.search(EMAIL_REGEX, x))
        )
    else:
        df["email_detected"] = False

    # NAME DETECTION
    if "name" in df.columns:
        df["name_detected"] = df["name"].astype(str).apply(
            lambda x: len(x.strip()) > 0
        )
    else:
        df["name_detected"] = False

    # PHONE NUMBER DETECTION
    if "phone" in df.columns:
        df["phone_detected"] = df["phone"].astype(str).apply(
            lambda x: bool(re.fullmatch(PHONE_REGEX, x.strip())) and len(re.sub(r"\D", "", x)) >= 7
        )
    else:
        df["phone_detected"] = False

    # FINANCIAL RISK (high income OR poor credit score)
    if "income" in df.columns and "credit_score" in df.columns:
        income_num = pd.to_numeric(df["income"], errors="coerce")
        credit_num = pd.to_numeric(df["credit_score"], errors="coerce")
        df["financial_risk"] = (income_num > 100000) | (credit_num < 600)
        df["financial_risk"] = df["financial_risk"].fillna(False)
    else:
        df["financial_risk"] = False

    return df


# =========================
# ANONYMIZATION
# =========================
def anonymize_data(df):
    """Mask/generalize sensitive fields. Assumes detect_sensitive_data already ran."""
    df = df.copy()

    if "email" in df.columns:
        df["email"] = df["email"].astype(str).apply(
            lambda x: x[:2] + "***@" + x.split("@")[-1] if "@" in x else x
        )

    if "name" in df.columns:
        df["name"] = [f"User_{i}" for i in range(1000, 1000 + len(df))]

    if "phone" in df.columns:
        df["phone"] = df["phone"].astype(str).apply(
            lambda x: ("*" * max(len(re.sub(r"\D", "", x)) - 2, 0)) + re.sub(r"\D", "", x)[-2:]
            if len(re.sub(r"\D", "", x)) >= 2 else x
        )

    if "income" in df.columns:
        income_num = pd.to_numeric(df["income"], errors="coerce")
        df["income"] = income_num.apply(
            lambda x: "Low" if pd.isna(x) or x < 50000
            else "Medium" if x < 100000
            else "High"
        )

    if "credit_score" in df.columns:
        df["credit_score"] = "Masked"

    return df


# =========================
# RISK SCORING
# =========================
DEFAULT_WEIGHTS = {
    "email": 2,
    "name": 2,
    "phone": 2,
    "financial": 3,
    "gender": 1,
}


def apply_risk_scoring(df, weights=None):
    """
    Score privacy risk using the detection flags computed on the raw data.

    `weights` optionally overrides DEFAULT_WEIGHTS (e.g. from a sidebar control),
    letting the risk model be tuned without touching code. High/Medium/Low
    thresholds scale with the max possible score so custom weights still map
    sensibly onto the three buckets.
    """
    df = df.copy()
    w = {**DEFAULT_WEIGHTS, **(weights or {})}

    score = (
        df["email_detected"].astype(int) * w["email"]
        + df["name_detected"].astype(int) * w["name"]
        + df["financial_risk"].astype(int) * w["financial"]
    )

    if "phone_detected" in df.columns:
        score = score + df["phone_detected"].astype(int) * w["phone"]

    # Extra points if gender was captured (a sensitive attribute under GDPR/DPDP)
    if "gender" in df.columns:
        score = score + df["gender"].isin(["Male", "Female"]).astype(int) * w["gender"]

    df["privacy_risk_score"] = score

    max_score = sum(w.values())

    if max_score <= 0:
        # No signal can contribute anything; nothing detected can be "risky".
        df["risk_level"] = "Low"
    else:
        high_cut = max_score * 0.6
        med_cut = max_score * 0.35
        df["risk_level"] = df["privacy_risk_score"].apply(
            lambda x: "High" if x >= high_cut else "Medium" if x >= med_cut else "Low"
        )

    return df


# =========================
# DATA QUALITY CHECK
# =========================
def check_data_quality(df):
    """
    Run basic data quality checks on the RAW uploaded dataframe, before any
    processing. Returns a dict summary plus a per-column table of issues,
    so the user can catch problems (missing values, duplicates, obvious
    outliers) before trusting the privacy audit built on top of the data.
    """
    issues = []

    # Missing values per column
    missing = df.isna().sum()
    for col, count in missing.items():
        if count > 0:
            issues.append({
                "Check": "Missing values",
                "Column": col,
                "Issue Count": int(count),
                "% of Rows": round(100 * count / len(df), 2),
            })

    # Duplicate rows
    dup_rows = df.duplicated().sum()
    if dup_rows > 0:
        issues.append({
            "Check": "Duplicate rows",
            "Column": "(entire row)",
            "Issue Count": int(dup_rows),
            "% of Rows": round(100 * dup_rows / len(df), 2),
        })

    # Duplicate IDs, if an id-like column exists
    id_col = find_column(df, ["customer_id", "id"])
    if id_col:
        dup_ids = df[id_col].duplicated().sum()
        if dup_ids > 0:
            issues.append({
                "Check": "Duplicate IDs",
                "Column": id_col,
                "Issue Count": int(dup_ids),
                "% of Rows": round(100 * dup_ids / len(df), 2),
            })

    # Negative or implausible income
    income_col = find_column(df, ["income", "salary"])
    if income_col:
        income_num = pd.to_numeric(df[income_col], errors="coerce")
        bad_income = (income_num < 0).sum()
        if bad_income > 0:
            issues.append({
                "Check": "Negative income",
                "Column": income_col,
                "Issue Count": int(bad_income),
                "% of Rows": round(100 * bad_income / len(df), 2),
            })

    # Out-of-range age
    age_col = find_column(df, ["age"])
    if age_col:
        age_num = pd.to_numeric(df[age_col], errors="coerce")
        bad_age = ((age_num < 0) | (age_num > 120)).sum()
        if bad_age > 0:
            issues.append({
                "Check": "Implausible age",
                "Column": age_col,
                "Issue Count": int(bad_age),
                "% of Rows": round(100 * bad_age / len(df), 2),
            })

    # Out-of-range credit score (valid FICO range is 300-850)
    credit_col = find_column(df, ["credit"])
    if credit_col:
        credit_num = pd.to_numeric(df[credit_col], errors="coerce")
        bad_credit = ((credit_num < 300) | (credit_num > 850)).sum()
        if bad_credit > 0:
            issues.append({
                "Check": "Credit score out of valid range (300-850)",
                "Column": credit_col,
                "Issue Count": int(bad_credit),
                "% of Rows": round(100 * bad_credit / len(df), 2),
            })

    summary = {
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "issues_found": len(issues),
        "clean": len(issues) == 0,
    }

    return summary, pd.DataFrame(issues)


# =========================
# COMPLIANCE CHECK
# =========================
def apply_compliance(df):
    """
    Verify GDPR / DPDP-style compliance on the ANONYMIZED data:
      - consent_ok:        did the customer opt in to marketing?
      - pii_masked_ok:     was the direct PII (name/email) actually masked?
      - minimization_ok:   was sensitive financial data (credit_score) minimized?

    NOTE: this must run AFTER anonymize_data(), since it checks the anonymized
    values to confirm masking actually took effect (not just that a masking
    function was called).
    """
    df = df.copy()

    # Consent
    if "marketing_opt_in" in df.columns:
        df["consent_ok"] = df["marketing_opt_in"] == True  # noqa: E712
    else:
        df["consent_ok"] = False

    # PII masking actually verified on the anonymized values
    def _pii_masked_ok(row):
        name_ok = True
        email_ok = True
        phone_ok = True
        if "name" in df.columns:
            name_ok = str(row.get("name", "")).startswith("User_")
        if "email" in df.columns:
            email_ok = "***@" in str(row.get("email", ""))
        if "phone" in df.columns:
            phone_ok = "*" in str(row.get("phone", "")) or str(row.get("phone", "")).strip() == ""
        return name_ok and email_ok and phone_ok

    df["pii_masked_ok"] = df.apply(_pii_masked_ok, axis=1)

    # Data minimization verified: credit score should no longer be a raw value
    if "credit_score" in df.columns:
        df["minimization_ok"] = df["credit_score"] == "Masked"
    else:
        df["minimization_ok"] = True

    df["compliance_status"] = df.apply(
        lambda r: "Compliant"
        if r["consent_ok"] and r["pii_masked_ok"] and r["minimization_ok"]
        else "Non-Compliant",
        axis=1,
    )

    return df
