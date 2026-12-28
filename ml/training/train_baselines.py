import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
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
RESULTS_PATH = ML_DIR / "evaluation" / "baseline_results.json"
ARTIFACTS_DIR = ML_DIR / "artifacts"

RANDOM_STATE = 42


def load_split(csv_path: Path) -> tuple[pd.Series, pd.Series]:
    """Load text inputs and queue target labels from a processed split CSV."""
    df = pd.read_csv(csv_path)

    # Guard against accidental empty values without modifying the CSV file.
    if df["text"].isna().any() or df["queue"].isna().any():
        raise ValueError(f"Missing 'text' or 'queue' values found in {csv_path}.")

    return df["text"].astype(str), df["queue"].astype(str)


def build_pipelines(random_state: int = RANDOM_STATE) -> dict[str, Pipeline]:
    """Build two independent TF-IDF + linear classifier pipelines.

    Putting TfidfVectorizer inside each Pipeline guarantees that TF-IDF
    learns its vocabulary and IDF weights ONLY from training data when
    pipeline.fit(X_train, y_train) is called.

    We intentionally do not pass stop_words='english' because this dataset
    contains both English and German tickets.
    """
    logreg_pipeline = Pipeline(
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
                LogisticRegression(
                    max_iter=1000,
                    random_state=random_state,
                ),
            ),
        ]
    )

    linearsvc_pipeline = Pipeline(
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
                    random_state=random_state,
                ),
            ),
        ]
    )

    return {
        "tfidf_logistic_regression": logreg_pipeline,
        "tfidf_linear_svc": linearsvc_pipeline,
    }


def evaluate_model(
    name: str,
    pipeline: Pipeline,
    X_val: pd.Series,
    y_val: pd.Series,
) -> dict:
    """Evaluate a fitted pipeline on the validation split and return metrics."""
    y_pred = pipeline.predict(X_val)

    accuracy = float(accuracy_score(y_val, y_pred))
    macro_f1 = float(f1_score(y_val, y_pred, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_val, y_pred, average="weighted", zero_division=0))
    report_dict = classification_report(
        y_val, y_pred, output_dict=True, zero_division=0
    )
    report_text = classification_report(y_val, y_pred, zero_division=0)

    print(f"\n{'=' * 70}")
    print(f"Validation Results — {name}")
    print("=" * 70)
    print(f"Accuracy   : {accuracy:.4f}")
    print(f"Macro F1   : {macro_f1:.4f}  (primary selection metric)")
    print(f"Weighted F1: {weighted_f1:.4f}")
    print("\nClassification Report:")
    print(report_text)

    return {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "classification_report": report_dict,
    }


def select_best_model(results: dict[str, dict]) -> str:
    """Select the better model primarily by macro F1 (imbalanced classes).

    If two models tie on macro F1, break ties with weighted F1 and accuracy.
    """
    return max(
        results,
        key=lambda model_name: (
            results[model_name]["macro_f1"],
            results[model_name]["weighted_f1"],
            results[model_name]["accuracy"],
        ),
    )


def save_artifacts(
    pipelines: dict[str, Pipeline],
    artifacts_dir: Path,
) -> dict[str, str]:
    """Save each fitted pipeline to disk using joblib."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: dict[str, str] = {}

    for model_name, pipeline in pipelines.items():
        artifact_path = artifacts_dir / f"queue_{model_name}_baseline.joblib"
        joblib.dump(pipeline, artifact_path)
        saved_paths[model_name] = str(artifact_path)

    return saved_paths


def main() -> None:
    # Load ONLY training and validation splits (test.csv is intentionally untouched).
    print(f"Loading train split     : {TRAIN_PATH}")
    X_train, y_train = load_split(TRAIN_PATH)
    print(f"Loading validation split: {VAL_PATH}")
    X_val, y_val = load_split(VAL_PATH)

    print(f"Train samples     : {len(X_train):,}")
    print(f"Validation samples: {len(X_val):,}")
    print(f"Number of queues  : {y_train.nunique()}")

    pipelines = build_pipelines(random_state=RANDOM_STATE)
    evaluation_results: dict[str, dict] = {}

    # Fit each pipeline strictly on training data, then evaluate on validation data.
    for model_name, pipeline in pipelines.items():
        print(f"\nTraining '{model_name}' on training split only...")
        pipeline.fit(X_train, y_train)
        evaluation_results[model_name] = evaluate_model(
            model_name, pipeline, X_val, y_val
        )

    best_model_name = select_best_model(evaluation_results)
    saved_artifact_paths = save_artifacts(pipelines, ARTIFACTS_DIR)

    # Save structured metrics and comparison summary to JSON.
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "task": "queue_classification_baseline",
        "target_column": "queue",
        "input_column": "text",
        "selection_metric": "macro_f1",
        "random_state": RANDOM_STATE,
        "train_samples": int(len(X_train)),
        "validation_samples": int(len(X_val)),
        "test_set_used": False,
        "models": evaluation_results,
        "artifacts": saved_artifact_paths,
        "best_model": {
            "name": best_model_name,
            "macro_f1": evaluation_results[best_model_name]["macro_f1"],
            "weighted_f1": evaluation_results[best_model_name]["weighted_f1"],
            "accuracy": evaluation_results[best_model_name]["accuracy"],
        },
    }
    RESULTS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Print concise side-by-side comparison.
    print(f"\n{'=' * 70}")
    print("Model Comparison Summary (Validation Split)")
    print("=" * 70)
    print(f"{'Model':<30} {'Accuracy':>10} {'Macro F1':>10} {'Weighted F1':>12}")
    print("-" * 70)
    for model_name, metrics in evaluation_results.items():
        print(
            f"{model_name:<30} "
            f"{metrics['accuracy']:>10.4f} "
            f"{metrics['macro_f1']:>10.4f} "
            f"{metrics['weighted_f1']:>12.4f}"
        )

    best_metrics = evaluation_results[best_model_name]
    print(
        f"\nBest baseline model (by Macro F1): {best_model_name} "
        f"(macro_f1={best_metrics['macro_f1']:.4f}, "
        f"weighted_f1={best_metrics['weighted_f1']:.4f}, "
        f"accuracy={best_metrics['accuracy']:.4f})"
    )

    print(f"\nSaved evaluation results: {RESULTS_PATH}")
    print("Saved model artifacts:")
    for model_name, path in saved_artifact_paths.items():
        print(f"  - {model_name}: {path}")


if __name__ == "__main__":
    main()
