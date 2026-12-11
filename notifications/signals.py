
"""Automatically generate order and payment notifications."""

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from orders.models import Order, OrderStatusHistory

from .services import (
    sync_order_notification,
    notify_admin_new_order,
    notify_payment_success,
)


def _after_commit(order_id, using, created=False):

    def process_notifications():

        order = Order.objects.using(using).filter(
            pk=order_id
        ).first()

        if order is None:
            return

        sync_order_notification(
            order_id,
            using=using,
            queue_email=True
        )

        if created:
            notify_admin_new_order(
                order,
                using=using
            )

        if order.payment_status == "PAID":
            notify_payment_success(
                order,
                using=using
            )

    transaction.on_commit(
        process_notifications,
        using=using,
        robust=True
    )


@receiver(
    post_save,
    sender=Order,
    dispatch_uid="gaslink_notification_order_saved"
)
def on_order_saved(
    sender,
    instance,
    created=False,
    raw=False,
    using="default",
    **kwargs
):
    if not raw:
        _after_commit(
            instance.pk,
            using,
            created=created
        )


@receiver(
    post_save,
    sender=OrderStatusHistory,
    dispatch_uid="gaslink_notification_status_history_saved"
)
def on_order_history_saved(
    sender,
    instance,
    created=False,
    raw=False,
    using="default",
    **kwargs
):
    if created and not raw:
        _after_commit(
            instance.order_id,
            using
        )
