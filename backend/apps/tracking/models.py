"""Real-time GPS telemetry, geofencing, and alert models."""
from django.db import models

from apps.trips.models import Trip
from apps.vehicles.models import Vehicle


class GPSLocation(models.Model):
    class TelemetryStatus(models.TextChoices):
        MOVING = "MOVING", "Moving"
        IDLE = "IDLE", "Idle"
        STOPPED = "STOPPED", "Stopped"
        OFFLINE = "OFFLINE", "Offline"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="gps_locations")
    trip = models.ForeignKey(
        Trip, on_delete=models.SET_NULL, null=True, blank=True, related_name="gps_locations"
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    speed_kmh = models.FloatField(default=0.0)
    heading = models.FloatField(default=0.0)
    ignition_on = models.BooleanField(default=True)
    status = models.CharField(
        max_length=15,
        choices=TelemetryStatus.choices,
        default=TelemetryStatus.MOVING,
    )
    engine_temp_c = models.FloatField(default=88.0)
    battery_health_pct = models.FloatField(default=92.0)
    fuel_level_pct = models.FloatField(default=75.0)
    is_simulated = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["vehicle", "-timestamp"]),
            models.Index(fields=["trip", "timestamp"]),
        ]

    def __str__(self):
        return (
            f"{self.vehicle.vehicle_code} [{self.status}] "
            f"({self.latitude}, {self.longitude}) @ {self.speed_kmh} km/h"
        )


class TrackingAlert(models.Model):
    class AlertType(models.TextChoices):
        OVERSPEED = "OVERSPEED", "Overspeed Detected"
        ROUTE_DEVIATION = "ROUTE_DEVIATION", "Route Deviation"
        UNEXPECTED_STOP = "UNEXPECTED_STOP", "Unexpected Stop"
        GEOFENCE_BREACH = "GEOFENCE_BREACH", "Geofence Breach"
        HIGH_ENGINE_TEMP = "HIGH_ENGINE_TEMP", "High Engine Temperature"
        LOW_BATTERY = "LOW_BATTERY", "Low Battery Health"

    class Severity(models.TextChoices):
        INFO = "INFO", "Info"
        WARNING = "WARNING", "Warning"
        CRITICAL = "CRITICAL", "Critical"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="tracking_alerts")
    trip = models.ForeignKey(
        Trip, on_delete=models.SET_NULL, null=True, blank=True, related_name="tracking_alerts"
    )
    alert_type = models.CharField(max_length=30, choices=AlertType.choices)
    severity = models.CharField(max_length=15, choices=Severity.choices, default=Severity.WARNING)
    message = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.severity}] {self.vehicle.vehicle_code}: {self.alert_type}"


class Geofence(models.Model):
    class ZoneType(models.TextChoices):
        DEPOT = "DEPOT", "Depot"
        HUB = "HUB", "Logistics Hub"
        RESTRICTED = "RESTRICTED", "Restricted Zone"

    name = models.CharField(max_length=100)
    center_lat = models.FloatField()
    center_lng = models.FloatField()
    radius_meters = models.FloatField(default=1000.0)
    zone_type = models.CharField(max_length=20, choices=ZoneType.choices, default=ZoneType.HUB)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.zone_type})"
