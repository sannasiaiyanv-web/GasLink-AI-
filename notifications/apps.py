from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "notifications"
    verbose_name = "GasLink Notifications"

    def ready(self):
        # Register order event handlers when Django starts.
        from . import signals  # noqa: F401
