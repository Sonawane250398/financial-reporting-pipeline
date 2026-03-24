import os
import random
from datetime import date

import pandas as pd
from faker import Faker


NUM_ROWS = 1000
DISCREPANCY_RATE = 0.10


def weighted_category() -> str:
    categories = ["Revenue", "Expense", "Payroll", "Inventory"]
    weights = [0.35, 0.30, 0.20, 0.15]
    return random.choices(categories, weights=weights, k=1)[0]


def amount_for_category(category: str) -> float:
    if category == "Revenue":
        return round(random.uniform(500.0, 50000.0), 2)
    if category == "Expense":
        return round(random.uniform(50.0, 15000.0), 2)
    if category == "Payroll":
        return round(random.uniform(1000.0, 12000.0), 2)
    return round(random.uniform(200.0, 30000.0), 2)


def generate_source_data(num_rows: int) -> pd.DataFrame:
    fake = Faker()
    Faker.seed(42)
    random.seed(42)

    account_codes = [f"ACCT-{i:04d}" for i in range(100, 200)]
    departments = [
        "Finance",
        "Sales",
        "Operations",
        "Engineering",
        "HR",
        "Marketing",
        "Procurement",
        "Customer Success",
    ]
    currencies = ["USD", "EUR", "GBP"]

    records = []
    for i in range(1, num_rows + 1):
        category = weighted_category()
        records.append(
            {
                "transaction_id": f"TXN-{i:06d}",
                "date": fake.date_between(start_date=date(2023, 1, 1), end_date="today"),
                "account_code": random.choice(account_codes),
                "department": random.choice(departments),
                "amount_source": amount_for_category(category),
                "currency": random.choice(currencies),
                "category": category,
            }
        )

    return pd.DataFrame(records)


def create_reported_data(source_df: pd.DataFrame, discrepancy_rate: float) -> tuple[pd.DataFrame, int]:
    reported_df = source_df.copy()
    reported_df["amount_reported"] = reported_df["amount_source"]

    num_discrepancies = int(len(reported_df) * discrepancy_rate)
    discrepancy_indices = random.sample(range(len(reported_df)), num_discrepancies)

    for idx in discrepancy_indices:
        source_amount = reported_df.at[idx, "amount_source"]
        # Inject realistic variance: +/- 0.5% to 8%
        delta_pct = random.uniform(0.005, 0.08)
        sign = random.choice([-1, 1])
        adjusted = source_amount * (1 + sign * delta_pct)
        reported_df.at[idx, "amount_reported"] = round(adjusted, 2)

    return reported_df, num_discrepancies


def main() -> None:
    source_df = generate_source_data(NUM_ROWS)
    reported_df, num_discrepancies = create_reported_data(source_df, DISCREPANCY_RATE)

    os.makedirs("data", exist_ok=True)

    source_output = os.path.join("data", "source_transactions.csv")
    reported_output = os.path.join("data", "reported_transactions.csv")

    source_df.to_csv(source_output, index=False)
    reported_df.to_csv(reported_output, index=False)

    print("Data generation complete.")
    print(f"Total records: {NUM_ROWS}")
    print(f"Discrepancies injected: {num_discrepancies}")
    print(f"Source data file: {source_output}")
    print(f"Reported data file: {reported_output}")


if __name__ == "__main__":
    main()
