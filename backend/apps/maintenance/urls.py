from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    LatestPredictionsView,
    MaintenancePredictView,
    MaintenanceRecordViewSet,
    ModelMetricsView,
    PredictAllVehiclesView,
)

router = DefaultRouter()
router.register("records", MaintenanceRecordViewSet, basename="maintenance-record")

urlpatterns = [
    path("predict/", MaintenancePredictView.as_view(), name="maintenance-predict"),
    path("predict-all/", PredictAllVehiclesView.as_view(), name="maintenance-predict-all"),
    path("predictions/", LatestPredictionsView.as_view(), name="maintenance-predictions"),
    path("model-metrics/", ModelMetricsView.as_view(), name="maintenance-model-metrics"),
    path("", include(router.urls)),
]
