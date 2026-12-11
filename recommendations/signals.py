import logging

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from orders.models import OrderStatusHistory
from .refill_engine import build_refill_prediction

logger = logging.getLogger(__name__)


@receiver(post_save, sender=OrderStatusHistory)
def update_refill_after_delivery(sender, instance, created, **kwargs):
    if not created or instance.status_name != "DELIVERED":
        return

    customer_id = instance.order.customer_id

    def calculate_after_commit():
        try:
            customer = get_user_model().objects.get(pk=customer_id)
            build_refill_prediction(customer)
        except Exception:
            logger.exception(
                "Failed to update refill prediction for customer %s",
                customer_id
            )

    transaction.on_commit(calculate_after_commit)
