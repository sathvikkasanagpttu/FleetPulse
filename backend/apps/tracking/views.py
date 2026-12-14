from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerAdminOrReadOnly, IsOperationalContributor
from apps.trips.models import Trip
from apps.vehicles.models import Vehicle

from .cache import get_many_vehicle_live_states, set_vehicle_live_state
from .models import Geofence, GPSLocation, TrackingAlert
from .serializers import (
    GeofenceSerializer,
    GPSLocationSerializer,
    GPSUpdateInputSerializer,
    TrackingAlertSerializer,
)
from .services import build_vehicle_live_dict, ingest_gps_telemetry
from .simulator import gps_simulator


class LiveTrackingView(APIView):
    """Return latest telemetry snapshot from Redis/DB for all vehicles + active alerts + simulator status."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        vehicles = list(
            Vehicle.objects.select_related("current_driver")
            .prefetch_related("trips")
            .all()
            .order_by("vehicle_code")
        )
        cached_map = get_many_vehicle_live_states([v.id for v in vehicles])

        live_vehicles = []
        for v in vehicles:
            cached = cached_map.get(v.id)
            if cached:
                live_vehicles.append(cached)
            else:
                built = build_vehicle_live_dict(v)
                set_vehicle_live_state(v.id, built)
                live_vehicles.append(built)

        counts = {
            "moving": sum(1 for v in live_vehicles if v.get("telemetry_status") == "MOVING"),
            "idle": sum(1 for v in live_vehicles if v.get("telemetry_status") == "IDLE"),
            "stopped": sum(1 for v in live_vehicles if v.get("telemetry_status") in ("STOPPED", "OFFLINE")),
            "total": len(live_vehicles),
        }

        alerts = TrackingAlert.objects.select_related("vehicle").filter(is_resolved=False)[:30]
        geofences = Geofence.objects.filter(is_active=True)
        return Response(
            {
                "vehicles": live_vehicles,
                "counts": counts,
                "alerts": TrackingAlertSerializer(alerts, many=True).data,
                "geofences": GeofenceSerializer(geofences, many=True).data,
                "simulator": gps_simulator.status(),
            }
        )


class GPSUpdateView(APIView):
    """Ingest real or simulated GPS coordinates, cache in Redis, evaluate alerts, and broadcast."""

    permission_classes = [IsOperationalContributor]

    def post(self, request):
        serializer = GPSUpdateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        vehicle = None
        if data.get("vehicle_id"):
            vehicle = Vehicle.objects.filter(pk=data["vehicle_id"]).first()
        elif data.get("vehicle_code"):
            vehicle = Vehicle.objects.filter(vehicle_code=data["vehicle_code"]).first()

        if not vehicle:
            return Response(
                {"detail": "Provide a valid vehicle_id or vehicle_code."},
                status=status.HTTP_404_NOT_FOUND,
            )

        trip = Trip.objects.filter(pk=data["trip_id"]).first() if data.get("trip_id") else None

        res = ingest_gps_telemetry(
            vehicle=vehicle,
            latitude=data["resolved_latitude"],
            longitude=data["resolved_longitude"],
            speed_kmh=data["resolved_speed"],
            heading=data.get("heading"),
            ignition_on=data["resolved_ignition"],
            engine_temp_c=data.get("engine_temp_c"),
            battery_health_pct=data.get("battery_health_pct"),
            fuel_level_pct=data.get("fuel_level_pct"),
            trip=trip,
            is_simulated=data.get("is_simulated", False),
        )
        return Response(
            {
                "location": GPSLocationSerializer(res["gps"]).data,
                "vehicle": res["live_vehicle"],
                "alerts_triggered": TrackingAlertSerializer(res["alerts"], many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )


class VehicleLocationHistoryView(APIView):
    """Return ordered polyline coordinates [lat, lng, speed, timestamp] for historical trip replay."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, vehicle_id):
        trip_id = request.query_params.get("trip_id")
        qs = GPSLocation.objects.select_related("vehicle", "trip").filter(vehicle_id=vehicle_id)
        if trip_id:
            qs = qs.filter(trip_id=trip_id)

        locations = list(qs.order_by("timestamp")[:300])
        polyline = [
            [
                float(loc.latitude),
                float(loc.longitude),
                float(loc.speed_kmh),
                loc.timestamp.isoformat(),
            ]
            for loc in locations
        ]

        # If a trip_id was requested or vehicle has an active/recent trip with fewer than 2 GPS points,
        # include planned route coordinates as fallback preview if GPS points are empty.
        trip_meta = None
        trip_obj = Trip.objects.filter(pk=trip_id).first() if trip_id else Trip.objects.filter(vehicle_id=vehicle_id).order_by("-created_at").first()
        if trip_obj:
            trip_meta = {
                "id": trip_obj.id,
                "trip_code": trip_obj.trip_code,
                "source_name": trip_obj.source_name,
                "destination_name": trip_obj.destination_name,
                "status": trip_obj.status,
            }
            if len(polyline) < 2 and trip_obj.route_polyline:
                now_iso = timezone.now().isoformat()
                polyline = [
                    [float(pt[0]), float(pt[1]), 48.0, now_iso]
                    for pt in trip_obj.route_polyline
                    if len(pt) >= 2
                ]

        trips_list = list(
            Trip.objects.filter(vehicle_id=vehicle_id)
            .order_by("-created_at")[:10]
            .values("id", "trip_code", "source_name", "destination_name", "status")
        )

        return Response(
            {
                "vehicle_id": vehicle_id,
                "trip": trip_meta,
                "available_trips": trips_list,
                "count": len(polyline),
                "polyline": polyline,
                "points": GPSLocationSerializer(locations, many=True).data,
            }
        )


class SimulatorControlView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(gps_simulator.status())

    def post(self, request, action_name=None):
        if action_name == "start":
            interval = request.data.get("interval_seconds", 2.0)
            return Response(gps_simulator.start(interval_seconds=interval))
        if action_name == "stop":
            return Response(gps_simulator.stop())
        if action_name == "step":
            updated = gps_simulator.step()
            return Response(
                {
                    "simulator": gps_simulator.status(),
                    "updated_count": len(updated),
                    "vehicles": updated,
                }
            )
        return Response({"detail": "Unknown simulator action."}, status=status.HTTP_400_BAD_REQUEST)


class TrackingAlertViewSet(viewsets.ModelViewSet):
    queryset = TrackingAlert.objects.select_related("vehicle").all()
    serializer_class = TrackingAlertSerializer
    permission_classes = [IsManagerAdminOrReadOnly]
    filterset_fields = ["alert_type", "severity", "is_resolved", "vehicle"]

    def get_queryset(self):
        qs = super().get_queryset()
        # Default GET /api/tracking/alerts/ returns unresolved alerts unless ?all=true
        if self.action == "list" and self.request.query_params.get("all") != "true" and "is_resolved" not in self.request.query_params:
            return qs.filter(is_resolved=False)
        return qs

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        alert = self.get_object()
        alert.is_resolved = True
        alert.resolved_at = timezone.now()
        alert.save(update_fields=["is_resolved", "resolved_at"])
        return Response(self.get_serializer(alert).data)


class GeofenceViewSet(viewsets.ModelViewSet):
    queryset = Geofence.objects.all()
    serializer_class = GeofenceSerializer
    permission_classes = [IsManagerAdminOrReadOnly]
