"""Real-time GPS telemetry, hardware tracker bindings, geofencing, and alert models."""
import hashlib
import secrets

from django.db import models
from django.utils import timezone

from apps.trips.models import Trip
from apps.vehicles.models import Vehicle


class TrackerDevice(models.Model):
    """Registered GPS hardware device (AIS-140 / Teltonika / Concox / Mobile) bound to a Vehicle."""

    class HardwareType(models.TextChoices):
        AIS140 = "AIS140", "AIS-140 Cellular GPS"
        TELTONIKA = "TELTONIKA", "Teltonika FMB Series"
        CONCOX = "CONCOX", "Concox GT06/AT4"
        MOBILE_APP = "MOBILE_APP", "Driver Mobile App"
        SIMULATOR = "SIMULATOR", "FleetPulse Simulator"

    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.CASCADE, related_name="tracker_devices"
    )
    imei = models.CharField(max_length=32, unique=True, db_index=True)
    device_name = models.CharField(max_length=80, blank=True, default="Primary GPS Unit")
    hardware_type = models.CharField(
        max_length=20, choices=HardwareType.choices, default=HardwareType.AIS140
    )
    token_prefix = models.CharField(max_length=12, blank=True)
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    is_active = models.BooleanField(default=True)
    last_heartbeat_at = models.DateTimeField(null=True, blank=True)
    firmware_version = models.CharField(max_length=40, blank=True, default="v1.0")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @staticmethod
    def hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @classmethod
    def issue_new_token(cls) -> tuple[str, str, str]:
        raw = f"fpt_{secrets.token_urlsafe(24)}"
        return raw, raw[:10], cls.hash_token(raw)

    def rotate_token(self) -> str:
        raw, prefix, digest = self.issue_new_token()
        self.token_prefix = prefix
        self.token_hash = digest
        self.save(update_fields=["token_prefix", "token_hash", "updated_at"])
        return raw

    def __str__(self):
        return f"{self.imei} -> {self.vehicle.vehicle_code} ({self.hardware_type})"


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
    tracker_device = models.ForeignKey(
        TrackerDevice, on_delete=models.SET_NULL, null=True, blank=True, related_name="gps_locations"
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
    is_outlier = models.BooleanField(default=False)
    outlier_reason = models.CharField(max_length=160, blank=True)
    idempotency_key = models.CharField(max_length=96, blank=True, db_index=True)
    device_timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-device_timestamp", "-timestamp"]
        indexes = [
            models.Index(fields=["vehicle", "-device_timestamp"]),
            models.Index(fields=["vehicle", "-timestamp"]),
            models.Index(fields=["trip", "device_timestamp"]),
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
        PROLONGED_IDLE = "PROLONGED_IDLE", "Prolonged Idling"
        GEOFENCE_BREACH = "GEOFENCE_BREACH", "Geofence Breach"
        GEOFENCE_ENTRY = "GEOFENCE_ENTRY", "Geofence Entry"
        GEOFENCE_EXIT = "GEOFENCE_EXIT", "Geofence Exit"
        VEHICLE_OFFLINE = "VEHICLE_OFFLINE", "Vehicle Offline / Signal Lost"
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
