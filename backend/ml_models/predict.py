"""Inference helper for Predictive Vehicle Maintenance."""
import json
from functools import lru_cache

import joblib
import pandas as pd

from .train_model import FEATURE_COLUMNS, MODEL_VERSION, get_paths, train_and_evaluate


@lru_cache(maxsize=1)
def _load_pipeline():
    paths = get_paths()
    if not paths["model"].exists():
        train_and_evaluate()
    return joblib.load(paths["model"])


def get_model_metrics() -> dict:
    paths = get_paths()
    if not paths["metrics"].exists():
        return train_and_evaluate()
    return json.loads(paths["metrics"].read_text())


def reload_model():
    _load_pipeline.cache_clear()
    return _load_pipeline()


def predict_maintenance_risk(features: dict) -> dict:
    pipeline = _load_pipeline()
    row = {col: float(features.get(col, 0.0)) for col in FEATURE_COLUMNS}
    df = pd.DataFrame([row], columns=FEATURE_COLUMNS)

    proba_arr = pipeline.predict_proba(df)[0]
    classes = list(pipeline.classes_)
    probs = {cls: round(float(p), 4) for cls, p in zip(classes, proba_arr)}

    p_low = probs.get("LOW", 0.0)
    p_med = probs.get("MEDIUM", 0.0)
    p_high = probs.get("HIGH", 0.0)

    # Calibrated continuous risk score 0..100
    risk_score = round(min(99.0, max(1.0, (p_med * 52.0 + p_high * 100.0))), 1)
    predicted_class = str(pipeline.predict(df)[0])
    confidence = round(max(p_low, p_med, p_high) * 100.0, 1)

    factors = []
    if row["km_since_last_service"] >= 14000:
        factors.append(f"Overdue distance since last service ({row['km_since_last_service']:.0f} km)")
    elif row["km_since_last_service"] >= 10000:
        factors.append(f"Approaching service interval ({row['km_since_last_service']:.0f} km)")
    if row["engine_temp_c"] >= 100.0:
        factors.append(f"Elevated engine temperature ({row['engine_temp_c']:.1f}°C)")
    if row["battery_health_pct"] <= 60.0:
        factors.append(f"Degraded battery health ({row['battery_health_pct']:.0f}%)")
    if row["historical_breakdowns"] >= 2:
        factors.append(f"Prior breakdown history ({int(row['historical_breakdowns'])} incidents)")
    if row["days_since_last_service"] >= 180:
        factors.append(f"Extended days since service ({int(row['days_since_last_service'])} days)")
    if not factors:
        factors.append("All monitored telemetry & service intervals within nominal range")

    if predicted_class == "HIGH":
        recommendation = "Schedule immediate preventive inspection and component check before next dispatch."
    elif predicted_class == "MEDIUM":
        recommendation = "Plan preventive maintenance within the next 7 days or 1,500 km."
    else:
        recommendation = "Vehicle healthy. Continue standard scheduled service intervals."

    return {
        "risk_level": predicted_class,
        "risk_score": risk_score,
        "confidence": confidence,
        "probabilities": probs,
        "feature_snapshot": row,
        "top_factors": factors,
        "recommendation": recommendation,
        "model_version": MODEL_VERSION,
        "prediction_status": "completed",
    }
