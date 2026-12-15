"""Hardware tracker token authentication for GPS ingestion endpoints."""
from django.utils import timezone
from rest_framework import authentication, exceptions, permissions

from .models import TrackerDevice


class TrackerPrincipal:
    """Lightweight authenticated principal representing a hardware GPS device."""

    def __init__(self, device: TrackerDevice):
        self.device = device
        self.pk = f"tracker_{device.id}"
        self.id = self.pk
        self.is_authenticated = True
        self.is_active = device.is_active
        self.role = "TRACKER_DEVICE"
        self.username = f"tracker:{device.imei}"

    def __str__(self):
        return self.username


class TrackerDeviceAuthentication(authentication.BaseAuthentication):
    """
    Authenticate GPS tracker gateways using `X-Tracker-Token: <raw_token>`
    or `Authorization: Tracker <raw_token>`.
    """

    def authenticate_header(self, request):
        return 'Tracker realm="fleetpulse"'

    def authenticate(self, request):
        raw_token = request.META.get("HTTP_X_TRACKER_TOKEN", "").strip()
        if not raw_token:
            auth_header = request.META.get("HTTP_AUTHORIZATION", "").strip()
            if auth_header.lower().startswith("tracker "):
                raw_token = auth_header[8:].strip()

        if not raw_token:
            return None  # Fall through to JWTAuthentication

        digest = TrackerDevice.hash_token(raw_token)
        device = (
            TrackerDevice.objects.select_related("vehicle")
            .filter(token_hash=digest, is_active=True)
            .first()
        )
        if not device:
            raise exceptions.AuthenticationFailed("Invalid or inactive GPS tracker token.")

        device.last_heartbeat_at = timezone.now()
        device.save(update_fields=["last_heartbeat_at"])
        return (TrackerPrincipal(device), device)


class IsTrackerOrOperationalUser(permissions.BasePermission):
    """Allow authenticated hardware TrackerDevice or Super Admin / Fleet Manager / Driver."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not getattr(user, "is_authenticated", False):
            return False
        if isinstance(user, TrackerPrincipal):
            return True
        return (
            getattr(user, "role", None) in ("SUPER_ADMIN", "FLEET_MANAGER", "DRIVER")
            or getattr(user, "is_superuser", False)
        )
