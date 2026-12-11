from django.conf import settings
from django.db import models


class RefillRecommendation(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('NOTIFIED', 'Notified'),
        ('ORDERED', 'Ordered'),
    ]

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    predicted_date = models.DateField()
    average_interval_days = models.PositiveIntegerField(default=0)
    recommendation_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    last_calculated_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.customer.username} - {self.predicted_date}"
