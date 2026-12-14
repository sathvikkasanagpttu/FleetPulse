from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsManagerAdminOrReadOnly, log_audit
from apps.drivers.models import Driver

from .models import Expense, Vehicle
from .serializers import ExpenseSerializer, VehicleSerializer


class VehicleViewSet(viewsets.ModelViewSet):
    queryset = Vehicle.objects.select_related("current_driver").prefetch_related(
        "maintenance_predictions"
    ).all()
    serializer_class = VehicleSerializer
    permission_classes = [IsManagerAdminOrReadOnly]
    filterset_fields = ["status", "vehicle_type", "fuel_type", "current_driver"]
    search_fields = ["vehicle_code", "registration_number", "manufacturer", "model_name"]
    ordering_fields = ["vehicle_code", "total_distance_km", "year", "status", "engine_temp_c"]

    def perform_create(self, serializer):
        vehicle = serializer.save()
        log_audit(self.request, "CREATE", "Vehicle", vehicle.id, {"vehicle_code": vehicle.vehicle_code})

    def perform_update(self, serializer):
        vehicle = serializer.save()
        log_audit(self.request, "UPDATE", "Vehicle", vehicle.id, {"vehicle_code": vehicle.vehicle_code})

    def perform_destroy(self, instance):
        vid = instance.id
        code = instance.vehicle_code
        instance.delete()
        log_audit(self.request, "DELETE", "Vehicle", vid, {"vehicle_code": code})

    @action(detail=True, methods=["post"], url_path="assign-driver")
    def assign_driver(self, request, pk=None):
        vehicle = self.get_object()
        driver_id = request.data.get("driver_id")
        if driver_id is None:
            vehicle.current_driver = None
            vehicle.save(update_fields=["current_driver", "updated_at"])
            log_audit(request, "UNASSIGN_DRIVER", "Vehicle", vehicle.id)
            return Response(self.get_serializer(vehicle).data)

        driver = Driver.objects.filter(pk=driver_id).first()
        if not driver:
            return Response({"detail": "Driver not found."}, status=status.HTTP_404_NOT_FOUND)
        # Release driver from other vehicles if already assigned
        Vehicle.objects.filter(current_driver=driver).exclude(pk=vehicle.pk).update(current_driver=None)
        vehicle.current_driver = driver
        vehicle.save(update_fields=["current_driver", "updated_at"])
        log_audit(
            request,
            "ASSIGN_DRIVER",
            "Vehicle",
            vehicle.id,
            {"driver_id": driver.id, "driver_code": driver.driver_code},
        )
        return Response(self.get_serializer(vehicle).data)

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        vehicle = self.get_object()
        trips = list(
            vehicle.trips.order_by("-created_at")[:15].values(
                "id",
                "trip_code",
                "source_name",
                "destination_name",
                "status",
                "planned_distance_km",
                "actual_distance_km",
                "scheduled_start",
                "completed_at",
                "driver__full_name",
            )
        )
        fuel_records = list(
            vehicle.fuel_records.order_by("-filled_at")[:15].values(
                "id",
                "litres",
                "price_per_litre",
                "total_cost",
                "odometer_km",
                "calculated_mileage_kmpl",
                "cost_per_km",
                "is_anomaly",
                "filled_at",
            )
        )
        maintenance = list(
            vehicle.maintenance_records.order_by("-service_date")[:15].values(
                "id",
                "service_type",
                "service_date",
                "odometer_at_service_km",
                "cost",
                "status",
                "components_replaced",
            )
        )
        predictions = list(
            vehicle.maintenance_predictions.order_by("-predicted_at")[:5].values(
                "id",
                "risk_level",
                "risk_score",
                "recommendation",
                "predicted_at",
            )
        )
        return Response(
            {
                "vehicle": self.get_serializer(vehicle).data,
                "trips": trips,
                "fuel_records": fuel_records,
                "maintenance_records": maintenance,
                "predictions": predictions,
            }
        )


class ExpenseViewSet(viewsets.ModelViewSet):
    queryset = Expense.objects.select_related("vehicle").all()
    serializer_class = ExpenseSerializer
    permission_classes = [IsManagerAdminOrReadOnly]
    filterset_fields = ["vehicle", "expense_type"]
    search_fields = ["vehicle__vehicle_code", "description"]
