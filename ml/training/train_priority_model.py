import json
from pathlib import Path
import re

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ML_DIR = Path(__file__).resolve().parent.parent
TRAIN_PATH = ML_DIR / "data" / "processed" / "train.csv"
VAL_PATH = ML_DIR / "data" / "processed" / "validation.csv"
OUTPUT_ARTIFACT_PATH = ML_DIR / "artifacts" / "priority_tfidf_linear_svc.joblib"
OUTPUT_RESULTS_PATH = ML_DIR / "evaluation" / "priority_results.json"

RANDOM_STATE = 42
LABEL_ORDER = ["low", "medium", "high"]
TFIDF_PARAMS = {
    "ngram_range": (1, 2),
    "min_df": 2,
    "sublinear_tf": True,
}


def normalize_text(text: str) -> str:
    """Normalize whitespace consistently with preprocessing and inference."""
    return re.sub(r"\s+", " ", str(text)).strip()


def load_split(csv_path: Path) -> tuple[pd.Series, pd.Series]:
    """Load only text inputs and priority targets (excluding queue/language/row_id)."""
    df = pd.read_csv(csv_path)

    for col in ("text", "priority"):
        if col not in df.columns:
            raise ValueError(f"Required column '{col}' missing in {csv_path}.")
        if df[col].isna().any():
            raise ValueError(f"Missing '{col}' values found in {csv_path}.")

    X = df["text"].astype(str).map(normalize_text)
    y = df["priority"].astype(str).str.strip().str.lower()

    if X.eq("").any():
        raise ValueError(f"Empty normalized text found in {csv_path}.")

    unexpected_labels = sorted(set(y.unique()) - set(LABEL_ORDER))
    if unexpected_labels:
        raise ValueError(f"Unexpected priority labels in {csv_path}: {unexpected_labels}")

    return X, y


def build_pipeline(class_weight: str | None) -> Pipeline:
    """Build a TF-IDF + LinearSVC pipeline for priority classification."""
    return Pipeline(
        steps=[
            ("tfidf", TfidfVectorizer(**TFIDF_PARAMS)),
            (
                "classifier",
                LinearSVC(
                    class_weight=class_weight,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


def evaluate_candidate(
    name: str,
    pipeline: Pipeline,
    X_val: pd.Series,
    y_val: pd.Series,
) -> dict:
    """Evaluate a fitted pipeline strictly on the validation split."""
    y_pred = pipeline.predict(X_val)

    accuracy = float(accuracy_score(y_val, y_pred))
    macro_precision = float(
        precision_score(y_val, y_pred, average="macro", zero_division=0)
    )
    macro_recall = float(recall_score(y_val, y_pred, average="macro", zero_division=0))
    macro_f1 = float(f1_score(y_val, y_pred, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_val, y_pred, average="weighted", zero_division=0))
    report_dict = classification_report(
        y_val,
        y_pred,
        labels=LABEL_ORDER,
        output_dict=True,
        zero_division=0,
    )
    report_text = classification_report(
        y_val,
        y_pred,
        labels=LABEL_ORDER,
        zero_division=0,
    )
    cm = confusion_matrix(y_val, y_pred, labels=LABEL_ORDER)

    print(f"\n{'=' * 72}")
    print(f"Validation Results — {name}")
    print("=" * 72)
    print(f"Accuracy        : {accuracy:.4f}")
    print(f"Macro Precision : {macro_precision:.4f}")
    print(f"Macro Recall    : {macro_recall:.4f}")
    print(f"Macro F1        : {macro_f1:.4f}  (primary selection metric)")
    print(f"Weighted F1     : {weighted_f1:.4f}")
    print("\nClassification Report:")
    print(report_text)
    print(f"Confusion Matrix (rows=true, cols=pred, order={LABEL_ORDER}):")
    print(cm)

    return {
        "accuracy": round(accuracy, 4),
        "macro_precision": round(macro_precision, 4),
        "macro_recall": round(macro_recall, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "classification_report": report_dict,
        "confusion_matrix": {
            "labels": LABEL_ORDER,
            "matrix": cm.tolist(),
        },
    }


def distribution_dict(labels: pd.Series) -> dict[str, dict[str, float | int]]:
    counts = labels.value_counts().reindex(LABEL_ORDER, fill_value=0)
    total = len(labels)
    return {
        label: {
            "count": int(counts[label]),
            "percentage": round(float(counts[label]) / total * 100, 2),
        }
        for label in LABEL_ORDER
    }


def main() -> None:
    print(f"Loading train split     : {TRAIN_PATH}")
    X_train, y_train = load_split(TRAIN_PATH)
    print(f"Loading validation split: {VAL_PATH}")
    X_val, y_val = load_split(VAL_PATH)

    train_dist = distribution_dict(y_train)
    val_dist = distribution_dict(y_val)

    print(f"\nTrain samples     : {len(X_train):,}")
    print(f"Validation samples: {len(X_val):,}")
    print(f"Train distribution: {train_dist}")
    print(f"Val distribution  : {val_dist}")

    candidates = [
        ("priority_tfidf_linear_svc_unbalanced", None),
        ("priority_tfidf_linear_svc_balanced", "balanced"),
    ]

    fitted_models: dict[str, Pipeline] = {}
    results: dict[str, dict] = {}
    candidate_params: dict[str, dict] = {}

    for name, class_weight in candidates:
        print(f"\nTraining '{name}' on training split only...")
        pipeline = build_pipeline(class_weight=class_weight)
        pipeline.fit(X_train, y_train)
        fitted_models[name] = pipeline
        results[name] = evaluate_candidate(name, pipeline, X_val, y_val)
        candidate_params[name] = {
            "tfidf": {
                "ngram_range": list(TFIDF_PARAMS["ngram_range"]),
                "min_df": TFIDF_PARAMS["min_df"],
                "sublinear_tf": TFIDF_PARAMS["sublinear_tf"],
            },
            "classifier": {
                "type": "LinearSVC",
                "class_weight": class_weight,
                "random_state": RANDOM_STATE,
            },
        }

    # Select strictly using validation Macro F1 (tie-break: Weighted F1, Accuracy).
    selected_name = max(
        results,
        key=lambda n: (
            results[n]["macro_f1"],
            results[n]["weighted_f1"],
            results[n]["accuracy"],
        ),
    )
    selected_pipeline = fitted_models[selected_name]
    selected_metrics = results[selected_name]

    OUTPUT_ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(selected_pipeline, OUTPUT_ARTIFACT_PATH)

    OUTPUT_RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "task": "priority_prediction",
        "input_column": "text",
        "target_column": "priority",
        "labels": LABEL_ORDER,
        "excluded_columns": ["row_id", "queue", "language", "answer"],
        "selection_metric": "macro_f1",
        "random_state": RANDOM_STATE,
        "train_samples": int(len(X_train)),
        "validation_samples": int(len(X_val)),
        "test_set_used": False,
        "label_distribution": {
            "train": train_dist,
            "validation": val_dist,
        },
        "candidates": results,
        "candidate_params": candidate_params,
        "selected_model": {
            "name": selected_name,
            "params": candidate_params[selected_name],
            "metrics": selected_metrics,
        },
        "artifact_path": "ml/artifacts/priority_tfidf_linear_svc.joblib",
    }
    OUTPUT_RESULTS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"\n{'=' * 72}")
    print("Priority Model Selection Summary (Validation Split)")
    print("=" * 72)
    print(f"Selected model: {selected_name}")
    print(f"Accuracy      : {selected_metrics['accuracy']:.4f}")
    print(f"Macro F1      : {selected_metrics['macro_f1']:.4f}")
    print(f"Weighted F1   : {selected_metrics['weighted_f1']:.4f}")
    print(f"Saved artifact: {OUTPUT_ARTIFACT_PATH}")
    print(f"Saved metrics : {OUTPUT_RESULTS_PATH}")


if __name__ == "__main__":
    main()
