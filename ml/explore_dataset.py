from pathlib import Path

import pandas as pd

DATA_PATH = Path(__file__).resolve().parent / "data" / "customer_support_tickets.csv"


def print_heading(title: str) -> None:
    print(f"\n{'=' * 60}")
    print(title)
    print("=" * 60)


def main() -> None:
    print_heading("1. Loading Dataset")
    print(f"Path: {DATA_PATH}")
    df = pd.read_csv(DATA_PATH)
    print("Dataset loaded successfully.")

    print_heading("2. First 5 Rows")
    print(df.head())

    print_heading("3. Dataset Shape (Rows, Columns)")
    rows, cols = df.shape
    print(f"Rows: {rows}")
    print(f"Columns: {cols}")
    print(f"Shape: {df.shape}")

    print_heading("4. Column Names")
    for idx, col in enumerate(df.columns, start=1):
        print(f"{idx}. {col}")

    print_heading("5. Data Types")
    print(df.dtypes)

    print_heading("6. Missing Values per Column")
    print(df.isna().sum())

    print_heading("7. Duplicate Row Count")
    print(f"Duplicate rows: {df.duplicated().sum()}")

    print_heading("8. Unique Values and Counts for Queue and Priority")
    col_lookup = {c.lower(): c for c in df.columns}
    for target in ("Queue", "Priority"):
        col = col_lookup.get(target.lower())
        print(f"\n--- {col or target} ---")
        if col is not None:
            print(f"Unique values (including NaN): {df[col].nunique(dropna=False)}")
            print(df[col].value_counts(dropna=False))
        else:
            print(f"Column '{target}' not found in dataset.")


if __name__ == "__main__":
    main()
