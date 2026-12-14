from django.conf import settings
from django.db import models

from apps.vehicles.models import Vehicle


class OptimizedRoute(models.Model):
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="optimized_routes"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    name = models.CharField(max_length=140, default="Delivery Route Plan")
    origin_name = models.CharField(max_length=120)
    origin_lat = models.FloatField()
    origin_lng = models.FloatField()
    destination_name = models.CharField(max_length=120)
    destination_lat = models.FloatField()
    destination_lng = models.FloatField()
    stops_input = models.JSONField(default=list)
    optimized_sequence = models.JSONField(default=list)
    total_distance_km = models.FloatField(default=0.0)
    estimated_duration_min = models.FloatField(default=0.0)
    distance_saved_km = models.FloatField(default=0.0)
    fuel_saved_pct = models.FloatField(default=0.0)
    routing_engine = models.CharField(max_length=40, default="2-Opt-Haversine")
    polyline = models.JSONField(default=list)
    alternatives = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.total_distance_km} km)"
