from django.core.management.base import BaseCommand

from apps.tracking.services import check_stale_vehicles


class Command(BaseCommand):
    help = "Check for stale GPS trackers and mark offline vehicles."

    def add_arguments(self, parser):
        parser.add_argument(
            "--offline-seconds",
            type=int,
            default=None,
            help="Override offline threshold in seconds.",
        )

    def handle(self, *args, **options):
        offline = check_stale_vehicles(offline_seconds=options["offline_seconds"])
        self.stdout.write(self.style.SUCCESS(f"Marked {len(offline)} stale vehicle(s) OFFLINE."))
