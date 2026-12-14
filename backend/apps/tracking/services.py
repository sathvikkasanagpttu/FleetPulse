"""Telemetry ingestion, Redis live caching, alert evaluation, and Channels broadcasting."""
import math
from datetime import timedelta
from decimal import Decimal

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

from apps.accounts.models import CompanySettings
from apps.trips.models import Trip
from apps.vehicles.models import Vehicle

from .cache import set_vehicle_live_state
from .models import Geofence, GPSLocation, TrackingAlert

FLEET_LIVE_GROUP = "fleet_live"


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlambda = math.radians(lon2 - lon1)
    x = math.sin(dlambda) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
    bearing = math.degrees(math.atan2(x, y))
    return round((bearing + 360.0) % 360.0, 1)


def min_distance_to_polyline_meters(lat: float, lng: float, polyline: list) -> float:
    if not polyline:
        return 0.0
    return min(haversine_meters(lat, lng, float(pt[0]), float(pt[1])) for pt in polyline if len(pt) >= 2)


def derive_telemetry_status(speed_kmh: float, ignition_on: bool) -> str:
    if not ignition_on:
        return GPSLocation.TelemetryStatus.STOPPED
    if speed_kmh >= 3.0:
        return GPSLocation.TelemetryStatus.MOVING
    return GPSLocation.TelemetryStatus.IDLE


def _create_alert_if_not_recent(
    vehicle: Vehicle,
    trip: Trip | None,
    alert_type: str,
    severity: str,
    message: str,
    lat: float,
    lng: float,
    cooldown_seconds: int = 35,
) -> TrackingAlert | None:
    recent_cutoff = timezone.now() - timedelta(seconds=cooldown_seconds)
    exists = TrackingAlert.objects.filter(
        vehicle=vehicle,
        alert_type=alert_type,
        is_resolved=False,
        created_at__gte=recent_cutoff,
    ).exists()
    if exists:
        return None
    return TrackingAlert.objects.create(
        vehicle=vehicle,
        trip=trip,
        alert_type=alert_type,
        severity=severity,
        message=message,
        latitude=Decimal(str(round(lat, 6))),
        longitude=Decimal(str(round(lng, 6))),
    )


def broadcast_to_fleet_live(handler_type: str, payload: dict) -> None:
    try:
        channel_layer = get_channel_layer()
        if channel_layer is not None:
            async_to_sync(channel_layer.group_send)(
                FLEET_LIVE_GROUP,
                {"type": handler_type, "payload": payload},
            )
    except Exception:
        pass


def build_vehicle_live_dict(vehicle: Vehicle, active_trip: Trip | None = None, telemetry_status: str | None = None, ignition_on: bool | None = None, is_simulated: bool = False) -> dict:
    if telemetry_status is None:
        if vehicle.status == Vehicle.Status.INACTIVE:
            telemetry_status = GPSLocation.TelemetryStatus.OFFLINE
        elif vehicle.status == Vehicle.Status.UNDER_MAINTENANCE:
            telemetry_status = GPSLocation.TelemetryStatus.STOPPED
        elif (vehicle.latest_speed_kmh or 0.0) >= 3.0:
            telemetry_status = GPSLocation.TelemetryStatus.MOVING
        elif vehicle.status == Vehicle.Status.ACTIVE:
            telemetry_status = GPSLocation.TelemetryStatus.MOVING
        else:
            telemetry_status = GPSLocation.TelemetryStatus.IDLE

    if ignition_on is None:
        ignition_on = telemetry_status in (GPSLocation.TelemetryStatus.MOVING, GPSLocation.TelemetryStatus.IDLE)

    if active_trip is None:
        active_trip = vehicle.trips.filter(status=Trip.Status.IN_PROGRESS).first()

    return {
        "id": vehicle.id,
        "vehicle_id": vehicle.id,
        "vehicle_code": vehicle.vehicle_code,
        "registration_number": vehicle.registration_number,
        "vehicle_type": vehicle.vehicle_type,
        "model_name": vehicle.model_name,
        "status": vehicle.status,
        "telemetry_status": telemetry_status,
        "ignition_on": ignition_on,
        "driver_name": vehicle.current_driver.full_name if vehicle.current_driver else None,
        "driver_code": vehicle.current_driver.driver_code if vehicle.current_driver else None,
        "latitude": float(vehicle.latest_latitude) if vehicle.latest_latitude is not None else None,
        "longitude": float(vehicle.latest_longitude) if vehicle.latest_longitude is not None else None,
        "speed_kmh": vehicle.latest_speed_kmh,
        "heading": vehicle.latest_heading,
        "engine_temp_c": vehicle.engine_temp_c,
        "battery_health_pct": vehicle.battery_health_pct,
        "tank_level_pct": vehicle.tank_level_pct,
        "total_distance_km": vehicle.total_distance_km,
        "last_seen_at": vehicle.last_seen_at.isoformat() if vehicle.last_seen_at else None,
        "active_trip_id": active_trip.id if active_trip else None,
        "active_trip_code": active_trip.trip_code if active_trip else None,
        "active_trip_route": active_trip.route_polyline if active_trip else [],
        "is_simulated": is_simulated,
    }


def ingest_gps_telemetry(
    vehicle: Vehicle,
    latitude: float,
    longitude: float,
    speed_kmh: float = 0.0,
    heading: float | None = None,
    ignition_on: bool = True,
    engine_temp_c: float | None = None,
    battery_health_pct: float | None = None,
    fuel_level_pct: float | None = None,
    trip: Trip | None = None,
    is_simulated: bool = False,
) -> dict:
    """Validate, persist GPSLocation, cache in Redis, evaluate alerts, and broadcast over fleet_live."""
    now = timezone.now()
    settings_obj = CompanySettings.get_solo()

    if trip is None:
        trip = Trip.objects.filter(vehicle=vehicle, status=Trip.Status.IN_PROGRESS).first()

    prev_lat, prev_lng = vehicle.latest_latitude, vehicle.latest_longitude
    if heading is None:
        if prev_lat is not None and prev_lng is not None and (prev_lat != latitude or prev_lng != longitude):
            heading = compute_bearing(prev_lat, prev_lng, latitude, longitude)
        else:
            heading = vehicle.latest_heading or 0.0

    step_km = 0.0
    if prev_lat is not None and prev_lng is not None:
        step_km = haversine_meters(prev_lat, prev_lng, latitude, longitude) / 1000.0
        if step_km > 25.0:
            step_km = 0.0

    speed_val = round(max(0.0, float(speed_kmh)), 1)
    if not ignition_on:
        speed_val = 0.0
    telemetry_status = derive_telemetry_status(speed_val, ignition_on)

    temp = float(engine_temp_c if engine_temp_c is not None else vehicle.engine_temp_c)
    battery = float(battery_health_pct if battery_health_pct is not None else vehicle.battery_health_pct)
    fuel_pct = float(fuel_level_pct if fuel_level_pct is not None else vehicle.tank_level_pct)

    gps = GPSLocation.objects.create(
        vehicle=vehicle,
        trip=trip,
        latitude=Decimal(str(round(latitude, 6))),
        longitude=Decimal(str(round(longitude, 6))),
        speed_kmh=speed_val,
        heading=round(float(heading) % 360.0, 1),
        ignition_on=ignition_on,
        status=telemetry_status,
        engine_temp_c=round(temp, 1),
        battery_health_pct=round(battery, 1),
        fuel_level_pct=round(fuel_pct, 1),
        is_simulated=is_simulated,
    )

    vehicle.latest_latitude = round(latitude, 6)
    vehicle.latest_longitude = round(longitude, 6)
    vehicle.latest_speed_kmh = speed_val
    vehicle.latest_heading = round(float(heading) % 360.0, 1)
    vehicle.engine_temp_c = round(temp, 1)
    vehicle.battery_health_pct = round(battery, 1)
    vehicle.tank_level_pct = round(fuel_pct, 1)
    vehicle.last_seen_at = now
    if step_km > 0:
        vehicle.total_distance_km = round(vehicle.total_distance_km + step_km, 2)
    if vehicle.status != Vehicle.Status.UNDER_MAINTENANCE:
        vehicle.status = Vehicle.Status.ACTIVE if telemetry_status == GPSLocation.TelemetryStatus.MOVING else Vehicle.Status.IDLE
    vehicle.save()

    live_vehicle = build_vehicle_live_dict(
        vehicle,
        active_trip=trip,
        telemetry_status=telemetry_status,
        ignition_on=ignition_on,
        is_simulated=is_simulated,
    )
    set_vehicle_live_state(vehicle.id, live_vehicle)

    new_alerts = []

    # 1. Overspeed check
    if speed_val > settings_obj.speed_limit_kmh:
        alert = _create_alert_if_not_recent(
            vehicle,
            trip,
            TrackingAlert.AlertType.OVERSPEED,
            TrackingAlert.Severity.WARNING if speed_val < settings_obj.speed_limit_kmh + 20 else TrackingAlert.Severity.CRITICAL,
            f"Speed {speed_val:.0f} km/h exceeds limit ({settings_obj.speed_limit_kmh:.0f} km/h)",
            latitude,
            longitude,
        )
        if alert:
            new_alerts.append(alert)
            if vehicle.current_driver:
                drv = vehicle.current_driver
                drv.speed_violations += 1
                drv.recalculate_performance(save=True)

    # 2. High Engine Temperature check
    if temp >= 102.0:
        alert = _create_alert_if_not_recent(
            vehicle,
            trip,
            TrackingAlert.AlertType.HIGH_ENGINE_TEMP,
            TrackingAlert.Severity.CRITICAL,
            f"Engine temperature critical: {temp:.1f}°C",
            latitude,
            longitude,
        )
        if alert:
            new_alerts.append(alert)

    # 3. Low Battery check
    if battery <= 45.0:
        alert = _create_alert_if_not_recent(
            vehicle,
            trip,
            TrackingAlert.AlertType.LOW_BATTERY,
            TrackingAlert.Severity.WARNING,
            f"Battery health degraded to {battery:.0f}%",
            latitude,
            longitude,
        )
        if alert:
            new_alerts.append(alert)

    # 4. Route deviation check
    if trip and trip.route_polyline:
        dev_m = min_distance_to_polyline_meters(latitude, longitude, trip.route_polyline)
        if dev_m > settings_obj.route_deviation_meters:
            alert = _create_alert_if_not_recent(
                vehicle,
                trip,
                TrackingAlert.AlertType.ROUTE_DEVIATION,
                TrackingAlert.Severity.WARNING,
                f"Deviated {dev_m:.0f}m from planned route ({trip.trip_code})",
                latitude,
                longitude,
            )
            if alert:
                new_alerts.append(alert)

    # 5. Unexpected stop check
    if trip and speed_val < 2.0:
        recent_points = list(GPSLocation.objects.filter(vehicle=vehicle).order_by("-timestamp")[:3])
        if len(recent_points) == 3 and all(p.speed_kmh < 2.0 for p in recent_points):
            if vehicle.current_driver:
                drv = vehicle.current_driver
                drv.idle_minutes += 1
                drv.save(update_fields=["idle_minutes", "updated_at"])
            alert = _create_alert_if_not_recent(
                vehicle,
                trip,
                TrackingAlert.AlertType.UNEXPECTED_STOP,
                TrackingAlert.Severity.WARNING,
                f"Unexpected stationary stop during active trip {trip.trip_code}",
                latitude,
                longitude,
                cooldown_seconds=90,
            )
            if alert:
                new_alerts.append(alert)

    # 6. Restricted geofence breach
    for gf in Geofence.objects.filter(is_active=True, zone_type=Geofence.ZoneType.RESTRICTED):
        dist = haversine_meters(latitude, longitude, gf.center_lat, gf.center_lng)
        if dist <= gf.radius_meters:
            alert = _create_alert_if_not_recent(
                vehicle,
                trip,
                TrackingAlert.AlertType.GEOFENCE_BREACH,
                TrackingAlert.Severity.CRITICAL,
                f"Entered restricted geofence: {gf.name}",
                latitude,
                longitude,
            )
            if alert:
                new_alerts.append(alert)

    serialized_alerts = [
        {
            "id": a.id,
            "vehicle_id": vehicle.id,
            "vehicle_code": vehicle.vehicle_code,
            "registration_number": vehicle.registration_number,
            "alert_type": a.alert_type,
            "severity": a.severity,
            "message": a.message,
            "latitude": float(a.latitude) if a.latitude is not None else None,
            "longitude": float(a.longitude) if a.longitude is not None else None,
            "is_resolved": a.is_resolved,
            "created_at": a.created_at.isoformat(),
        }
        for a in new_alerts
    ]

    # Broadcast location_update event to fleet_live group
    location_payload = {
        "type": "location_update",
        "event": "telemetry_update",
        "vehicle": live_vehicle,
        "alerts": serialized_alerts,
    }
    broadcast_to_fleet_live("location_update", location_payload)

    # Also broadcast discrete new_alert events
    for alert_dict in serialized_alerts:
        broadcast_to_fleet_live(
            "new_alert",
            {
                "type": "new_alert",
                "alert": alert_dict,
            },
        )

    return {
        "gps": gps,
        "alerts": new_alerts,
        "live_vehicle": live_vehicle,
        "payload": location_payload,
    }
