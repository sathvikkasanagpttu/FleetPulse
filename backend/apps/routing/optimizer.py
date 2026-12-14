"""Multi-stop route optimization engine using OSRM (when reachable) + 2-opt TSP solver."""
import math
import requests
from django.conf import settings

ROAD_WINDING_FACTOR = 1.24
AVG_FREIGHT_SPEED_KMH = 44.0
DEFAULT_DIESEL_PRICE = 95.0
DEFAULT_MILEAGE_KMPL = 5.2


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def leg_distance_km(a: dict, b: dict) -> float:
    return haversine_km(a["latitude"], a["longitude"], b["latitude"], b["longitude"]) * ROAD_WINDING_FACTOR


def route_total_distance(origin: dict, stops: list[dict], destination: dict) -> float:
    nodes = [origin] + stops + [destination]
    return sum(leg_distance_km(nodes[i], nodes[i + 1]) for i in range(len(nodes) - 1))


def nearest_neighbor_order(origin: dict, stops: list[dict], destination: dict) -> list[dict]:
    remaining = list(stops)
    ordered = []
    current = origin
    while remaining:
        nxt = min(remaining, key=lambda s: leg_distance_km(current, s))
        ordered.append(nxt)
        remaining.remove(nxt)
        current = nxt
    return ordered


def two_opt_optimize(origin: dict, stops: list[dict], destination: dict) -> list[dict]:
    if len(stops) <= 2:
        return nearest_neighbor_order(origin, stops, destination)

    best = nearest_neighbor_order(origin, stops, destination)
    best_dist = route_total_distance(origin, best, destination)
    improved = True
    while improved:
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                candidate = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                cand_dist = route_total_distance(origin, candidate, destination)
                if cand_dist + 1e-6 < best_dist:
                    best = candidate
                    best_dist = cand_dist
                    improved = True
    return best


def priority_weighted_order(origin: dict, stops: list[dict], destination: dict) -> list[dict]:
    """Order stops balancing high priority (1=urgent) and proximity."""
    remaining = list(stops)
    ordered = []
    current = origin
    while remaining:
        nxt = min(
            remaining,
            key=lambda s: leg_distance_km(current, s) * (0.65 + 0.25 * float(s.get("priority", 2))),
        )
        ordered.append(nxt)
        remaining.remove(nxt)
        current = nxt
    return ordered


def try_osrm_geometry(nodes: list[dict]) -> dict | None:
    """Attempt real road-network routing via OSRM; return None gracefully if unreachable."""
    if len(nodes) < 2:
        return None
    coords_str = ";".join(f"{n['longitude']},{n['latitude']}" for n in nodes)
    url = f"{settings.OSRM_BASE_URL.rstrip('/')}/route/v1/driving/{coords_str}"
    try:
        resp = requests.get(
            url,
            params={"overview": "full", "geometries": "geojson"},
            timeout=2.5,
        )
        if resp.status_code == 200:
            data = resp.json()
            routes = data.get("routes") or []
            if routes:
                r = routes[0]
                geojson_coords = r["geometry"]["coordinates"]
                polyline = [[c[1], c[0]] for c in geojson_coords]
                return {
                    "distance_km": round(r["distance"] / 1000.0, 2),
                    "duration_min": round(r["duration"] / 60.0, 1),
                    "polyline": polyline,
                    "engine": "OSRM-OpenStreetMap",
                }
    except Exception:
        return None
    return None


def _build_route_summary(
    label: str,
    strategy: str,
    origin: dict,
    ordered_stops: list[dict],
    destination: dict,
    baseline_dist_km: float,
    baseline_time_min: float,
    use_osrm: bool = True,
) -> dict:
    nodes = [origin] + ordered_stops + [destination]
    osrm_data = try_osrm_geometry(nodes) if use_osrm else None

    if osrm_data:
        dist_km = osrm_data["distance_km"]
        dur_min = osrm_data["duration_min"]
        polyline = osrm_data["polyline"]
        engine = osrm_data["engine"]
    else:
        dist_km = round(route_total_distance(origin, ordered_stops, destination), 2)
        stop_dwell_min = len(ordered_stops) * 10.0
        dur_min = round((dist_km / AVG_FREIGHT_SPEED_KMH) * 60.0 + stop_dwell_min, 1)
        polyline = [[n["latitude"], n["longitude"]] for n in nodes]
        engine = "FleetPulse 2-Opt Solver"

    fuel_liters = round(dist_km / DEFAULT_MILEAGE_KMPL, 2)
    fuel_cost = round(fuel_liters * DEFAULT_DIESEL_PRICE, 2)
    dist_saved = round(max(0.0, baseline_dist_km - dist_km), 2)
    fuel_saved_pct = round((dist_saved / max(baseline_dist_km, 0.1)) * 100.0, 1)
    time_saved_pct = round((max(0.0, baseline_time_min - dur_min) / max(baseline_time_min, 0.1)) * 100.0, 1)

    legs = []
    cumulative_km = 0.0
    cumulative_min = 0.0
    for idx in range(len(nodes) - 1):
        d = round(leg_distance_km(nodes[idx], nodes[idx + 1]), 2)
        t = round((d / AVG_FREIGHT_SPEED_KMH) * 60.0, 1)
        cumulative_km = round(cumulative_km + d, 2)
        cumulative_min = round(cumulative_min + t + (10.0 if idx > 0 else 0.0), 1)
        legs.append(
            {
                "from": nodes[idx]["location_name"],
                "to": nodes[idx + 1]["location_name"],
                "distance_km": d,
                "duration_min": t,
                "cumulative_km": cumulative_km,
                "eta_minutes": cumulative_min,
            }
        )

    sequence = []
    for idx, stop in enumerate(ordered_stops, start=1):
        sequence.append({**stop, "stop_order": idx})

    return {
        "label": label,
        "strategy": strategy,
        "engine": engine,
        "total_distance_km": dist_km,
        "estimated_duration_min": dur_min,
        "estimated_fuel_liters": fuel_liters,
        "estimated_fuel_cost": fuel_cost,
        "distance_saved_km": dist_saved,
        "fuel_savings_pct": fuel_saved_pct,
        "time_savings_pct": time_saved_pct,
        "total_demand_kg": round(sum(float(s.get("demand_kg", 0)) for s in ordered_stops), 1),
        "ordered_stops": sequence,
        "polyline": polyline,
        "legs": legs,
    }


def optimize_multi_stop_route(
    origin: dict,
    destination: dict,
    stops: list[dict],
    vehicle_capacity_kg: float | None = None,
    use_osrm: bool = True,
) -> dict:
    # Baseline unoptimized order (as entered by user)
    baseline_dist = max(0.1, route_total_distance(origin, stops, destination))
    baseline_time = (baseline_dist / AVG_FREIGHT_SPEED_KMH) * 60.0 + len(stops) * 10.0

    # Strategy 1: Shortest Distance (Nearest-Neighbor + 2-Opt)
    opt_stops = two_opt_optimize(origin, stops, destination)
    primary = _build_route_summary(
        label="Optimal Shortest Route (2-Opt)",
        strategy="SHORTEST_DISTANCE",
        origin=origin,
        ordered_stops=opt_stops,
        destination=destination,
        baseline_dist_km=baseline_dist,
        baseline_time_min=baseline_time,
        use_osrm=use_osrm,
    )

    # Strategy 2: Priority-Weighted Route
    prio_stops = priority_weighted_order(origin, stops, destination)
    priority_alt = _build_route_summary(
        label="Priority-First Delivery Route",
        strategy="PRIORITY_FIRST",
        origin=origin,
        ordered_stops=prio_stops,
        destination=destination,
        baseline_dist_km=baseline_dist,
        baseline_time_min=baseline_time,
        use_osrm=False,
    )

    # Strategy 3: Unoptimized Baseline for comparison
    baseline_alt = _build_route_summary(
        label="Original Unoptimized Order",
        strategy="BASELINE",
        origin=origin,
        ordered_stops=stops,
        destination=destination,
        baseline_dist_km=baseline_dist,
        baseline_time_min=baseline_time,
        use_osrm=False,
    )

    total_load = sum(float(s.get("demand_kg", 0)) for s in stops)
    capacity_ok = True if not vehicle_capacity_kg else total_load <= vehicle_capacity_kg

    return {
        "origin": origin,
        "destination": destination,
        "capacity_check": {
            "total_load_kg": round(total_load, 1),
            "vehicle_capacity_kg": vehicle_capacity_kg,
            "within_capacity": capacity_ok,
        },
        "recommended": primary,
        "alternatives": [primary, priority_alt, baseline_alt],
    }
