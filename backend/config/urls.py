"""Root URL configuration for FleetPulse API."""
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/vehicles/", include("apps.vehicles.urls")),
    path("api/drivers/", include("apps.drivers.urls")),
    path("api/trips/", include("apps.trips.urls")),
    path("api/tracking/", include("apps.tracking.urls")),
    path("api/fuel/", include("apps.fuel.urls")),
    path("api/routes/", include("apps.routing.urls")),
    path("api/maintenance/", include("apps.maintenance.urls")),
    path("api/analytics/", include("apps.analytics.urls")),
    path("api/reports/", include("apps.analytics.report_urls")),
]
