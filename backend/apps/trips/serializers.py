from rest_framework import serializers

from .models import RouteStop, Trip


class RouteStopSerializer(serializers.ModelSerializer):
    class Meta:
        model = RouteStop
        fields = [
            "id",
            "location_name",
            "latitude",
            "longitude",
            "stop_order",
            "priority",
            "demand_kg",
            "time_window_start",
            "time_window_end",
            "status",
            "arrived_at",
            "completed_at",
        ]


class TripSerializer(serializers.ModelSerializer):
    stops = RouteStopSerializer(many=True, required=False)
    vehicle_code = serializers.CharField(source="vehicle.vehicle_code", read_only=True)
    vehicle_model = serializers.CharField(source="vehicle.model_name", read_only=True)
    driver_name = serializers.CharField(source="driver.full_name", read_only=True)
    driver_code = serializers.CharField(source="driver.driver_code", read_only=True)

    class Meta:
        model = Trip
        fields = [
            "id",
            "trip_code",
            "vehicle",
            "vehicle_code",
            "vehicle_model",
            "driver",
            "driver_name",
            "driver_code",
            "source_name",
            "source_lat",
            "source_lng",
            "destination_name",
            "destination_lat",
            "destination_lng",
            "status",
            "planned_distance_km",
            "actual_distance_km",
            "estimated_duration_min",
            "actual_duration_min",
            "planned_fuel_liters",
            "actual_fuel_liters",
            "scheduled_start",
            "scheduled_end",
            "started_at",
            "completed_at",
            "on_time",
            "route_polyline",
            "notes",
            "stops",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def create(self, validated_data):
        stops_data = validated_data.pop("stops", [])
        if not validated_data.get("route_polyline"):
            coords = [[validated_data["source_lat"], validated_data["source_lng"]]]
            for s in sorted(stops_data, key=lambda x: x.get("stop_order", 1)):
                coords.append([s["latitude"], s["longitude"]])
            coords.append([validated_data["destination_lat"], validated_data["destination_lng"]])
            validated_data["route_polyline"] = coords
        trip = Trip.objects.create(**validated_data)
        for idx, stop_data in enumerate(stops_data, start=1):
            stop_data.setdefault("stop_order", idx)
            RouteStop.objects.create(trip=trip, **stop_data)
        return trip

    def update(self, instance, validated_data):
        stops_data = validated_data.pop("stops", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if stops_data is not None:
            instance.stops.all().delete()
            for idx, stop_data in enumerate(stops_data, start=1):
                stop_data.setdefault("stop_order", idx)
                RouteStop.objects.create(trip=instance, **stop_data)
        return instance
