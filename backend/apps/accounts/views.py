from django.contrib.auth import get_user_model
from rest_framework import generics, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import AuditLog, CompanySettings
from .permissions import IsFleetManagerOrAdmin, IsSuperAdmin, log_audit
from .serializers import (
    AuditLogSerializer,
    CompanySettingsSerializer,
    FleetTokenObtainPairSerializer,
    UserSerializer,
)

User = get_user_model()


class LoginView(TokenObtainPairView):
    serializer_class = FleetTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            username = request.data.get("username", "")
            user = User.objects.filter(username=username).first()
            if user:
                AuditLog.objects.create(
                    actor=user,
                    action="LOGIN",
                    entity_type="User",
                    entity_id=str(user.id),
                    details={"role": user.role},
                )
        return response


class RefreshView(TokenRefreshView):
    pass


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = UserSerializer(
            request.user,
            data={k: v for k, v in request.data.items() if k in ("first_name", "last_name", "email", "phone")},
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by("id")
    serializer_class = UserSerializer
    permission_classes = [IsSuperAdmin]
    search_fields = ["username", "email", "first_name", "last_name", "role"]
    filterset_fields = ["role", "is_active"]

    def perform_create(self, serializer):
        user = serializer.save()
        log_audit(self.request, "CREATE", "User", user.id, {"username": user.username, "role": user.role})

    def perform_update(self, serializer):
        user = serializer.save()
        log_audit(self.request, "UPDATE", "User", user.id, {"username": user.username, "role": user.role})

    def perform_destroy(self, instance):
        uid = instance.id
        uname = instance.username
        instance.delete()
        log_audit(self.request, "DELETE", "User", uid, {"username": uname})


class CompanySettingsView(APIView):
    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated()]
        return [IsSuperAdmin()]

    def get(self, request):
        return Response(CompanySettingsSerializer(CompanySettings.get_solo()).data)

    def put(self, request):
        settings_obj = CompanySettings.get_solo()
        serializer = CompanySettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit(request, "UPDATE", "CompanySettings", settings_obj.id, request.data)
        return Response(serializer.data)

    def patch(self, request):
        return self.put(request)


class AuditLogListView(generics.ListAPIView):
    queryset = AuditLog.objects.select_related("actor").all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsFleetManagerOrAdmin]
    filterset_fields = ["action", "entity_type"]
    search_fields = ["action", "entity_type", "entity_id", "actor__username"]
