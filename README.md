# PesaPap Fintech & Mobile Money Growth Analytics (Track B Capstone)

**Author:** Collins Rotich  
**Track:** Track B — Fintech and Mobile Money  
**Repository:** `plp-capstone-b-collins-rotich`  
**Analysis Window:** January 1, 2026 – July 15, 2026  

---

## 1. Business Problem
PesaPap is a digital-payments and mobile-money product operating across five major Kenyan counties (`Nairobi`, `Mombasa`, `Kisumu`, `Nakuru`, and `Eldoret`). Leadership needed an end-to-end, reproducible analytics workflow to answer four commercial questions:
1. **Product Mix & Reliability:** Which payment products (`Send Money`, `Airtime`, `Bill Pay`, `Merchant Pay`) drive completed gross transaction volume (GTV) and completion reliability?
2. **Acquisition Channel Unit Economics:** Which channels (`Referral`, `Social`, `Agent`, `Search`) acquire the highest-activating and highest-ARPU users?
3. **Cohort Retention & User Segmentation:** How well do monthly signup cohorts retain from `M+0` through `M+6`, and how is transaction volume distributed across user activity tiers?
4. **Onboarding Experiment Impact:** Does the simplified onboarding flow (`Group B`) produce a statistically significant conversion lift over the baseline flow (`Group A`)?

---

## 2. Executive Summary of Key Findings
* **Portfolio Scale & Reliability:** Across **4,371** validated registered users, **3,789** (**86.68%**) completed at least one post-signup transaction, generating **KES 13,522,368.45** across **10,252** completed post-signup transactions (**93.18%** completion rate, **KES 3,093.66** ARPU, **KES 3,568.85** ARPAU).
* **Core Payment Engines:** **Send Money** (`KES 4,849,336.40`, `35.86%` share) and **Airtime** (`KES 4,042,572.15`, `29.90%` share) account for **65.76%** of completed GTV, while **Bill Pay** leads completion reliability (**93.97%**) and **Merchant Pay** commands the highest average ticket (**KES 1,360.72**).
* **Channel Economics:** **Agent** delivers the highest user activation rate (**87.34%**) and highest ARPU (**KES 3,215.36**), while **Referral** generates the largest total GTV (**KES 3,783,268.20** across `1,218` users). A Kruskal-Wallis test confirms per-active-user spend distributions are consistent across channels ($H = 1.4057, p = 0.7042$), meaning channel GTV differences are driven by acquisition volume and activation rate.
* **Cohort Retention & Value Concentration:** Monthly signup cohorts stabilize at **43%–48%** active retention in `M+1` through `M+4`. **Regular (3–4 txns)** and **Power (5+ txns)** users represent **40.33%** of registered users (`1,763` users) but generate **70.40%** of completed GTV (`KES 9,519,726.55`).
* **Onboarding A/B Experiment Win:** Simplified onboarding (**Group B**) lifted conversion by **+4.08 percentage points** over Control (**Group A**) (`15.27%` vs. `11.19%`, `+36.44%` relative lift, $z = 3.9686, p = 7.23 \times 10^{-5}$), with strongest gains in **Agent** (`+5.48 pp`) and **Referral** (`+4.36 pp`).

---

## 3. Repository Structure

```text
plp-capstone-b-collins-rotich/
├── data/
│   ├── generate_data.py          # Synthetic PesaPap data generator (seed=77) with dirty-data injection
│   └── README.md                 # Data dictionary, schema, reproduction guide, and privacy statement
├── notebooks/
│   ├── 01_cleaning.ipynb         # Six-dimension data quality audit, cleaning log, and SQLite persistence
│   ├── 02_eda.ipynb              # Univariate, bivariate, user segmentation, and cohort retention analysis
│   └── 03_analysis.ipynb         # Analytical SQL queries, KPI scorecard, and hypothesis testing
├── reports/
│   ├── executive_summary.pdf     # Executive decision brief and Q3 2026 recommendations
│   ├── visual_report.pdf         # Full visual diagnostic report with embedded charts and segment tables
│   ├── slides.pdf                # Stakeholder presentation deck
│   └── stakeholder_summary.xlsx  # Multi-tab Excel workbook with live formulas and cohort formatting
├── sql/
│   └── queries.sql               # Six commented SQLite queries (JOINs, HAVING, LAG, DENSE_RANK)
├── src/
│   └── cleaning.py               # Reusable audit, SHA-256 pseudonymisation, and cleaning pipeline
├── .gitignore                    # Excludes generated CSVs, SQLite DBs, and local caches
├── requirements.txt              # Python package dependencies
└── README.md                     # Project overview, findings, and execution instructions
