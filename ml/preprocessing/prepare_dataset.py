import re
from pathlib import Path

import numpy as np
import pandas as pd

ML_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = ML_DIR / "data" / "customer_support_tickets.csv"
PROCESSED_DIR = ML_DIR / "data" / "processed"

TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
TEST_RATIO = 0.15
RANDOM_SEED = 42


def normalize_whitespace(text: object) -> str:
    """Safely convert a value to string and collapse repeated whitespace."""
    if pd.isna(text):
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def combine_subject_and_body(subject: object, body: object) -> str:
    """Combine subject and body into one text field without using answer."""
    clean_subject = normalize_whitespace(subject)
    clean_body = normalize_whitespace(body)

    if clean_subject and clean_body:
        return f"{clean_subject} {clean_body}"
    return clean_subject or clean_body


def is_missing_or_blank(series: pd.Series) -> pd.Series:
    """Return True for NaN or empty/whitespace-only values."""
    return series.isna() | series.astype(str).str.strip().eq("")


def load_and_prepare(csv_path: Path) -> tuple[pd.DataFrame, int, int]:
    """Load raw CSV read-only and build the leak-free modeling dataframe."""
    raw_df = pd.read_csv(csv_path)
    original_rows = len(raw_df)

    # Assign a stable 0-based identifier matching the original CSV row order.
    prepared = pd.DataFrame(
        {
            "row_id": raw_df.index.astype(int),
            "text": [
                combine_subject_and_body(subject, body)
                for subject, body in zip(raw_df["subject"], raw_df["body"])
            ],
            "queue": raw_df["queue"].map(
                lambda value: normalize_whitespace(value) if pd.notna(value) else pd.NA
            ),
            "priority": raw_df["priority"].map(
                lambda value: normalize_whitespace(value) if pd.notna(value) else pd.NA
            ),
            "language": raw_df["language"].map(
                lambda value: normalize_whitespace(value) if pd.notna(value) else pd.NA
            ),
        }
    )

    # Remove rows only when combined text is empty or required targets are missing.
    invalid_mask = (
        is_missing_or_blank(prepared["text"])
        | is_missing_or_blank(prepared["queue"])
        | is_missing_or_blank(prepared["priority"])
    )
    removed_rows = int(invalid_mask.sum())
    cleaned = prepared.loc[~invalid_mask].reset_index(drop=True)

    return cleaned, original_rows, removed_rows


def stratified_split_indices(
    labels: pd.Series,
    train_ratio: float,
    val_ratio: float,
    test_ratio: float,
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Split row indices into stratified train/validation/test sets."""
    assert abs((train_ratio + val_ratio + test_ratio) - 1.0) < 1e-9, (
        "Split ratios must sum to 1.0."
    )

    rng = np.random.default_rng(seed)
    train_parts: list[np.ndarray] = []
    val_parts: list[np.ndarray] = []
    test_parts: list[np.ndarray] = []

    for label in sorted(labels.unique()):
        class_positions = np.flatnonzero(labels.to_numpy() == label)
        rng.shuffle(class_positions)

        n_total = len(class_positions)
        n_train = round(n_total * train_ratio)
        n_val = round(n_total * val_ratio)
        # Assign remaining samples to test so every row is kept exactly once.
        n_test = n_total - n_train - n_val

        assert n_train >= 0 and n_val >= 0 and n_test >= 0, (
            f"Invalid split counts for class '{label}': "
            f"train={n_train}, val={n_val}, test={n_test}"
        )

        train_parts.append(class_positions[:n_train])
        val_parts.append(class_positions[n_train : n_train + n_val])
        test_parts.append(class_positions[n_train + n_val :])

    train_idx = np.concatenate(train_parts)
    val_idx = np.concatenate(val_parts)
    test_idx = np.concatenate(test_parts)

    # Shuffle each split so classes are not grouped sequentially.
    rng.shuffle(train_idx)
    rng.shuffle(val_idx)
    rng.shuffle(test_idx)

    return train_idx, val_idx, test_idx


def verify_splits(
    full_df: pd.DataFrame,
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
) -> None:
    """Assert split integrity: no overlap, exact coverage, and expected sizes."""
    # Ensure the answer column is never included in processed classification data.
    for name, split_df in (
        ("train", train_df),
        ("validation", val_df),
        ("test", test_df),
    ):
        assert "answer" not in split_df.columns, f"'answer' leaked into {name} split."
        assert not is_missing_or_blank(split_df["text"]).any(), (
            f"Empty text found in {name} split."
        )
        assert not is_missing_or_blank(split_df["queue"]).any(), (
            f"Missing queue label found in {name} split."
        )
        assert not is_missing_or_blank(split_df["priority"]).any(), (
            f"Missing priority label found in {name} split."
        )

    train_ids = set(train_df["row_id"])
    val_ids = set(val_df["row_id"])
    test_ids = set(test_df["row_id"])
    all_ids = set(full_df["row_id"])

    assert len(train_ids) == len(train_df), "Duplicate row_id found in train split."
    assert len(val_ids) == len(val_df), "Duplicate row_id found in validation split."
    assert len(test_ids) == len(test_df), "Duplicate row_id found in test split."

    assert train_ids.isdisjoint(val_ids), "Overlap found between train and validation."
    assert train_ids.isdisjoint(test_ids), "Overlap found between train and test."
    assert val_ids.isdisjoint(test_ids), "Overlap found between validation and test."

    combined_ids = train_ids | val_ids | test_ids
    assert combined_ids == all_ids, "Splits do not exactly cover all valid row IDs."

    total_rows = len(full_df)
    assert len(train_df) + len(val_df) + len(test_df) == total_rows, (
        "Split row counts do not sum to total valid rows."
    )

    # Allow tiny rounding difference bounded by the number of stratified classes.
    num_classes = full_df["queue"].nunique()
    expected_train = round(total_rows * TRAIN_RATIO)
    expected_val = round(total_rows * VAL_RATIO)
    expected_test = round(total_rows * TEST_RATIO)

    assert abs(len(train_df) - expected_train) <= num_classes, (
        f"Unexpected train size: {len(train_df)} (expected ~{expected_train})."
    )
    assert abs(len(val_df) - expected_val) <= num_classes, (
        f"Unexpected validation size: {len(val_df)} (expected ~{expected_val})."
    )
    assert abs(len(test_df) - expected_test) <= num_classes, (
        f"Unexpected test size: {len(test_df)} (expected ~{expected_test})."
    )


def print_distribution(df: pd.DataFrame, column: str) -> None:
    """Print category counts and percentages for a column."""
    counts = df[column].value_counts()
    percentages = (counts / len(df) * 100).round(2)
    table = pd.DataFrame(
        {
            "count": counts,
            "percentage": percentages.map(lambda value: f"{value:.2f}%"),
        }
    )
    print(table.to_string())


def print_split_report(name: str, split_df: pd.DataFrame, total_rows: int) -> None:
    """Print row count, queue distribution, and priority distribution for a split."""
    share = len(split_df) / total_rows * 100
    print(f"\n{'=' * 65}")
    print(f"{name} Split — {len(split_df):,} rows ({share:.2f}%)")
    print("=" * 65)
    print("\nQueue Distribution:")
    print_distribution(split_df, "queue")
    print("\nPriority Distribution:")
    print_distribution(split_df, "priority")


def save_splits(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    output_dir: Path,
) -> tuple[Path, Path, Path]:
    """Save train, validation, and test splits as CSV files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    train_path = output_dir / "train.csv"
    val_path = output_dir / "validation.csv"
    test_path = output_dir / "test.csv"

    train_df.to_csv(train_path, index=False)
    val_df.to_csv(val_path, index=False)
    test_df.to_csv(test_path, index=False)

    return train_path, val_path, test_path


def main() -> None:
    print(f"Loading raw dataset from: {DATA_PATH}")
    full_df, original_rows, removed_rows = load_and_prepare(DATA_PATH)
    print(f"Original rows : {original_rows:,}")
    print(f"Removed rows  : {removed_rows:,}")
    print(f"Valid rows    : {len(full_df):,}")
    print(f"Output columns: {list(full_df.columns)}")

    train_idx, val_idx, test_idx = stratified_split_indices(
        full_df["queue"],
        train_ratio=TRAIN_RATIO,
        val_ratio=VAL_RATIO,
        test_ratio=TEST_RATIO,
        seed=RANDOM_SEED,
    )

    train_df = full_df.iloc[train_idx].reset_index(drop=True)
    val_df = full_df.iloc[val_idx].reset_index(drop=True)
    test_df = full_df.iloc[test_idx].reset_index(drop=True)

    verify_splits(full_df, train_df, val_df, test_df)
    print("\nAll split integrity assertions passed (no overlap, expected sizes).")

    train_path, val_path, test_path = save_splits(
        train_df, val_df, test_df, PROCESSED_DIR
    )

    print_split_report("Train", train_df, len(full_df))
    print_split_report("Validation", val_df, len(full_df))
    print_split_report("Test", test_df, len(full_df))

    print(f"\n{'=' * 65}")
    print("Saved Processed Splits")
    print("=" * 65)
    print(f"- {train_path}")
    print(f"- {val_path}")
    print(f"- {test_path}")


if __name__ == "__main__":
    main()
