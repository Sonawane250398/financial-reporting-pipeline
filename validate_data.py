import os
from typing import Dict, List, Optional

import pandas as pd


SOURCE_PATH = "data/source_transactions.csv"
REPORTED_PATH = "data/reported_transactions.csv"
EXCEPTIONS_PATH = "data/exceptions_report.csv"
SUMMARY_PATH = "data/reconciliation_summary.csv"

CRITICAL_FIELDS = [
    "transaction_id",
    "date",
    "account_code",
    "amount_source",
    "amount_reported",
]
VALID_CATEGORIES = {"Revenue", "Expense", "Payroll", "Inventory"}
VALID_CURRENCIES = {"USD", "EUR", "GBP"}


def variance_severity(source_value: float, reported_value: float) -> Optional[str]:
    if pd.isna(source_value) or pd.isna(reported_value):
        return None

    absolute_diff = abs(source_value - reported_value)
    if absolute_diff <= 0.01:
        return None

    base_value = abs(source_value)
    if base_value <= 0.0:
        pct_diff = 100.0 if absolute_diff > 0 else 0.0
    else:
        pct_diff = (absolute_diff / base_value) * 100.0

    if pct_diff > 10.0:
        return "CRITICAL"
    if pct_diff >= 5.0:
        return "HIGH"
    if pct_diff >= 1.0:
        return "MEDIUM"
    # <1% still breaches absolute threshold but no explicit severity band provided
    return "LOW"


def load_and_join_data() -> pd.DataFrame:
    source_df = pd.read_csv(SOURCE_PATH)
    reported_df = pd.read_csv(REPORTED_PATH)

    source_cols = [c for c in source_df.columns if c != "transaction_id"]
    reported_cols = [c for c in reported_df.columns if c != "transaction_id"]

    source_renamed = source_df.rename(columns={c: f"{c}_src" for c in source_cols})
    reported_renamed = reported_df.rename(columns={c: f"{c}_rep" for c in reported_cols})

    merged = source_renamed.merge(
        reported_renamed,
        on="transaction_id",
        how="outer",
        indicator=True,
    )

    def col_or_na(col_name: str) -> pd.Series:
        if col_name in merged.columns:
            return merged[col_name]
        return pd.Series([pd.NA] * len(merged), index=merged.index)

    merged["amount_source"] = col_or_na("amount_source_src").combine_first(
        col_or_na("amount_source_rep")
    )
    merged["amount_reported"] = col_or_na("amount_reported_rep").combine_first(
        col_or_na("amount_reported_src")
    )
    merged["date"] = col_or_na("date_src").combine_first(col_or_na("date_rep"))
    merged["account_code"] = col_or_na("account_code_src").combine_first(
        col_or_na("account_code_rep")
    )
    merged["department"] = col_or_na("department_src").combine_first(
        col_or_na("department_rep")
    )
    merged["currency"] = col_or_na("currency_src").combine_first(
        col_or_na("currency_rep")
    )
    merged["category"] = col_or_na("category_src").combine_first(
        col_or_na("category_rep")
    )

    return merged


def append_exception(
    exceptions: List[Dict[str, str]],
    transaction_id: str,
    check_type: str,
    severity: str,
    details: str,
) -> None:
    exceptions.append(
        {
            "transaction_id": str(transaction_id) if pd.notna(transaction_id) else "",
            "check_type": check_type,
            "severity": severity,
            "details": details,
        }
    )


def run_validation() -> None:
    if not os.path.exists(SOURCE_PATH) or not os.path.exists(REPORTED_PATH):
        raise FileNotFoundError(
            f"Missing required input files. Expected '{SOURCE_PATH}' and '{REPORTED_PATH}'."
        )

    source_df = pd.read_csv(SOURCE_PATH)
    reported_df = pd.read_csv(REPORTED_PATH)
    combined_df = load_and_join_data()

    exceptions: List[Dict[str, str]] = []
    check_stats = {
        "Null Check": {"total": 0, "failed": 0},
        "Duplicate Check": {"total": 0, "failed": 0},
        "Variance Check": {"total": 0, "failed": 0},
        "Category Validation": {"total": 0, "failed": 0},
        "Currency Validation": {"total": 0, "failed": 0},
    }

    # 1) Null Check
    check_stats["Null Check"]["total"] = len(combined_df)
    for _, row in combined_df.iterrows():
        missing_fields = [f for f in CRITICAL_FIELDS if pd.isna(row.get(f))]
        if missing_fields:
            check_stats["Null Check"]["failed"] += 1
            append_exception(
                exceptions,
                row.get("transaction_id"),
                "Null Check",
                "CRITICAL",
                f"Missing critical fields: {', '.join(missing_fields)}",
            )

    # 2) Duplicate Check (in either file)
    check_stats["Duplicate Check"]["total"] = len(source_df) + len(reported_df)
    duplicate_source = source_df[source_df.duplicated("transaction_id", keep=False)]
    duplicate_reported = reported_df[reported_df.duplicated("transaction_id", keep=False)]
    check_stats["Duplicate Check"]["failed"] = len(duplicate_source) + len(duplicate_reported)

    for _, row in duplicate_source.iterrows():
        append_exception(
            exceptions,
            row.get("transaction_id"),
            "Duplicate Check",
            "CRITICAL",
            "Duplicate transaction_id found in source file",
        )
    for _, row in duplicate_reported.iterrows():
        append_exception(
            exceptions,
            row.get("transaction_id"),
            "Duplicate Check",
            "CRITICAL",
            "Duplicate transaction_id found in reported file",
        )

    # 3) Variance Check
    variance_df = combined_df[
        combined_df["amount_source"].notna() & combined_df["amount_reported"].notna()
    ]
    check_stats["Variance Check"]["total"] = len(variance_df)
    for _, row in variance_df.iterrows():
        severity = variance_severity(row["amount_source"], row["amount_reported"])
        if severity is not None:
            check_stats["Variance Check"]["failed"] += 1
            src_amt = float(row["amount_source"])
            rep_amt = float(row["amount_reported"])
            abs_diff = abs(src_amt - rep_amt)
            pct_diff = (abs_diff / abs(src_amt) * 100.0) if abs(src_amt) > 0 else 100.0
            append_exception(
                exceptions,
                row.get("transaction_id"),
                "Variance Check",
                severity,
                f"amount_source={src_amt:.2f}, amount_reported={rep_amt:.2f}, "
                f"abs_diff={abs_diff:.2f}, pct_diff={pct_diff:.2f}%",
            )

    # 4) Category Validation
    check_stats["Category Validation"]["total"] = len(combined_df)
    for _, row in combined_df.iterrows():
        category = row.get("category")
        if pd.isna(category) or category not in VALID_CATEGORIES:
            check_stats["Category Validation"]["failed"] += 1
            append_exception(
                exceptions,
                row.get("transaction_id"),
                "Category Validation",
                "LOW",
                f"Invalid category: {category}",
            )

    # 5) Currency Validation
    check_stats["Currency Validation"]["total"] = len(combined_df)
    for _, row in combined_df.iterrows():
        currency = row.get("currency")
        if pd.isna(currency) or currency not in VALID_CURRENCIES:
            check_stats["Currency Validation"]["failed"] += 1
            append_exception(
                exceptions,
                row.get("transaction_id"),
                "Currency Validation",
                "LOW",
                f"Invalid currency: {currency}",
            )

    exceptions_df = pd.DataFrame(
        exceptions, columns=["transaction_id", "check_type", "severity", "details"]
    )
    exceptions_df.to_csv(EXCEPTIONS_PATH, index=False)

    # Reconciliation summary (clean pass rates by category + department)
    variance_index = variance_df.index
    row_pass_mask = pd.Series(True, index=combined_df.index)

    # Fail when variance > 0.01
    variance_fail_mask = pd.Series(False, index=combined_df.index)
    variance_fail_mask.loc[variance_index] = (
        (combined_df.loc[variance_index, "amount_source"] - combined_df.loc[variance_index, "amount_reported"]).abs()
        > 0.01
    )
    row_pass_mask &= ~variance_fail_mask

    # Fail on nulls, invalid category/currency
    for field in CRITICAL_FIELDS:
        row_pass_mask &= combined_df[field].notna()
    row_pass_mask &= combined_df["category"].isin(VALID_CATEGORIES)
    row_pass_mask &= combined_df["currency"].isin(VALID_CURRENCIES)

    summary_df = combined_df[["category", "department"]].copy()
    summary_df["is_pass"] = row_pass_mask
    reconciliation_summary = (
        summary_df.groupby(["category", "department"], dropna=False)
        .agg(total_records=("is_pass", "size"), passed_records=("is_pass", "sum"))
        .reset_index()
    )
    reconciliation_summary["pass_rate_pct"] = (
        reconciliation_summary["passed_records"]
        / reconciliation_summary["total_records"]
        * 100.0
    ).round(2)
    reconciliation_summary.to_csv(SUMMARY_PATH, index=False)

    # Print summary table
    summary_rows = []
    for check_name, stats in check_stats.items():
        total = int(stats["total"])
        failed = int(stats["failed"])
        passed = total - failed
        summary_rows.append(
            {
                "check_type": check_name,
                "total_checked": total,
                "passed": passed,
                "failed": failed,
            }
        )
    summary_table_df = pd.DataFrame(summary_rows)

    severity_counts = (
        exceptions_df["severity"].value_counts()
        if not exceptions_df.empty
        else pd.Series(dtype="int64")
    )

    print("Validation Summary")
    print(summary_table_df.to_string(index=False))
    print()
    print(f"Exceptions report saved to: {EXCEPTIONS_PATH}")
    print(f"Reconciliation summary saved to: {SUMMARY_PATH}")
    print()
    print("Exception Counts by Severity")
    for sev in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
        print(f"{sev}: {int(severity_counts.get(sev, 0))}")


if __name__ == "__main__":
    run_validation()
