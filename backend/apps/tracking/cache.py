"""Redis-backed (with automatic in-memory fallback) live coordinate cache for FleetPulse."""
import json
import os
from typing import Any

from django.core.cache import cache

try:
    import redis as redis_lib
except ImportError:
    redis_lib = None

_redis_client = None


def _get_redis():
    global _redis_client
    use_redis = os.getenv("USE_REDIS", "False").lower() in ("true", "1", "yes")
    if not use_redis or redis_lib is None:
        return None
    if _redis_client is None:
        try:
            _redis_client = redis_lib.Redis.from_url(
                os.getenv("REDIS_URL", "redis://localhost:6379/0"),
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
            )
            _redis_client.ping()
        except Exception:
            _redis_client = False
    return _redis_client if _redis_client else None


def cache_key_for_vehicle(vehicle_id: int) -> str:
    return f"vehicle_live:{vehicle_id}"


def set_vehicle_live_state(vehicle_id: int, payload: dict[str, Any], ttl_seconds: int = 3600) -> None:
    key = cache_key_for_vehicle(vehicle_id)
    r = _get_redis()
    if r is not None:
        try:
            r.setex(key, ttl_seconds, json.dumps(payload))
            return
        except Exception:
            pass
    cache.set(key, payload, timeout=ttl_seconds)


def get_vehicle_live_state(vehicle_id: int) -> dict[str, Any] | None:
    key = cache_key_for_vehicle(vehicle_id)
    r = _get_redis()
    if r is not None:
        try:
            raw = r.get(key)
            if raw:
                return json.loads(raw)
        except Exception:
            pass
    return cache.get(key)


def get_many_vehicle_live_states(vehicle_ids: list[int]) -> dict[int, dict[str, Any]]:
    result: dict[int, dict[str, Any]] = {}
    if not vehicle_ids:
        return result
    r = _get_redis()
    keys = [cache_key_for_vehicle(vid) for vid in vehicle_ids]
    if r is not None:
        try:
            values = r.mget(keys)
            for vid, raw in zip(vehicle_ids, values):
                if raw:
                    result[vid] = json.loads(raw)
            return result
        except Exception:
            pass
    cached = cache.get_many(keys)
    for vid, key in zip(vehicle_ids, keys):
        if key in cached and cached[key]:
            result[vid] = cached[key]
    return result
