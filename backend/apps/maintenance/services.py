"""Services connecting Vehicle telemetry & service history to the ML predictor."""
from datetime import date

from django.db.models import Sum

from apps.vehicles.models import Vehicle
from ml_models.predict import predict_maintenance_risk

from .models import MaintenancePrediction, MaintenanceRecord


def build_vehicle_features(vehicle: Vehicle, overrides: dict | None = None) -> dict:
    days_since_service = (
        (date.today() - vehicle.last_service_date).days
        if vehicle.last_service_date
        else 180
    )
    prev_cost = (
        MaintenanceRecord.objects.filter(vehicle=vehicle).aggregate(total=Sum("cost"))["total"]
        or 8000.0
    )
    features = {
        "vehicle_age_years": vehicle.vehicle_age_years,
        "total_distance_km": vehicle.total_distance_km,
        "km_since_last_service": vehicle.km_since_last_service,
        "days_since_last_service": max(0, days_since_service),
        "historical_breakdowns": vehicle.historical_breakdowns,
        "engine_temp_c": vehicle.engine_temp_c,
        "battery_health_pct": vehicle.battery_health_pct,
        "previous_maintenance_cost": float(prev_cost),
    }
    if overrides:
        for k, v in overrides.items():
            if v is not None and k in features:
                features[k] = float(v)
    return features


def evaluate_vehicle_maintenance(vehicle: Vehicle, overrides: dict | None = None) -> MaintenancePrediction:
    features = build_vehicle_features(vehicle, overrides=overrides)
    result = predict_maintenance_risk(features)
    return MaintenancePrediction.objects.create(
        vehicle=vehicle,
        risk_level=result["risk_level"],
        risk_score=result["risk_score"],
        confidence=result["confidence"],
        probabilities=result["probabilities"],
        feature_snapshot=result["feature_snapshot"],
        top_factors=result["top_factors"],
        recommendation=result["recommendation"],
        model_version=result["model_version"],
    )
