
import os
from decimal import Decimal

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from orders.models import Order
from .models import PaymentTransaction
from .webhooks import verify_signature


@csrf_exempt
@require_POST
def billplz_callback(request):

    # Reject duplicate callback parameters
    if any(len(values) != 1 for _, values in request.POST.lists()):
        return HttpResponse("Invalid parameters", status=400)

    data = request.POST.dict()

    # Verify Billplz digital signature
    if not verify_signature(data):
        return HttpResponse("Invalid signature", status=403)

    bill_id = data.get("id", "")
    collection_id = data.get("collection_id", "")

    if not bill_id:
        return HttpResponse("Missing bill ID", status=400)

    # Verify the collection belongs to GasLink
    if collection_id != os.environ["BILLPLZ_COLLECTION_ID"].strip():
        return HttpResponse("Invalid collection", status=400)

    try:
        amount = int(data.get("amount", ""))
        paid_amount = int(data.get("paid_amount", ""))
    except (ValueError, TypeError):
        return HttpResponse("Invalid amount", status=400)

    with transaction.atomic():

        payment = (
            PaymentTransaction.objects
            .select_for_update()
            .filter(bill_id=bill_id)
            .first()
        )

        if payment is None:
            return HttpResponse("Payment not found", status=404)

        order = Order.objects.select_for_update().get(
            pk=payment.order_id
        )

        if (
            payment.gateway != "BILLPLZ"
            or payment.environment != "SANDBOX"
            or payment.currency != "MYR"
            or order.payment_method == "COD"
        ):
            return HttpResponse("Invalid transaction", status=400)

        expected_amount = int(
            payment.amount * Decimal("100")
        )

        if (
            expected_amount <= 0
            or amount != expected_amount
            or payment.amount != order.total_amount
        ):
            return HttpResponse("Amount mismatch", status=400)

        # An unsuccessful attempt must not mark an order paid
        if data.get("paid") != "true" or data.get("state") != "paid":
            return HttpResponse("Payment not completed", status=200)

        if paid_amount != expected_amount:
            return HttpResponse("Paid amount mismatch", status=400)

        # Prevent repeated processing of the same callback
        if payment.status == "PAID" and payment.verified:
            return HttpResponse("Already processed", status=200)

        # Flag unexpected additional payments for investigation
        if order.payment_status == "PAID":
            return HttpResponse("Order already paid", status=409)

        if payment.status not in ("PENDING", "PROCESSING"):
            return HttpResponse("Unexpected payment state", status=409)

        payment.status = "PAID"
        payment.verified = True
        payment.paid_at = timezone.now()

        payment.save(update_fields=[
            "status",
            "verified",
            "paid_at",
            "updated_at",
        ])

        order.payment_status = "PAID"
        order.save(update_fields=["payment_status"])

    return HttpResponse("OK", status=200)

# =====================================================
# BILLPLZ PAYMENT INITIATION
# =====================================================

from urllib.parse import urlsplit
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect

from .services import create_bill, BillplzError


@login_required
@require_POST
def initiate_payment(request, order_id):

    with transaction.atomic():

        order = get_object_or_404(
            Order.objects.select_for_update(),
            id=order_id,
            customer=request.user
        )

        if order.payment_method != "ONLINE_BANKING":
            messages.error(request, "Invalid online payment method.")
            return redirect("order_receipt", order_id=order.id)

        if order.payment_status != "PENDING":
            return redirect("order_receipt", order_id=order.id)

        existing = PaymentTransaction.objects.filter(
            order=order,
            gateway="BILLPLZ",
            status__in=["PENDING", "PROCESSING"]
        ).first()

        if existing:
            if existing.bill_id and existing.payment_url:
                return redirect(existing.payment_url)

            messages.info(
                request,
                "Payment initiation is pending verification."
            )
            return redirect("order_receipt", order_id=order.id)

        callback_url = os.getenv("BILLPLZ_CALLBACK_URL", "").strip()
        redirect_url = os.getenv("BILLPLZ_REDIRECT_URL", "").strip()

        if not callback_url or not redirect_url:
            messages.error(request, "Payment gateway is not configured.")
            return redirect("order_receipt", order_id=order.id)

        payment = PaymentTransaction.objects.create(
            order=order,
            amount=order.total_amount,
            gateway="BILLPLZ",
            environment="SANDBOX",
            currency="MYR",
            status="PROCESSING"
        )

    try:
        bill = create_bill(
            payment,
            callback_url=callback_url,
            redirect_url=redirect_url
        )

        bill_id = bill.get("id")
        payment_url = bill.get("url", "")
        parsed_url = urlsplit(payment_url)

        if (
            not bill_id
            or parsed_url.scheme != "https"
            or parsed_url.netloc != "www.billplz-sandbox.com"
        ):
            raise BillplzError("Invalid sandbox bill response.")

        payment.bill_id = bill_id
        payment.payment_url = payment_url
        payment.status = "PENDING"

        payment.save(update_fields=[
            "bill_id",
            "payment_url",
            "status",
            "updated_at"
        ])

        return redirect(payment.payment_url)

    except BillplzError:
        messages.error(
            request,
            "Payment could not be confirmed. "
            "Please contact support before retrying."
        )

        return redirect("order_receipt", order_id=order.id)


# =====================================================
# BILLPLZ CUSTOMER RETURN
# =====================================================

@login_required
def billplz_return(request):

    messages.info(
        request,
        "Please check your order history for the "
        "verified payment status."
    )

    return redirect("order_history")
