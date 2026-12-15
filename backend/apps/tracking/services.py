"""Telemetry ingestion, data hygiene, Redis live caching, alert evaluation, and offline detection."""
import math
from datetime import datetime, timedelta
from decimal import Decimal

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.cache import cache
from django.db.models import F
from django.utils import timezone

from apps.accounts.models import CompanySettings
from apps.trips.models import Trip
from apps.vehicles.models import Vehicle

from .cache import get_vehicle_live_state, set_vehicle_live_state
from .models import Geofence, GPSLocation, TrackerDevice, TrackingAlert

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
    lat: float | None,
    lng: float | None,
    cooldown_seconds: int = 45,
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
        latitude=Decimal(str(round(lat, 6))) if lat is not None else None,
        longitude=Decimal(str(round(lng, 6))) if lng is not None else None,
    )


def _serialize_alert(a: TrackingAlert, vehicle: Vehicle) -> dict:
    return {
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


def build_vehicle_live_dict(
    vehicle: Vehicle,
    active_trip: Trip | None = None,
    telemetry_status: str | None = None,
    ignition_on: bool | None = None,
    is_simulated: bool = False,
) -> dict:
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
        ignition_on = telemetry_status in (
            GPSLocation.TelemetryStatus.MOVING,
            GPSLocation.TelemetryStatus.IDLE,
        )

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
    tracker_device: TrackerDevice | None = None,
    device_timestamp: datetime | None = None,
    idempotency_key: str = "",
    is_simulated: bool = False,
) -> dict:
    """
    Validate, deduplicate, guard against out-of-order & impossible GPS jumps,
    persist GPSLocation, cache in Redis, evaluate alerts, and broadcast over fleet_live.
    """
    now = timezone.now()
    event_ts = device_timestamp or now
    if timezone.is_naive(event_ts):
        event_ts = timezone.make_aware(event_ts, timezone.get_current_timezone())

    # 0. Sanity validation (NaN, Inf, null-island 0,0)
    if (
        math.isnan(latitude)
        or math.isnan(longitude)
        or math.isinf(latitude)
        or math.isinf(longitude)
        or (abs(latitude) < 1e-6 and abs(longitude) < 1e-6)
    ):
        raise ValueError("Invalid GPS fix coordinates (NaN/Inf or null-island 0,0).")

    settings_obj = CompanySettings.get_solo()
    if trip is None:
        trip = Trip.objects.filter(vehicle=vehicle, status=Trip.Status.IN_PROGRESS).first()

    # 1. Idempotency check
    effective_idem = idempotency_key.strip()
    if not effective_idem and device_timestamp is not None:
        effective_idem = f"{vehicle.id}:{event_ts.isoformat()}"

    if effective_idem:
        existing = GPSLocation.objects.filter(vehicle=vehicle, idempotency_key=effective_idem).first()
        if existing:
            return {
                "gps": existing,
                "alerts": [],
                "live_vehicle": build_vehicle_live_dict(vehicle, active_trip=trip),
                "duplicate": True,
                "out_of_order": False,
                "outlier_filtered": False,
                "live_state_updated": False,
            }

    speed_val = round(max(0.0, float(speed_kmh)), 1)
    if not ignition_on:
        speed_val = 0.0
    telemetry_status = derive_telemetry_status(speed_val, ignition_on)

    temp = float(engine_temp_c if engine_temp_c is not None else vehicle.engine_temp_c)
    battery = float(battery_health_pct if battery_health_pct is not None else vehicle.battery_health_pct)
    fuel_pct = float(fuel_level_pct if fuel_level_pct is not None else vehicle.tank_level_pct)

    # 2. Out-of-order delayed packet check: store for history replay, do NOT overwrite newer live state
    is_out_of_order = bool(vehicle.last_seen_at and event_ts < vehicle.last_seen_at)
    if is_out_of_order:
        gps = GPSLocation.objects.create(
            vehicle=vehicle,
            trip=trip,
            tracker_device=tracker_device,
            latitude=Decimal(str(round(latitude, 6))),
            longitude=Decimal(str(round(longitude, 6))),
            speed_kmh=speed_val,
            heading=round(float(heading if heading is not None else (vehicle.latest_heading or 0.0)) % 360.0, 1),
            ignition_on=ignition_on,
            status=telemetry_status,
            engine_temp_c=round(temp, 1),
            battery_health_pct=round(battery, 1),
            fuel_level_pct=round(fuel_pct, 1),
            is_simulated=is_simulated,
            is_outlier=False,
            outlier_reason="Delayed out-of-order packet (live state preserved)",
            idempotency_key=effective_idem,
            device_timestamp=event_ts,
        )
        return {
            "gps": gps,
            "alerts": [],
            "live_vehicle": get_vehicle_live_state(vehicle.id) or build_vehicle_live_dict(vehicle, active_trip=trip),
            "duplicate": False,
            "out_of_order": True,
            "outlier_filtered": False,
            "live_state_updated": False,
        }

    # 3. GPS jump / impossible implied speed filter
    prev_lat, prev_lng = vehicle.latest_latitude, vehicle.latest_longitude
    step_km = 0.0
    if prev_lat is not None and prev_lng is not None:
        dist_m = haversine_meters(prev_lat, prev_lng, latitude, longitude)
        step_km = dist_m / 1000.0
        if vehicle.last_seen_at:
            dt_seconds = max(1.0, (event_ts - vehicle.last_seen_at).total_seconds())
            implied_kmh = step_km / (dt_seconds / 3600.0)
            max_allowed = getattr(settings, "MAX_IMPLIED_SPEED_KMH", 200.0)
            if dist_m > 500.0 and dt_seconds <= 3600.0 and implied_kmh > max_allowed:
                reason = f"Impossible GPS jump: {step_km:.1f} km in {dt_seconds:.0f}s ({implied_kmh:.0f} km/h)"
                gps = GPSLocation.objects.create(
                    vehicle=vehicle,
                    trip=trip,
                    tracker_device=tracker_device,
                    latitude=Decimal(str(round(latitude, 6))),
                    longitude=Decimal(str(round(longitude, 6))),
                    speed_kmh=speed_val,
                    heading=round(float(heading if heading is not None else (vehicle.latest_heading or 0.0)) % 360.0, 1),
                    ignition_on=ignition_on,
                    status=telemetry_status,
                    engine_temp_c=round(temp, 1),
                    battery_health_pct=round(battery, 1),
                    fuel_level_pct=round(fuel_pct, 1),
                    is_simulated=is_simulated,
                    is_outlier=True,
                    outlier_reason=reason,
                    idempotency_key=effective_idem,
                    device_timestamp=event_ts,
                )
                return {
                    "gps": gps,
                    "alerts": [],
                    "live_vehicle": get_vehicle_live_state(vehicle.id) or build_vehicle_live_dict(vehicle, active_trip=trip),
                    "duplicate": False,
                    "out_of_order": False,
                    "outlier_filtered": True,
                    "live_state_updated": False,
                }
        # Filter tiny stationary GPS drift from odometer
        if step_km < 0.015 or (speed_val < 2.0 and step_km < 0.05):
            step_km = 0.0
        elif step_km > 25.0:
            step_km = 0.0

    if heading is None:
        if prev_lat is not None and prev_lng is not None and (prev_lat != latitude or prev_lng != longitude):
            heading = compute_bearing(prev_lat, prev_lng, latitude, longitude)
        else:
            heading = vehicle.latest_heading or 0.0

    gps = GPSLocation.objects.create(
        vehicle=vehicle,
        trip=trip,
        tracker_device=tracker_device,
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
        is_outlier=False,
        idempotency_key=effective_idem,
        device_timestamp=event_ts,
    )

    vehicle.latest_latitude = round(latitude, 6)
    vehicle.latest_longitude = round(longitude, 6)
    vehicle.latest_speed_kmh = speed_val
    vehicle.latest_heading = round(float(heading) % 360.0, 1)
    vehicle.engine_temp_c = round(temp, 1)
    vehicle.battery_health_pct = round(battery, 1)
    vehicle.tank_level_pct = round(fuel_pct, 1)
    vehicle.last_seen_at = event_ts
    if step_km > 0:
        vehicle.total_distance_km = round(vehicle.total_distance_km + step_km, 2)
    if vehicle.status != Vehicle.Status.UNDER_MAINTENANCE:
        vehicle.status = (
            Vehicle.Status.ACTIVE
            if telemetry_status == GPSLocation.TelemetryStatus.MOVING
            else Vehicle.Status.IDLE
        )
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

    # 4. Overspeed check
    if speed_val > settings_obj.speed_limit_kmh:
        alert = _create_alert_if_not_recent(
            vehicle,
            trip,
            TrackingAlert.AlertType.OVERSPEED,
            TrackingAlert.Severity.WARNING
            if speed_val < settings_obj.speed_limit_kmh + 20
            else TrackingAlert.Severity.CRITICAL,
            f"Speed {speed_val:.0f} km/h exceeds limit ({settings_obj.speed_limit_kmh:.0f} km/h)",
            latitude,
            longitude,
        )
        if alert:
            new_alerts.append(alert)
            if vehicle.current_driver:
                drv = vehicle.current_driver
                drv.speed_violations = F("speed_violations") + 1
                drv.save(update_fields=["speed_violations", "updated_at"])
                drv.refresh_from_db()
                drv.recalculate_performance(save=True)

    # 5. High Engine Temperature & Low Battery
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

    # 6. Route deviation check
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

    # 7. Prolonged Idling & Unexpected Stop checks
    if telemetry_status == GPSLocation.TelemetryStatus.IDLE:
        idle_cutoff = event_ts - timedelta(minutes=settings_obj.idle_threshold_minutes)
        recent_idle = list(
            GPSLocation.objects.filter(vehicle=vehicle, is_outlier=False, device_timestamp__gte=idle_cutoff)
            .order_by("device_timestamp")
            .values_list("status", "device_timestamp")
        )
        if len(recent_idle) >= 2 and all(st == GPSLocation.TelemetryStatus.IDLE for st, _ in recent_idle):
            idle_span_min = (recent_idle[-1][1] - recent_idle[0][1]).total_seconds() / 60.0
            if idle_span_min >= settings_obj.idle_threshold_minutes:
                alert = _create_alert_if_not_recent(
                    vehicle,
                    trip,
                    TrackingAlert.AlertType.PROLONGED_IDLE,
                    TrackingAlert.Severity.WARNING,
                    f"Engine idling stationary for {idle_span_min:.0f} min",
                    latitude,
                    longitude,
                    cooldown_seconds=180,
                )
                if alert:
                    new_alerts.append(alert)

    if trip and speed_val < 2.0:
        recent_points = list(
            GPSLocation.objects.filter(vehicle=vehicle, is_outlier=False).order_by("-device_timestamp")[:3]
        )
        if len(recent_points) == 3 and all(p.speed_kmh < 2.0 for p in recent_points):
            if vehicle.current_driver:
                drv = vehicle.current_driver
                drv.idle_minutes = F("idle_minutes") + 1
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

    # 8. Geofence Entry / Exit / Restricted Breach
    for gf in Geofence.objects.filter(is_active=True):
        dist = haversine_meters(latitude, longitude, gf.center_lat, gf.center_lng)
        is_inside = dist <= gf.radius_meters
        gf_cache_key = f"geofence_state:{vehicle.id}:{gf.id}"
        was_inside = cache.get(gf_cache_key)

        if gf.zone_type == Geofence.ZoneType.RESTRICTED and is_inside:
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
        elif was_inside is not None and is_inside != was_inside:
            evt_type = (
                TrackingAlert.AlertType.GEOFENCE_ENTRY
                if is_inside
                else TrackingAlert.AlertType.GEOFENCE_EXIT
            )
            verb = "Entered" if is_inside else "Exited"
            alert = _create_alert_if_not_recent(
                vehicle,
                trip,
                evt_type,
                TrackingAlert.Severity.INFO,
                f"{verb} geofence {gf.name} ({gf.zone_type})",
                latitude,
                longitude,
                cooldown_seconds=60,
            )
            if alert:
                new_alerts.append(alert)

        cache.set(gf_cache_key, is_inside, timeout=86400)

    serialized_alerts = [_serialize_alert(a, vehicle) for a in new_alerts]

    location_payload = {
        "type": "location_update",
        "event": "telemetry_update",
        "vehicle": live_vehicle,
        "alerts": serialized_alerts,
    }
    broadcast_to_fleet_live("location_update", location_payload)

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
        "duplicate": False,
        "out_of_order": False,
        "outlier_filtered": False,
        "live_state_updated": True,
    }


def check_stale_vehicles(offline_seconds: int | None = None) -> list[dict]:
    """Detect vehicles whose GPS heartbeat has gone stale and mark them OFFLINE + emit alerts."""
    settings_obj = CompanySettings.get_solo()
    threshold = int(
        offline_seconds
        if offline_seconds is not None
        else (settings_obj.offline_threshold_seconds or getattr(settings, "TRACKER_OFFLINE_SECONDS", 300))
    )
    cutoff = timezone.now() - timedelta(seconds=threshold)

    stale_vehicles = (
        Vehicle.objects.exclude(status=Vehicle.Status.UNDER_MAINTENANCE)
        .exclude(status=Vehicle.Status.INACTIVE)
        .filter(last_seen_at__isnull=False, last_seen_at__lt=cutoff)
        .select_related("current_driver")
    )

    marked_offline = []
    for v in stale_vehicles:
        v.status = Vehicle.Status.INACTIVE
        v.latest_speed_kmh = 0.0
        v.save(update_fields=["status", "latest_speed_kmh", "updated_at"])

        live_v = build_vehicle_live_dict(
            v,
            telemetry_status=GPSLocation.TelemetryStatus.OFFLINE,
            ignition_on=False,
        )
        set_vehicle_live_state(v.id, live_v)

        alert = _create_alert_if_not_recent(
            v,
            None,
            TrackingAlert.AlertType.VEHICLE_OFFLINE,
            TrackingAlert.Severity.WARNING,
            f"Tracker signal lost for >{threshold}s (last seen {v.last_seen_at:%H:%M:%S})",
            v.latest_latitude,
            v.latest_longitude,
            cooldown_seconds=max(120, threshold),
        )
        serialized_alerts = [_serialize_alert(alert, v)] if alert else []
        broadcast_to_fleet_live(
            "location_update",
            {
                "type": "location_update",
                "event": "telemetry_update",
                "vehicle": live_v,
                "alerts": serialized_alerts,
            },
        )
        for ad in serialized_alerts:
            broadcast_to_fleet_live("new_alert", {"type": "new_alert", "alert": ad})

        marked_offline.append(live_v)

    return marked_offline
