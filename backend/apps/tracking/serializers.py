from rest_framework import serializers

from .models import Geofence, GPSLocation, TrackingAlert


class GPSLocationSerializer(serializers.ModelSerializer):
    vehicle_code = serializers.CharField(source="vehicle.vehicle_code", read_only=True)
    registration_number = serializers.CharField(source="vehicle.registration_number", read_only=True)
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()

    class Meta:
        model = GPSLocation
        fields = [
            "id",
            "vehicle",
            "vehicle_code",
            "registration_number",
            "trip",
            "latitude",
            "longitude",
            "speed_kmh",
            "heading",
            "ignition_on",
            "status",
            "engine_temp_c",
            "battery_health_pct",
            "fuel_level_pct",
            "is_simulated",
            "timestamp",
        ]


class GPSUpdateInputSerializer(serializers.Serializer):
    """Accepts both canonical spec keys (lat, lng, speed, ignition) and full keys (latitude, longitude, speed_kmh, ignition_on)."""

    vehicle_id = serializers.IntegerField(required=False)
    vehicle_code = serializers.CharField(required=False)
    trip_id = serializers.IntegerField(required=False, allow_null=True)

    lat = serializers.FloatField(min_value=-90.0, max_value=90.0, required=False)
    lng = serializers.FloatField(min_value=-180.0, max_value=180.0, required=False)
    latitude = serializers.FloatField(min_value=-90.0, max_value=90.0, required=False)
    longitude = serializers.FloatField(min_value=-180.0, max_value=180.0, required=False)

    speed = serializers.FloatField(min_value=0.0, max_value=220.0, required=False)
    speed_kmh = serializers.FloatField(min_value=0.0, max_value=220.0, required=False)

    heading = serializers.FloatField(min_value=0.0, max_value=360.0, required=False, allow_null=True)
    ignition = serializers.BooleanField(required=False)
    ignition_on = serializers.BooleanField(required=False)

    engine_temp_c = serializers.FloatField(min_value=-20.0, max_value=160.0, required=False, allow_null=True)
    battery_health_pct = serializers.FloatField(min_value=0.0, max_value=100.0, required=False, allow_null=True)
    fuel_level_pct = serializers.FloatField(min_value=0.0, max_value=100.0, required=False, allow_null=True)
    is_simulated = serializers.BooleanField(default=False)

    def validate(self, attrs):
        lat = attrs.get("latitude") if attrs.get("latitude") is not None else attrs.get("lat")
        lng = attrs.get("longitude") if attrs.get("longitude") is not None else attrs.get("lng")
        if lat is None or lng is None:
            raise serializers.ValidationError("Both latitude/lat and longitude/lng are required.")
        attrs["resolved_latitude"] = float(lat)
        attrs["resolved_longitude"] = float(lng)

        speed = attrs.get("speed_kmh") if attrs.get("speed_kmh") is not None else attrs.get("speed", 0.0)
        attrs["resolved_speed"] = float(speed)

        if attrs.get("ignition_on") is not None:
            attrs["resolved_ignition"] = bool(attrs["ignition_on"])
        elif attrs.get("ignition") is not None:
            attrs["resolved_ignition"] = bool(attrs["ignition"])
        else:
            attrs["resolved_ignition"] = True

        return attrs


class TrackingAlertSerializer(serializers.ModelSerializer):
    vehicle_code = serializers.CharField(source="vehicle.vehicle_code", read_only=True)
    registration_number = serializers.CharField(source="vehicle.registration_number", read_only=True)
    latitude = serializers.FloatField(allow_null=True)
    longitude = serializers.FloatField(allow_null=True)

    class Meta:
        model = TrackingAlert
        fields = [
            "id",
            "vehicle",
            "vehicle_code",
            "registration_number",
            "trip",
            "alert_type",
            "severity",
            "message",
            "latitude",
            "longitude",
            "is_resolved",
            "created_at",
            "resolved_at",
        ]


class GeofenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Geofence
        fields = "__all__"
