from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.accounts.permissions import IsManagerAdminOrReadOnly, log_audit
from apps.trips.models import Trip
from apps.vehicles.models import Vehicle

from .authentication import IsTrackerOrOperationalUser, TrackerDeviceAuthentication, TrackerPrincipal
from .cache import get_many_vehicle_live_states, set_vehicle_live_state
from .models import Geofence, GPSLocation, TrackerDevice, TrackingAlert
from .serializers import (
    GeofenceSerializer,
    GPSLocationSerializer,
    GPSUpdateInputSerializer,
    TrackerDeviceSerializer,
    TrackingAlertSerializer,
)
from .services import build_vehicle_live_dict, check_stale_vehicles, ingest_gps_telemetry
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
            "stopped": sum(
                1 for v in live_vehicles if v.get("telemetry_status") in ("STOPPED", "OFFLINE")
            ),
            "offline": sum(1 for v in live_vehicles if v.get("telemetry_status") == "OFFLINE"),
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
    """Ingest hardware tracker or operational GPS telemetry with device binding, hygiene, and ordering."""

    authentication_classes = [TrackerDeviceAuthentication, JWTAuthentication]
    permission_classes = [IsTrackerOrOperationalUser]

    def post(self, request):
        serializer = GPSUpdateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        tracker_device = None
        if isinstance(request.user, TrackerPrincipal):
            tracker_device = request.user.device
            bound_vehicle = tracker_device.vehicle
            if data.get("imei") and data["imei"] != tracker_device.imei:
                return Response(
                    {"detail": "Tracker IMEI does not match authenticated device token."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            if data.get("vehicle_id") and int(data["vehicle_id"]) != bound_vehicle.id:
                return Response(
                    {"detail": "Tracker token is not authorized for the requested vehicle_id."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            if data.get("vehicle_code") and data["vehicle_code"] != bound_vehicle.vehicle_code:
                return Response(
                    {"detail": "Tracker token is not authorized for the requested vehicle_code."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            vehicle = bound_vehicle
        else:
            vehicle = None
            if data.get("vehicle_id"):
                vehicle = Vehicle.objects.select_related("current_driver").filter(pk=data["vehicle_id"]).first()
            elif data.get("vehicle_code"):
                vehicle = Vehicle.objects.select_related("current_driver").filter(
                    vehicle_code=data["vehicle_code"]
                ).first()
            elif data.get("imei"):
                dev = TrackerDevice.objects.select_related("vehicle__current_driver").filter(
                    imei=data["imei"], is_active=True
                ).first()
                if dev:
                    vehicle = dev.vehicle
                    tracker_device = dev

            if not vehicle:
                return Response(
                    {"detail": "Provide a valid vehicle_id, vehicle_code, or registered IMEI."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if getattr(request.user, "role", None) == "DRIVER":
                drv_profile = getattr(request.user, "driver_profile", None)
                if drv_profile is None or vehicle.current_driver_id != drv_profile.id:
                    return Response(
                        {"detail": "Drivers can only submit GPS telemetry for their assigned vehicle."},
                        status=status.HTTP_403_FORBIDDEN,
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
            tracker_device=tracker_device,
            device_timestamp=data.get("resolved_device_timestamp"),
            idempotency_key=data.get("idempotency_key", ""),
            is_simulated=data.get("is_simulated", False),
        )

        http_code = status.HTTP_200_OK if res["duplicate"] else status.HTTP_201_CREATED
        return Response(
            {
                "location": GPSLocationSerializer(res["gps"]).data,
                "vehicle": res["live_vehicle"],
                "alerts_triggered": TrackingAlertSerializer(res["alerts"], many=True).data,
                "duplicate": res["duplicate"],
                "out_of_order": res["out_of_order"],
                "outlier_filtered": res["outlier_filtered"],
                "live_state_updated": res["live_state_updated"],
            },
            status=http_code,
        )


class VehicleLocationHistoryView(APIView):
    """Return ordered polyline coordinates [lat, lng, speed, timestamp] for historical trip replay."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, vehicle_id):
        trip_id = request.query_params.get("trip_id")
        qs = GPSLocation.objects.select_related("vehicle", "trip").filter(
            vehicle_id=vehicle_id, is_outlier=False
        )
        if trip_id:
            qs = qs.filter(trip_id=trip_id)

        locations = list(qs.order_by("device_timestamp", "timestamp")[:300])
        polyline = [
            [
                float(loc.latitude),
                float(loc.longitude),
                float(loc.speed_kmh),
                loc.device_timestamp.isoformat(),
            ]
            for loc in locations
        ]

        trip_meta = None
        trip_obj = (
            Trip.objects.filter(pk=trip_id).first()
            if trip_id
            else Trip.objects.filter(vehicle_id=vehicle_id).order_by("-created_at").first()
        )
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


class CheckOfflineVehiclesView(APIView):
    """Trigger stale-tracker check and mark offline vehicles."""

    permission_classes = [IsManagerAdminOrReadOnly]

    def post(self, request):
        seconds = request.data.get("offline_seconds")
        offline_list = check_stale_vehicles(
            offline_seconds=int(seconds) if seconds is not None else None
        )
        return Response({"marked_offline_count": len(offline_list), "vehicles": offline_list})


class TrackerDeviceViewSet(viewsets.ModelViewSet):
    """Manage GPS hardware devices bound to vehicles and issue/rotate tracker API tokens."""

    queryset = TrackerDevice.objects.select_related("vehicle").all().order_by("-created_at")
    serializer_class = TrackerDeviceSerializer
    permission_classes = [IsManagerAdminOrReadOnly]
    filterset_fields = ["vehicle", "hardware_type", "is_active"]
    search_fields = ["imei", "device_name", "vehicle__vehicle_code", "vehicle__registration_number"]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw_token, prefix, digest = TrackerDevice.issue_new_token()
        device = serializer.save(token_prefix=prefix, token_hash=digest)
        log_audit(request, "CREATE", "TrackerDevice", device.id, {"imei": device.imei, "vehicle": device.vehicle.vehicle_code})
        out = self.get_serializer(device).data
        out["raw_token"] = raw_token  # Shown once upon provisioning
        return Response(out, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="rotate-token")
    def rotate_token(self, request, pk=None):
        device = self.get_object()
        raw_token = device.rotate_token()
        log_audit(request, "ROTATE_TOKEN", "TrackerDevice", device.id, {"imei": device.imei})
        out = self.get_serializer(device).data
        out["raw_token"] = raw_token
        return Response(out)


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
        if (
            self.action == "list"
            and self.request.query_params.get("all") != "true"
            and "is_resolved" not in self.request.query_params
        ):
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
