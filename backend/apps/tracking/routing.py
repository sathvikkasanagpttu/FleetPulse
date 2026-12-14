from django.urls import re_path

from .consumers import FleetTrackingConsumer

websocket_urlpatterns = [
    re_path(r"^ws/tracking/$", FleetTrackingConsumer.as_asgi()),
]
