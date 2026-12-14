from rest_framework import serializers

from .models import OptimizedRoute


class StopInputSerializer(serializers.Serializer):
    location_name = serializers.CharField(max_length=120)
    latitude = serializers.FloatField(min_value=-90.0, max_value=90.0)
    longitude = serializers.FloatField(min_value=-180.0, max_value=180.0)
    priority = serializers.IntegerField(min_value=1, max_value=5, default=2)
    demand_kg = serializers.FloatField(min_value=0.0, default=400.0)
    time_window_start = serializers.CharField(required=False, allow_blank=True, default="")
    time_window_end = serializers.CharField(required=False, allow_blank=True, default="")


class RouteOptimizeInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=140, required=False, default="Optimized Route Plan")
    vehicle_id = serializers.IntegerField(required=False, allow_null=True)
    use_osrm = serializers.BooleanField(required=False, default=False)
    origin = StopInputSerializer()
    destination = StopInputSerializer()
    stops = StopInputSerializer(many=True, min_length=1)


class OptimizedRouteSerializer(serializers.ModelSerializer):
    vehicle_code = serializers.CharField(source="vehicle.vehicle_code", read_only=True, default=None)

    class Meta:
        model = OptimizedRoute
        fields = "__all__"
