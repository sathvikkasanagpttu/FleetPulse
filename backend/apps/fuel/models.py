"""Fuel purchase, mileage, cost-per-km, and consumption anomaly models."""
from django.db import models
from django.utils import timezone

from apps.accounts.models import CompanySettings
from apps.drivers.models import Driver
from apps.trips.models import Trip
from apps.vehicles.models import Expense, Vehicle


class FuelRecord(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="fuel_records")
    driver = models.ForeignKey(
        Driver, on_delete=models.SET_NULL, null=True, blank=True, related_name="fuel_records"
    )
    trip = models.ForeignKey(
        Trip, on_delete=models.SET_NULL, null=True, blank=True, related_name="fuel_records"
    )
    litres = models.FloatField()
    price_per_litre = models.FloatField(default=95.0)
    total_cost = models.FloatField(default=0.0)
    odometer_km = models.FloatField()
    distance_since_last_km = models.FloatField(default=0.0)
    calculated_mileage_kmpl = models.FloatField(default=0.0)
    cost_per_km = models.FloatField(default=0.0)
    station_name = models.CharField(max_length=120, blank=True, default="IOCL Highway Hub")
    is_anomaly = models.BooleanField(default=False)
    anomaly_reason = models.CharField(max_length=255, blank=True)
    filled_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-filled_at", "-created_at"]

    def compute_metrics(self):
        self.total_cost = round(float(self.litres) * float(self.price_per_litre), 2)
        if not self.distance_since_last_km or self.distance_since_last_km <= 0:
            prev = (
                FuelRecord.objects.filter(vehicle=self.vehicle, odometer_km__lt=self.odometer_km)
                .exclude(pk=self.pk)
                .order_by("-odometer_km")
                .first()
            )
            if prev:
                self.distance_since_last_km = round(max(0.0, self.odometer_km - prev.odometer_km), 2)
            elif self.trip and self.trip.actual_distance_km > 0:
                self.distance_since_last_km = self.trip.actual_distance_km
            else:
                self.distance_since_last_km = round(float(self.litres) * 5.0, 2)

        if self.litres > 0 and self.distance_since_last_km > 0:
            self.calculated_mileage_kmpl = round(self.distance_since_last_km / self.litres, 2)
            self.cost_per_km = round(self.total_cost / self.distance_since_last_km, 2)
        else:
            self.calculated_mileage_kmpl = 0.0
            self.cost_per_km = 0.0

        # Abnormal consumption detection against historical vehicle average or fleet baseline (5.0 km/l)
        hist = FuelRecord.objects.filter(vehicle=self.vehicle, calculated_mileage_kmpl__gt=0).exclude(pk=self.pk)
        baseline = (
            sum(h.calculated_mileage_kmpl for h in hist[:10]) / min(hist.count(), 10)
            if hist.exists()
            else 5.2
        )
        threshold_pct = CompanySettings.get_solo().fuel_anomaly_threshold_pct
        min_expected = baseline * (1.0 - threshold_pct / 100.0)
        if self.calculated_mileage_kmpl > 0 and self.calculated_mileage_kmpl < min_expected:
            self.is_anomaly = True
            drop_pct = ((baseline - self.calculated_mileage_kmpl) / max(baseline, 0.1)) * 100.0
            self.anomaly_reason = (
                f"Mileage {self.calculated_mileage_kmpl:.2f} km/l is {drop_pct:.0f}% below baseline ({baseline:.2f} km/l)"
            )
        else:
            self.is_anomaly = False
            self.anomaly_reason = ""

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        self.compute_metrics()
        super().save(*args, **kwargs)
        if is_new:
            # Update vehicle odometer if higher & refill tank estimate
            v = self.vehicle
            changed_fields = []
            if self.odometer_km > v.total_distance_km:
                v.total_distance_km = self.odometer_km
                changed_fields.append("total_distance_km")
            v.tank_level_pct = min(100.0, round(v.tank_level_pct + (self.litres / max(v.fuel_capacity_liters, 1.0)) * 100.0, 1))
            changed_fields.append("tank_level_pct")
            v.save(update_fields=changed_fields + ["updated_at"])

            # Create corresponding Expense entry
            Expense.objects.create(
                vehicle=self.vehicle,
                expense_type=Expense.ExpenseType.FUEL,
                amount=self.total_cost,
                description=f"Fuel fill {self.litres}L @ ₹{self.price_per_litre}/L ({self.station_name})",
                incurred_at=self.filled_at.date() if hasattr(self.filled_at, "date") else timezone.now().date(),
            )

    def __str__(self):
        return f"{self.vehicle.vehicle_code}: {self.litres}L (₹{self.total_cost})"
