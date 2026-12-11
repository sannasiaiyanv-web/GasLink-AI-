from django.contrib import admin
from .models import Notification, OrderNotificationState, EmailDelivery


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "kind", "title", "is_read", "created_at")
    list_filter = ("kind", "is_read", "created_at")
    search_fields = ("title", "message", "user__username")
    readonly_fields = ("created_at", "read_at")


@admin.register(OrderNotificationState)
class OrderNotificationStateAdmin(admin.ModelAdmin):
    list_display = ("order", "last_status", "updated_at")
    readonly_fields = ("order", "last_status", "updated_at")

    def has_add_permission(self, request):
        return False


@admin.register(EmailDelivery)
class EmailDeliveryAdmin(admin.ModelAdmin):
    list_display = ("id", "event_key", "recipient_email", "status", "attempts", "sent_at")
    list_filter = ("status", "created_at", "sent_at")
    search_fields = ("event_key", "recipient_email", "subject")
    readonly_fields = (
        "notification", "event_key", "recipient_email", "subject", "body",
        "status", "attempts", "last_error", "next_attempt_at",
        "last_attempt_at", "sent_at", "created_at", "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
