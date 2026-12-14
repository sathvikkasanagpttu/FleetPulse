"""Connected trip lifecycle services linking Trips -> Vehicles -> Drivers -> Fuel -> ML Maintenance."""
from django.db import transaction
from django.utils import timezone

from apps.drivers.models import Driver
from apps.vehicles.models import Vehicle

from .models import RouteStop, Trip


@transaction.atomic
def start_trip(trip: Trip) -> Trip:
    now = timezone.now()
    trip.status = Trip.Status.IN_PROGRESS
    if not trip.started_at:
        trip.started_at = now
    trip.save(update_fields=["status", "started_at", "updated_at"])

    vehicle = trip.vehicle
    vehicle.status = Vehicle.Status.ACTIVE
    vehicle.current_driver = trip.driver
    if vehicle.latest_latitude is None:
        vehicle.latest_latitude = trip.source_lat
        vehicle.latest_longitude = trip.source_lng
    vehicle.save(
        update_fields=[
            "status",
            "current_driver",
            "latest_latitude",
            "latest_longitude",
            "updated_at",
        ]
    )

    driver = trip.driver
    driver.status = Driver.Status.ON_TRIP
    driver.save(update_fields=["status", "updated_at"])
    return trip


@transaction.atomic
def complete_trip(
    trip: Trip,
    actual_distance_km: float | None = None,
    actual_fuel_liters: float | None = None,
) -> dict:
    now = timezone.now()
    if trip.status == Trip.Status.COMPLETED:
        return {"trip": trip, "already_completed": True}

    distance = float(
        actual_distance_km
        if actual_distance_km is not None and actual_distance_km > 0
        else (trip.actual_distance_km or trip.planned_distance_km or 0.0)
    )
    fuel_used = float(
        actual_fuel_liters
        if actual_fuel_liters is not None and actual_fuel_liters > 0
        else (trip.actual_fuel_liters or trip.planned_fuel_liters or (distance / 5.2 if distance else 0.0))
    )

    trip.status = Trip.Status.COMPLETED
    trip.completed_at = now
    if not trip.started_at:
        trip.started_at = trip.scheduled_start or now
    trip.actual_distance_km = round(distance, 2)
    trip.actual_fuel_liters = round(fuel_used, 2)
    trip.actual_duration_min = round(
        max(15.0, (now - trip.started_at).total_seconds() / 60.0), 1
    )
    if trip.scheduled_end:
        trip.on_time = now <= trip.scheduled_end
    trip.save()

    # Mark pending stops completed
    trip.stops.filter(status__in=[RouteStop.StopStatus.PENDING, RouteStop.StopStatus.ARRIVED]).update(
        status=RouteStop.StopStatus.COMPLETED, completed_at=now
    )

    # Update Vehicle odometer & location
    vehicle = trip.vehicle
    vehicle.total_distance_km = round(vehicle.total_distance_km + distance, 2)
    vehicle.latest_latitude = trip.destination_lat
    vehicle.latest_longitude = trip.destination_lng
    vehicle.latest_speed_kmh = 0.0
    vehicle.last_seen_at = now
    tank_burn_pct = (fuel_used / max(vehicle.fuel_capacity_liters, 1.0)) * 100.0
    vehicle.tank_level_pct = round(max(5.0, vehicle.tank_level_pct - tank_burn_pct), 1)
    # If no other active trips for this vehicle, set status IDLE
    other_active = Trip.objects.filter(vehicle=vehicle, status=Trip.Status.IN_PROGRESS).exclude(pk=trip.pk).exists()
    if not other_active and vehicle.status == Vehicle.Status.ACTIVE:
        vehicle.status = Vehicle.Status.IDLE
    vehicle.save()

    # Update Driver metrics & performance score
    driver = trip.driver
    driver.total_trips += 1
    driver.completed_trips += 1
    if trip.on_time:
        driver.on_time_trips += 1
    driver.total_distance_km = round(driver.total_distance_km + distance, 2)
    if fuel_used > 0 and distance > 0:
        trip_eff = distance / fuel_used
        # Exponential moving average with existing fuel efficiency
        driver.fuel_efficiency_kmpl = round(0.7 * driver.fuel_efficiency_kmpl + 0.3 * trip_eff, 2)
    other_driver_active = Trip.objects.filter(driver=driver, status=Trip.Status.IN_PROGRESS).exclude(pk=trip.pk).exists()
    if not other_driver_active:
        driver.status = Driver.Status.AVAILABLE
    driver.recalculate_performance(save=False)
    driver.save()

    # Trigger predictive maintenance re-scoring for this vehicle
    from apps.maintenance.services import evaluate_vehicle_maintenance

    prediction = evaluate_vehicle_maintenance(vehicle)

    return {
        "trip": trip,
        "already_completed": False,
        "vehicle_total_distance_km": vehicle.total_distance_km,
        "driver_performance_score": driver.performance_score,
        "maintenance_risk": prediction.risk_level,
        "maintenance_risk_score": prediction.risk_score,
    }
