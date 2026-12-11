
"""Central, database-backed notification creation and order reconciliation."""

import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F

from orders.models import Order

from .models import Notification, OrderNotificationState
from .email_service import queue_email_for_notification


# =====================================================
# 1. ORDER STATUS TITLES
# =====================================================

STATUS_TITLES = {
    "RECEIVED": "Order received",
    "PROCESSING": "Order processing",
    "OUT_FOR_DELIVERY": "Out for delivery",
    "DELIVERED": "Order delivered",
    "CANCELLED": "Order cancelled",
    "CANCELED": "Order cancelled",
}


def _status_label(order):
    try:
        return order.get_current_status_display()
    except AttributeError:
        return str(order.current_status).replace("_", " ").title()


# =====================================================
# 2. GENERAL CUSTOMER NOTIFICATION
# =====================================================

def notify_customer(
    user, title, message, *,
    kind=Notification.GENERAL,
    order=None,
    event_key=None
):
    if event_key:
        obj, _created = Notification.objects.get_or_create(
            event_key=event_key,
            defaults={
                "user": user,
                "title": title,
                "message": message,
                "kind": kind,
                "order": order,
            },
        )
        return obj

    return Notification.objects.create(
        user=user,
        title=title,
        message=message,
        kind=kind,
        order=order
    )


# =====================================================
# 3. CUSTOMER ORDER NOTIFICATION
# =====================================================

def sync_order_notification(
    order_id, *,
    using="default",
    queue_email=False,
    queue_status_email=False
):
    with transaction.atomic(using=using):

        order = Order.objects.using(using).filter(
            pk=order_id
        ).first()

        if order is None or not order.customer_id:
            return None

        status = str(order.current_status)

        state, is_first = (
            OrderNotificationState.objects.using(using)
            .select_for_update()
            .get_or_create(
                order_id=order.pk,
                defaults={"last_status": status},
            )
        )

        if is_first:

            item, created = (
                Notification.objects.using(using)
                .get_or_create(
                    event_key=f"gaslink-order-created-{order.pk}",
                    defaults={
                        "user_id": order.customer_id,
                        "order": order,
                        "kind": Notification.ORDER_CREATED,
                        "title": f"Order #{order.pk} received",
                        "message": (
                            f"Your LPG order #{order.pk} "
                            f"has been recorded. "
                            f"Current status: {_status_label(order)}."
                        ),
                    },
                )
            )

            if created and queue_email:
                queue_email_for_notification(
                    item,
                    using=using
                )

            return item

        if state.last_status == status:
            return None

        item = Notification.objects.using(using).create(
            user_id=order.customer_id,
            order=order,
            kind=Notification.ORDER_STATUS,
            title=(
                f"Order #{order.pk}: "
                f"{STATUS_TITLES.get(status, 'Status updated')}"
            ),
            message=(
                f"Your LPG order #{order.pk} status is now "
                f"{_status_label(order)}."
            ),
            event_key=(
                f"gaslink-order-status-{order.pk}-"
                f"{uuid.uuid4().hex}"
            ),
        )

        state.last_status = status

        state.save(
            using=using,
            update_fields=["last_status", "updated_at"]
        )

        if queue_email or queue_status_email:
            queue_email_for_notification(
                item,
                using=using
            )

        return item


# =====================================================
# 4. CUSTOMER ORDER RECONCILIATION
# =====================================================

def sync_customer_orders(user, *, limit=200):

    order_ids = list(
        Order.objects.filter(customer_id=user.pk)
        .order_by("-pk")
        .values_list("pk", flat=True)[:limit]
    )

    for order_id in order_ids:
        sync_order_notification(
            order_id,
            queue_status_email=True
        )


def sync_missed_status_changes(*, limit=50):

    changed_ids = list(
        Order.objects
        .filter(gaslink_notification_state__isnull=False)
        .exclude(
            current_status=F(
                "gaslink_notification_state__last_status"
            )
        )
        .order_by("-pk")
        .values_list("pk", flat=True)[:limit]
    )

    for order_id in changed_ids:
        sync_order_notification(
            order_id,
            queue_status_email=True
        )

    return len(changed_ids)


# =====================================================
# 5. ADMIN NOTIFICATION RECIPIENTS
# =====================================================

def get_notification_admins(*, using="default"):

    usernames = getattr(
        settings,
        "GASLINK_ADMIN_NOTIFICATION_USERS",
        []
    )

    return get_user_model().objects.using(using).filter(
        username__in=usernames,
        is_staff=True,
        is_active=True
    )


# =====================================================
# 6. UNIQUE EVENT NOTIFICATION
# =====================================================

def create_event_notification(
    user,
    order,
    kind,
    title,
    message,
    event_key,
    *,
    using="default"
):

    with transaction.atomic(using=using):

        notification, created = (
            Notification.objects.using(using).get_or_create(
                event_key=event_key,
                defaults={
                    "user": user,
                    "order": order,
                    "kind": kind,
                    "title": title,
                    "message": message,
                }
            )
        )

        if created:
            queue_email_for_notification(
                notification,
                using=using
            )

        return notification


# =====================================================
# 7. ADMIN NEW ORDER NOTIFICATION
# =====================================================

def notify_admin_new_order(order, *, using="default"):

    for admin_user in get_notification_admins(using=using):

        create_event_notification(
            user=admin_user,
            order=order,
            kind=Notification.ADMIN_NEW_ORDER,
            title=f"Admin - New Order #{order.pk}",
            message=(
                "A customer has placed a new LPG order.\n\n"
                f"Order ID: #{order.pk}\n"
                f"Customer: {order.customer.username}\n"
                f"Amount: RM{order.total_amount:.2f}\n"
                f"Payment method: "
                f"{order.get_payment_method_display()}\n"
                f"Payment status: "
                f"{order.get_payment_status_display()}\n\n"
                "Sign in to the supplier dashboard "
                "to review the order."
            ),
            event_key=(
                f"admin-new-order-{order.pk}-{admin_user.pk}"
            ),
            using=using
        )


# =====================================================
# 8. VERIFIED BILLPLZ PAYMENT NOTIFICATION
# =====================================================

def notify_payment_success(order, *, using="default"):

    from payments.models import PaymentTransaction

    if order.payment_status != "PAID":
        return

    if order.payment_method != "ONLINE_BANKING":
        return

    verified = PaymentTransaction.objects.using(using).filter(
        order=order,
        gateway="BILLPLZ",
        environment="SANDBOX",
        status="PAID",
        verified=True,
        amount=order.total_amount,
        currency="MYR"
    ).exists()

    if not verified:
        return

    # Customer payment confirmation

    create_event_notification(
        user=order.customer,
        order=order,
        kind=Notification.PAYMENT_SUCCESS,
        title=f"Payment Successful - Order #{order.pk}",
        message=(
            "Thank you for using GasLink AI!\n\n"
            f"Your payment of RM{order.total_amount:.2f} "
            "has been successfully verified.\n\n"
            f"Order ID: #{order.pk}\n"
            "Payment status: PAID\n"
            "Payment gateway: Billplz Sandbox\n\n"
            "Your LPG order is ready for processing."
        ),
        event_key=f"customer-payment-success-{order.pk}",
        using=using
    )

    # Admin payment confirmation

    for admin_user in get_notification_admins(using=using):

        create_event_notification(
            user=admin_user,
            order=order,
            kind=Notification.ADMIN_PAYMENT,
            title=f"Admin - Payment Received #{order.pk}",
            message=(
                "An online payment has been verified.\n\n"
                f"Order ID: #{order.pk}\n"
                f"Customer: {order.customer.username}\n"
                f"Amount: RM{order.total_amount:.2f}\n"
                "Payment gateway: Billplz Sandbox\n"
                "Payment status: PAID\n\n"
                "The order is ready for processing."
            ),
            event_key=(
                f"admin-payment-success-{order.pk}-{admin_user.pk}"
            ),
            using=using
        )
