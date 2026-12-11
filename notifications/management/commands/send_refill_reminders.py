
import time

from datetime import datetime
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from django.utils import timezone

from notifications.refill_service import (
    get_refill_customers,
    process_customer_refill,
)


MALAYSIA_TZ = ZoneInfo("Asia/Kuala_Lumpur")


class Command(BaseCommand):

    help = "Automatically generate LPG refill reminders."

    def add_arguments(self, parser):

        parser.add_argument(
            "--watch",
            action="store_true",
        )

        parser.add_argument(
            "--interval",
            type=int,
            default=60,
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
        )

    def run_reminders(self, dry_run=False):

        close_old_connections()

        checked = 0
        created = 0
        eligible = 0
        errors = 0

        with timezone.override(MALAYSIA_TZ):

            for user in get_refill_customers().iterator():

                checked += 1

                try:

                    result = process_customer_refill(
                        user,
                        dry_run=dry_run,
                    )

                    if result.startswith("CREATED"):
                        created += 1

                    if result.startswith("WOULD_SEND"):
                        eligible += 1

                    self.stdout.write(
                        f"{user.get_username()} | {result}"
                    )

                except Exception as exc:

                    errors += 1

                    self.stderr.write(
                        f"{user.get_username()} | "
                        f"ERROR: {type(exc).__name__}: {exc}"
                    )

        self.stdout.write(
            f"Checked: {checked} | "
            f"Eligible (dry run): {eligible} | "
            f"Created: {created} | "
            f"Errors: {errors}"
        )

        return errors

    def handle(self, *args, **options):

        watch = options["watch"]
        dry_run = options["dry_run"]
        interval = max(30, options["interval"])

        if not watch:

            errors = self.run_reminders(dry_run=dry_run)

            if errors:
                raise CommandError("Refill reminder check failed.")

            return

        self.stdout.write(
            self.style.SUCCESS(
                "GasLink AI Refill Reminder Scheduler Started"
            )
        )

        self.stdout.write(
            "Daily schedule: 09:00 AM Malaysia time"
        )

        last_run_date = None

        try:

            while True:

                now = datetime.now(MALAYSIA_TZ)

                if (
                    now.hour >= 9
                    and last_run_date != now.date()
                ):

                    self.stdout.write(
                        f"Running refill reminder check: {now}"
                    )

                    errors = self.run_reminders(
                        dry_run=dry_run
                    )

                    if errors == 0:
                        last_run_date = now.date()

                time.sleep(interval)

        except KeyboardInterrupt:

            self.stdout.write(
                "Refill reminder scheduler stopped."
            )
