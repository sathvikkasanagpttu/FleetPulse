from rest_framework import serializers

from .models import Expense, Vehicle


class VehicleSerializer(serializers.ModelSerializer):
    driver_name = serializers.CharField(source="current_driver.full_name", read_only=True, default=None)
    driver_code = serializers.CharField(source="current_driver.driver_code", read_only=True, default=None)
    km_since_last_service = serializers.FloatField(read_only=True)
    vehicle_age_years = serializers.IntegerField(read_only=True)
    compliance_warning = serializers.BooleanField(read_only=True)
    latest_risk = serializers.SerializerMethodField()

    class Meta:
        model = Vehicle
        fields = [
            "id",
            "vehicle_code",
            "registration_number",
            "vehicle_type",
            "manufacturer",
            "model_name",
            "year",
            "fuel_type",
            "fuel_capacity_liters",
            "tank_level_pct",
            "capacity_kg",
            "status",
            "current_driver",
            "driver_name",
            "driver_code",
            "total_distance_km",
            "insurance_expiry",
            "registration_expiry",
            "last_service_date",
            "last_service_km",
            "km_since_last_service",
            "vehicle_age_years",
            "compliance_warning",
            "engine_temp_c",
            "battery_health_pct",
            "historical_breakdowns",
            "latest_latitude",
            "latest_longitude",
            "latest_speed_kmh",
            "latest_heading",
            "last_seen_at",
            "latest_risk",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_latest_risk(self, obj):
        pred = obj.maintenance_predictions.order_by("-predicted_at").first()
        if not pred:
            return None
        return {
            "risk_level": pred.risk_level,
            "risk_score": pred.risk_score,
            "recommendation": pred.recommendation,
            "predicted_at": pred.predicted_at,
        }


class ExpenseSerializer(serializers.ModelSerializer):
    vehicle_code = serializers.CharField(source="vehicle.vehicle_code", read_only=True)

    class Meta:
        model = Expense
        fields = [
            "id",
            "vehicle",
            "vehicle_code",
            "expense_type",
            "amount",
            "description",
            "incurred_at",
            "created_at",
        ]
