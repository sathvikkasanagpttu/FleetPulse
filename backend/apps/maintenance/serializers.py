from rest_framework import serializers

from .models import MaintenancePrediction, MaintenanceRecord


class MaintenanceRecordSerializer(serializers.ModelSerializer):
    vehicle_code = serializers.CharField(source="vehicle.vehicle_code", read_only=True)
    registration_number = serializers.CharField(source="vehicle.registration_number", read_only=True)

    class Meta:
        model = MaintenanceRecord
        fields = "__all__"


class MaintenancePredictionSerializer(serializers.ModelSerializer):
    vehicle_code = serializers.CharField(source="vehicle.vehicle_code", read_only=True)
    registration_number = serializers.CharField(source="vehicle.registration_number", read_only=True)
    model_name = serializers.CharField(source="vehicle.model_name", read_only=True)

    class Meta:
        model = MaintenancePrediction
        fields = [
            "id",
            "vehicle",
            "vehicle_code",
            "registration_number",
            "model_name",
            "risk_level",
            "risk_score",
            "confidence",
            "probabilities",
            "feature_snapshot",
            "top_factors",
            "recommendation",
            "model_version",
            "predicted_at",
        ]
