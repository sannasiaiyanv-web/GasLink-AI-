from django.conf import settings
from django.db import models


class Notification(models.Model):
    ORDER_CREATED = "ORDER_CREATED"
    ORDER_STATUS = "ORDER_STATUS"
    REFILL_REMINDER = "REFILL_REMINDER"
    GENERAL = "GENERAL"
    PAYMENT_SUCCESS = "PAYMENT_SUCCESS"
    ADMIN_NEW_ORDER = "ADMIN_NEW_ORDER"
    ADMIN_PAYMENT = "ADMIN_PAYMENT"

    TYPE_CHOICES = [
        (ORDER_CREATED, "Order placed"),
        (ORDER_STATUS, "Order update"),
        (REFILL_REMINDER, "Refill reminder"),
        (GENERAL, "General"),
        (PAYMENT_SUCCESS, "Payment successful"),
        (ADMIN_NEW_ORDER, "Admin new order"),
        (ADMIN_PAYMENT, "Admin payment received"),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gaslink_notifications",
    )
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gaslink_notifications",
    )
    kind = models.CharField(max_length=24, choices=TYPE_CHOICES, default=GENERAL)
    title = models.CharField(max_length=180)
    message = models.TextField()
    # A unique identifier prevents double-creation of the first order notification.
    event_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self):
        return f"{self.user_id}: {self.title}"


class OrderNotificationState(models.Model):
    """Tracks the last customer-visible status notified for each order."""

    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.CASCADE,
        related_name="gaslink_notification_state",
    )
    last_status = models.CharField(max_length=64)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Order #{self.order_id}: {self.last_status}"


class EmailDelivery(models.Model):
    """Durable SMTP outbox. Retained when a user clears an in-app notification."""

    PENDING = "PENDING"
    SENDING = "SENDING"
    SENT = "SENT"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    STATUS_CHOICES = [
        (PENDING, "Pending"),
        (SENDING, "Sending"),
        (SENT, "Sent to SMTP"),
        (FAILED, "Failed (retry scheduled)"),
        (SKIPPED, "Skipped"),
    ]

    notification = models.OneToOneField(
        "notifications.Notification", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="email_delivery",
    )
    event_key = models.CharField(max_length=160, unique=True)
    recipient_email = models.EmailField(blank=True)
    subject = models.CharField(max_length=255)
    body = models.TextField()
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=PENDING, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.TextField(blank=True)
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.event_key}: {self.status}"
    # =====================================================
# AUTOMATIC LPG REFILL REMINDER RECORD
# =====================================================


class RefillReminderRecord(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="refill_reminder_records",
    )

    predicted_date = models.DateField()

    days_before = models.SmallIntegerField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "user",
                    "predicted_date",
                    "days_before"
                ],
                name="unique_customer_refill_reminder"
            )
        ]

        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.user_id} | "
            f"{self.predicted_date} | "
            f"{self.days_before} day(s) before"
        )
