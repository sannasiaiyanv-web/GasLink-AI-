"""Send queued order emails via Brevo. Run in a second terminal for local demos."""

import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from notifications.email_service import process_email_batch
from notifications.services import sync_missed_status_changes


class Command(BaseCommand):
    help = "Dispatch GasLink email outbox, once or continuously with --watch"

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true", help="Poll continuously until Ctrl+C")
        parser.add_argument("--interval", type=float, default=5.0, help="Polling interval in seconds")
        parser.add_argument("--batch-size", type=int, default=20)

    def handle(self, *args, **options):
        if not getattr(settings, "GASLINK_EMAIL_NOTIFICATIONS_ENABLED", False):
            raise CommandError("Set GASLINK_EMAIL_NOTIFICATIONS_ENABLED=True after validating Brevo")
        if options["interval"] < 1:
            raise CommandError("--interval must be at least 1 second")
        if options["batch_size"] < 1:
            raise CommandError("--batch-size must be at least 1")

        if options["watch"]:
            self.stdout.write(self.style.SUCCESS(
                "GasLink email worker started. Keep this terminal open; Ctrl+C stops it."
            ))
        try:
            while True:
                # Catch supplier QuerySet.update() changes as well as normal
                # model.save()/OrderStatusHistory signals. Never bulk-email
                # baseline orders with no previously recorded status.
                sync_missed_status_changes(limit=options["batch_size"])
                processed = process_email_batch(max_items=options["batch_size"])
                if processed:
                    self.stdout.write(f"Processed {processed} queued email(s). Check Django admin for status.")
                if not options["watch"]:
                    break
                time.sleep(options["interval"])
        except KeyboardInterrupt:
            self.stdout.write("\nGasLink email worker stopped.")
