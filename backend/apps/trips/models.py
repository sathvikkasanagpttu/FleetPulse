"""Trip management and multi-stop route waypoint models."""
from django.db import models

from apps.drivers.models import Driver
from apps.vehicles.models import Vehicle


class Trip(models.Model):
    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    trip_code = models.CharField(max_length=25, unique=True)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="trips")
    driver = models.ForeignKey(Driver, on_delete=models.CASCADE, related_name="trips")
    source_name = models.CharField(max_length=120)
    source_lat = models.FloatField()
    source_lng = models.FloatField()
    destination_name = models.CharField(max_length=120)
    destination_lat = models.FloatField()
    destination_lng = models.FloatField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    planned_distance_km = models.FloatField(default=0.0)
    actual_distance_km = models.FloatField(default=0.0)
    estimated_duration_min = models.FloatField(default=0.0)
    actual_duration_min = models.FloatField(default=0.0)
    planned_fuel_liters = models.FloatField(default=0.0)
    actual_fuel_liters = models.FloatField(default=0.0)
    scheduled_start = models.DateTimeField()
    scheduled_end = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    on_time = models.BooleanField(default=True)
    route_polyline = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-scheduled_start", "-created_at"]

    def __str__(self):
        return f"{self.trip_code}: {self.source_name} -> {self.destination_name}"


class RouteStop(models.Model):
    class StopStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ARRIVED = "ARRIVED", "Arrived"
        COMPLETED = "COMPLETED", "Completed"
        SKIPPED = "SKIPPED", "Skipped"

    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="stops")
    location_name = models.CharField(max_length=120)
    latitude = models.FloatField()
    longitude = models.FloatField()
    stop_order = models.PositiveIntegerField(default=1)
    priority = models.PositiveIntegerField(default=2)
    demand_kg = models.FloatField(default=500.0)
    time_window_start = models.CharField(max_length=20, blank=True)
    time_window_end = models.CharField(max_length=20, blank=True)
    status = models.CharField(
        max_length=20, choices=StopStatus.choices, default=StopStatus.PENDING
    )
    arrived_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["stop_order", "id"]

    def __str__(self):
        return f"{self.trip.trip_code} Stop #{self.stop_order}: {self.location_name}"
