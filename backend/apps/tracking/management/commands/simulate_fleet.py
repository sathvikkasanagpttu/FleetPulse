"""Simulate 5-8 Hyderabad fleet vehicles hitting POST /api/tracking/update/ every 2 seconds."""
import time

import requests
from django.core.management.base import BaseCommand

from apps.tracking.simulator import (
    advance_vehicle_simulation_state,
    get_corridor_waypoints_for_vehicle,
    gps_simulator,
)
from apps.vehicles.models import Vehicle


class Command(BaseCommand):
    help = "Simulate 5-8 Hyderabad vehicles streaming live GPS telemetry to POST /api/tracking/update/ every 2s."

    def add_arguments(self, parser):
        parser.add_argument("--base-url", type=str, default="http://127.0.0.1:8000", help="Backend base URL")
        parser.add_argument("--username", type=str, default="manager", help="JWT auth username")
        parser.add_argument("--password", type=str, default="Password@123", help="JWT auth password")
        parser.add_argument("--interval", type=float, default=2.0, help="Interval in seconds between ticks")
        parser.add_argument("--steps", type=int, default=0, help="Number of ticks (0 = run until Ctrl+C)")
        parser.add_argument("--direct", action="store_true", help="Call simulator directly in-process without HTTP")

    def handle(self, *args, **options):
        base_url = options["base_url"].rstrip("/")
        interval = max(0.5, options["interval"])
        max_steps = options["steps"]
        use_direct = options["direct"]

        session = requests.Session()
        session.trust_env = False
        token = None
        if not use_direct:
            try:
                login_resp = session.post(
                    f"{base_url}/api/auth/login/",
                    json={"username": options["username"], "password": options["password"]},
                    timeout=5,
                )
                if login_resp.status_code == 200:
                    token = login_resp.json()["access"]
                    self.stdout.write(
                        self.style.SUCCESS(f"Authenticated with {base_url} as {options['username']}")
                    )
                else:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Login returned {login_resp.status_code}; falling back to --direct mode."
                        )
                    )
                    use_direct = True
            except Exception as exc:
                self.stdout.write(
                    self.style.WARNING(
                        f"Server unreachable at {base_url} ({exc}); falling back to --direct mode."
                    )
                )
                use_direct = True

        vehicles = list(
            Vehicle.objects.exclude(status=Vehicle.Status.UNDER_MAINTENANCE)
            .exclude(status=Vehicle.Status.INACTIVE)
            .order_by("id")[:8]
        )
        if not vehicles:
            self.stdout.write(
                self.style.ERROR("No active vehicles found. Run `python manage.py seed_fleetpulse` first.")
            )
            return

        state = {
            v.id: {"seg_idx": i % 3, "progress": (i * 0.15) % 1.0, "direction": 1}
            for i, v in enumerate(vehicles)
        }

        self.stdout.write(
            self.style.SUCCESS(
                f"Simulating {len(vehicles)} Hyderabad vehicles "
                f"({'direct' if use_direct else 'HTTP POST /api/tracking/update/'}) every {interval}s..."
            )
        )

        tick = 0
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            while True:
                tick += 1
                if use_direct:
                    updated = gps_simulator.step()
                    self.stdout.write(f"Tick #{tick}: updated {len(updated)} vehicles directly")
                else:
                    ok_count = 0
                    for idx, v in enumerate(vehicles):
                        waypoints = get_corridor_waypoints_for_vehicle(v, idx)
                        if len(waypoints) < 2:
                            continue
                        packet = advance_vehicle_simulation_state(v, waypoints, state[v.id])
                        r = session.post(
                            f"{base_url}/api/tracking/update/",
                            json=packet,
                            headers=headers,
                            timeout=5,
                        )
                        if r.status_code in (200, 201):
                            ok_count += 1
                    self.stdout.write(
                        f"Tick #{tick}: posted {ok_count}/{len(vehicles)} GPS packets to /api/tracking/update/"
                    )

                if max_steps and tick >= max_steps:
                    break
                time.sleep(interval)
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("Fleet simulation stopped."))
