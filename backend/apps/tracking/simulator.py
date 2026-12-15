"""Shared GPS simulation engine for FleetPulse live tracking."""
import random
import threading
import time

from django.db import close_old_connections

from apps.trips.models import Trip
from apps.vehicles.models import Vehicle

from .services import broadcast_to_fleet_live, compute_bearing, ingest_gps_telemetry

# Realistic Hyderabad & Outer Ring Road logistics corridors
SIMULATION_CORRIDORS = [
    # Corridor 1: Shamshabad Airport Hub -> ORR -> Gachibowli -> Madhapur -> Hitech City
    [
        (17.2403, 78.4294),
        (17.3020, 78.3890),
        (17.3650, 78.3590),
        (17.4401, 78.3489),
        (17.4483, 78.3915),
        (17.4580, 78.3730),
    ],
    # Corridor 2: Patancheru Industrial -> Kukatpally -> Begumpet -> Secunderabad -> Uppal
    [
        (17.5326, 78.2644),
        (17.4948, 78.3996),
        (17.4435, 78.4671),
        (17.4399, 78.4983),
        (17.4065, 78.5591),
    ],
    # Corridor 3: Gachibowli -> Jubilee Hills -> Banjara Hills -> LB Nagar -> Hayathnagar
    [
        (17.4401, 78.3489),
        (17.4326, 78.4071),
        (17.4156, 78.4347),
        (17.3850, 78.4867),
        (17.3457, 78.5522),
        (17.3260, 78.6040),
    ],
    # Corridor 4: ORR North Medchal -> Kompally -> Bowrampet -> Patancheru
    [
        (17.6295, 78.4810),
        (17.5690, 78.4840),
        (17.5420, 78.4150),
        (17.5326, 78.2644),
    ],
    # Corridor 5: Uppal -> Ghatkesar ORR -> Shamshabad
    [
        (17.4065, 78.5591),
        (17.4480, 78.6340),
        (17.3680, 78.6120),
        (17.2850, 78.5140),
        (17.2403, 78.4294),
    ],
]


def get_corridor_waypoints_for_vehicle(vehicle: Vehicle, idx: int) -> list[tuple[float, float]]:
    active_trip = (
        Trip.objects.filter(vehicle=vehicle, status=Trip.Status.IN_PROGRESS)
        .prefetch_related("stops")
        .first()
    )
    if active_trip and active_trip.route_polyline and len(active_trip.route_polyline) >= 2:
        return [(float(p[0]), float(p[1])) for p in active_trip.route_polyline if len(p) >= 2]
    return SIMULATION_CORRIDORS[idx % len(SIMULATION_CORRIDORS)]


def advance_vehicle_simulation_state(
    vehicle: Vehicle,
    waypoints: list[tuple[float, float]],
    state: dict,
) -> dict:
    """Single canonical step generator shared by both the in-process manager and CLI simulate_fleet."""
    if state["seg_idx"] >= len(waypoints) - 1:
        state["seg_idx"] = 0
        state["progress"] = 0.0
        state["direction"] = 1

    roll = random.random()
    if roll < 0.07:
        speed = random.uniform(83.0, 96.0)  # Overspeed event
        ignition_on = True
        step_delta = 0.22
    elif roll < 0.14:
        speed = 0.0  # Idle with ignition on
        ignition_on = True
        step_delta = 0.0
    elif roll < 0.18:
        speed = 0.0  # Stopped with ignition off
        ignition_on = False
        step_delta = 0.0
    else:
        speed = random.uniform(38.0, 72.0)
        ignition_on = True
        step_delta = random.uniform(0.14, 0.24)

    state["progress"] += step_delta * state["direction"]
    if state["progress"] >= 1.0:
        if state["seg_idx"] < len(waypoints) - 2:
            state["seg_idx"] += 1
            state["progress"] = 0.0
        else:
            state["direction"] = -1
            state["progress"] = 1.0
    elif state["progress"] <= 0.0:
        if state["seg_idx"] > 0:
            state["seg_idx"] -= 1
            state["progress"] = 1.0
        else:
            state["direction"] = 1
            state["progress"] = 0.0

    p1 = waypoints[state["seg_idx"]]
    p2 = waypoints[state["seg_idx"] + 1]
    t = max(0.0, min(1.0, state["progress"]))
    lat = round(p1[0] + (p2[0] - p1[0]) * t, 6)
    lng = round(p1[1] + (p2[1] - p1[1]) * t, 6)
    heading = (
        compute_bearing(p1[0], p1[1], p2[0], p2[1])
        if state["direction"] == 1
        else compute_bearing(p2[0], p2[1], p1[0], p1[1])
    )
    new_temp = round(max(78.0, min(107.0, vehicle.engine_temp_c + random.uniform(-0.5, 0.8))), 1)
    fuel_pct = round(max(8.0, vehicle.tank_level_pct - (0.12 if speed > 0 else 0.01)), 1)

    return {
        "vehicle_id": vehicle.id,
        "lat": lat,
        "lng": lng,
        "speed": round(speed, 1),
        "heading": heading,
        "ignition": ignition_on,
        "engine_temp_c": new_temp,
        "fuel_level_pct": fuel_pct,
        "is_simulated": True,
    }


class GPSSimulatorManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._running = False
        self._thread: threading.Thread | None = None
        self._interval_sec = 2.0
        self._tick_count = 0
        self._vehicle_state: dict[int, dict] = {}

    @property
    def is_running(self) -> bool:
        return self._running

    def status(self) -> dict:
        return {
            "running": self._running,
            "interval_seconds": self._interval_sec,
            "tick_count": self._tick_count,
            "tracked_vehicles": len(self._vehicle_state),
        }

    def start(self, interval_seconds: float = 2.0) -> dict:
        with self._lock:
            self._interval_sec = max(1.0, min(15.0, float(interval_seconds)))
            if self._running and self._thread and self._thread.is_alive():
                return self.status()
            self._running = True
            self._thread = threading.Thread(
                target=self._run_loop, daemon=True, name="fleetpulse-gps-sim"
            )
            self._thread.start()
        broadcast_to_fleet_live(
            "tracking_message",
            {"type": "simulator_status", "event": "simulator_status", "status": self.status()},
        )
        return self.status()

    def stop(self) -> dict:
        with self._lock:
            self._running = False
        broadcast_to_fleet_live(
            "tracking_message",
            {"type": "simulator_status", "event": "simulator_status", "status": self.status()},
        )
        return self.status()

    def _run_loop(self):
        while self._running:
            try:
                close_old_connections()
                self.step()
            except Exception:
                pass
            time.sleep(self._interval_sec)

    def step(self) -> list[dict]:
        vehicles = list(
            Vehicle.objects.exclude(status=Vehicle.Status.UNDER_MAINTENANCE)
            .exclude(status=Vehicle.Status.INACTIVE)
            .select_related("current_driver")
            .order_by("id")
        )
        results = []
        self._tick_count += 1

        for idx, vehicle in enumerate(vehicles):
            waypoints = get_corridor_waypoints_for_vehicle(vehicle, idx)
            if len(waypoints) < 2:
                continue

            state = self._vehicle_state.setdefault(
                vehicle.id,
                {
                    "seg_idx": idx % (len(waypoints) - 1),
                    "progress": 0.15 * (idx % 5),
                    "direction": 1,
                },
            )
            packet = advance_vehicle_simulation_state(vehicle, waypoints, state)
            res = ingest_gps_telemetry(
                vehicle=vehicle,
                latitude=packet["lat"],
                longitude=packet["lng"],
                speed_kmh=packet["speed"],
                heading=packet["heading"],
                ignition_on=packet["ignition"],
                engine_temp_c=packet["engine_temp_c"],
                fuel_level_pct=packet["fuel_level_pct"],
                is_simulated=True,
            )
            results.append(res["live_vehicle"])

        return results


gps_simulator = GPSSimulatorManager()
