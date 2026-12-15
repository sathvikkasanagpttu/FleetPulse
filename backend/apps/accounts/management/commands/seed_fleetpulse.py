"""Seed FleetPulse with realistic users, vehicles, drivers, trips, fuel, ML predictions, and GPS history."""
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import CompanySettings
from apps.drivers.models import Driver
from apps.fuel.models import FuelRecord
from apps.maintenance.models import MaintenanceRecord
from apps.maintenance.services import evaluate_vehicle_maintenance
from apps.tracking.models import Geofence, GPSLocation, TrackerDevice, TrackingAlert
from apps.trips.models import RouteStop, Trip
from apps.vehicles.models import Vehicle
from ml_models.train_model import train_and_evaluate

User = get_user_model()


class Command(BaseCommand):
    help = "Seed FleetPulse database with realistic demonstration data and train ML model."

    def handle(self, *args, **options):
        if Vehicle.objects.exists():
            self.stdout.write(self.style.WARNING("FleetPulse data already exists. Skipping seed."))
            return

        self.stdout.write("Training Random Forest predictive maintenance model...")
        metrics = train_and_evaluate(force_regenerate_data=True)
        self.stdout.write(
            self.style.SUCCESS(
                f"ML model ready (Accuracy: {metrics['accuracy']*100:.1f}%, 5-Fold CV: {metrics['cv_5fold_accuracy']*100:.1f}%)"
            )
        )

        CompanySettings.get_solo()

        # 1. Users for all 4 RBAC roles
        users_spec = [
            ("admin", "admin@fleetpulse.io", "Vikram", "Rao", "SUPER_ADMIN", "Executive", True),
            ("manager", "manager@fleetpulse.io", "Ananya", "Sharma", "FLEET_MANAGER", "Fleet Ops", False),
            ("driver1", "driver1@fleetpulse.io", "Ramesh", "Kumar", "DRIVER", "Logistics", False),
            ("analyst", "analyst@fleetpulse.io", "Karthik", "Nair", "ANALYST", "Analytics", False),
        ]
        created_users = {}
        for uname, email, fn, ln, role, dept, is_su in users_spec:
            u = User(
                username=uname,
                email=email,
                first_name=fn,
                last_name=ln,
                role=role,
                department=dept,
                is_staff=is_su,
                is_superuser=is_su,
            )
            u.set_password("Password@123")
            u.save()
            created_users[uname] = u

        today = date.today()
        now = timezone.now()

        # 2. Drivers
        drivers_data = [
            ("DRV-001", created_users["driver1"], "Ramesh Kumar", "+91-9848011101", "TS092019001122", today + timedelta(days=420), 8, "ON_TRIP", 44, 42, 39, 45200, 5.6, 1, 35),
            ("DRV-002", None, "Suresh Reddy", "+91-9848011102", "TS092018004411", today + timedelta(days=18), 10, "ON_TRIP", 58, 56, 51, 61400, 5.2, 3, 55),
            ("DRV-003", None, "Mahesh Yadav", "+91-9848011103", "TS082020007722", today + timedelta(days=290), 6, "ON_TRIP", 36, 35, 34, 38900, 6.1, 0, 20),
            ("DRV-004", None, "Arjun Singh", "+91-9848011104", "AP162017003344", today + timedelta(days=510), 9, "ON_TRIP", 51, 49, 44, 52100, 5.4, 2, 42),
            ("DRV-005", None, "Imran Pasha", "+91-9848011105", "TS072021009988", today + timedelta(days=12), 5, "AVAILABLE", 29, 28, 27, 29400, 6.4, 0, 18),
            ("DRV-006", None, "Prakash Verma", "+91-9848011106", "KA012019006655", today + timedelta(days=340), 7, "AVAILABLE", 41, 39, 36, 43800, 5.8, 1, 30),
            ("DRV-007", None, "Nitin Joshi", "+91-9848011107", "MH122020005533", today + timedelta(days=610), 4, "AVAILABLE", 22, 21, 19, 21500, 6.2, 1, 25),
            ("DRV-008", None, "Deepak Nair", "+91-9848011108", "TS102016002299", today + timedelta(days=190), 11, "OFF_DUTY", 63, 60, 52, 68900, 4.9, 4, 80),
        ]
        drivers = []
        for code, u, name, phone, lic, exp, yrs, st, tot, comp, ot, dist, eff, viol, idle in drivers_data:
            d = Driver.objects.create(
                driver_code=code,
                user=u,
                full_name=name,
                phone=phone,
                email=f"{code.lower()}@fleetpulse.io",
                licence_number=lic,
                licence_expiry=exp,
                experience_years=yrs,
                status=st,
                attendance_status="OFF_DUTY" if st == "OFF_DUTY" else "PRESENT",
                total_trips=tot,
                completed_trips=comp,
                on_time_trips=ot,
                total_distance_km=dist,
                fuel_efficiency_kmpl=eff,
                speed_violations=viol,
                idle_minutes=idle,
            )
            d.recalculate_performance(save=True)
            drivers.append(d)

        # 3. Vehicles
        vehicles_data = [
            ("VH-1001", "TS09AB1234", "HEAVY_TRUCK", "Tata", "Tata Prima 5530", 2023, "DIESEL", 365, 82, 25000, "ACTIVE", drivers[0], 45000, today + timedelta(days=240), today + timedelta(days=400), today - timedelta(days=25), 42500, 90.0, 94.0, 0, 17.3850, 78.4867, 58.0, 65.0),
            ("VH-1002", "TS09CD5678", "HEAVY_TRUCK", "Ashok Leyland", "Captain 3718", 2019, "DIESEL", 350, 48, 22000, "ACTIVE", drivers[1], 78000, today + timedelta(days=19), today + timedelta(days=160), today - timedelta(days=210), 59000, 105.0, 52.0, 3, 17.4483, 78.3915, 64.0, 120.0),
            ("VH-1003", "TS08EF9012", "CONTAINER", "BharatBenz", "3528C Heavy", 2021, "DIESEL", 300, 66, 18000, "ACTIVE", drivers[2], 60000, today + timedelta(days=150), today + timedelta(days=280), today - timedelta(days=125), 47500, 95.5, 76.0, 1, 17.4399, 78.4983, 52.0, 35.0),
            ("VH-1004", "TS07GH3456", "LIGHT_TRUCK", "Eicher", "Pro 2095XP", 2024, "DIESEL", 190, 88, 9500, "ACTIVE", drivers[3], 24500, today + timedelta(days=310), today + timedelta(days=540), today - timedelta(days=30), 21000, 86.0, 96.0, 0, 17.2850, 78.4010, 61.0, 210.0),
            ("VH-1005", "TS10IJ7890", "EV_VAN", "Tata", "Ace EV Cargo", 2025, "ELECTRIC", 120, 91, 2500, "IDLE", drivers[4], 12400, today + timedelta(days=290), today + timedelta(days=600), today - timedelta(days=15), 11000, 79.0, 98.0, 0, 17.4401, 78.3489, 0.0, 0.0),
            ("VH-1006", "AP16KL2468", "HEAVY_TRUCK", "Mahindra", "Blazo X 46", 2020, "DIESEL", 400, 55, 28000, "IDLE", drivers[5], 91200, today + timedelta(days=95), today + timedelta(days=220), today - timedelta(days=90), 82000, 92.0, 79.0, 2, 17.4156, 78.5591, 0.0, 180.0),
            ("VH-1007", "TS09MN1357", "DELIVERY_VAN", "Force", "Traveller Delivery", 2022, "CNG", 140, 72, 4500, "IDLE", drivers[6], 38700, today + timedelta(days=145), today + timedelta(days=320), today - timedelta(days=45), 34000, 88.5, 89.0, 0, 17.4948, 78.3996, 0.0, 90.0),
            ("VH-1008", "KA01PQ8642", "HEAVY_TRUCK", "Volvo", "FH16 Sleeper", 2018, "DIESEL", 450, 34, 32000, "UNDER_MAINTENANCE", drivers[7], 134500, today + timedelta(days=12), today + timedelta(days=80), today - timedelta(days=240), 112000, 103.5, 48.0, 4, 17.3616, 78.4747, 0.0, 0.0),
        ]
        vehicles = []
        for (
            vcode, reg, vtype, mfr, model, yr, fuel, cap_l, tank, cap_kg, st, drv,
            dist, ins_exp, reg_exp, last_srv_dt, last_srv_km, temp, batt, brk, lat, lng, spd, hdg
        ) in vehicles_data:
            v = Vehicle.objects.create(
                vehicle_code=vcode,
                registration_number=reg,
                vehicle_type=vtype,
                manufacturer=mfr,
                model_name=model,
                year=yr,
                fuel_type=fuel,
                fuel_capacity_liters=cap_l,
                tank_level_pct=tank,
                capacity_kg=cap_kg,
                status=st,
                current_driver=drv,
                total_distance_km=dist,
                insurance_expiry=ins_exp,
                registration_expiry=reg_exp,
                last_service_date=last_srv_dt,
                last_service_km=last_srv_km,
                engine_temp_c=temp,
                battery_health_pct=batt,
                historical_breakdowns=brk,
                latest_latitude=lat,
                latest_longitude=lng,
                latest_speed_kmh=spd,
                latest_heading=hdg,
                last_seen_at=now,
            )
            vehicles.append(v)

        # 4. Trips (Active + Completed)
        trips_spec = [
            (
                "TRP-2026-01", vehicles[0], drivers[0],
                "Shamshabad Cargo Hub", 17.2403, 78.4294,
                "Uppal Industrial Park", 17.4065, 78.5591,
                "IN_PROGRESS", 42.5, 0.0, 75, 8.2,
                [[17.2403, 78.4294], [17.3210, 78.4120], [17.3850, 78.4867], [17.4065, 78.5591]],
                [("Rajendranagar Depot", 17.3210, 78.4120, 1, 1, 1500), ("LB Nagar Hub", 17.3457, 78.5522, 2, 2, 1200)],
            ),
            (
                "TRP-2026-02", vehicles[1], drivers[1],
                "Patancheru Logistics Yard", 17.5326, 78.2644,
                "Hayathnagar Warehouse", 17.3260, 78.6040,
                "IN_PROGRESS", 56.8, 0.0, 95, 11.4,
                [[17.5326, 78.2644], [17.4948, 78.3996], [17.4483, 78.3915], [17.3457, 78.5522], [17.3260, 78.6040]],
                [("Kukatpally Drop", 17.4948, 78.3996, 1, 1, 2200), ("Madhapur Hub", 17.4483, 78.3915, 2, 2, 1800)],
            ),
            (
                "TRP-2026-03", vehicles[2], drivers[2],
                "Gachibowli Tech Hub", 17.4401, 78.3489,
                "Medchal Freight Terminal", 17.6295, 78.4810,
                "IN_PROGRESS", 38.4, 0.0, 68, 7.1,
                [[17.4401, 78.3489], [17.4399, 78.4983], [17.5690, 78.4840], [17.6295, 78.4810]],
                [("Secunderabad Yard", 17.4399, 78.4983, 1, 1, 1100)],
            ),
            (
                "TRP-2026-04", vehicles[3], drivers[3],
                "Hyderabad Central Hub", 17.3616, 78.4747,
                "Jadcherla Supply Center", 17.0420, 78.2210,
                "IN_PROGRESS", 84.0, 0.0, 120, 14.5,
                [[17.3616, 78.4747], [17.2850, 78.4010], [17.1680, 78.3180], [17.0420, 78.2210]],
                [("Shadnagar Stop", 17.1680, 78.3180, 1, 2, 950)],
            ),
            (
                "TRP-2026-05", vehicles[4], drivers[4],
                "HITEC City Hub", 17.4435, 78.3772,
                "Banjara Hills Retail", 17.4156, 78.4347,
                "COMPLETED", 16.5, 16.2, 35, 0.0,
                [[17.4435, 78.3772], [17.4156, 78.4347]],
                [],
            ),
            (
                "TRP-2026-06", vehicles[5], drivers[5],
                "Uppal Depot", 17.4065, 78.5591,
                "Bhongir Distribution", 17.5105, 78.8880,
                "COMPLETED", 49.0, 50.4, 80, 9.6,
                [[17.4065, 78.5591], [17.4510, 78.6850], [17.5105, 78.8880]],
                [],
            ),
            (
                "TRP-2026-07", vehicles[6], drivers[6],
                "Kukatpally Hub", 17.4948, 78.3996,
                "Begumpet Depot", 17.4435, 78.4671,
                "PLANNED", 14.2, 0.0, 30, 2.4,
                [[17.4948, 78.3996], [17.4435, 78.4671]],
                [],
            ),
        ]
        for (
            tcode, veh, drv, sname, slat, slng, dname, dlat, dlng,
            st, pdist, adist, dur, pfuel, poly, stops
        ) in trips_spec:
            trip = Trip.objects.create(
                trip_code=tcode,
                vehicle=veh,
                driver=drv,
                source_name=sname,
                source_lat=slat,
                source_lng=slng,
                destination_name=dname,
                destination_lat=dlat,
                destination_lng=dlng,
                status=st,
                planned_distance_km=pdist,
                actual_distance_km=adist,
                estimated_duration_min=dur,
                actual_duration_min=dur if st == "COMPLETED" else 0.0,
                planned_fuel_liters=pfuel,
                actual_fuel_liters=pfuel if st == "COMPLETED" else 0.0,
                scheduled_start=now - timedelta(hours=3) if st != "PLANNED" else now + timedelta(hours=2),
                scheduled_end=now + timedelta(hours=2),
                started_at=now - timedelta(hours=2) if st in ("IN_PROGRESS", "COMPLETED") else None,
                completed_at=now - timedelta(minutes=30) if st == "COMPLETED" else None,
                route_polyline=poly,
            )
            for loc, lat, lng, order, prio, dem in stops:
                RouteStop.objects.create(
                    trip=trip,
                    location_name=loc,
                    latitude=lat,
                    longitude=lng,
                    stop_order=order,
                    priority=prio,
                    demand_kg=dem,
                    status="COMPLETED" if st == "COMPLETED" else "PENDING",
                )

        # 5. Multi-month Fuel Records (connected to mileage & anomaly engine)
        for months_ago in range(4, -1, -1):
            fill_dt = now - timedelta(days=30 * months_ago + 3)
            for idx, v in enumerate(vehicles[:6]):
                if v.fuel_type == "ELECTRIC":
                    continue
                litres = 95.0 + idx * 14.0
                # Inject realistic anomaly on VH-1002 in current month
                dist = 240.0 if (v.vehicle_code == "VH-1002" and months_ago == 0) else round(litres * (5.4 - idx * 0.18), 1)
                odo = max(1000.0, v.total_distance_km - months_ago * 2200)
                FuelRecord.objects.create(
                    vehicle=v,
                    driver=v.current_driver,
                    litres=litres,
                    price_per_litre=95.0,
                    odometer_km=odo,
                    distance_since_last_km=dist,
                    station_name=["IOCL Shamshabad", "HPCL ORR Exit", "BPCL Patancheru", "Shell Gachibowli"][idx % 4],
                    filled_at=fill_dt,
                )

        # 6. Maintenance Records across past months
        maint_seed = [
            (vehicles[0], "ROUTINE", "20,000 km scheduled inspection & oil change", today - timedelta(days=25), 42500, 12500, "Engine oil, air filter", "COMPLETED"),
            (vehicles[1], "BRAKE", "Rear brake pad & hydraulic check", today - timedelta(days=120), 59000, 24800, "Brake pads, brake fluid", "COMPLETED"),
            (vehicles[2], "TIRE", "Front axle tire alignment & rotation", today - timedelta(days=65), 47500, 16200, "2x radial tires", "COMPLETED"),
            (vehicles[5], "OIL_CHANGE", "Transmission oil & coolant flush", today - timedelta(days=90), 82000, 18400, "Coolant, gear oil", "COMPLETED"),
            (vehicles[7], "ENGINE", "Turbocharger & injector overhaul", today - timedelta(days=2), 134500, 48500, "Fuel injector, turbo gasket", "IN_PROGRESS"),
        ]
        for veh, stype, desc, dt, odo, cost, comp, st in maint_seed:
            MaintenanceRecord.objects.create(
                vehicle=veh,
                service_type=stype,
                description=desc,
                service_date=dt,
                odometer_at_service_km=odo,
                cost=cost,
                components_replaced=comp,
                status=st,
            )

        # 7. Run ML Predictive Maintenance for every vehicle
        for v in vehicles:
            evaluate_vehicle_maintenance(v)

        # 8. Geofences & Initial GPS breadcrumbs + Alerts
        Geofence.objects.create(
            name="Shamshabad Central Logistics Hub",
            center_lat=17.2403,
            center_lng=78.4294,
            radius_meters=2500,
            zone_type="HUB",
        )
        Geofence.objects.create(
            name="Patancheru Industrial Depot",
            center_lat=17.5326,
            center_lng=78.2644,
            radius_meters=2000,
            zone_type="DEPOT",
        )
        Geofence.objects.create(
            name="Old City Heavy-Truck Restricted Zone",
            center_lat=17.3616,
            center_lng=78.4747,
            radius_meters=1200,
            zone_type="RESTRICTED",
        )

        for idx, v in enumerate(vehicles):
            _, prefix, digest = TrackerDevice.issue_new_token()
            TrackerDevice.objects.create(
                vehicle=v,
                imei=f"86091205000{1000 + idx}",
                device_name=f"AIS-140 Unit {v.vehicle_code}",
                hardware_type="AIS140",
                token_prefix=prefix,
                token_hash=digest,
                last_heartbeat_at=now,
            )
            if v.latest_latitude and v.latest_longitude:
                GPSLocation.objects.create(
                    vehicle=v,
                    latitude=v.latest_latitude,
                    longitude=v.latest_longitude,
                    speed_kmh=v.latest_speed_kmh,
                    heading=v.latest_heading,
                    engine_temp_c=v.engine_temp_c,
                    battery_health_pct=v.battery_health_pct,
                    fuel_level_pct=v.tank_level_pct,
                    is_simulated=True,
                )

        TrackingAlert.objects.create(
            vehicle=vehicles[1],
            alert_type="HIGH_ENGINE_TEMP",
            severity="CRITICAL",
            message="Engine temperature critical: 105.0°C on TS09CD5678",
            latitude=vehicles[1].latest_latitude,
            longitude=vehicles[1].latest_longitude,
        )
        TrackingAlert.objects.create(
            vehicle=vehicles[2],
            alert_type="OVERSPEED",
            severity="WARNING",
            message="Speed 88 km/h exceeds limit (80 km/h)",
            latitude=vehicles[2].latest_latitude,
            longitude=vehicles[2].latest_longitude,
        )
        TrackingAlert.objects.create(
            vehicle=vehicles[7],
            alert_type="LOW_BATTERY",
            severity="WARNING",
            message="Battery health degraded to 48%",
            latitude=vehicles[7].latest_latitude,
            longitude=vehicles[7].latest_longitude,
        )

        self.stdout.write(self.style.SUCCESS("FleetPulse database seeded successfully!"))
