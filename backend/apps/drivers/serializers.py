from rest_framework import serializers

from .models import Driver


class DriverSerializer(serializers.ModelSerializer):
    on_time_delivery_pct = serializers.FloatField(read_only=True)
    is_licence_expiring_soon = serializers.BooleanField(read_only=True)
    assigned_vehicle = serializers.SerializerMethodField()

    class Meta:
        model = Driver
        fields = [
            "id",
            "driver_code",
            "user",
            "full_name",
            "phone",
            "email",
            "licence_number",
            "licence_expiry",
            "experience_years",
            "status",
            "attendance_status",
            "total_trips",
            "completed_trips",
            "on_time_trips",
            "on_time_delivery_pct",
            "is_licence_expiring_soon",
            "total_distance_km",
            "fuel_efficiency_kmpl",
            "speed_violations",
            "idle_minutes",
            "performance_score",
            "assigned_vehicle",
            "joined_date",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "performance_score", "created_at", "updated_at"]

    def get_assigned_vehicle(self, obj):
        vehicle = obj.assigned_vehicles.first()
        if not vehicle:
            return None
        return {
            "id": vehicle.id,
            "vehicle_code": vehicle.vehicle_code,
            "registration_number": vehicle.registration_number,
            "model_name": vehicle.model_name,
        }
