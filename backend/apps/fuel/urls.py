from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import FuelAnalyticsView, FuelRecordViewSet

router = DefaultRouter()
router.register("records", FuelRecordViewSet, basename="fuel-record-alt")
router.register("", FuelRecordViewSet, basename="fuel-record")

urlpatterns = [
    path("analytics/", FuelAnalyticsView.as_view(), name="fuel-analytics"),
    path("", include(router.urls)),
]
