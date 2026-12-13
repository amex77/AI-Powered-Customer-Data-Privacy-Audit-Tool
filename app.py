import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import sys
import os
import io
from datetime import datetime

# ---------- PDF imports ----------
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

# ---------- Import backend logic ----------
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from privacy_engine import (
    normalize_columns,
    detect_sensitive_data,
    anonymize_data,
    apply_risk_scoring,
    apply_compliance,
    check_data_quality,
    DEFAULT_WEIGHTS,
)

# =========================================================
# THEME
# =========================================================
NAVY = "#101B33"
NAVY_LIGHT = "#1D2D50"
TEAL = "#14B8A6"
CORAL = "#F0654A"
AMBER = "#F2A93B"
SLATE = "#5B6B8C"
BG = "#F4F6FB"
CARD = "#FFFFFF"
BORDER = "#E4E9F2"

RISK_COLORS = {"Low": TEAL, "Medium": AMBER, "High": CORAL}
COMPLIANCE_COLORS = {"Compliant": TEAL, "Non-Compliant": CORAL}

st.set_page_config(page_title="Privacy Audit | Dashboard", layout="wide", page_icon="🔒")

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500&display=swap');

html, body, [class*="css"] {{
    font-family: 'Inter', sans-serif;
}}

.stApp {{
    background: {BG};
}}

section[data-testid="stSidebar"] {{
    background: {NAVY};
    border-right: 1px solid {NAVY_LIGHT};
}}
section[data-testid="stSidebar"] * {{
    color: #E8ECF6 !important;
}}
section[data-testid="stSidebar"] .stSlider label, 
section[data-testid="stSidebar"] .stCheckbox label {{
    color: #E8ECF6 !important;
    font-weight: 500;
}}
section[data-testid="stSidebar"] hr {{
    border-color: {NAVY_LIGHT};
}}

/* Hero header */
.hero {{
    background: linear-gradient(135deg, {NAVY} 0%, #1B2E58 100%);
    border-radius: 16px;
    padding: 2.2rem 2.4rem;
    margin-bottom: 1.8rem;
    color: white;
}}
.hero-eyebrow {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: {TEAL};
    margin-bottom: 0.5rem;
}}
.hero h1 {{
    font-size: 1.9rem;
    font-weight: 800;
    margin: 0 0 0.6rem 0;
    color: white;
}}
.hero p {{
    color: #B9C2DB;
    font-size: 0.98rem;
    max-width: 780px;
    line-height: 1.55;
    margin: 0;
}}

/* Section headers */
.section-head {{
    display: flex;
    align-items: baseline;
    gap: 0.6rem;
    margin: 1.8rem 0 0.2rem 0;
}}
.section-head .num {{
    font-family: 'JetBrains Mono', monospace;
    color: {TEAL};
    font-weight: 600;
    font-size: 0.85rem;
}}
.section-head h2 {{
    font-size: 1.15rem;
    font-weight: 700;
    color: {NAVY};
    margin: 0;
}}
.section-sub {{
    color: {SLATE};
    font-size: 0.88rem;
    margin: 0.1rem 0 0.9rem 0;
}}

/* KPI cards */
.kpi-card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 14px;
    padding: 1.1rem 1.3rem;
    border-left: 4px solid var(--accent, {TEAL});
    height: 100%;
}}
.kpi-label {{
    font-size: 0.78rem;
    color: {SLATE};
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-bottom: 0.35rem;
}}
.kpi-value {{
    font-size: 1.9rem;
    font-weight: 800;
    color: {NAVY};
    font-family: 'JetBrains Mono', monospace;
}}
.kpi-foot {{
    font-size: 0.78rem;
    color: {SLATE};
    margin-top: 0.2rem;
}}

/* Chart card wrapper — targets Streamlit's native bordered container */
div[data-testid="stVerticalBlockBorderWrapper"] {{
    background: {CARD};
    border: 1px solid {BORDER} !important;
    border-radius: 14px !important;
    padding: 0.4rem 0.2rem;
    margin-bottom: 1rem;
}}

/* Badge */
.badge {{
    display: inline-block;
    padding: 0.15rem 0.6rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
}}
.badge-clean {{ background: rgba(20,184,166,0.12); color: {TEAL}; }}
.badge-issue {{ background: rgba(240,101,74,0.12); color: {CORAL}; }}

div[data-testid="stDataFrame"] {{
    border: 1px solid {BORDER};
    border-radius: 10px;
    overflow: hidden;
}}

.stButton > button, .stDownloadButton > button {{
    background: {NAVY};
    color: white;
    border: none;
    border-radius: 8px;
    font-weight: 600;
    padding: 0.55rem 1.2rem;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
    background: {TEAL};
    color: {NAVY};
}}
</style>
""", unsafe_allow_html=True)


def section_head(number, title, subtitle=None):
    st.markdown(f"""
    <div class="section-head"><span class="num">{number}</span><h2>{title}</h2></div>
    """, unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="section-sub">{subtitle}</div>', unsafe_allow_html=True)


def kpi_card(label, value, foot="", accent=TEAL):
    st.markdown(f"""
    <div class="kpi-card" style="--accent:{accent}">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        <div class="kpi-foot">{foot}</div>
    </div>
    """, unsafe_allow_html=True)


PLOTLY_LAYOUT = dict(
    font=dict(family="Inter, sans-serif", color=NAVY, size=13),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    margin=dict(l=10, r=10, t=10, b=10),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
)

# =========================================================
# HERO
# =========================================================
st.markdown(f"""
<div class="hero">
    <div class="hero-eyebrow">Privacy &amp; Compliance</div>
    <h1>🔒 AI-Powered Customer Data Privacy Audit Tool</h1>
    <p>
    Detects sensitive data, anonymizes personal information, scores privacy risk,
    checks GDPR &amp; DPDP-style compliance, and generates an audit report,
    the kind of first-pass a data/privacy team would otherwise run by hand.
    </p>
    <p><strong>Built by Ashish Kumar Mishra</strong> · Data Privacy &amp; Risk Analyst</p>
</div>
""", unsafe_allow_html=True)

link_col1, link_col2, link_col3 = st.columns(3)
link_col1.link_button(
    "⭐ View Source Code on GitHub",
    "https://github.com/amex77/AI-Powered-Customer-Data-Privacy-Audit-Tool",
)
link_col2.link_button("💼 LinkedIn", "https://www.linkedin.com/in/amex")
link_col3.link_button("🐙 GitHub · amex77", "https://github.com/amex77")

st.sidebar.markdown("### 👨‍💻 Ashish Kumar Mishra")
st.sidebar.caption("Data Privacy & Risk Analyst · New Delhi, India")
st.sidebar.markdown("[LinkedIn](https://www.linkedin.com/in/amex) · [GitHub](https://github.com/amex77)")
st.sidebar.markdown("---")
# ---------- Data source ----------
SAMPLE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "synthetic_customers.csv")

st.sidebar.markdown("### 📂 Data Source")
use_sample = st.sidebar.checkbox(
    "Use bundled sample dataset (100k synthetic customers)",
    value=True,
    help="Load the sample dataset shipped with this project instead of uploading your own CSV.",
)

uploaded_file = None
if not use_sample:
    uploaded_file = st.sidebar.file_uploader("Upload CSV file", type=["csv"])

@st.cache_data(show_spinner="Loading sample dataset...")
def load_sample_data(path):
    return pd.read_csv(path)


df = None
if use_sample and os.path.exists(SAMPLE_PATH):
    df = load_sample_data(SAMPLE_PATH)
elif uploaded_file is not None:
    try:
        df = pd.read_csv(uploaded_file)
    except Exception as e:
        st.error(f"Could not read the uploaded file as a CSV: {e}")

st.sidebar.markdown("---")
st.sidebar.markdown("### ⚖️ Risk Scoring Weights")
st.sidebar.caption("Tune how much each detected signal contributes to the privacy risk score.")
weights = {
    "email": st.sidebar.slider("Email detected", 0, 5, DEFAULT_WEIGHTS["email"]),
    "name": st.sidebar.slider("Name detected", 0, 5, DEFAULT_WEIGHTS["name"]),
    "phone": st.sidebar.slider("Phone detected", 0, 5, DEFAULT_WEIGHTS["phone"]),
    "financial": st.sidebar.slider("Financial risk", 0, 5, DEFAULT_WEIGHTS["financial"]),
    "gender": st.sidebar.slider("Gender captured", 0, 5, DEFAULT_WEIGHTS["gender"]),
}
if sum(weights.values()) == 0:
    st.sidebar.warning("All weights are 0 — every record will score as Low risk.")

if df is None:
    st.info("Upload a CSV file, or check 'Use bundled sample dataset' in the sidebar, to get started.")
    st.stop()

if df.empty:
    st.warning("The uploaded file has no rows to analyze.")
    st.stop()

# =========================================================
# 01 — RAW PREVIEW
# =========================================================
section_head("01", "Original Dataset", f"{len(df):,} rows × {len(df.columns)} columns")
st.dataframe(df.head(), width='stretch')

# =========================================================
# 02 — DATA QUALITY
# =========================================================
section_head("02", "Data Quality Check", "Runs on the raw data before any privacy analysis, so quality issues don't silently distort the results.")

dq_summary, dq_issues = check_data_quality(df)

c1, c2, c3 = st.columns(3)
with c1:
    kpi_card("Rows", f"{dq_summary['total_rows']:,}", accent=NAVY)
with c2:
    kpi_card("Columns", dq_summary["total_columns"], accent=NAVY)
with c3:
    badge = '<span class="badge badge-clean">CLEAN</span>' if dq_summary["clean"] else '<span class="badge badge-issue">ISSUES FOUND</span>'
    kpi_card("Data Quality", badge, accent=(TEAL if dq_summary["clean"] else CORAL))

if not dq_summary["clean"]:
    with st.container(border=True):
        st.dataframe(dq_issues, width='stretch', hide_index=True)

# =========================================================
# 03 — FILTERS
# =========================================================
section_head("03", "Filters", "Narrow the dataset before running the privacy audit.")

filter_cols = st.columns(3)
filtered_df = df.copy()

with filter_cols[0]:
    if "country" in df.columns:
        countries = sorted(df["country"].dropna().unique().tolist())
        selected_countries = st.multiselect("Country", countries)
        if selected_countries:
            filtered_df = filtered_df[filtered_df["country"].isin(selected_countries)]

with filter_cols[1]:
    if "age" in df.columns:
        age_min, age_max = int(df["age"].min()), int(df["age"].max())
        age_range = st.slider("Age range", age_min, age_max, (age_min, age_max))
        filtered_df = filtered_df[(filtered_df["age"] >= age_range[0]) & (filtered_df["age"] <= age_range[1])]

with filter_cols[2]:
    if "device_type" in df.columns:
        devices = sorted(df["device_type"].dropna().unique().tolist())
        selected_devices = st.multiselect("Device type", devices)
        if selected_devices:
            filtered_df = filtered_df[filtered_df["device_type"].isin(selected_devices)]

st.caption(f"**{len(filtered_df):,}** of **{len(df):,}** rows selected after filters")

analyze = st.button("▶  Analyze Privacy", type="primary", width="content")

if analyze:
    if filtered_df.empty:
        st.error("No rows match the current filters. Adjust filters and try again.")
        st.session_state["analyzed"] = False
    else:
        st.session_state["analyzed"] = True

if st.session_state.get("analyzed") and not filtered_df.empty:

    with st.spinner("Analyzing data privacy..."):
        audit_df = normalize_columns(filtered_df)
        audit_df = detect_sensitive_data(audit_df)
        identifiable_emails_before = int(audit_df["email_detected"].sum())
        identifiable_names_before = int(audit_df["name_detected"].sum())
        audit_df = anonymize_data(audit_df)
        audit_df = apply_risk_scoring(audit_df, weights=weights)
        audit_df = apply_compliance(audit_df)

    st.success("Privacy analysis completed successfully.")

    total_records = len(audit_df)
    high_risk = int((audit_df["risk_level"] == "High").sum())
    non_compliant = int((audit_df["compliance_status"] == "Non-Compliant").sum())
    compliance_rate = 100 * (total_records - non_compliant) / total_records

    # =========================================================
    # 04 — KPI OVERVIEW
    # =========================================================
    section_head("04", "Dashboard Overview")
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_card("Total Records", f"{total_records:,}", accent=NAVY)
    with k2:
        kpi_card("High Risk Records", f"{high_risk:,}", f"{100*high_risk/total_records:.1f}% of records", accent=CORAL)
    with k3:
        kpi_card("Non-Compliant", f"{non_compliant:,}", f"{100*non_compliant/total_records:.1f}% of records", accent=AMBER)
    with k4:
        kpi_card("Compliance Rate", f"{compliance_rate:.1f}%", "records fully compliant", accent=TEAL)

    # =========================================================
    # 05 — RISK & COMPLIANCE DISTRIBUTION
    # =========================================================
    section_head("05", "Risk & Compliance Distribution")
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        with st.container(border=True):
            st.markdown("**Privacy Risk Levels**")
            risk_counts = audit_df["risk_level"].value_counts().reindex(["Low", "Medium", "High"]).fillna(0).reset_index()
            risk_counts.columns = ["Risk Level", "Count"]
            fig = go.Figure(data=[go.Pie(
                labels=risk_counts["Risk Level"], values=risk_counts["Count"], hole=0.62,
                marker=dict(colors=[RISK_COLORS[r] for r in risk_counts["Risk Level"]]),
                textinfo="label+percent", textfont=dict(size=12),
            )])
            fig.update_layout(**PLOTLY_LAYOUT, height=300, showlegend=False,
                               annotations=[dict(text=f"{total_records:,}<br><span style='font-size:11px;color:{SLATE}'>records</span>",
                                                  x=0.5, y=0.5, font_size=20, showarrow=False)])
            st.plotly_chart(fig, width='stretch')

    with chart_col2:
        with st.container(border=True):
            st.markdown("**Compliance Status**")
            comp_counts = audit_df["compliance_status"].value_counts().reset_index()
            comp_counts.columns = ["Compliance Status", "Count"]
            fig = go.Figure(data=[go.Pie(
                labels=comp_counts["Compliance Status"], values=comp_counts["Count"], hole=0.62,
                marker=dict(colors=[COMPLIANCE_COLORS[c] for c in comp_counts["Compliance Status"]]),
                textinfo="label+percent", textfont=dict(size=12),
            )])
            fig.update_layout(**PLOTLY_LAYOUT, height=300, showlegend=False,
                               annotations=[dict(text=f"{compliance_rate:.0f}%<br><span style='font-size:11px;color:{SLATE}'>compliant</span>",
                                                  x=0.5, y=0.5, font_size=20, showarrow=False)])
            st.plotly_chart(fig, width='stretch')

    # Risk score histogram
    with st.container(border=True):
        st.markdown("**Risk Score Distribution**")
        st.caption("How privacy risk points are spread across all records — a wider spread means the weight settings are meaningfully differentiating records.")
        fig = px.histogram(audit_df, x="privacy_risk_score", nbins=max(audit_df["privacy_risk_score"].nunique(), 1),
                            color_discrete_sequence=[NAVY_LIGHT])
        fig.update_layout(**PLOTLY_LAYOUT, height=260, bargap=0.15,
                           xaxis_title="Privacy Risk Score", yaxis_title="Records")
        st.plotly_chart(fig, width='stretch')

    # =========================================================
    # 06 — NON-COMPLIANCE BREAKDOWN
    # =========================================================
    if non_compliant > 0:
        section_head("06", "Non-Compliance Breakdown", "Why records failed compliance, not just that they did.")
        reasons = {
            "Missing marketing consent": int((~audit_df["consent_ok"]).sum()),
            "PII not fully masked": int((~audit_df["pii_masked_ok"]).sum()),
            "Sensitive data not minimized": int((~audit_df["minimization_ok"]).sum()),
        }
        reasons_df = pd.DataFrame(reasons.items(), columns=["Reason", "Record Count"]).sort_values("Record Count", ascending=True)
        with st.container(border=True):
            fig = go.Figure(go.Bar(
                x=reasons_df["Record Count"], y=reasons_df["Reason"], orientation="h",
                marker_color=CORAL, text=reasons_df["Record Count"], textposition="outside",
            ))
            fig.update_layout(**PLOTLY_LAYOUT, height=220, xaxis_title="Records affected")
            st.plotly_chart(fig, width='stretch')

    # =========================================================
    # 07 — SEGMENT VIEWS (only if the relevant columns exist)
    # =========================================================
    has_country = "country" in audit_df.columns
    has_churn = "churn_risk" in audit_df.columns
    has_category = "favorite_category" in audit_df.columns

    if has_country or has_churn:
        section_head("07", "Segment Analysis", "Where privacy risk concentrates, and how it relates to other business signals.")
        seg_col1, seg_col2 = st.columns(2)

        if has_country:
            with seg_col1:
                with st.container(border=True):
                    st.markdown("**High-Risk Records by Country** (top 10)")
                    top_countries = (
                        audit_df[audit_df["risk_level"] == "High"]["country"]
                        .value_counts().head(10).sort_values(ascending=True)
                    )
                    if len(top_countries) > 0:
                        fig = go.Figure(go.Bar(
                            x=top_countries.values, y=top_countries.index, orientation="h",
                            marker_color=CORAL,
                        ))
                        fig.update_layout(**PLOTLY_LAYOUT, height=320, xaxis_title="High-risk records")
                        st.plotly_chart(fig, width='stretch')
                    else:
                        st.caption("No high-risk records in the current selection.")

        if has_churn:
            with seg_col2:
                with st.container(border=True):
                    st.markdown("**Privacy Risk vs. Churn Risk**")
                    st.caption("Does higher privacy risk (more identifiable customers) relate to churn likelihood?")
                    sample = audit_df.sample(min(2000, len(audit_df)), random_state=42)
                    fig = px.scatter(
                        sample, x="privacy_risk_score", y="churn_risk", color="risk_level",
                        color_discrete_map=RISK_COLORS, opacity=0.55,
                    )
                    fig.update_layout(**PLOTLY_LAYOUT, height=320,
                                       xaxis_title="Privacy Risk Score", yaxis_title="Churn Probability")
                    st.plotly_chart(fig, width='stretch')

    if has_category:
        with st.container(border=True):
            st.markdown("**Risk Level by Favorite Category**")
            cat_risk = audit_df.groupby(["favorite_category", "risk_level"]).size().reset_index(name="count")
            fig = px.bar(
                cat_risk, x="favorite_category", y="count", color="risk_level",
                color_discrete_map=RISK_COLORS, barmode="stack",
            )
            fig.update_layout(**PLOTLY_LAYOUT, height=320, xaxis_title="", yaxis_title="Records",
                               legend_title_text="")
            st.plotly_chart(fig, width='stretch')

    # =========================================================
    # 08 — BEFORE / AFTER + ANONYMIZED PREVIEW
    # =========================================================
    section_head("08", "Anonymization Results")
    ba_col, prev_col = st.columns([1, 2])
    with ba_col:
        with st.container(border=True):
            st.markdown("**Before vs. After**")
            before_after = pd.DataFrame({
                "Metric": ["Identifiable Emails", "Identifiable Names"],
                "Before": [identifiable_emails_before, identifiable_names_before],
                "After": [0, 0],
            })
            st.dataframe(before_after, width='stretch', hide_index=True)
    with prev_col:
        with st.container(border=True):
            st.markdown("**Anonymized Dataset Preview**")
            st.dataframe(audit_df.head(5), width='stretch')

    # =========================================================
    # 09 — DOWNLOADS
    # =========================================================
    section_head("09", "Download Reports")
    dl1, dl2, dl3 = st.columns(3)

    csv_data = audit_df.to_csv(index=False).encode("utf-8")
    dl1.download_button("⬇ Download CSV", data=csv_data, file_name="privacy_audit_report.csv", mime="text/csv", width='stretch')

    # Excel export of 100k rows is slow (~1 min), so generate it only on demand
    # and cache it for this exact result set.
    excel_signature = (len(audit_df), tuple(weights.values()),
                       int(audit_df["privacy_risk_score"].sum()))
    if st.session_state.get("excel_signature") == excel_signature and "excel_data" in st.session_state:
        dl2.download_button("⬇ Download Excel", data=st.session_state["excel_data"],
                             file_name="privacy_audit_report.xlsx",
                             mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             width='stretch')
    elif dl2.button("⬇ Prepare Excel", width='stretch',
                    help="Generating the Excel report for a large dataset can take about a minute."):
        with st.spinner("Generating Excel report..."):
            excel_buffer = io.BytesIO()
            with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
                audit_df.to_excel(writer, index=False, sheet_name="Audit Report")
                risk_counts.to_excel(writer, index=False, sheet_name="Risk Summary")
                comp_counts.to_excel(writer, index=False, sheet_name="Compliance Summary")
            st.session_state["excel_data"] = excel_buffer.getvalue()
            st.session_state["excel_signature"] = excel_signature
        st.rerun()

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(50, height - 50, "AI-Powered Data Privacy Audit Report")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, height - 80, f"Generated on: {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}")
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, height - 120, "Summary")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, height - 140, f"Total Records Analyzed: {len(audit_df)}")
    risk_counts_dict = audit_df["risk_level"].value_counts().to_dict()
    y = height - 180
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, y, "Privacy Risk Distribution")
    y -= 20
    pdf.setFont("Helvetica", 10)
    for k, v in risk_counts_dict.items():
        pdf.drawString(70, y, f"{k}: {v}")
        y -= 15
    compliance_counts_dict = audit_df["compliance_status"].value_counts().to_dict()
    y -= 10
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, y, "Compliance Summary")
    y -= 20
    pdf.setFont("Helvetica", 10)
    for k, v in compliance_counts_dict.items():
        pdf.drawString(70, y, f"{k}: {v}")
        y -= 15
    pdf.showPage()
    pdf.save()
    buffer.seek(0)
    dl3.download_button("⬇ Download PDF", data=buffer, file_name="privacy_audit_report.pdf",
                         mime="application/pdf", width='stretch')
