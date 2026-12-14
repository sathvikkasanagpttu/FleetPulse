"""Vehicle registry and fleet expense models."""
from datetime import date, timedelta

from django.db import models

from apps.drivers.models import Driver


class Vehicle(models.Model):
    class VehicleType(models.TextChoices):
        HEAVY_TRUCK = "HEAVY_TRUCK", "Heavy Truck"
        DELIVERY_VAN = "DELIVERY_VAN", "Delivery Van"
        LIGHT_TRUCK = "LIGHT_TRUCK", "Light Truck"
        CONTAINER = "CONTAINER", "Container Carrier"
        EV_VAN = "EV_VAN", "Electric Van"

    class FuelType(models.TextChoices):
        DIESEL = "DIESEL", "Diesel"
        PETROL = "PETROL", "Petrol"
        ELECTRIC = "ELECTRIC", "Electric"
        CNG = "CNG", "CNG"
        HYBRID = "HYBRID", "Hybrid"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        IDLE = "IDLE", "Idle"
        UNDER_MAINTENANCE = "UNDER_MAINTENANCE", "Under Maintenance"
        INACTIVE = "INACTIVE", "Inactive"

    vehicle_code = models.CharField(max_length=20, unique=True)
    registration_number = models.CharField(max_length=30, unique=True)
    vehicle_type = models.CharField(
        max_length=25, choices=VehicleType.choices, default=VehicleType.HEAVY_TRUCK
    )
    manufacturer = models.CharField(max_length=60)
    model_name = models.CharField(max_length=80)
    year = models.PositiveIntegerField(default=2023)
    fuel_type = models.CharField(max_length=20, choices=FuelType.choices, default=FuelType.DIESEL)
    fuel_capacity_liters = models.FloatField(default=200.0)
    tank_level_pct = models.FloatField(default=78.0)
    capacity_kg = models.FloatField(default=10000.0)
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.ACTIVE)
    current_driver = models.ForeignKey(
        Driver,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_vehicles",
    )
    total_distance_km = models.FloatField(default=0.0)
    insurance_expiry = models.DateField()
    registration_expiry = models.DateField()
    last_service_date = models.DateField(null=True, blank=True)
    last_service_km = models.FloatField(default=0.0)
    engine_temp_c = models.FloatField(default=88.0)
    battery_health_pct = models.FloatField(default=92.0)
    historical_breakdowns = models.PositiveIntegerField(default=0)
    latest_latitude = models.FloatField(null=True, blank=True)
    latest_longitude = models.FloatField(null=True, blank=True)
    latest_speed_kmh = models.FloatField(default=0.0)
    latest_heading = models.FloatField(default=0.0)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["vehicle_code"]

    @property
    def km_since_last_service(self) -> float:
        return round(max(0.0, self.total_distance_km - self.last_service_km), 1)

    @property
    def vehicle_age_years(self) -> int:
        return max(0, date.today().year - self.year)

    @property
    def compliance_warning(self) -> bool:
        soon = date.today() + timedelta(days=30)
        return self.insurance_expiry <= soon or self.registration_expiry <= soon

    def __str__(self):
        return f"{self.vehicle_code} ({self.registration_number})"


class Expense(models.Model):
    class ExpenseType(models.TextChoices):
        FUEL = "FUEL", "Fuel"
        MAINTENANCE = "MAINTENANCE", "Maintenance"
        TOLL = "TOLL", "Toll"
        INSURANCE = "INSURANCE", "Insurance"
        PERMIT = "PERMIT", "Permit"
        OTHER = "OTHER", "Other"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="expenses")
    expense_type = models.CharField(max_length=25, choices=ExpenseType.choices)
    amount = models.FloatField()
    description = models.CharField(max_length=255, blank=True)
    incurred_at = models.DateField(default=date.today)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-incurred_at", "-created_at"]

    def __str__(self):
        return f"{self.vehicle.vehicle_code} {self.expense_type} ₹{self.amount}"
