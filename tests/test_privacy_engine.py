"""
Unit tests for privacy_engine.py

Run with:
    pytest tests/
"""
import os
import sys

import pandas as pd
import pytest

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from privacy_engine import (
    normalize_columns,
    detect_sensitive_data,
    anonymize_data,
    apply_risk_scoring,
    apply_compliance,
    check_data_quality,
    find_column,
)


@pytest.fixture
def sample_df():
    return pd.DataFrame({
        "customer_id": ["CUST-1", "CUST-2", "CUST-3"],
        "name": ["Jane Doe", "John Smith", ""],
        "email": ["jane@example.com", "not-an-email", "john@example.org"],
        "income": [120000, 40000, 90000],
        "credit_score": [750, 550, 680],
        "gender": ["Female", "Male", "Non-binary"],
        "marketing_opt_in": [True, False, True],
    })


# ---------- find_column / normalize_columns ----------

def test_find_column_matches_keyword():
    df = pd.DataFrame({"Customer Email Address": [], "full_name": []})
    assert find_column(df, ["email"]) == "Customer Email Address"
    assert find_column(df, ["name"]) == "full_name"
    assert find_column(df, ["nonexistent"]) is None


def test_normalize_columns_renames_variants():
    df = pd.DataFrame({"Customer Email": [], "Full Name": [], "Annual Income": []})
    out = normalize_columns(df)
    assert set(["email", "name", "income"]).issubset(out.columns)


# ---------- detect_sensitive_data ----------

def test_email_detection(sample_df):
    out = detect_sensitive_data(sample_df)
    assert out["email_detected"].tolist() == [True, False, True]


def test_name_detection(sample_df):
    out = detect_sensitive_data(sample_df)
    # empty string name should NOT be flagged as detected
    assert out["name_detected"].tolist() == [True, True, False]


def test_financial_risk_flagging(sample_df):
    out = detect_sensitive_data(sample_df)
    # row0: income>100000 -> risk; row1: credit_score<600 -> risk; row2: neither -> no risk
    assert out["financial_risk"].tolist() == [True, True, False]


def test_missing_columns_default_to_false():
    df = pd.DataFrame({"customer_id": ["A", "B"]})
    out = detect_sensitive_data(df)
    assert not out["email_detected"].any()
    assert not out["name_detected"].any()
    assert not out["financial_risk"].any()


# ---------- anonymize_data ----------

def test_email_masking(sample_df):
    out = anonymize_data(sample_df)
    assert out["email"].iloc[0].startswith("ja") and "***@" in out["email"].iloc[0]


def test_name_replacement(sample_df):
    out = anonymize_data(sample_df)
    assert all(name.startswith("User_") for name in out["name"])


def test_income_bucketing(sample_df):
    out = anonymize_data(sample_df)
    assert out["income"].tolist() == ["High", "Low", "Medium"]


def test_credit_score_masked(sample_df):
    out = anonymize_data(sample_df)
    assert (out["credit_score"] == "Masked").all()


# ---------- apply_risk_scoring ----------

def test_risk_scoring_produces_valid_levels(sample_df):
    df = detect_sensitive_data(sample_df)
    df = apply_risk_scoring(df)
    assert set(df["risk_level"].unique()).issubset({"Low", "Medium", "High"})


def test_custom_weights_change_score(sample_df):
    df = detect_sensitive_data(sample_df)
    default_scored = apply_risk_scoring(df.copy())
    zero_weighted = apply_risk_scoring(df.copy(), weights={"email": 0, "name": 0, "financial": 0, "gender": 0})
    # with all weights zeroed, every score should collapse to 0
    assert (zero_weighted["privacy_risk_score"] == 0).all()
    assert default_scored["privacy_risk_score"].sum() > 0


def test_all_zero_weights_does_not_mark_everything_high(sample_df):
    # Regression test: previously, max_score == 0 made the "High" threshold
    # 0 too, so every record (even with score 0) satisfied score >= 0 and
    # was incorrectly labeled "High".
    df = detect_sensitive_data(sample_df)
    df = apply_risk_scoring(df, weights={"email": 0, "name": 0, "phone": 0, "financial": 0, "gender": 0})
    assert (df["risk_level"] == "Low").all()


# ---------- apply_compliance ----------

def test_compliance_requires_actual_masking(sample_df):
    df = detect_sensitive_data(sample_df)
    df = anonymize_data(df)
    df = apply_risk_scoring(df)
    df = apply_compliance(df)
    # row1 has a malformed email ("not-an-email", no "@"), so anonymize_data
    # correctly leaves it unmasked -- pii_masked_ok should catch that.
    assert df["pii_masked_ok"].tolist() == [True, False, True]
    # credit_score is always overwritten with "Masked", so minimization always succeeds
    assert df["minimization_ok"].all()
    # a row is only Compliant if consent AND masking both succeeded
    expected = df["consent_ok"] & df["pii_masked_ok"] & df["minimization_ok"]
    assert (df["compliance_status"] == "Compliant").tolist() == expected.tolist()


def test_compliance_fails_if_masking_did_not_happen(sample_df):
    # Simulate a bug where anonymization was skipped: raw names/emails still present
    df = detect_sensitive_data(sample_df)
    df = apply_risk_scoring(df)
    df = apply_compliance(df)  # NOTE: anonymize_data() deliberately NOT called
    assert not df["pii_masked_ok"].any()


# ---------- check_data_quality ----------

def test_data_quality_flags_missing_values():
    df = pd.DataFrame({"customer_id": ["A", "B", None], "income": [1000, None, 3000]})
    summary, issues = check_data_quality(df)
    assert summary["issues_found"] > 0
    assert "Missing values" in issues["Check"].values


def test_data_quality_flags_duplicate_ids():
    df = pd.DataFrame({"customer_id": ["A", "A", "B"], "income": [1000, 1000, 2000]})
    summary, issues = check_data_quality(df)
    assert "Duplicate IDs" in issues["Check"].values


def test_data_quality_flags_negative_income():
    df = pd.DataFrame({"customer_id": ["A", "B"], "income": [-500, 2000]})
    summary, issues = check_data_quality(df)
    assert "Negative income" in issues["Check"].values


def test_data_quality_clean_dataset():
    df = pd.DataFrame({"customer_id": ["A", "B"], "income": [1000, 2000], "age": [30, 40]})
    summary, issues = check_data_quality(df)
    assert summary["clean"] is True
    assert issues.empty
