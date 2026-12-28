import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score,
)
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ML_DIR = Path(__file__).resolve().parent.parent
TRAIN_PATH = ML_DIR / "data" / "processed" / "train.csv"
VAL_PATH = ML_DIR / "data" / "processed" / "validation.csv"
BASELINE_RESULTS_PATH = ML_DIR / "evaluation" / "baseline_results.json"
OUTPUT_RESULTS_PATH = ML_DIR / "evaluation" / "balanced_baseline_results.json"
OUTPUT_ARTIFACT_PATH = ML_DIR / "artifacts" / "queue_tfidf_linear_svc_balanced.joblib"

RANDOM_STATE = 42
MODEL_NAME = "tfidf_linear_svc_balanced"
REFERENCE_MODEL_NAME = "tfidf_linear_svc"


def load_split(csv_path: Path) -> tuple[pd.Series, pd.Series]:
    """Load text inputs and queue labels from a processed split CSV."""
    df = pd.read_csv(csv_path)

    if df["text"].isna().any() or df["queue"].isna().any():
        raise ValueError(f"Missing 'text' or 'queue' values found in {csv_path}.")

    return df["text"].astype(str), df["queue"].astype(str)


def build_balanced_pipeline(random_state: int = RANDOM_STATE) -> Pipeline:
    """Build a TF-IDF + balanced LinearSVC pipeline.

    TF-IDF settings match the existing unbalanced LinearSVC baseline so
    this experiment isolates the effect of class_weight='balanced'.
    English-only stop words are omitted because tickets are bilingual (en/de).
    """
    return Pipeline(
        steps=[
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=2,
                    sublinear_tf=True,
                ),
            ),
            (
                "classifier",
                LinearSVC(
                    class_weight="balanced",
                    random_state=random_state,
                ),
            ),
        ]
    )


def evaluate_model(
    pipeline: Pipeline,
    X_val: pd.Series,
    y_val: pd.Series,
) -> dict:
    """Evaluate the pipeline on validation data and return metrics."""
    y_pred = pipeline.predict(X_val)

    accuracy = float(accuracy_score(y_val, y_pred))
    macro_f1 = float(f1_score(y_val, y_pred, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_val, y_pred, average="weighted", zero_division=0))
    report_dict = classification_report(
        y_val, y_pred, output_dict=True, zero_division=0
    )
    report_text = classification_report(y_val, y_pred, zero_division=0)

    print(f"\n{'=' * 72}")
    print(f"Validation Results — {MODEL_NAME}")
    print("=" * 72)
    print(f"Accuracy   : {accuracy:.4f}")
    print(f"Macro F1   : {macro_f1:.4f}  (primary selection metric)")
    print(f"Weighted F1: {weighted_f1:.4f}")
    print("\nClassification Report (per-class precision, recall, F1):")
    print(report_text)

    return {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "classification_report": report_dict,
    }


def load_reference_metrics(results_path: Path, model_name: str) -> dict:
    """Read the existing unbalanced LinearSVC baseline metrics read-only."""
    data = json.loads(results_path.read_text(encoding="utf-8"))
    if model_name not in data.get("models", {}):
        raise KeyError(f"Model '{model_name}' not found in {results_path}.")
    return data["models"][model_name]


def build_comparison(balanced_metrics: dict, reference_metrics: dict) -> dict:
    """Compute overall and per-class metric deltas vs. unbalanced LinearSVC."""
    overall_deltas = {
        metric: round(balanced_metrics[metric] - reference_metrics[metric], 4)
        for metric in ("accuracy", "macro_f1", "weighted_f1")
    }

    bal_report = balanced_metrics["classification_report"]
    ref_report = reference_metrics["classification_report"]
    summary_keys = {"accuracy", "macro avg", "weighted avg"}
    classes = sorted(key for key in bal_report if key not in summary_keys)

    per_class_deltas: dict[str, dict[str, float]] = {}
    for cls in classes:
        per_class_deltas[cls] = {
            "precision_delta": round(
                bal_report[cls]["precision"] - ref_report[cls]["precision"], 4
            ),
            "recall_delta": round(
                bal_report[cls]["recall"] - ref_report[cls]["recall"], 4
            ),
            "f1_delta": round(
                bal_report[cls]["f1-score"] - ref_report[cls]["f1-score"], 4
            ),
        }

    better_by_macro_f1 = (
        MODEL_NAME
        if balanced_metrics["macro_f1"] > reference_metrics["macro_f1"]
        else REFERENCE_MODEL_NAME
        if balanced_metrics["macro_f1"] < reference_metrics["macro_f1"]
        else "tie"
    )

    return {
        "reference_model": REFERENCE_MODEL_NAME,
        "overall_reference": {
            "accuracy": reference_metrics["accuracy"],
            "macro_f1": reference_metrics["macro_f1"],
            "weighted_f1": reference_metrics["weighted_f1"],
        },
        "overall_balanced": {
            "accuracy": balanced_metrics["accuracy"],
            "macro_f1": balanced_metrics["macro_f1"],
            "weighted_f1": balanced_metrics["weighted_f1"],
        },
        "deltas_balanced_minus_unbalanced": overall_deltas,
        "per_class_deltas": per_class_deltas,
        "better_model_by_macro_f1": better_by_macro_f1,
    }


def print_comparison(comparison: dict) -> None:
    """Print a side-by-side comparison of unbalanced vs balanced LinearSVC."""
    ref = comparison["overall_reference"]
    bal = comparison["overall_balanced"]
    deltas = comparison["deltas_balanced_minus_unbalanced"]

    print(f"\n{'=' * 72}")
    print("Comparison vs. Unbalanced LinearSVC Baseline (Validation Split)")
    print("=" * 72)
    print(f"{'Metric':<16} {'Unbalanced':>12} {'Balanced':>12} {'Delta':>12}")
    print("-" * 72)
    for metric, label in (
        ("accuracy", "Accuracy"),
        ("macro_f1", "Macro F1"),
        ("weighted_f1", "Weighted F1"),
    ):
        print(
            f"{label:<16} {ref[metric]:>12.4f} {bal[metric]:>12.4f} {deltas[metric]:>+12.4f}"
        )

    print("\nPer-Class Deltas (Balanced - Unbalanced):")
    print(f"{'Queue':<34} {'dPrec':>8} {'dRecall':>9} {'dF1':>8}")
    print("-" * 72)
    for cls, diff in comparison["per_class_deltas"].items():
        print(
            f"{cls:<34} "
            f"{diff['precision_delta']:>+8.4f} "
            f"{diff['recall_delta']:>+9.4f} "
            f"{diff['f1_delta']:>+8.4f}"
        )

    print(f"\nBetter model by Macro F1: {comparison['better_model_by_macro_f1']}")


def main() -> None:
    # Load ONLY training and validation splits (test.csv is never touched).
    print(f"Loading train split     : {TRAIN_PATH}")
    X_train, y_train = load_split(TRAIN_PATH)
    print(f"Loading validation split: {VAL_PATH}")
    X_val, y_val = load_split(VAL_PATH)

    print(f"Train samples     : {len(X_train):,}")
    print(f"Validation samples: {len(X_val):,}")

    # Fit strictly on training data so TF-IDF never sees validation text.
    print(f"\nTraining '{MODEL_NAME}' on training split only...")
    pipeline = build_balanced_pipeline(random_state=RANDOM_STATE)
    pipeline.fit(X_train, y_train)

    balanced_metrics = evaluate_model(pipeline, X_val, y_val)

    # Read existing unbalanced baseline results without overwriting anything.
    reference_metrics = load_reference_metrics(
        BASELINE_RESULTS_PATH, REFERENCE_MODEL_NAME
    )
    comparison = build_comparison(balanced_metrics, reference_metrics)
    print_comparison(comparison)

    # Save new model artifact and evaluation results to dedicated paths.
    OUTPUT_ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, OUTPUT_ARTIFACT_PATH)

    OUTPUT_RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "task": "queue_classification_balanced_baseline",
        "model_name": MODEL_NAME,
        "target_column": "queue",
        "input_column": "text",
        "selection_metric": "macro_f1",
        "random_state": RANDOM_STATE,
        "tfidf_params": {
            "ngram_range": [1, 2],
            "min_df": 2,
            "sublinear_tf": True,
        },
        "classifier_params": {
            "class_weight": "balanced",
            "random_state": RANDOM_STATE,
        },
        "train_samples": int(len(X_train)),
        "validation_samples": int(len(X_val)),
        "test_set_used": False,
        "metrics": balanced_metrics,
        "comparison_vs_unbalanced_linear_svc": comparison,
        "artifact_path": str(OUTPUT_ARTIFACT_PATH),
    }
    OUTPUT_RESULTS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"\nSaved balanced model artifact  : {OUTPUT_ARTIFACT_PATH}")
    print(f"Saved balanced evaluation JSON : {OUTPUT_RESULTS_PATH}")


if __name__ == "__main__":
    main()
