
"""Brevo SMTP outbox: email is never sent inside checkout or Django signals.

Queue entries are committed to PostgreSQL alongside the customer notification.
A separate management-command worker performs the network I/O and retries.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import EmailDelivery, Notification


MAX_ATTEMPTS = 5
LEASE_SECONDS = 120


# =====================================================
# 1. QUEUE EMAIL NOTIFICATION
# =====================================================

def queue_email_for_notification(notification, *, using="default"):
    """Queue an email once per notification."""

    if not getattr(
        settings,
        "GASLINK_EMAIL_NOTIFICATIONS_ENABLED",
        False
    ):
        return None

    # Supported email notification types
    if notification.kind not in {
        Notification.ORDER_CREATED,
        Notification.ORDER_STATUS,
        Notification.PAYMENT_SUCCESS,
        Notification.ADMIN_NEW_ORDER,
        Notification.ADMIN_PAYMENT,
        Notification.REFILL_REMINDER,
    }:
        return None

    # Retrieve recipient username and email
    recipient = (
        get_user_model().objects.using(using)
        .filter(pk=notification.user_id)
        .first()
    )

    username = (
        recipient.get_username()
        if recipient
        else "Unknown"
    )

    username = " ".join(username.splitlines())

    address = (
        (recipient.email or "").strip()
        if recipient
        else ""
    )

    # Validate recipient email address
    valid = bool(address)

    if valid:
        try:
            validate_email(address)
        except ValidationError:
            valid = False

    # Identify administrator notifications
    is_admin_notification = notification.kind in {
        Notification.ADMIN_NEW_ORDER,
        Notification.ADMIN_PAYMENT,
    }

    account_role = (
        "Admin"
        if is_admin_notification
        else "Customer"
    )

    # Select email footer according to notification type
    if is_admin_notification:

        footer = (
            "Sign in to the GasLink AI supplier dashboard "
            "to review the order."
        )

    elif notification.kind == Notification.REFILL_REMINDER:

        footer = (
            "Sign in to GasLink AI to place your next LPG order.\n"
            "This reminder is based on your estimated LPG usage."
        )

    else:

        footer = (
            "Sign in to GasLink AI to view your order details.\n"
            "If you did not place this order, contact GasLink support."
        )

    # Select the email heading
    if notification.kind == Notification.REFILL_REMINDER:

        email_heading = "GasLink AI Refill Reminder"

    else:

        email_heading = "GasLink AI Order Notification"

    # Create email record with duplicate protection
    delivery, _created = EmailDelivery.objects.using(
        using
    ).get_or_create(
        event_key=(
            f"gaslink-email-notification-{notification.pk}"
        ),
        defaults={
            "notification": notification,

            "recipient_email": (
                address if valid else ""
            ),

            "subject": (
                f"GasLink AI - [{username}] "
                f"{notification.title}"
            )[:255],

            "body": (
                f"{email_heading}\n\n"
                f"Hello {username},\n\n"
                f"Account Username: {username}\n"
                f"Account Role: {account_role}\n\n"
                f"{notification.message}\n\n"
                f"{footer}\n\n"
                "Thank you,\n"
                "GasLink AI Team"
            ),

            "status": (
                EmailDelivery.PENDING
                if valid
                else EmailDelivery.SKIPPED
            ),

            "last_error": (
                ""
                if valid
                else "Recipient has no valid email address"
            ),
        },
    )

    return delivery


# =====================================================
# 2. CLAIM EMAIL FROM DATABASE QUEUE
# =====================================================

def _claim_email(*, using="default"):
    """Reserve one message and recover stale leases."""

    now = timezone.now()

    eligible = (
        Q(
            status=EmailDelivery.PENDING,
            next_attempt_at__isnull=True
        )
        | Q(
            status=EmailDelivery.FAILED,
            next_attempt_at__lte=now
        )
        | Q(
            status=EmailDelivery.SENDING,
            next_attempt_at__lte=now
        )
    )

    with transaction.atomic(using=using):

        email = (
            EmailDelivery.objects.using(using)
            .filter(
                eligible,
                attempts__lt=MAX_ATTEMPTS
            )
            .select_for_update(skip_locked=True)
            .order_by("created_at", "pk")
            .first()
        )

        if not email:
            return None

        email.status = EmailDelivery.SENDING

        email.attempts += 1

        email.last_attempt_at = now

        email.next_attempt_at = (
            now + timedelta(seconds=LEASE_SECONDS)
        )

        email.save(
            using=using,
            update_fields=[
                "status",
                "attempts",
                "last_attempt_at",
                "next_attempt_at",
                "updated_at"
            ]
        )

        return email


# =====================================================
# 3. SEND QUEUED EMAIL VIA BREVO SMTP
# =====================================================

def send_one_queued_email(*, using="default"):
    """Send at most one queued message."""

    delivery = _claim_email(using=using)

    if delivery is None:
        return False

    try:

        if not getattr(
            settings,
            "GASLINK_EMAIL_NOTIFICATIONS_ENABLED",
            False
        ):
            raise RuntimeError(
                "Email notifications are disabled "
                "in Django settings"
            )

        if not settings.DEFAULT_FROM_EMAIL:

            raise RuntimeError(
                "DEFAULT_FROM_EMAIL is empty"
            )

        accepted = send_mail(
            subject=delivery.subject,
            message=delivery.body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[
                delivery.recipient_email
            ],
            fail_silently=False,
        )

        if accepted != 1:

            raise RuntimeError(
                f"SMTP backend accepted {accepted} messages"
            )

    except Exception as exc:

        delivery.status = EmailDelivery.FAILED

        # Automatic retry with exponential delay
        delivery.next_attempt_at = (
            timezone.now()
            + timedelta(
                seconds=min(
                    60 * 2 ** (delivery.attempts - 1),
                    3600
                )
            )
            if delivery.attempts < MAX_ATTEMPTS
            else None
        )

        delivery.last_error = (
            f"{type(exc).__name__}: {str(exc)}"
        )[:500]

        delivery.save(
            using=using,
            update_fields=[
                "status",
                "next_attempt_at",
                "last_error",
                "updated_at"
            ]
        )

        return True

    # Mark email as successfully submitted to SMTP
    delivery.status = EmailDelivery.SENT

    delivery.sent_at = timezone.now()

    delivery.next_attempt_at = None

    delivery.last_error = ""

    delivery.save(
        using=using,
        update_fields=[
            "status",
            "sent_at",
            "next_attempt_at",
            "last_error",
            "updated_at"
        ]
    )

    return True


# =====================================================
# 4. PROCESS EMAIL BATCH
# =====================================================

def process_email_batch(
    *,
    max_items=20,
    using="default"
):

    processed = 0

    for _ in range(max_items):

        if not send_one_queued_email(using=using):
            break

        processed += 1

    return processed
