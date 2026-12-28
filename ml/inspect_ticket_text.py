from pathlib import Path

import pandas as pd

DATA_PATH = Path(__file__).resolve().parent / "data" / "customer_support_tickets.csv"
RANDOM_SEED = 42
BODY_PREVIEW_LEN = 240


def print_heading(title: str) -> None:
    """Print a clear section heading to the console."""
    print(f"\n{'=' * 70}")
    print(title)
    print("=" * 70)


def format_text(value: object, max_len: int | None = None) -> str:
    """Format a text cell safely for display without modifying the dataset."""
    if pd.isna(value):
        return "<MISSING>"
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    if text == "":
        return "<EMPTY/WHITESPACE>"
    if max_len is not None and len(text) > max_len:
        return text[:max_len] + "..."
    return text


def is_blank_string(series: pd.Series) -> pd.Series:
    """Return True for non-missing strings that are empty or whitespace-only."""
    return series.notna() & series.astype(str).str.strip().eq("")


def is_missing_or_blank(series: pd.Series) -> pd.Series:
    """Return True for missing (NaN) or empty/whitespace-only entries."""
    return series.isna() | is_blank_string(series)


def display_examples(df_subset: pd.DataFrame, label: str, n: int) -> None:
    """Display up to n ticket subject/body examples from the provided subset."""
    if df_subset.empty:
        print(f"No rows available for {label}.")
        return
    sample_size = min(n, len(df_subset))
    sample = df_subset.sample(n=sample_size, random_state=RANDOM_SEED)
    for i, (row_idx, row) in enumerate(sample.iterrows(), start=1):
        lang = row["language"] if "language" in row else "n/a"
        print(f"\n[{label} {i}] row_index={row_idx} | language={lang}")
        print(f"  Subject: {format_text(row['subject'])}")
        print(f"  Body   : {format_text(row['body'], max_len=BODY_PREVIEW_LEN)}")


def compute_text_stats(series: pd.Series) -> dict[str, float | int]:
    """Compute character length and word count statistics on non-missing text."""
    non_null = series.dropna().astype(str)
    char_lengths = non_null.str.len()
    word_counts = non_null.str.split().str.len()

    return {
        "non_missing_count": int(len(non_null)),
        "char_mean": float(char_lengths.mean()) if not char_lengths.empty else 0.0,
        "char_median": float(char_lengths.median()) if not char_lengths.empty else 0.0,
        "char_min": int(char_lengths.min()) if not char_lengths.empty else 0,
        "char_max": int(char_lengths.max()) if not char_lengths.empty else 0,
        "word_mean": float(word_counts.mean()) if not word_counts.empty else 0.0,
        "word_median": float(word_counts.median()) if not word_counts.empty else 0.0,
        "word_min": int(word_counts.min()) if not word_counts.empty else 0,
        "word_max": int(word_counts.max()) if not word_counts.empty else 0,
    }


def print_text_stats(stats: dict[str, float | int], column_name: str) -> None:
    """Print character and word length statistics in a readable format."""
    print(f"\n--- {column_name} (non-missing rows: {stats['non_missing_count']:,}) ---")
    print(
        f"  Character length -> mean: {stats['char_mean']:.2f}, "
        f"median: {stats['char_median']:.2f}, "
        f"min: {stats['char_min']}, max: {stats['char_max']}"
    )
    print(
        f"  Word count       -> mean: {stats['word_mean']:.2f}, "
        f"median: {stats['word_median']:.2f}, "
        f"min: {stats['word_min']}, max: {stats['word_max']}"
    )


def inspect_duplicates(series: pd.Series, column_name: str) -> dict[str, int]:
    """Check exact duplicate non-missing values in a single column."""
    non_null = series.dropna().astype(str)
    dup_mask_first = non_null.duplicated(keep="first")
    dup_mask_all = non_null.duplicated(keep=False)

    duplicate_rows = int(dup_mask_first.sum())
    unique_duplicated_values = int(non_null[dup_mask_all].nunique())
    unique_count = int(non_null.nunique())

    print(f"\n--- Exact duplicates in '{column_name}' (excluding NaN) ---")
    print(f"  Non-missing rows          : {len(non_null):,}")
    print(f"  Unique values             : {unique_count:,}")
    print(f"  Extra duplicate rows      : {duplicate_rows:,}")
    print(f"  Unique values duplicated  : {unique_duplicated_values:,}")

    if duplicate_rows > 0:
        print("  Top 5 most repeated values:")
        top_repeated = non_null[dup_mask_all].value_counts().head(5)
        for text, count in top_repeated.items():
            print(f"    - ({count:,}x) {format_text(text, max_len=100)}")

    return {
        "non_missing": int(len(non_null)),
        "unique": unique_count,
        "duplicate_rows": duplicate_rows,
        "unique_duplicated_values": unique_duplicated_values,
    }


def main() -> None:
    df = pd.read_csv(DATA_PATH)
    print(f"Loaded {len(df):,} rows and {len(df.columns)} columns from {DATA_PATH}")

    # 1. 10 randomly selected ticket subjects and bodies
    print_heading(f"1. 10 Randomly Selected Tickets (seed={RANDOM_SEED})")
    display_examples(df, "Random Ticket", 10)

    # 2. 5 examples each from English and German tickets
    print_heading("2. Language Examples (5 English, 5 German)")
    en_df = df[df["language"].eq("en")]
    de_df = df[df["language"].eq("de")]
    print(f"\n>>> English ('en') tickets — {len(en_df):,} total")
    display_examples(en_df, "EN", 5)
    print(f"\n>>> German ('de') tickets — {len(de_df):,} total")
    display_examples(de_df, "DE", 5)

    # 3. Character length and word count statistics for subject and body
    print_heading("3. Character Length and Word Count Statistics (Non-Missing Values)")
    subject_stats = compute_text_stats(df["subject"])
    body_stats = compute_text_stats(df["body"])
    print_text_stats(subject_stats, "subject")
    print_text_stats(body_stats, "body")

    # 4. Empty or whitespace-only subjects and bodies (alongside NaN counts)
    print_heading("4. Missing and Empty/Whitespace-Only Counts")
    subj_missing = int(df["subject"].isna().sum())
    subj_blank = int(is_blank_string(df["subject"]).sum())
    body_missing = int(df["body"].isna().sum())
    body_blank = int(is_blank_string(df["body"]).sum())

    print(f"subject -> NaN: {subj_missing:,} | empty/whitespace-only: {subj_blank:,} | combined: {subj_missing + subj_blank:,}")
    print(f"body    -> NaN: {body_missing:,} | empty/whitespace-only: {body_blank:,} | combined: {body_missing + body_blank:,}")

    # 5. Exact duplicate values in subject and body separately
    print_heading("5. Exact Duplicate Check (subject and body separately)")
    subj_dups = inspect_duplicates(df["subject"], "subject")
    body_dups = inspect_duplicates(df["body"], "body")

    # 6. 5 examples of tickets with missing subjects
    print_heading("6. 5 Examples of Tickets with Missing Subjects")
    missing_subj_df = df[df["subject"].isna()]
    print(f"Total rows with missing (NaN) subject: {len(missing_subj_df):,}")
    display_examples(missing_subj_df, "Missing Subject", 5)

    # 7. Check whether subject and body are both empty (missing or whitespace-only)
    print_heading("7. Tickets Where Both Subject and Body Are Empty")
    both_empty_mask = is_missing_or_blank(df["subject"]) & is_missing_or_blank(df["body"])
    both_empty_df = df[both_empty_mask]
    print(f"Tickets with both subject and body missing/blank: {len(both_empty_df):,}")
    if not both_empty_df.empty:
        display_examples(both_empty_df, "Both Empty", min(5, len(both_empty_df)))

    # 8. Concise summary of findings
    print_heading("8. Concise Summary of Findings")
    print(f"- Total tickets inspected: {len(df):,} (en: {len(en_df):,}, de: {len(de_df):,}).")
    print(
        f"- Missing/blank subjects: {subj_missing:,} NaN + {subj_blank:,} blank "
        f"({(subj_missing + subj_blank) / len(df) * 100:.2f}% of tickets)."
    )
    print(
        f"- Missing/blank bodies: {body_missing:,} NaN + {body_blank:,} blank "
        f"({(body_missing + body_blank) / len(df) * 100:.2f}% of tickets)."
    )
    print(
        f"- Both subject and body missing/blank: {len(both_empty_df):,} ticket(s)."
    )
    print(
        f"- Subject length (non-missing): median {subject_stats['char_median']:.0f} chars "
        f"({subject_stats['word_median']:.0f} words), range {subject_stats['char_min']}–{subject_stats['char_max']} chars."
    )
    print(
        f"- Body length (non-missing): median {body_stats['char_median']:.0f} chars "
        f"({body_stats['word_median']:.0f} words), range {body_stats['char_min']}–{body_stats['char_max']} chars."
    )
    print(
        f"- Exact duplicates (non-missing): {subj_dups['duplicate_rows']:,} extra duplicate rows in 'subject' "
        f"({subj_dups['unique_duplicated_values']:,} repeated values); "
        f"{body_dups['duplicate_rows']:,} extra duplicate rows in 'body' "
        f"({body_dups['unique_duplicated_values']:,} repeated values)."
    )


if __name__ == "__main__":
    main()
