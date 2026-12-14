"""Driver management, licensing, attendance, and performance scoring models."""
from datetime import date, timedelta

from django.conf import settings
from django.db import models


class Driver(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        ON_TRIP = "ON_TRIP", "On Trip"
        OFF_DUTY = "OFF_DUTY", "Off Duty"
        ON_LEAVE = "ON_LEAVE", "On Leave"

    class Attendance(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        ON_LEAVE = "ON_LEAVE", "On Leave"

    driver_code = models.CharField(max_length=20, unique=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="driver_profile",
    )
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=25)
    email = models.EmailField(blank=True)
    licence_number = models.CharField(max_length=40, unique=True)
    licence_expiry = models.DateField()
    experience_years = models.PositiveIntegerField(default=3)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    attendance_status = models.CharField(
        max_length=20, choices=Attendance.choices, default=Attendance.PRESENT
    )
    total_trips = models.PositiveIntegerField(default=0)
    completed_trips = models.PositiveIntegerField(default=0)
    on_time_trips = models.PositiveIntegerField(default=0)
    total_distance_km = models.FloatField(default=0.0)
    fuel_efficiency_kmpl = models.FloatField(default=5.5)
    speed_violations = models.PositiveIntegerField(default=0)
    idle_minutes = models.PositiveIntegerField(default=0)
    performance_score = models.FloatField(default=88.0)
    joined_date = models.DateField(default=date.today)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["driver_code"]

    @property
    def on_time_delivery_pct(self) -> float:
        if self.completed_trips == 0:
            return 100.0
        return round((self.on_time_trips / self.completed_trips) * 100.0, 1)

    @property
    def is_licence_expiring_soon(self) -> bool:
        return self.licence_expiry <= date.today() + timedelta(days=30)

    def recalculate_performance(self, save=True):
        """Compute weighted driver performance score (0-100) from operational metrics."""
        on_time_pct = self.on_time_delivery_pct
        efficiency_score = min(100.0, max(35.0, (self.fuel_efficiency_kmpl / 8.0) * 100.0))
        violation_penalty = min(35.0, self.speed_violations * 3.5)
        idle_penalty = min(15.0, (self.idle_minutes / 60.0) * 1.5)
        raw = 0.45 * on_time_pct + 0.35 * efficiency_score + 20.0 - violation_penalty - idle_penalty
        self.performance_score = round(min(100.0, max(10.0, raw)), 1)
        if save:
            self.save(update_fields=["performance_score", "updated_at"])
        return self.performance_score

    def __str__(self):
        return f"{self.driver_code} - {self.full_name}"
