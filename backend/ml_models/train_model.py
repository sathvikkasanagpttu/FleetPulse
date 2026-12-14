"""Train and evaluate the Random Forest Predictive Maintenance classifier."""
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .generate_dataset import generate_maintenance_dataset

FEATURE_COLUMNS = [
    "vehicle_age_years",
    "total_distance_km",
    "km_since_last_service",
    "days_since_last_service",
    "historical_breakdowns",
    "engine_temp_c",
    "battery_health_pct",
    "previous_maintenance_cost",
]
TARGET_COLUMN = "risk_label"
MODEL_VERSION = "rf-v1.0"


def get_paths():
    ml_dir = Path(__file__).resolve().parent
    project_root = ml_dir.parent.parent
    dataset_path = project_root / "dataset" / "vehicle_maintenance_history.csv"
    saved_dir = ml_dir / "saved_models"
    saved_dir.mkdir(parents=True, exist_ok=True)
    return {
        "dataset": dataset_path,
        "model": saved_dir / "maintenance_rf.joblib",
        "metrics": saved_dir / "model_metrics.json",
    }


def train_and_evaluate(force_regenerate_data: bool = False) -> dict:
    paths = get_paths()
    if force_regenerate_data or not paths["dataset"].exists():
        generate_maintenance_dataset(paths["dataset"])

    df = pd.read_csv(paths["dataset"])
    X = df[FEATURE_COLUMNS]
    y = df[TARGET_COLUMN]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    pipeline = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            (
                "rf",
                RandomForestClassifier(
                    n_estimators=180,
                    max_depth=12,
                    min_samples_split=4,
                    class_weight="balanced",
                    random_state=42,
                    n_jobs=1,
                ),
            ),
        ]
    )
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    acc = round(float(accuracy_score(y_test, y_pred)), 4)
    f1_weighted = round(float(f1_score(y_test, y_pred, average="weighted")), 4)
    cv_scores = cross_val_score(pipeline, X, y, cv=5, scoring="accuracy")
    cv_mean = round(float(cv_scores.mean()), 4)

    labels = ["LOW", "MEDIUM", "HIGH"]
    cm = confusion_matrix(y_test, y_pred, labels=labels).tolist()
    report = classification_report(y_test, y_pred, labels=labels, output_dict=True)

    rf_est = pipeline.named_steps["rf"]
    importances = sorted(
        [
            {"feature": col, "importance": round(float(imp), 4)}
            for col, imp in zip(FEATURE_COLUMNS, rf_est.feature_importances_)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )

    metrics = {
        "model_name": "RandomForestClassifier",
        "model_version": MODEL_VERSION,
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "accuracy": acc,
        "f1_weighted": f1_weighted,
        "cv_5fold_accuracy": cv_mean,
        "class_distribution": {k: int(v) for k, v in y.value_counts().to_dict().items()},
        "labels": labels,
        "confusion_matrix": cm,
        "classification_report": report,
        "feature_importances": importances,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    joblib.dump(pipeline, paths["model"])
    paths["metrics"].write_text(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    result = train_and_evaluate(force_regenerate_data=True)
    print(f"Trained RandomForest model: accuracy={result['accuracy']}, cv={result['cv_5fold_accuracy']}")
