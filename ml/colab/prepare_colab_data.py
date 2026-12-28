from pathlib import Path

import pandas as pd

ML_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ML_DIR / "data" / "processed"
COLAB_DIR = ML_DIR / "colab"

TRAIN_INPUT_PATH = PROCESSED_DIR / "train.csv"
VAL_INPUT_PATH = PROCESSED_DIR / "validation.csv"

TRAIN_OUTPUT_PATH = COLAB_DIR / "train.csv"
VAL_OUTPUT_PATH = COLAB_DIR / "validation.csv"

REQUIRED_COLUMNS = ("text", "queue", "row_id")


def is_missing_or_blank(series: pd.Series) -> pd.Series:
    """Return True for NaN or empty/whitespace-only string values."""
    return series.isna() | series.astype(str).str.strip().eq("")


def load_and_verify_split(csv_path: Path, split_name: str) -> pd.DataFrame:
    """Load a processed split read-only and verify required columns and data quality."""
    print(f"\n--- Loading '{split_name}' split: {csv_path} ---")
    if not csv_path.exists():
        raise FileNotFoundError(f"Expected split file not found: {csv_path}")

    df = pd.read_csv(csv_path)
    print(f"Rows loaded: {len(df):,} | Columns: {list(df.columns)}")

    # Step 1: Confirm all required columns exist before checking values.
    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(
            f"Missing required column(s) in '{split_name}': {missing_columns}"
        )

    # Guard against accidentally carrying the 'answer' column into Colab files.
    if "answer" in df.columns:
        raise ValueError(
            f"Unexpected 'answer' column found in '{split_name}'. Aborting to avoid leakage."
        )

    # Step 2: Check for missing or blank text, queue labels, and row IDs.
    missing_text_mask = is_missing_or_blank(df["text"])
    missing_queue_mask = is_missing_or_blank(df["queue"])
    missing_row_id_mask = df["row_id"].isna()

    missing_text_count = int(missing_text_mask.sum())
    missing_queue_count = int(missing_queue_mask.sum())
    missing_row_id_count = int(missing_row_id_mask.sum())

    print(f"Missing/blank 'text'   : {missing_text_count:,}")
    print(f"Missing/blank 'queue'  : {missing_queue_count:,}")
    print(f"Missing 'row_id'       : {missing_row_id_count:,}")

    # Step 3: Check row_id uniqueness inside the split.
    duplicate_ids = int(df["row_id"].duplicated().sum())
    print(f"Duplicate 'row_id'     : {duplicate_ids:,}")
    if duplicate_ids > 0:
        raise ValueError(
            f"Found {duplicate_ids} duplicate row_id values in '{split_name}'."
        )

    # Step 4: Keep all valid records without altering original labels or source CSVs.
    invalid_mask = missing_text_mask | missing_queue_mask | missing_row_id_mask
    valid_df = df.loc[~invalid_mask].copy().reset_index(drop=True)

    dropped_count = int(invalid_mask.sum())
    if dropped_count > 0:
        print(f"Dropped {dropped_count:,} invalid row(s) from exported Colab copy.")
    else:
        print("All records are valid and preserved.")

    return valid_df


def print_class_distribution(df: pd.DataFrame, split_name: str) -> None:
    """Print queue class counts and percentages for a split."""
    print(f"\n=== Class Distribution: {split_name} ({len(df):,} rows) ===")
    counts = df["queue"].value_counts(dropna=False)
    percentages = (counts / len(df) * 100).round(2)
    table = pd.DataFrame(
        {
            "count": counts,
            "percentage": percentages.map(lambda value: f"{value:.2f}%"),
        }
    )
    print(table.to_string())


def print_colab_instructions(train_path: Path, val_path: Path) -> None:
    """Print clear steps for uploading the exported CSV files to Google Colab."""
    print("\n" + "=" * 70)
    print("Google Colab Upload Instructions")
    print("=" * 70)
    print("1. Open Google Colab (https://colab.research.google.com/) and create")
    print("   or open your DistilBERT training notebook.")
    print("2. Enable a GPU runtime: Runtime -> Change runtime type -> T4 GPU")
    print("   (or another available GPU), then click Save.")
    print("3. Upload both exported CSV files (do NOT upload test.csv):")
    print(f"   - {train_path}")
    print(f"   - {val_path}")
    print("4. Choose either upload option:")
    print("   Option A — Colab Files sidebar (quick, temporary session storage):")
    print("     Click the folder icon on the left, click 'Upload to session storage',")
    print("     and select train.csv and validation.csv.")
    print("   Option B — Google Drive (persistent across sessions):")
    print("     Upload train.csv and validation.csv to a Drive folder such as")
    print("     'IntelliDesk-X/colab/', then mount Drive in your notebook.")
    print("5. Verify in Colab that both files load with the expected row counts")
    print("   and contain columns: row_id, text, queue.")
    print("=" * 70)


def main() -> None:
    # Only process train.csv and validation.csv (test.csv is intentionally excluded).
    train_df = load_and_verify_split(TRAIN_INPUT_PATH, "train")
    val_df = load_and_verify_split(VAL_INPUT_PATH, "validation")

    # Verify there is no row_id overlap between train and validation exports.
    overlap = set(train_df["row_id"]).intersection(set(val_df["row_id"]))
    assert len(overlap) == 0, (
        f"Found {len(overlap)} overlapping row_id(s) between train and validation."
    )
    print("\nVerified: 0 overlapping row_id values between train and validation.")

    # Print class distributions so you can confirm label balance before training.
    print_class_distribution(train_df, "train")
    print_class_distribution(val_df, "validation")

    # Confirm validation does not contain unseen labels missing from train.
    unseen_labels = set(val_df["queue"]) - set(train_df["queue"])
    assert len(unseen_labels) == 0, (
        f"Validation split contains label(s) absent from train: {sorted(unseen_labels)}"
    )

    # Export clean copies to ml/colab/ without modifying ml/data/processed/*.csv.
    COLAB_DIR.mkdir(parents=True, exist_ok=True)
    train_df.to_csv(TRAIN_OUTPUT_PATH, index=False)
    val_df.to_csv(VAL_OUTPUT_PATH, index=False)

    print("\nExported Colab-ready datasets:")
    print(f"- {TRAIN_OUTPUT_PATH} ({len(train_df):,} rows)")
    print(f"- {VAL_OUTPUT_PATH} ({len(val_df):,} rows)")

    print_colab_instructions(TRAIN_OUTPUT_PATH, VAL_OUTPUT_PATH)


if __name__ == "__main__":
    main()
