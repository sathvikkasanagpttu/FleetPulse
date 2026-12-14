"""Generate a realistic historical vehicle maintenance dataset for ML training."""
from pathlib import Path
import numpy as np
import pandas as pd


def generate_maintenance_dataset(output_path: Path | None = None, n_samples: int = 1500, seed: int = 42) -> Path:
    rng = np.random.default_rng(seed)
    if output_path is None:
        output_path = Path(__file__).resolve().parent.parent.parent / "dataset" / "vehicle_maintenance_history.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    vehicle_age_years = rng.integers(0, 12, size=n_samples)
    total_distance_km = rng.uniform(5000, 260000, size=n_samples).round(1)
    km_since_last_service = rng.uniform(300, 32000, size=n_samples).round(1)
    days_since_last_service = rng.integers(5, 365, size=n_samples)
    historical_breakdowns = rng.poisson(lam=0.9 + 0.18 * vehicle_age_years, size=n_samples)
    engine_temp_c = rng.normal(loc=89.0, scale=7.5, size=n_samples).clip(72.0, 118.0).round(1)
    battery_health_pct = rng.normal(loc=82.0 - 2.0 * vehicle_age_years, scale=12.0, size=n_samples).clip(22.0, 100.0).round(1)
    previous_maintenance_cost = (
        4000
        + 1200 * historical_breakdowns
        + 0.08 * total_distance_km
        + rng.normal(0, 3500, size=n_samples)
    ).clip(1500, 95000).round(2)

    # Underlying wear risk latent score + stochastic sensor noise
    latent_risk = (
        0.0022 * km_since_last_service
        + 0.085 * days_since_last_service
        + 1.35 * np.maximum(0, engine_temp_c - 92.0)
        + 0.75 * np.maximum(0, 75.0 - battery_health_pct)
        + 5.5 * historical_breakdowns
        + 1.4 * vehicle_age_years
        + 0.00008 * total_distance_km
        + rng.normal(0, 5.5, size=n_samples)
    )

    risk_label = np.where(
        latent_risk >= 62.0,
        "HIGH",
        np.where(latent_risk >= 36.0, "MEDIUM", "LOW"),
    )

    df = pd.DataFrame(
        {
            "vehicle_age_years": vehicle_age_years,
            "total_distance_km": total_distance_km,
            "km_since_last_service": km_since_last_service,
            "days_since_last_service": days_since_last_service,
            "historical_breakdowns": historical_breakdowns,
            "engine_temp_c": engine_temp_c,
            "battery_health_pct": battery_health_pct,
            "previous_maintenance_cost": previous_maintenance_cost,
            "risk_label": risk_label,
        }
    )
    df.to_csv(output_path, index=False)
    return output_path


if __name__ == "__main__":
    path = generate_maintenance_dataset()
    print(f"Dataset generated at {path}")
