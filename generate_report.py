import os
from typing import List, Optional, Tuple

os.environ.setdefault("MPLCONFIGDIR", os.path.join(os.getcwd(), ".matplotlib_cache"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


EXCEPTIONS_PATH = "data/exceptions_report.csv"
RECONCILIATION_PATH = "data/reconciliation_summary.csv"
SOURCE_TRANSACTIONS_PATH = "data/source_transactions.csv"
REPORTS_DIR = "reports"


def ensure_reports_dir() -> None:
    os.makedirs(REPORTS_DIR, exist_ok=True)


def read_inputs() -> Tuple[pd.DataFrame, pd.DataFrame]:
    exceptions_df = pd.read_csv(EXCEPTIONS_PATH)
    reconciliation_df = pd.read_csv(RECONCILIATION_PATH)
    return exceptions_df, reconciliation_df


def plot_exception_severity_breakdown(
    exceptions_df: pd.DataFrame, ax: Optional[plt.Axes] = None
) -> plt.Axes:
    severity_order = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    severity_colors = {
        "CRITICAL": "#d62728",  # red
        "HIGH": "#ff7f0e",  # orange
        "MEDIUM": "#f1c40f",  # yellow
        "LOW": "#7f8c8d",  # gray
    }

    severity_counts = (
        exceptions_df["severity"].value_counts().reindex(severity_order, fill_value=0)
    )
    colors = [severity_colors[s] for s in severity_order]

    if ax is None:
        _, ax = plt.subplots(figsize=(9, 5))
    ax.barh(severity_order, severity_counts.values, color=colors)
    ax.set_title("Exception Severity Breakdown")
    ax.set_xlabel("Count")
    ax.set_ylabel("Severity")
    ax.invert_yaxis()
    return ax


def _build_category_pass_fail(exceptions_df: pd.DataFrame) -> pd.DataFrame:
    categories = ["Revenue", "Expense", "Payroll", "Inventory"]

    source_df = pd.read_csv(SOURCE_TRANSACTIONS_PATH)
    category_total = source_df["category"].value_counts().reindex(categories, fill_value=0)

    variance_fail_ids = exceptions_df.loc[
        exceptions_df["check_type"] == "Variance Check", "transaction_id"
    ]
    variance_fail_ids = set(variance_fail_ids.astype(str).tolist())

    category_failed = (
        source_df[source_df["transaction_id"].astype(str).isin(variance_fail_ids)]["category"]
        .value_counts()
        .reindex(categories, fill_value=0)
    )
    category_passed = category_total - category_failed

    return pd.DataFrame(
        {"category": categories, "passed": category_passed.values, "failed": category_failed.values}
    )


def _build_department_pass_rate_from_variance(exceptions_df: pd.DataFrame) -> pd.DataFrame:
    source_df = pd.read_csv(SOURCE_TRANSACTIONS_PATH, usecols=["transaction_id", "department"])
    variance_fail_ids = exceptions_df.loc[
        exceptions_df["check_type"] == "Variance Check", "transaction_id"
    ]
    variance_fail_ids = set(variance_fail_ids.astype(str).tolist())

    dept_total = source_df.groupby("department", dropna=False).size().rename("total_records")
    dept_failed = (
        source_df[source_df["transaction_id"].astype(str).isin(variance_fail_ids)]
        .groupby("department", dropna=False)
        .size()
        .rename("failed_records")
    )

    department_summary = (
        pd.concat([dept_total, dept_failed], axis=1)
        .fillna(0)
        .reset_index()
        .rename(columns={"index": "department"})
    )
    department_summary["failed_records"] = department_summary["failed_records"].astype(int)
    department_summary["total_records"] = department_summary["total_records"].astype(int)
    department_summary["passed_records"] = (
        department_summary["total_records"] - department_summary["failed_records"]
    )
    department_summary["pass_rate_pct"] = (
        department_summary["passed_records"] / department_summary["total_records"] * 100.0
    ).round(2)
    return department_summary.sort_values("pass_rate_pct", ascending=True)


def plot_variance_by_category(
    exceptions_df: pd.DataFrame, ax: Optional[plt.Axes] = None
) -> plt.Axes:
    category_stats = _build_category_pass_fail(exceptions_df)

    if ax is None:
        _, ax = plt.subplots(figsize=(10, 6))

    x = range(len(category_stats))
    width = 0.38
    ax.bar([i - width / 2 for i in x], category_stats["passed"], width=width, label="Pass", color="#2ca02c")
    ax.bar([i + width / 2 for i in x], category_stats["failed"], width=width, label="Fail", color="#d62728")

    ax.set_xticks(list(x))
    ax.set_xticklabels(category_stats["category"])
    ax.set_title("Variance by Category")
    ax.set_ylabel("Transaction Count")
    ax.legend()
    return ax


def plot_pass_rate_by_department(
    reconciliation_df: pd.DataFrame,
    exceptions_df: pd.DataFrame,
    ax: Optional[plt.Axes] = None,
) -> plt.Axes:
    # Keep reconciliation_df parameter unchanged in function signature usage.
    _ = reconciliation_df
    department_summary = _build_department_pass_rate_from_variance(exceptions_df)

    def color_for_rate(rate: float) -> str:
        if rate > 90:
            return "#2ca02c"  # green
        if rate >= 80:
            return "#f39c12"  # amber
        return "#d62728"  # red

    colors = [color_for_rate(v) for v in department_summary["pass_rate_pct"]]

    if ax is None:
        _, ax = plt.subplots(figsize=(10, 6))
    ax.barh(department_summary["department"], department_summary["pass_rate_pct"], color=colors)
    ax.set_title("Pass Rate by Department")
    ax.set_xlabel("Pass Rate (%)")
    ax.set_ylabel("Department")
    ax.set_xlim(0, 100)
    return ax


def plot_exception_trend_by_date(
    exceptions_df: pd.DataFrame, ax: Optional[plt.Axes] = None
) -> plt.Axes:
    source_df = pd.read_csv(SOURCE_TRANSACTIONS_PATH, usecols=["transaction_id", "date"])
    merged = exceptions_df.merge(source_df, on="transaction_id", how="left")
    merged["date"] = pd.to_datetime(merged["date"], errors="coerce")
    trend = (
        merged.dropna(subset=["date"])
        .set_index("date")
        .resample("W")
        .size()
        .rename("exception_count")
        .reset_index()
    )

    if ax is None:
        _, ax = plt.subplots(figsize=(11, 5))

    ax.plot(trend["date"], trend["exception_count"], marker="o", color="#10b981", linewidth=2)
    ax.set_title("Exception Trend by Date")
    ax.set_xlabel("Week")
    ax.set_ylabel("Exceptions")
    ax.grid(True, linestyle="--", alpha=0.4)
    return ax


def save_individual_charts(
    exceptions_df: pd.DataFrame, reconciliation_df: pd.DataFrame
) -> List[str]:
    paths = []

    fig, ax = plt.subplots(figsize=(9, 5))
    plot_exception_severity_breakdown(exceptions_df, ax=ax)
    p = os.path.join(REPORTS_DIR, "exception_severity_breakdown.png")
    fig.tight_layout()
    fig.savefig(p, dpi=150)
    plt.close(fig)
    paths.append(p)

    fig, ax = plt.subplots(figsize=(10, 6))
    plot_variance_by_category(exceptions_df, ax=ax)
    p = os.path.join(REPORTS_DIR, "variance_by_category.png")
    fig.tight_layout()
    fig.savefig(p, dpi=150)
    plt.close(fig)
    paths.append(p)

    fig, ax = plt.subplots(figsize=(10, 6))
    plot_pass_rate_by_department(reconciliation_df, exceptions_df, ax=ax)
    p = os.path.join(REPORTS_DIR, "pass_rate_by_department.png")
    fig.tight_layout()
    fig.savefig(p, dpi=150)
    plt.close(fig)
    paths.append(p)

    fig, ax = plt.subplots(figsize=(11, 5))
    plot_exception_trend_by_date(exceptions_df, ax=ax)
    p = os.path.join(REPORTS_DIR, "exception_trend_by_date.png")
    fig.tight_layout()
    fig.savefig(p, dpi=150)
    plt.close(fig)
    paths.append(p)

    return paths


def save_combined_dashboard(exceptions_df: pd.DataFrame, reconciliation_df: pd.DataFrame) -> str:
    fig, axes = plt.subplots(2, 2, figsize=(18, 12))
    fig.patch.set_facecolor("#0f172a")
    fig.suptitle(
        "Financial Data Quality Dashboard",
        fontsize=16,
        fontweight="bold",
        color="#10b981",
    )

    plot_exception_severity_breakdown(exceptions_df, ax=axes[0, 0])
    plot_variance_by_category(exceptions_df, ax=axes[0, 1])
    plot_pass_rate_by_department(reconciliation_df, exceptions_df, ax=axes[1, 0])
    plot_exception_trend_by_date(exceptions_df, ax=axes[1, 1])

    for ax in axes.flatten():
        ax.set_facecolor("#0f172a")
        ax.title.set_color("white")
        ax.xaxis.label.set_color("white")
        ax.yaxis.label.set_color("white")
        ax.tick_params(colors="white")
        ax.grid(True, linestyle="--", alpha=0.2, color="white")
        for spine in ax.spines.values():
            spine.set_color("#10b981")
            spine.set_linewidth(1.2)
        legend = ax.get_legend()
        if legend is not None:
            legend.get_frame().set_facecolor("#0f172a")
            legend.get_frame().set_edgecolor("#10b981")
            for txt in legend.get_texts():
                txt.set_color("white")

    fig.tight_layout(rect=[0, 0.02, 1, 0.97])
    output_path = os.path.join(REPORTS_DIR, "financial_quality_dashboard.png")
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def main() -> None:
    ensure_reports_dir()
    exceptions_df, reconciliation_df = read_inputs()
    chart_paths = save_individual_charts(exceptions_df, reconciliation_df)
    dashboard_path = save_combined_dashboard(exceptions_df, reconciliation_df)

    print("Report generation complete.")
    print("Individual charts saved:")
    for p in chart_paths:
        print(f"- {p}")
    print(f"Combined dashboard saved: {dashboard_path}")


if __name__ == "__main__":
    main()
