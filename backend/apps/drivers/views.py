from datetime import date, timedelta

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsManagerAdminOrReadOnly, log_audit

from .models import Driver
from .serializers import DriverSerializer


class DriverViewSet(viewsets.ModelViewSet):
    queryset = Driver.objects.prefetch_related("assigned_vehicles").all()
    serializer_class = DriverSerializer
    permission_classes = [IsManagerAdminOrReadOnly]
    filterset_fields = ["status", "attendance_status"]
    search_fields = ["driver_code", "full_name", "licence_number", "phone"]
    ordering_fields = ["performance_score", "total_distance_km", "completed_trips", "licence_expiry"]

    def perform_create(self, serializer):
        driver = serializer.save()
        driver.recalculate_performance()
        log_audit(self.request, "CREATE", "Driver", driver.id, {"driver_code": driver.driver_code})

    def perform_update(self, serializer):
        driver = serializer.save()
        driver.recalculate_performance()
        log_audit(self.request, "UPDATE", "Driver", driver.id, {"driver_code": driver.driver_code})

    def perform_destroy(self, instance):
        did = instance.id
        code = instance.driver_code
        instance.delete()
        log_audit(self.request, "DELETE", "Driver", did, {"driver_code": code})

    @action(detail=False, methods=["get"], url_path="expiring-licences")
    def expiring_licences(self, request):
        cutoff = date.today() + timedelta(days=45)
        qs = self.get_queryset().filter(licence_expiry__lte=cutoff).order_by("licence_expiry")
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=["get"])
    def performance(self, request, pk=None):
        driver = self.get_object()
        trips = list(
            driver.trips.order_by("-created_at")[:15].values(
                "id",
                "trip_code",
                "source_name",
                "destination_name",
                "status",
                "planned_distance_km",
                "actual_distance_km",
                "on_time",
                "scheduled_start",
                "completed_at",
            )
        )
        return Response(
            {
                "driver": self.get_serializer(driver).data,
                "recent_trips": trips,
            }
        )

    @action(detail=True, methods=["post"])
    def attendance(self, request, pk=None):
        driver = self.get_object()
        attendance_status = request.data.get("attendance_status")
        if attendance_status not in dict(Driver.Attendance.choices):
            return Response(
                {"detail": "Invalid attendance_status."}, status=status.HTTP_400_BAD_REQUEST
            )
        driver.attendance_status = attendance_status
        if attendance_status in ("ABSENT", "ON_LEAVE"):
            driver.status = Driver.Status.ON_LEAVE if attendance_status == "ON_LEAVE" else Driver.Status.OFF_DUTY
        elif driver.status in ("OFF_DUTY", "ON_LEAVE"):
            driver.status = Driver.Status.AVAILABLE
        driver.save(update_fields=["attendance_status", "status", "updated_at"])
        return Response(self.get_serializer(driver).data)
