# 🔒 AI-Powered Customer Data Privacy Audit Tool

A Streamlit application that audits a customer dataset for privacy risk and
regulatory compliance (GDPR / DPDP style rules). It detects personally
identifiable information (PII), anonymizes it, scores each record's privacy
risk, checks compliance, and generates downloadable CSV/Excel/PDF audit
reports.

## 🌐 Live Demo

**Live Application**

https://ai-privacy-audit-tool.streamlit.app/

**GitHub Repository**

https://github.com/amex77/AI-Powered-Customer-Data-Privacy-Audit-Tool

## Screenshots

**Landing page and raw dataset preview:**

![Hero and dataset preview](assets/screenshots/hero-and-dataset.png)

**Dashboard overview with KPIs and risk/compliance distribution:**

![Dashboard overview](assets/screenshots/dashboard-overview.png)

**Segment analysis — high-risk records by country, and privacy risk vs. churn:**

![Segment analysis](assets/screenshots/segment-analysis.png)

**Anonymization results and report downloads:**

![Anonymization and downloads](assets/screenshots/anonymization-and-downloads.png)

## Business problem

Companies holding customer PII (names, emails, financial data) carry real
regulatory risk under laws like GDPR (EU) and DPDP (India) — mishandled
data can mean fines and loss of customer trust. Before a dataset is shared
across teams or used for analysis, someone needs to check: how sensitive is
this data, has it been properly anonymized, and does it meet basic
compliance requirements? This tool automates that first-pass audit, the
kind of check a data/privacy team would otherwise do manually.

## What it does

1. **Data quality check** — flags missing values, duplicate rows/IDs,
   negative income, implausible ages, and out-of-range credit scores in the
   *raw* data, before any privacy analysis runs. (Run against the bundled
   sample dataset, this alone surfaces ~39% duplicate customer IDs — a real
   issue worth catching before trusting any downstream numbers.)
2. **Filter** — narrow the dataset by country, age range, or device type
   before running the audit, so you can drill into a specific segment.
3. **Detect** — flags emails, names, phone numbers, and high-risk financial
   fields (high income or low credit score) in the raw data.
4. **Anonymize** — masks emails (`jo***@example.com`), replaces names with
   pseudonyms (`User_1000`), masks phone numbers, buckets income into
   Low/Medium/High, and masks credit score.
5. **Score risk** — assigns a privacy risk score per record based on what
   PII/financial risk was detected, bucketed into Low/Medium/High. Weights
   for each signal (email, name, phone, financial risk, gender) are
   adjustable live from the sidebar, so you can see how the risk model
   responds to different assumptions.
6. **Check compliance** — verifies, on the *anonymized* data, that (a) the
   customer opted into marketing (consent), (b) PII was actually masked,
   and (c) sensitive financial data was actually minimized. A record is
   only marked `Compliant` if all three hold — this is checked against the
   real anonymized values, not just assumed to be true after the masking
   functions ran.
7. **Report** — a numbered, card-based dashboard with KPI tiles, donut charts
   for risk/compliance distribution, a risk-score histogram, a
   non-compliance reason breakdown, and (when the relevant columns exist)
   segment views: high-risk records by country, privacy risk vs. churn
   risk, and risk level by favorite category. Plus one-click CSV / Excel /
   PDF audit report downloads.
   
## 🔄 Project Workflow

```text
Customer Dataset
       │
       ▼
Data Quality Validation
       │
       ▼
PII Detection
       │
       ▼
Data Anonymization
       │
       ▼
Privacy Risk Scoring
       │
       ▼
Compliance Validation
       │
       ▼
Interactive Dashboard
       │
       ▼
CSV | Excel | PDF Reports
```

## 🛠 Tech Stack

| Category | Technologies |
|----------|--------------|
| Language | Python |
| Dashboard | Streamlit |
| Data Processing | Pandas |
| Visualization | Plotly |
| Report Generation | ReportLab, OpenPyXL |
| Testing | Pytest |
| Version Control | Git, GitHub |
| Deployment | Streamlit Community Cloud |

## 📂 Project Structure

```text
privacy_audit_tool/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── assets/
│   └── screenshots/
├── data/
│   ├── synthetic_customers.csv
│   └── synthetic_customers_metadata.json
├── notebooks/
│   └── step3_pii_classification.ipynb
├── src/
│   └── privacy_engine.py
└── tests/
    └── test_privacy_engine.py
```

## Setup

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
streamlit run app.py
```

The application loads the bundled 100k-row synthetic customer dataset by default.

You can also upload your own CSV file for analysis.

Use the sidebar controls to:

- Adjust privacy risk scoring weights
- Filter data by country
- Filter data by age
- Filter data by device type

Click **Analyze Privacy** to generate the dashboard and reports.

## Run the tests

```bash
pip install pytest
pytest tests/
```

19 tests cover column normalization, PII detection, anonymization
correctness, risk scoring (including custom weights), the compliance logic
(including a regression test confirming it correctly fails when masking
didn't happen — this was a real bug in an earlier version of this project),
and the data quality checks.

## Expected input columns

The engine auto-detects columns by keyword matching, so exact names aren't
required, but it looks for something containing: `email`, `name`,
`phone`/`mobile`, `income`/`salary`, `credit`, and
`consent`/`marketing`/`opt`. Any dataset missing these columns will still
run — those specific checks are simply skipped rather than causing an
error.

## Notes on the compliance logic

Compliance is checked **after** anonymization, on the anonymized values —
not just assumed to be true. This means the tool is actually verifying that
masking worked (e.g. a malformed email that couldn't be masked correctly
gets caught and flagged), rather than trusting that the masking functions
ran without checking their output.

## Possible next steps

- Integrate Microsoft Presidio for advanced NLP-based PII detection.
- Support OCR for document privacy auditing.
- Detect addresses, passport numbers, and national IDs.
- Add user authentication and role-based access.
- Export interactive HTML reports.
- Add a privacy risk trend dashboard.
- Add a churn risk versus privacy risk correlation analysis.

## 👨‍💻 Developer

**Ashish Kumar Mishra**

GitHub

https://github.com/amex77

LinkedIn

https://www.linkedin.com/in/amex

## Disclaimer

This is a demonstration/portfolio project using **synthetic data**. The
compliance checks are simplified illustrations of GDPR/DPDP-style principles
(consent, data minimization, pseudonymization) and are not legal advice or a
substitute for a real compliance audit.

## ⭐ Support

If you found this project useful, please consider giving it a ⭐ on GitHub.