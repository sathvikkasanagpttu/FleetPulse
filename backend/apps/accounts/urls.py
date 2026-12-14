from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AuditLogListView,
    CompanySettingsView,
    LoginView,
    MeView,
    RefreshView,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")

urlpatterns = [
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("settings/", CompanySettingsView.as_view(), name="company-settings"),
    path("audit-logs/", AuditLogListView.as_view(), name="audit-logs"),
    path("", include(router.urls)),
]
