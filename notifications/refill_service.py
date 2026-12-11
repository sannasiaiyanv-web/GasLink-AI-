
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from orders.models import Order
from recommendations.views import build_refill_prediction

from .models import Notification, RefillReminderRecord
from .services import create_event_notification


REMINDER_DAYS = (3, 2, 1, 0, -1, -3, -7)

ACTIVE_ORDER_STATUSES = (
    "RECEIVED",
    "PROCESSING",
    "OUT_FOR_DELIVERY",
)


def process_customer_refill(user, *, dry_run=False):

    if (
        not user.is_active
        or user.is_staff
        or user.is_superuser
    ):
        return "SKIPPED_ACCOUNT"

    recommendation, evidence = build_refill_prediction(user)

    if recommendation is None:
        return "NO_PREDICTION"

    today = timezone.localdate()
    predicted_date = recommendation.predicted_date

    days_remaining = (predicted_date - today).days

    if days_remaining not in REMINDER_DAYS:
        return f"NOT_DUE ({days_remaining} days)"

    has_active_order = Order.objects.filter(
        customer=user,
        current_status__in=ACTIVE_ORDER_STATUSES,
    ).exists()

    if has_active_order:
        return "ACTIVE_ORDER_EXISTS"

    reminder_exists = RefillReminderRecord.objects.filter(
        user=user,
        predicted_date=predicted_date,
        days_before=days_remaining,
    ).exists()

    if reminder_exists:
        return "ALREADY_SENT"

    if dry_run:
        return f"WOULD_SEND ({days_remaining} days)"

    date_text = predicted_date.strftime("%d %B %Y")

    if days_remaining < 0:

        overdue_days = abs(days_remaining)

        title = (
            f"AI Refill Reminder - "
            f"{overdue_days} Day(s) Overdue"
        )

        message = (
            "Your estimated LPG refill date has passed.\n\n"
            f"Predicted refill date: {date_text}\n"
            f"Days overdue: {overdue_days}\n\n"
            "Please check your LPG supply and reorder if needed."
        )

    elif days_remaining == 0:

        title = "AI Refill Reminder - Due Today"

        message = (
            "Your estimated LPG refill date is today.\n\n"
            f"Predicted refill date: {date_text}\n\n"
            "Please check your LPG supply and reorder if needed."
        )

    elif days_remaining == 1:

        title = "AI Refill Reminder - Tomorrow"

        message = (
            "Your estimated LPG refill date is tomorrow.\n\n"
            f"Predicted refill date: {date_text}\n\n"
            "Please check your remaining LPG and place "
            "your next order if needed."
        )

    else:

        title = (
            f"AI Refill Reminder - "
            f"{days_remaining} Days Remaining"
        )

        message = (
            "Your estimated LPG refill date is approaching.\n\n"
            f"Days remaining: {days_remaining}\n"
            f"Predicted refill date: {date_text}\n\n"
            "Check your LPG supply and plan your next order."
        )

    message += (
        "\n\nThis prediction is based on your previous "
        "ordering history and is not an actual gas-level reading."
    )

    with transaction.atomic():

        record, created = (
            RefillReminderRecord.objects.get_or_create(
                user=user,
                predicted_date=predicted_date,
                days_before=days_remaining,
            )
        )

        if not created:
            return "ALREADY_SENT"

        event_key = (
            f"refill-{user.pk}-"
            f"{predicted_date.isoformat()}-"
            f"{days_remaining}"
        )

        create_event_notification(
            user=user,
            order=None,
            kind=Notification.REFILL_REMINDER,
            title=title,
            message=message,
            event_key=event_key,
        )

    return f"CREATED ({days_remaining} days)"


def get_refill_customers():

    return get_user_model().objects.filter(
        is_active=True,
        is_staff=False,
        is_superuser=False,
    ).order_by("pk")
