import time

from django.core.management.base import BaseCommand

from apps.tracking.simulator import gps_simulator


class Command(BaseCommand):
    help = "Run live GPS telemetry simulator for FleetPulse vehicles."

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=float, default=2.0, help="Seconds between ticks.")
        parser.add_argument("--steps", type=int, default=0, help="Number of ticks (0 = infinite).")

    def handle(self, *args, **options):
        interval = max(0.5, options["interval"])
        max_steps = options["steps"]
        self.stdout.write(self.style.SUCCESS(f"Starting FleetPulse GPS Simulator (interval={interval}s)..."))
        step_num = 0
        try:
            while True:
                updated = gps_simulator.step()
                step_num += 1
                self.stdout.write(f"Tick #{step_num}: updated {len(updated)} vehicles")
                if max_steps and step_num >= max_steps:
                    break
                time.sleep(interval)
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("Simulator stopped."))
