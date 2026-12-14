"""Django Channels WebSocket consumer streaming live fleet telemetry and alerts."""
import json
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import AccessToken

from apps.vehicles.models import Vehicle

from .models import TrackingAlert
from .services import FLEET_LIVE_GROUP, build_vehicle_live_dict
from .simulator import gps_simulator

User = get_user_model()


class FleetTrackingConsumer(AsyncWebsocketConsumer):
    group_name = FLEET_LIVE_GROUP

    async def connect(self):
        query_string = self.scope.get("query_string", b"").decode("utf-8")
        params = parse_qs(query_string)
        token_list = params.get("token", [])
        self.user = None
        if token_list and token_list[0]:
            self.user = await self._get_user_from_token(token_list[0])
            if self.user is None:
                await self.close(code=4001)
                return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        snapshot = await self._get_initial_snapshot()
        await self.send(text_data=json.dumps({"type": "initial_snapshot", "event": "initial_snapshot", **snapshot}))

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            content = json.loads(text_data)
        except json.JSONDecodeError:
            return

        action = content.get("action")
        if action == "ping":
            await self.send(text_data=json.dumps({"type": "pong", "event": "pong"}))
        elif action == "step_sim":
            updated = await database_sync_to_async(gps_simulator.step)()
            await self.send(
                text_data=json.dumps(
                    {"type": "sim_step_ack", "event": "sim_step_ack", "updated_count": len(updated)}
                )
            )
        elif action == "get_snapshot":
            snapshot = await self._get_initial_snapshot()
            await self.send(
                text_data=json.dumps({"type": "initial_snapshot", "event": "initial_snapshot", **snapshot})
            )

    async def location_update(self, event):
        await self.send(text_data=json.dumps(event["payload"]))

    async def new_alert(self, event):
        await self.send(text_data=json.dumps(event["payload"]))

    async def tracking_message(self, event):
        await self.send(text_data=json.dumps(event["payload"]))

    @database_sync_to_async
    def _get_user_from_token(self, token_str: str):
        try:
            access = AccessToken(token_str)
            user_id = access.get("user_id")
            return User.objects.filter(pk=user_id, is_active=True).first()
        except Exception:
            return None

    @database_sync_to_async
    def _get_initial_snapshot(self):
        vehicles = [
            build_vehicle_live_dict(v)
            for v in Vehicle.objects.select_related("current_driver").prefetch_related("trips").order_by("vehicle_code")
        ]
        alerts = [
            {
                "id": a.id,
                "vehicle_id": a.vehicle_id,
                "vehicle_code": a.vehicle.vehicle_code,
                "registration_number": a.vehicle.registration_number,
                "alert_type": a.alert_type,
                "severity": a.severity,
                "message": a.message,
                "latitude": float(a.latitude) if a.latitude is not None else None,
                "longitude": float(a.longitude) if a.longitude is not None else None,
                "is_resolved": a.is_resolved,
                "created_at": a.created_at.isoformat(),
            }
            for a in TrackingAlert.objects.select_related("vehicle").filter(is_resolved=False)[:25]
        ]
        return {
            "vehicles": vehicles,
            "alerts": alerts,
            "simulator": gps_simulator.status(),
        }
