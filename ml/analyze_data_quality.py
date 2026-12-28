from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ML_DIR = Path(__file__).resolve().parent
DATA_PATH = ML_DIR / "data" / "customer_support_tickets.csv"
OUTPUT_DIR = ML_DIR / "evaluation"


def print_heading(title: str) -> None:
    """Print a clear section heading to the console."""
    print(f"\n{'=' * 65}")
    print(title)
    print("=" * 65)


def load_dataset(csv_path: Path) -> pd.DataFrame:
    """Load the CSV dataset without modifying the original file."""
    return pd.read_csv(csv_path)


def build_distribution_table(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Return counts and percentages for every category in a column."""
    counts = df[column].value_counts(dropna=False)
    percentages = (counts / len(df) * 100).round(2)
    return pd.DataFrame({"count": counts, "percentage": percentages})


def print_distribution(df: pd.DataFrame, column: str, title: str) -> pd.DataFrame:
    """Compute and print a formatted distribution table for a column."""
    print_heading(title)
    table = build_distribution_table(df, column)
    formatted = table.copy()
    formatted["percentage"] = formatted["percentage"].map(lambda value: f"{value:.2f}%")
    print(formatted.to_string())
    return table


def calculate_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate missing-value counts and percentages for every column."""
    missing_counts = df.isna().sum()
    missing_percentages = (missing_counts / len(df) * 100).round(2)
    return pd.DataFrame(
        {
            "missing_count": missing_counts,
            "missing_percentage": missing_percentages,
        }
    )


def save_bar_chart(
    distribution: pd.DataFrame,
    title: str,
    xlabel: str,
    ylabel: str,
    output_path: Path,
    horizontal: bool = False,
    color: str = "#2563EB",
) -> None:
    """Create and save a readable bar chart with count and percentage labels."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plot_data = distribution.sort_values("count", ascending=horizontal)
    labels = [str(label) for label in plot_data.index]
    counts = plot_data["count"].values
    percentages = plot_data["percentage"].values

    fig, ax = plt.subplots(figsize=(10, 6) if horizontal else (8, 5))

    if horizontal:
        bars = ax.barh(labels, counts, color=color)
        max_count = max(counts) if len(counts) else 1
        ax.set_xlim(0, max_count * 1.22)
        for bar, count, pct in zip(bars, counts, percentages):
            ax.text(
                bar.get_width() + max_count * 0.015,
                bar.get_y() + bar.get_height() / 2,
                f"{count:,} ({pct:.2f}%)",
                va="center",
                ha="left",
                fontsize=9,
            )
    else:
        bars = ax.bar(labels, counts, color=color)
        max_count = max(counts) if len(counts) else 1
        ax.set_ylim(0, max_count * 1.15)
        for bar, count, pct in zip(bars, counts, percentages):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + max_count * 0.015,
                f"{count:,}\n({pct:.2f}%)",
                va="bottom",
                ha="center",
                fontsize=9,
            )

    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel(xlabel, fontsize=10)
    ax.set_ylabel(ylabel, fontsize=10)
    ax.grid(axis="x" if horizontal else "y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def print_summary(
    df: pd.DataFrame,
    queue_dist: pd.DataFrame,
    priority_dist: pd.DataFrame,
    language_dist: pd.DataFrame,
    missing_df: pd.DataFrame,
) -> None:
    """Print a short, objective summary of the data quality findings."""
    print_heading("Objective Summary of Findings")

    top_queue = queue_dist.index[0]
    top_queue_count = int(queue_dist.iloc[0]["count"])
    top_queue_pct = queue_dist.iloc[0]["percentage"]

    bottom_queue = queue_dist.index[-1]
    bottom_queue_count = int(queue_dist.iloc[-1]["count"])
    bottom_queue_pct = queue_dist.iloc[-1]["percentage"]
    queue_ratio = top_queue_count / bottom_queue_count if bottom_queue_count else 0

    top_priority = priority_dist.index[0]
    top_priority_pct = priority_dist.iloc[0]["percentage"]
    bottom_priority = priority_dist.index[-1]
    bottom_priority_pct = priority_dist.iloc[-1]["percentage"]

    num_languages = len(language_dist)
    top_lang = language_dist.index[0]
    top_lang_pct = language_dist.iloc[0]["percentage"]

    cols_with_missing = missing_df[missing_df["missing_count"] > 0]
    high_missing = cols_with_missing[cols_with_missing["missing_percentage"] >= 20]
    target_missing = int(
        df[["queue", "priority", "language"]].isna().sum().sum()
    )

    print(f"- Dataset size: {len(df):,} rows and {len(df.columns)} columns.")
    print(
        f"- Queue balance: {len(queue_dist)} categories ranging from "
        f"'{top_queue}' ({top_queue_count:,}, {top_queue_pct:.2f}%) to "
        f"'{bottom_queue}' ({bottom_queue_count:,}, {bottom_queue_pct:.2f}%), "
        f"a {queue_ratio:.1f}x ratio between largest and smallest class."
    )
    print(
        f"- Priority balance: {len(priority_dist)} categories; "
        f"'{top_priority}' is the largest ({top_priority_pct:.2f}%) and "
        f"'{bottom_priority}' is the smallest ({bottom_priority_pct:.2f}%)."
    )
    print(
        f"- Languages: {num_languages} unique language(s) present; "
        f"'{top_lang}' accounts for {top_lang_pct:.2f}% of tickets."
    )
    print(
        f"- Missing values: {target_missing} missing values in "
        f"queue/priority/language; {len(cols_with_missing)} of {len(df.columns)} "
        f"columns contain missing values overall."
    )
    if not high_missing.empty:
        names = ", ".join(
            f"{col} ({row['missing_percentage']:.2f}%)"
            for col, row in high_missing.iterrows()
        )
        print(f"- Columns with >=20% missing values: {names}.")


def main() -> None:
    df = load_dataset(DATA_PATH)
    print(f"Loaded {len(df):,} rows and {len(df.columns)} columns from {DATA_PATH}")

    queue_dist = print_distribution(df, "queue", "1. Queue Distribution")
    priority_dist = print_distribution(df, "priority", "2. Priority Distribution")
    language_dist = print_distribution(df, "language", "3. Language Distribution")

    print_heading("4. Missing-Value Percentages by Column")
    missing_df = calculate_missing_values(df)
    formatted_missing = missing_df.copy()
    formatted_missing["missing_percentage"] = formatted_missing[
        "missing_percentage"
    ].map(lambda value: f"{value:.2f}%")
    print(formatted_missing.to_string())

    queue_chart = OUTPUT_DIR / "queue_distribution.png"
    priority_chart = OUTPUT_DIR / "priority_distribution.png"
    language_chart = OUTPUT_DIR / "language_distribution.png"

    save_bar_chart(
        queue_dist,
        title="Customer Support Ticket Distribution by Queue",
        xlabel="Number of Tickets",
        ylabel="Queue",
        output_path=queue_chart,
        horizontal=True,
        color="#2563EB",
    )
    save_bar_chart(
        priority_dist,
        title="Customer Support Ticket Distribution by Priority",
        xlabel="Priority",
        ylabel="Number of Tickets",
        output_path=priority_chart,
        horizontal=False,
        color="#0D9488",
    )
    save_bar_chart(
        language_dist,
        title="Customer Support Ticket Distribution by Language",
        xlabel="Language",
        ylabel="Number of Tickets",
        output_path=language_chart,
        horizontal=False,
        color="#7C3AED",
    )

    print_heading("5. Saved Charts")
    for path in (queue_chart, priority_chart, language_chart):
        print(f"- {path}")

    print_summary(df, queue_dist, priority_dist, language_dist, missing_df)


if __name__ == "__main__":
    main()
