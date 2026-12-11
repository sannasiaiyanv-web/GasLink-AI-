from django.db import models


class Report(models.Model):
    REPORT_TYPES = [
        ('SALES', 'Sales Report'),
        ('DEMAND', 'Demand Report'),
    ]

    report_type = models.CharField(max_length=20, choices=REPORT_TYPES)
    generated_date = models.DateTimeField(auto_now_add=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return f"{self.report_type} - {self.generated_date}"