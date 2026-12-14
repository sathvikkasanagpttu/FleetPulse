from django.urls import path

from .views import ConvertRouteToTripView, RouteHistoryView, RouteOptimizeView

urlpatterns = [
    path("optimize/", RouteOptimizeView.as_view(), name="route-optimize"),
    path("create-trip/", ConvertRouteToTripView.as_view(), name="route-create-trip"),
    path("history/", RouteHistoryView.as_view(), name="route-history"),
]
