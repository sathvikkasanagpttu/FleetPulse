from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsOperationalContributor, log_audit

from .models import RouteStop, Trip
from .serializers import RouteStopSerializer, TripSerializer
from .services import complete_trip, start_trip


class TripViewSet(viewsets.ModelViewSet):
    queryset = Trip.objects.select_related("vehicle", "driver").prefetch_related("stops").all()
    serializer_class = TripSerializer
    permission_classes = [IsOperationalContributor]
    filterset_fields = ["status", "vehicle", "driver", "on_time"]
    search_fields = ["trip_code", "source_name", "destination_name", "vehicle__vehicle_code", "driver__full_name"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_authenticated and user.role == "DRIVER" and hasattr(user, "driver_profile"):
            return qs.filter(driver=user.driver_profile)
        return qs

    def perform_create(self, serializer):
        trip = serializer.save()
        log_audit(self.request, "CREATE", "Trip", trip.id, {"trip_code": trip.trip_code})

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        trip = self.get_object()
        if trip.status == Trip.Status.COMPLETED:
            return Response({"detail": "Trip already completed."}, status=status.HTTP_400_BAD_REQUEST)
        trip = start_trip(trip)
        log_audit(request, "START_TRIP", "Trip", trip.id, {"trip_code": trip.trip_code})
        return Response(self.get_serializer(trip).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        trip = self.get_object()
        actual_distance = request.data.get("actual_distance_km")
        actual_fuel = request.data.get("actual_fuel_liters")
        result = complete_trip(
            trip,
            actual_distance_km=float(actual_distance) if actual_distance is not None else None,
            actual_fuel_liters=float(actual_fuel) if actual_fuel is not None else None,
        )
        log_audit(
            request,
            "COMPLETE_TRIP",
            "Trip",
            trip.id,
            {
                "trip_code": trip.trip_code,
                "actual_distance_km": result["trip"].actual_distance_km,
                "maintenance_risk": result.get("maintenance_risk"),
            },
        )
        return Response(
            {
                "trip": self.get_serializer(result["trip"]).data,
                "vehicle_total_distance_km": result.get("vehicle_total_distance_km"),
                "driver_performance_score": result.get("driver_performance_score"),
                "maintenance_risk": result.get("maintenance_risk"),
                "maintenance_risk_score": result.get("maintenance_risk_score"),
            }
        )

    @action(detail=True, methods=["post"], url_path="stops/(?P<stop_id>[^/.]+)/status")
    def update_stop_status(self, request, pk=None, stop_id=None):
        trip = self.get_object()
        stop = RouteStop.objects.filter(trip=trip, pk=stop_id).first()
        if not stop:
            return Response({"detail": "Stop not found."}, status=status.HTTP_404_NOT_FOUND)
        new_status = request.data.get("status")
        if new_status not in dict(RouteStop.StopStatus.choices):
            return Response({"detail": "Invalid stop status."}, status=status.HTTP_400_BAD_REQUEST)
        stop.status = new_status
        now = timezone.now()
        if new_status == RouteStop.StopStatus.ARRIVED and not stop.arrived_at:
            stop.arrived_at = now
        if new_status == RouteStop.StopStatus.COMPLETED:
            stop.completed_at = now
        stop.save()
        return Response(RouteStopSerializer(stop).data)
