"""Comprehensive integration & unit tests for FleetPulse modules and WebSockets."""
from datetime import date, timedelta

from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from config.asgi import application
from apps.accounts.models import CompanySettings
from apps.drivers.models import Driver
from apps.fuel.models import FuelRecord
from apps.tracking.models import TrackingAlert
from apps.tracking.simulator import gps_simulator
from apps.trips.models import Trip
from apps.vehicles.models import Vehicle

User = get_user_model()


class FleetPulseIntegrationTests(TransactionTestCase):
    def setUp(self):
        CompanySettings.get_solo()
        self.admin = User.objects.create_user(
            username="admin_test", password="Password@123", role="SUPER_ADMIN", is_superuser=True
        )
        self.manager = User.objects.create_user(
            username="manager_test", password="Password@123", role="FLEET_MANAGER"
        )
        self.analyst = User.objects.create_user(
            username="analyst_test", password="Password@123", role="ANALYST"
        )

        self.driver = Driver.objects.create(
            driver_code="DRV-T01",
            full_name="Test Driver",
            phone="+91-9999900001",
            licence_number="TS09TEST0001",
            licence_expiry=date.today() + timedelta(days=365),
        )
        self.vehicle = Vehicle.objects.create(
            vehicle_code="VH-T01",
            registration_number="TS09TEST9999",
            vehicle_type="HEAVY_TRUCK",
            manufacturer="Tata",
            model_name="Prima 5530",
            year=2023,
            fuel_type="DIESEL",
            fuel_capacity_liters=350,
            capacity_kg=25000,
            status="ACTIVE",
            current_driver=self.driver,
            total_distance_km=45000,
            insurance_expiry=date.today() + timedelta(days=200),
            registration_expiry=date.today() + timedelta(days=300),
            last_service_date=date.today() - timedelta(days=30),
            last_service_km=43000,
            engine_temp_c=90.0,
            battery_health_pct=92.0,
            latest_latitude=17.385,
            latest_longitude=78.4867,
        )
        self.client = APIClient()

    def _auth_as(self, username):
        resp = self.client.post(
            "/api/auth/login/", {"username": username, "password": "Password@123"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        token = resp.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return token

    def test_rbac_permissions(self):
        # Analyst can read vehicles but cannot create vehicles
        self._auth_as("analyst_test")
        self.assertEqual(self.client.get("/api/vehicles/").status_code, 200)
        resp = self.client.post(
            "/api/vehicles/",
            {
                "vehicle_code": "VH-NO",
                "registration_number": "TS00NO1111",
                "manufacturer": "Tata",
                "model_name": "Ace",
                "insurance_expiry": "2027-01-01",
                "registration_expiry": "2027-01-01",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_connected_trip_completion_updates_all_modules(self):
        self._auth_as("manager_test")
        trip = Trip.objects.create(
            trip_code="TRP-T01",
            vehicle=self.vehicle,
            driver=self.driver,
            source_name="Hub A",
            source_lat=17.24,
            source_lng=78.42,
            destination_name="Hub B",
            destination_lat=17.45,
            destination_lng=78.55,
            planned_distance_km=120.0,
            scheduled_start=timezone.now(),
            scheduled_end=timezone.now() + timedelta(hours=4),
        )
        self.assertEqual(self.client.post(f"/api/trips/{trip.id}/start/").status_code, 200)

        comp = self.client.post(
            f"/api/trips/{trip.id}/complete/",
            {"actual_distance_km": 150.0, "actual_fuel_liters": 25.0},
            format="json",
        )
        self.assertEqual(comp.status_code, 200)
        self.vehicle.refresh_from_db()
        self.driver.refresh_from_db()
        self.assertEqual(self.vehicle.total_distance_km, 45150.0)
        self.assertEqual(self.driver.completed_trips, 1)
        self.assertIn(comp.data["maintenance_risk"], ("LOW", "MEDIUM", "HIGH"))

    def test_fuel_calculation_and_anomaly_detection(self):
        self._auth_as("manager_test")
        # Baseline record: 500 km / 100 L = 5.0 km/l, ₹95/L -> ₹9,500, ₹19/km
        r1 = self.client.post(
            "/api/fuel/",
            {
                "vehicle": self.vehicle.id,
                "litres": 100.0,
                "price_per_litre": 95.0,
                "odometer_km": 45500.0,
                "distance_since_last_km": 500.0,
            },
            format="json",
        )
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r1.data["calculated_mileage_kmpl"], 5.0)
        self.assertEqual(r1.data["total_cost"], 9500.0)
        self.assertEqual(r1.data["cost_per_km"], 19.0)
        self.assertFalse(r1.data["is_anomaly"])

        # Abnormal consumption: 200 km / 100 L = 2.0 km/l
        r2 = self.client.post(
            "/api/fuel/",
            {
                "vehicle": self.vehicle.id,
                "litres": 100.0,
                "price_per_litre": 95.0,
                "odometer_km": 45700.0,
                "distance_since_last_km": 200.0,
            },
            format="json",
        )
        self.assertEqual(r2.status_code, 201)
        self.assertTrue(r2.data["is_anomaly"])
        self.assertEqual(FuelRecord.objects.filter(is_anomaly=True).count(), 1)

    def test_route_optimization_and_ml_maintenance_and_reports(self):
        self._auth_as("manager_test")
        opt = self.client.post(
            "/api/routes/optimize/",
            {
                "vehicle_id": self.vehicle.id,
                "use_osrm": False,
                "origin": {"location_name": "Origin", "latitude": 17.24, "longitude": 78.42},
                "destination": {"location_name": "Dest", "latitude": 17.62, "longitude": 78.48},
                "stops": [
                    {"location_name": "S1", "latitude": 17.40, "longitude": 78.55, "priority": 2, "demand_kg": 800},
                    {"location_name": "S2", "latitude": 17.44, "longitude": 78.34, "priority": 1, "demand_kg": 900},
                    {"location_name": "S3", "latitude": 17.34, "longitude": 78.55, "priority": 3, "demand_kg": 500},
                ],
            },
            format="json",
        )
        self.assertEqual(opt.status_code, 200)
        self.assertEqual(len(opt.data["alternatives"]), 3)
        self.assertGreater(opt.data["recommended"]["total_distance_km"], 0)

        pred = self.client.post(
            "/api/maintenance/predict/",
            {"vehicle_id": self.vehicle.id, "features": {"engine_temp_c": 108, "km_since_last_service": 22000}},
            format="json",
        )
        self.assertEqual(pred.status_code, 200)
        self.assertIn(pred.data["maintenance_risk"], ("LOW", "MEDIUM", "HIGH"))

        dash = self.client.get("/api/analytics/dashboard/")
        self.assertEqual(dash.status_code, 200)
        self.assertIn("kpis", dash.data)

        xlsx = self.client.get("/api/reports/export/excel/")
        self.assertEqual(xlsx.status_code, 200)
        self.assertGreater(len(xlsx.content), 1000)

        pdf = self.client.get("/api/reports/export/pdf/")
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_gps_ingestion_simulator_and_alerts(self):
        self._auth_as("manager_test")
        resp = self.client.post(
            "/api/tracking/update/",
            {
                "vehicle_id": self.vehicle.id,
                "lat": 17.405,
                "lng": 78.495,
                "speed": 95.0,
                "heading": 125.0,
                "ignition": True,
                "engine_temp_c": 106.0,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["location"]["status"], "MOVING")
        self.assertTrue(resp.data["location"]["ignition_on"])
        self.assertGreaterEqual(len(resp.data["alerts_triggered"]), 2)
        self.assertTrue(TrackingAlert.objects.filter(alert_type="OVERSPEED").exists())
        self.assertTrue(TrackingAlert.objects.filter(alert_type="HIGH_ENGINE_TEMP").exists())

        live_resp = self.client.get("/api/tracking/live/")
        self.assertEqual(live_resp.status_code, 200)
        self.assertEqual(live_resp.data["counts"]["moving"], 1)

        hist_resp = self.client.get(f"/api/tracking/history/{self.vehicle.id}/")
        self.assertEqual(hist_resp.status_code, 200)
        self.assertGreaterEqual(hist_resp.data["count"], 1)
        self.assertEqual(len(hist_resp.data["polyline"][0]), 4)

        alerts_resp = self.client.get("/api/tracking/alerts/")
        self.assertEqual(alerts_resp.status_code, 200)
        self.assertGreaterEqual(len(alerts_resp.data["results"]), 2)

        updated = gps_simulator.step()
        self.assertEqual(len(updated), 1)

    async def test_websocket_live_tracking_stream(self):
        from channels.db import database_sync_to_async
        from rest_framework_simplejwt.tokens import AccessToken

        token = str(await database_sync_to_async(AccessToken.for_user)(self.manager))
        communicator = WebsocketCommunicator(application, f"/ws/tracking/?token={token}")
        connected, _ = await communicator.connect()
        self.assertTrue(connected)

        initial = await communicator.receive_json_from()
        self.assertEqual(initial["type"], "initial_snapshot")
        self.assertEqual(len(initial["vehicles"]), 1)

        await communicator.send_json_to({"action": "step_sim"})
        # Should receive location_update broadcast + sim_step_ack (and optional new_alert)
        received_types = set()
        for _ in range(3):
            try:
                msg = await communicator.receive_json_from(timeout=1.5)
                received_types.add(msg.get("type"))
                if "location_update" in received_types and "sim_step_ack" in received_types:
                    break
            except Exception:
                break
        self.assertIn("location_update", received_types)
        self.assertIn("sim_step_ack", received_types)
        await communicator.disconnect()
