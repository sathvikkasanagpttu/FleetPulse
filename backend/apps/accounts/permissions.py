"""Role-based DRF permissions and audit logging helpers."""
from rest_framework import permissions

from .models import AuditLog


class IsSuperAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.role == "SUPER_ADMIN" or request.user.is_superuser)
        )


class IsFleetManagerOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (
                request.user.role in ("SUPER_ADMIN", "FLEET_MANAGER")
                or request.user.is_superuser
            )
        )


class IsManagerAdminOrReadOnly(permissions.BasePermission):
    """Read access for all authenticated roles; write access for Super Admin & Fleet Manager."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.role in ("SUPER_ADMIN", "FLEET_MANAGER") or request.user.is_superuser


class IsOperationalContributor(permissions.BasePermission):
    """Super Admin, Fleet Manager, and Driver can submit operational updates (fuel/maintenance/trips)."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return (
            request.user.role in ("SUPER_ADMIN", "FLEET_MANAGER", "DRIVER")
            or request.user.is_superuser
        )


def log_audit(request, action: str, entity_type: str, entity_id: str = "", details: dict | None = None):
    ip = None
    if request is not None:
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        ip = xff.split(",")[0].strip() if xff else request.META.get("REMOTE_ADDR")
    actor = request.user if (request and request.user.is_authenticated) else None
    AuditLog.objects.create(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details or {},
        ip_address=ip,
    )
