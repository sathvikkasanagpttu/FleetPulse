from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CheckOfflineVehiclesView,
    GeofenceViewSet,
    GPSUpdateView,
    LiveTrackingView,
    SimulatorControlView,
    TrackerDeviceViewSet,
    TrackingAlertViewSet,
    VehicleLocationHistoryView,
)

router = DefaultRouter()
router.register("alerts", TrackingAlertViewSet, basename="tracking-alert")
router.register("geofences", GeofenceViewSet, basename="geofence")
router.register("devices", TrackerDeviceViewSet, basename="tracker-device")

urlpatterns = [
    path("live/", LiveTrackingView.as_view(), name="tracking-live"),
    path("update/", GPSUpdateView.as_view(), name="tracking-update"),
    path("check-offline/", CheckOfflineVehiclesView.as_view(), name="tracking-check-offline"),
    path("history/<int:vehicle_id>/", VehicleLocationHistoryView.as_view(), name="tracking-history"),
    path("simulator/status/", SimulatorControlView.as_view(), name="sim-status"),
    path("simulator/<str:action_name>/", SimulatorControlView.as_view(), name="sim-action"),
    path("", include(router.urls)),
]
