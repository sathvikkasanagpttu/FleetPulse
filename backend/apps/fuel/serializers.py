from rest_framework import serializers

from .models import FuelRecord


class FuelRecordSerializer(serializers.ModelSerializer):
    vehicle_code = serializers.CharField(source="vehicle.vehicle_code", read_only=True)
    registration_number = serializers.CharField(source="vehicle.registration_number", read_only=True)
    driver_name = serializers.CharField(source="driver.full_name", read_only=True, default=None)

    class Meta:
        model = FuelRecord
        fields = [
            "id",
            "vehicle",
            "vehicle_code",
            "registration_number",
            "driver",
            "driver_name",
            "trip",
            "litres",
            "price_per_litre",
            "total_cost",
            "odometer_km",
            "distance_since_last_km",
            "calculated_mileage_kmpl",
            "cost_per_km",
            "station_name",
            "is_anomaly",
            "anomaly_reason",
            "filled_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "total_cost",
            "calculated_mileage_kmpl",
            "cost_per_km",
            "is_anomaly",
            "anomaly_reason",
            "created_at",
        ]
