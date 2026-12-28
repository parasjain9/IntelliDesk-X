import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

ML_DIR = Path(__file__).resolve().parent.parent
RAW_DATA_PATH = ML_DIR / "data" / "customer_support_tickets.csv"
TRAIN_SPLIT_PATH = ML_DIR / "data" / "processed" / "train.csv"
VAL_SPLIT_PATH = ML_DIR / "data" / "processed" / "validation.csv"
TEST_SPLIT_PATH = ML_DIR / "data" / "processed" / "test.csv"

OUTPUT_DIR = ML_DIR / "artifacts" / "retrieval"
RECORDS_PATH = OUTPUT_DIR / "retrieval_records.json"
EMBEDDINGS_PATH = OUTPUT_DIR / "ticket_embeddings.npy"
METADATA_PATH = OUTPUT_DIR / "metadata.json"

DEFAULT_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"


def normalize_whitespace(value: object) -> str | None:
    """Return whitespace-normalized text, or None if missing/blank."""
    if pd.isna(value):
        return None
    cleaned = re.sub(r"\s+", " ", str(value)).strip()
    return cleaned or None


def combine_text(subject: str | None, body: str | None) -> str:
    """Combine subject and body consistently with dataset preprocessing."""
    if subject and body:
        return f"{subject} {body}"
    return subject or body or ""


def build_retrieval_corpus() -> tuple[list[dict], list[str], dict[str, int]]:
    """Construct a clean, leak-free retrieval corpus from train-split rows only."""
    if not RAW_DATA_PATH.exists():
        raise FileNotFoundError(f"Raw dataset not found: {RAW_DATA_PATH}")
    if not TRAIN_SPLIT_PATH.exists():
        raise FileNotFoundError(f"Train split not found: {TRAIN_SPLIT_PATH}")

    raw_df = pd.read_csv(RAW_DATA_PATH)
    train_df = pd.read_csv(TRAIN_SPLIT_PATH)

    if "row_id" not in train_df.columns:
        raise ValueError("Train split is missing required 'row_id' column.")

    train_ids = train_df["row_id"].astype(int).tolist()
    if len(train_ids) != len(set(train_ids)):
        raise ValueError("Duplicate row_id values detected in train split.")

    # Verify zero leakage from validation or test splits into the retrieval corpus.
    held_out_ids: set[int] = set()
    for split_path in (VAL_SPLIT_PATH, TEST_SPLIT_PATH):
        if split_path.exists():
            split_df = pd.read_csv(split_path, usecols=["row_id"])
            held_out_ids.update(split_df["row_id"].astype(int).tolist())

    overlap = set(train_ids).intersection(held_out_ids)
    if overlap:
        raise ValueError(
            f"Leakage detected: {len(overlap)} train row_id(s) overlap held-out splits."
        )

    records: list[dict] = []
    texts: list[str] = []
    skipped_empty = 0

    for row_id in train_ids:
        row = raw_df.iloc[row_id]
        subject = normalize_whitespace(row.get("subject"))
        body = normalize_whitespace(row.get("body"))
        combined = combine_text(subject, body)
        if not combined:
            skipped_empty += 1
            continue

        records.append(
            {
                "record_id": int(row_id),
                "subject": subject,
                "body": body,
                "queue": normalize_whitespace(row.get("queue")),
                "priority": normalize_whitespace(row.get("priority")),
                "language": normalize_whitespace(row.get("language")),
                "resolution": normalize_whitespace(row.get("answer")),
            }
        )
        texts.append(combined)

    stats = {
        "train_split_rows": len(train_ids),
        "corpus_records": len(records),
        "skipped_empty_text": skipped_empty,
        "records_with_resolution": sum(1 for r in records if r["resolution"] is not None),
        "held_out_overlap": len(overlap),
    }
    return records, texts, stats


def encode_corpus(
    texts: list[str],
    model_name: str,
    batch_size: int = 64,
) -> np.ndarray:
    """Encode corpus texts into L2-normalized float32 embeddings."""
    from sentence_transformers import SentenceTransformer

    print(f"Loading embedding model: {model_name}")
    model = SentenceTransformer(model_name)
    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )
    return np.asarray(embeddings, dtype=np.float32)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the IntelliDesk X similar-ticket retrieval corpus and embeddings."
    )
    parser.add_argument(
        "--model-name",
        default=DEFAULT_MODEL_NAME,
        help="Sentence Transformer model identifier.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=64,
        help="Batch size used during embedding encoding.",
    )
    parser.add_argument(
        "--records-only",
        action="store_true",
        help="Export cleaned retrieval_records.json without encoding embeddings.",
    )
    args = parser.parse_args()

    records, texts, stats = build_retrieval_corpus()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    RECORDS_PATH.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("Saved retrieval corpus:", RECORDS_PATH)
    print("Corpus stats:", json.dumps(stats, indent=2))

    if args.records_only:
        print("Skipping embedding generation (--records-only).")
        return

    embeddings = encode_corpus(texts, args.model_name, batch_size=args.batch_size)
    if embeddings.ndim != 2 or embeddings.shape[0] != len(records):
        raise ValueError(
            f"Embedding alignment mismatch: shape={embeddings.shape}, records={len(records)}"
        )

    np.save(EMBEDDINGS_PATH, embeddings)
    metadata = {
        "model_name": args.model_name,
        "corpus_size": len(records),
        "embedding_dim": int(embeddings.shape[1]),
        "dtype": str(embeddings.dtype),
        "normalized": True,
        "source_split": "ml/data/processed/train.csv",
        "held_out_splits_excluded": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "records_file": RECORDS_PATH.name,
        "embeddings_file": EMBEDDINGS_PATH.name,
    }
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print("Saved embeddings:", EMBEDDINGS_PATH, "shape=", embeddings.shape)
    print("Saved metadata  :", METADATA_PATH)


if __name__ == "__main__":
    main()
