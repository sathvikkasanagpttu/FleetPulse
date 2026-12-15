"""Accounts, role-based access control, company settings, and audit logging models."""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
        FLEET_MANAGER = "FLEET_MANAGER", "Fleet Manager"
        DRIVER = "DRIVER", "Driver"
        ANALYST = "ANALYST", "Analyst"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.FLEET_MANAGER,
    )
    phone = models.CharField(max_length=20, blank=True)
    department = models.CharField(max_length=80, blank=True, default="Operations")
    avatar_initials = models.CharField(max_length=4, blank=True)

    def save(self, *args, **kwargs):
        if not self.avatar_initials:
            name = (self.get_full_name() or self.username or "FP").strip()
            parts = name.split()
            self.avatar_initials = (
                (parts[0][0] + parts[-1][0]).upper()
                if len(parts) >= 2
                else name[:2].upper()
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.username} ({self.role})"


class CompanySettings(models.Model):
    """Organization-wide thresholds and configuration."""

    company_name = models.CharField(max_length=120, default="FleetPulse Logistics Pvt. Ltd.")
    currency_symbol = models.CharField(max_length=8, default="₹")
    speed_limit_kmh = models.FloatField(default=80.0)
    idle_threshold_minutes = models.PositiveIntegerField(default=15)
    maintenance_interval_km = models.PositiveIntegerField(default=15000)
    fuel_anomaly_threshold_pct = models.FloatField(default=25.0)
    route_deviation_meters = models.FloatField(default=1500.0)
    offline_threshold_seconds = models.PositiveIntegerField(default=300)
    gps_retention_days = models.PositiveIntegerField(default=90)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Company Settings"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AuditLog(models.Model):
    """Immutable audit log of sensitive operations."""

    actor = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs"
    )
    action = models.CharField(max_length=80)
    entity_type = models.CharField(max_length=60)
    entity_id = models.CharField(max_length=64, blank=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {self.action} {self.entity_type}#{self.entity_id}"
