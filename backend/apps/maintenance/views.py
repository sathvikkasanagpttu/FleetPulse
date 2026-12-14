from rest_framework import generics, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerAdminOrReadOnly, IsOperationalContributor, log_audit
from apps.vehicles.models import Vehicle
from ml_models.predict import get_model_metrics, predict_maintenance_risk, reload_model
from ml_models.train_model import train_and_evaluate

from .models import MaintenancePrediction, MaintenanceRecord
from .serializers import MaintenancePredictionSerializer, MaintenanceRecordSerializer
from .services import evaluate_vehicle_maintenance


class MaintenanceRecordViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceRecord.objects.select_related("vehicle").all()
    serializer_class = MaintenanceRecordSerializer
    permission_classes = [IsOperationalContributor]
    filterset_fields = ["vehicle", "service_type", "status"]
    search_fields = ["vehicle__vehicle_code", "components_replaced", "description"]

    def perform_create(self, serializer):
        rec = serializer.save()
        evaluate_vehicle_maintenance(rec.vehicle)
        log_audit(
            self.request,
            "CREATE",
            "MaintenanceRecord",
            rec.id,
            {"vehicle": rec.vehicle.vehicle_code, "service_type": rec.service_type},
        )


class MaintenancePredictView(APIView):
    """Predict maintenance risk for a registered vehicle OR custom feature input."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        vehicle_id = request.data.get("vehicle_id")
        vehicle_code = request.data.get("vehicle_code")
        overrides = request.data.get("features") or {}

        vehicle = None
        if vehicle_id:
            vehicle = Vehicle.objects.filter(pk=vehicle_id).first()
        elif vehicle_code:
            vehicle = Vehicle.objects.filter(vehicle_code=vehicle_code).first()

        if vehicle:
            pred = evaluate_vehicle_maintenance(vehicle, overrides=overrides)
            return Response(
                {
                    "vehicle_id": vehicle.vehicle_code,
                    "vehicle_pk": vehicle.id,
                    "maintenance_risk": pred.risk_level,
                    "risk_score": pred.risk_score,
                    "confidence": pred.confidence,
                    "probabilities": pred.probabilities,
                    "top_factors": pred.top_factors,
                    "feature_snapshot": pred.feature_snapshot,
                    "recommendation": pred.recommendation,
                    "prediction_status": "completed",
                    "prediction": MaintenancePredictionSerializer(pred).data,
                }
            )

        if overrides:
            res = predict_maintenance_risk(overrides)
            return Response(
                {
                    "vehicle_id": "CUSTOM-SIMULATION",
                    "maintenance_risk": res["risk_level"],
                    **res,
                }
            )

        return Response(
            {"detail": "Provide vehicle_id, vehicle_code, or features payload."},
            status=status.HTTP_400_BAD_REQUEST,
        )


class PredictAllVehiclesView(APIView):
    permission_classes = [IsManagerAdminOrReadOnly]

    def post(self, request):
        predictions = []
        for vehicle in Vehicle.objects.all():
            pred = evaluate_vehicle_maintenance(vehicle)
            predictions.append(MaintenancePredictionSerializer(pred).data)
        return Response({"count": len(predictions), "predictions": predictions})


class LatestPredictionsView(generics.ListAPIView):
    serializer_class = MaintenancePredictionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        latest_ids = []
        for v in Vehicle.objects.all():
            p = v.maintenance_predictions.order_by("-predicted_at").first()
            if p:
                latest_ids.append(p.id)
        return MaintenancePrediction.objects.select_related("vehicle").filter(id__in=latest_ids).order_by("-risk_score")


class ModelMetricsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(get_model_metrics())

    def post(self, request):
        metrics = train_and_evaluate(force_regenerate_data=bool(request.data.get("regenerate", False)))
        reload_model()
        return Response(metrics)
