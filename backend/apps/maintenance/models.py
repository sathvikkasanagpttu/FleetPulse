"""Maintenance records and ML risk prediction models."""
from datetime import date

from django.db import models

from apps.vehicles.models import Expense, Vehicle


class MaintenanceRecord(models.Model):
    class ServiceType(models.TextChoices):
        ROUTINE = "ROUTINE", "Routine Service"
        OIL_CHANGE = "OIL_CHANGE", "Oil & Filter Change"
        BRAKE = "BRAKE", "Brake Inspection & Repair"
        ENGINE = "ENGINE", "Engine Overhaul"
        BATTERY = "BATTERY", "Battery Replacement"
        TIRE = "TIRE", "Tire Rotation / Replacement"
        EMERGENCY = "EMERGENCY", "Emergency Breakdown Repair"

    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"

    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.CASCADE, related_name="maintenance_records"
    )
    service_type = models.CharField(
        max_length=25, choices=ServiceType.choices, default=ServiceType.ROUTINE
    )
    description = models.TextField(blank=True)
    service_date = models.DateField(default=date.today)
    odometer_at_service_km = models.FloatField(default=0.0)
    cost = models.FloatField(default=0.0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.COMPLETED)
    components_replaced = models.CharField(max_length=255, blank=True)
    next_service_due_km = models.FloatField(default=0.0)
    performed_by = models.CharField(max_length=120, blank=True, default="FleetPulse Service Center")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-service_date", "-created_at"]

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        if self.odometer_at_service_km <= 0:
            self.odometer_at_service_km = self.vehicle.total_distance_km
        if self.next_service_due_km <= 0:
            self.next_service_due_km = self.odometer_at_service_km + 15000.0
        super().save(*args, **kwargs)

        v = self.vehicle
        if self.status == self.Status.COMPLETED:
            v.last_service_date = self.service_date
            v.last_service_km = max(v.last_service_km, self.odometer_at_service_km)
            if v.status == Vehicle.Status.UNDER_MAINTENANCE:
                v.status = Vehicle.Status.IDLE
            if self.service_type == self.ServiceType.BATTERY:
                v.battery_health_pct = 98.0
            if self.service_type in (self.ServiceType.ENGINE, self.ServiceType.ROUTINE):
                v.engine_temp_c = min(v.engine_temp_c, 88.0)
            v.save(update_fields=["last_service_date", "last_service_km", "status", "battery_health_pct", "engine_temp_c", "updated_at"])
        elif self.status == self.Status.IN_PROGRESS:
            v.status = Vehicle.Status.UNDER_MAINTENANCE
            v.save(update_fields=["status", "updated_at"])

        if is_new and self.cost > 0:
            Expense.objects.create(
                vehicle=self.vehicle,
                expense_type=Expense.ExpenseType.MAINTENANCE,
                amount=self.cost,
                description=f"{self.get_service_type_display()}: {self.components_replaced or self.description[:80]}",
                incurred_at=self.service_date,
            )

    def __str__(self):
        return f"{self.vehicle.vehicle_code} - {self.service_type} ({self.service_date})"


class MaintenancePrediction(models.Model):
    class RiskLevel(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"

    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.CASCADE, related_name="maintenance_predictions"
    )
    risk_level = models.CharField(max_length=15, choices=RiskLevel.choices)
    risk_score = models.FloatField()
    confidence = models.FloatField(default=0.0)
    probabilities = models.JSONField(default=dict)
    feature_snapshot = models.JSONField(default=dict)
    top_factors = models.JSONField(default=list)
    recommendation = models.CharField(max_length=255)
    model_version = models.CharField(max_length=30, default="rf-v1.0")
    predicted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-predicted_at"]

    def __str__(self):
        return f"{self.vehicle.vehicle_code}: {self.risk_level} ({self.risk_score})"
