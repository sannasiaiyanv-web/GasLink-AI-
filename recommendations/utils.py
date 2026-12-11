from datetime import timedelta

from django.utils import timezone

from orders.models import Order
from .models import RefillRecommendation


def generate_refill_recommendation(customer):
    completed_orders = Order.objects.filter(
        customer=customer
    ).order_by('order_date')

    order_dates = [order.order_date.date() for order in completed_orders]

    if len(order_dates) >= 2:
        intervals = []

        for i in range(1, len(order_dates)):
            interval = (order_dates[i] - order_dates[i - 1]).days
            if interval > 0:
                intervals.append(interval)

        average_interval = int(sum(intervals) / len(intervals)) if intervals else 30

    else:
        average_interval = 30

    latest_order = completed_orders.last()

    if latest_order:
        predicted_date = latest_order.order_date.date() + timedelta(days=average_interval)
    else:
        predicted_date = timezone.now().date() + timedelta(days=30)

    recommendation = RefillRecommendation.objects.create(
        customer=customer,
        predicted_date=predicted_date,
        average_interval_days=average_interval,
        recommendation_status='PENDING'
    )

    return recommendation
