
import time

from django.core.management.base import BaseCommand, CommandError

from payments.models import PaymentTransaction
from payments.reconciliation import reconcile_payment
from payments.services import BillplzError


class Command(BaseCommand):

    help = "Automatically reconcile pending Billplz sandbox payments."

    def add_arguments(self, parser):

        parser.add_argument(
            "--watch",
            action="store_true",
            help="Continuously monitor pending payments.",
        )

        parser.add_argument(
            "--interval",
            type=int,
            default=60,
            help="Polling interval in seconds.",
        )

    def handle(self, *args, **options):

        watch = options["watch"]
        interval = options["interval"]

        if interval < 30:
            raise CommandError(
                "Polling interval must be at least 30 seconds."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "GasLink payment reconciliation started."
            )
        )

        try:

            while True:

                self.reconcile_pending_payments()

                if not watch:
                    break

                time.sleep(interval)

        except KeyboardInterrupt:

            self.stdout.write(
                "GasLink payment reconciliation stopped."
            )

    def reconcile_pending_payments(self):

        payments = list(
            PaymentTransaction.objects.filter(
                gateway="BILLPLZ",
                environment="SANDBOX",
                currency="MYR",
                status__in=["PENDING", "PROCESSING"],
                verified=False,
                order__payment_status="PENDING",
                order__payment_method="ONLINE_BANKING",
                order__current_status="RECEIVED",
            )
            .exclude(bill_id__isnull=True)
            .exclude(bill_id="")
            .order_by("updated_at")
            .values_list("bill_id", flat=True)
        )

        if not payments:
            return

        self.stdout.write(
            f"Checking {len(payments)} pending payment(s)."
        )

        for bill_id in payments:

            try:

                result = reconcile_payment(bill_id)

                self.stdout.write(
                    self.style.SUCCESS(result)
                )

            except BillplzError as exc:

                if str(exc) == "Bill has not been paid.":

                    self.stdout.write(
                        f"Bill {bill_id}: Awaiting payment."
                    )

                else:

                    self.stderr.write(
                        self.style.WARNING(
                            f"Bill {bill_id}: {exc}"
                        )
                    )

            except Exception as exc:

                self.stderr.write(
                    self.style.ERROR(
                        f"Bill {bill_id}: "
                        f"{type(exc).__name__}"
                    )
                )
