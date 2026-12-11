
from django.conf import settings
from django.db import models


class CustomerProfile(models.Model):
    ROLE_CHOICES = [
        ('CUSTOMER', 'Customer'),
        ('ADMIN', 'Admin'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    phone_number = models.CharField(
        max_length=20,
        blank=True
    )

    address = models.TextField(blank=True)

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='CUSTOMER'
    )

    # Email verification timestamp
    # NULL means the email has not been verified.
    email_verified_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def __str__(self):
        return self.user.username
