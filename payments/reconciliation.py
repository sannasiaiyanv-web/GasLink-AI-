
import os
from decimal import Decimal

from django.db import transaction
from django.utils.dateparse import parse_datetime
from django.utils import timezone

from orders.models import Order
from .models import PaymentTransaction
from .services import get_bill, BillplzError


def reconcile_payment(bill_id):
    """Recover a verified Billplz sandbox payment."""

    bill = get_bill(bill_id)

    # Verify remote bill identity
    if bill.get("id") != bill_id:
        raise BillplzError("Bill ID mismatch.")

    # Verify collection ownership
    if bill.get("collection_id") != os.environ[
        "BILLPLZ_COLLECTION_ID"
    ].strip():
        raise BillplzError("Collection ID mismatch.")

    # Confirm successful payment
    if bill.get("paid") is not True:
        raise BillplzError("Bill has not been paid.")

    if bill.get("state") != "paid":
        raise BillplzError("Invalid Billplz payment state.")

    try:
        amount = int(bill["amount"])
        paid_amount = int(bill["paid_amount"])
    except (KeyError, ValueError, TypeError) as exc:
        raise BillplzError("Invalid payment amount.") from exc

    with transaction.atomic():

        payment = (
            PaymentTransaction.objects
            .select_for_update()
            .get(bill_id=bill_id)
        )

        order = (
            Order.objects
            .select_for_update()
            .get(pk=payment.order_id)
        )

        # Validate local transaction
        if (
            payment.gateway != "BILLPLZ"
            or payment.environment != "SANDBOX"
            or payment.currency != "MYR"
            or order.payment_method != "ONLINE_BANKING"
        ):
            raise BillplzError("Invalid local transaction.")

        expected_amount = payment.amount * Decimal("100")

        if (
            expected_amount <= 0
            or expected_amount != amount
            or expected_amount != paid_amount
            or payment.amount != order.total_amount
        ):
            raise BillplzError("Payment amount mismatch.")

        # Prevent duplicate processing
        if payment.status == "PAID" and payment.verified:
            if order.payment_status != "PAID":
                raise BillplzError("Inconsistent local payment state.")

            return f"Order #{order.id} already verified."

        if order.payment_status != "PENDING":
            raise BillplzError("Unexpected order payment status.")

        if payment.status not in ("PENDING", "PROCESSING"):
            raise BillplzError("Unexpected transaction status.")

        if order.current_status != "RECEIVED":
            raise BillplzError("Order requires manual review.")

        paid_at = parse_datetime(bill.get("paid_at") or "")

        if paid_at is None or timezone.is_naive(paid_at):
            raise BillplzError("Invalid payment timestamp.")

        # Update verified transaction
        payment.status = "PAID"
        payment.verified = True
        payment.paid_at = paid_at

        payment.save(update_fields=[
            "status",
            "verified",
            "paid_at",
            "updated_at",
        ])

        # Existing Django signals generate payment notifications
        order.payment_status = "PAID"
        order.save(update_fields=["payment_status"])

    return f"Order #{order.id} successfully reconciled."
