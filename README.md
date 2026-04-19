# Financial Reporting Controls Monitoring Model
> Automated source-to-report validation pipeline that ingests financial 
transaction data, runs multi-layer quality checks, flags exceptions by 
severity, and produces a visual reporting dashboard.

## Problem Statement
Financial reporting teams manually reconcile source system data against 
reporting outputs — a slow, error-prone process. This pipeline automates 
that validation, catches discrepancies before they reach decision-makers, 
and produces exception reports by severity.

## Pipeline Architecture
Source Data → Data Generation → Validation Engine → Exception Classification → Visual Dashboard

## What It Does
- Generates 1,000 realistic financial transactions across 4 categories 
  (Revenue, Expense, Payroll, Inventory)
- Runs 5 automated validation checks: null check, duplicate detection, 
  variance analysis, category validation, currency validation
- Classifies exceptions by severity: CRITICAL / HIGH / MEDIUM / LOW
- Outputs exception report CSV, reconciliation summary CSV, and a 
  visual dashboard PNG

## Key Results (Sample Run)
- 1,000 transactions processed
- 100 discrepancies detected (10% injection rate)
- 0 CRITICAL exceptions
- 35 HIGH severity variances flagged
- 55 MEDIUM severity variances flagged
- Pass rate: 90% on variance checks

## Dashboard
![Financial Data Quality Dashboard](reports/financial_quality_dashboard.png)

## Tech Stack
- Python 3.x
- Pandas — data manipulation and validation
- Matplotlib / Seaborn — visualization
- Faker — realistic test data generation
- SQLite — lightweight data storage

## Project Structure
financial-reporting-pipeline/
├── generate_data.py       # Generates source and reporting datasets
├── validate_data.py       # Runs validation checks and exception engine
├── generate_report.py     # Produces visual dashboard
├── data/
│   ├── source_transactions.csv
│   ├── reported_transactions.csv
│   ├── exceptions_report.csv
│   └── reconciliation_summary.csv
└── reports/
    └── financial_quality_dashboard.png

## How to Run
pip install pandas matplotlib seaborn faker numpy
python generate_data.py
python validate_data.py
python generate_report.py

## Author
Yash Sonawane — Business Analyst | Financial Reporting & Data Quality
yashsonawane.vercel.app

---

**Yash Sonawane** — Business Analyst | Financial Data Integrity | SQL Reconciliation | Source-to-Report Validation

[Portfolio](https://yashsonawane.vercel.app) · [LinkedIn](https://linkedin.com/in/yash-sonawane25)
