
from datetime import timedelta

from django.utils import timezone
from django.db.models import Sum

from orders.models import Order, OrderItem


def build_consumption_summary(customer, recommendation):

    today = timezone.localdate()

    delivered_orders = Order.objects.filter(
        customer=customer,
        current_status="DELIVERED",
    ).order_by("-order_date", "-id")

    latest_delivered = delivered_orders.first()

    total_cylinders = (
        OrderItem.objects.filter(
            order__in=delivered_orders
        ).aggregate(
            total=Sum("quantity")
        )["total"] or 0
    )

    # Historical order-date intervals.
    order_dates = sorted({
        timezone.localtime(value).date()
        for value in delivered_orders.values_list(
            "order_date", flat=True
        )[:7]
    })

    history = []

    for previous, current in zip(
        order_dates, order_dates[1:]
    ):
        history.append({
            "date": current,
            "days": (current - previous).days,
        })

    max_gap = max(
        (row["days"] for row in history),
        default=1,
    )

    for row in history:
        row["width"] = round(
            row["days"] / max_gap * 100
        )

    # Recommend products from the latest delivered order.
    recommended_items = []

    if latest_delivered:

        items = OrderItem.objects.filter(
            order=latest_delivered
        ).select_related("product")

        quantities = {}

        for item in items:
            quantities[item.product_id] = (
                quantities.get(item.product_id, 0)
                + item.quantity
            )

        seen = set()

        for item in items:

            product = item.product

            if product.pk in seen:
                continue

            seen.add(product.pk)

            quantity = quantities[product.pk]

            recommended_items.append({
                "product": product,
                "quantity": quantity,
                "total": product.price * quantity,
                "available": (
                    product.availability
                    and product.price > 0
                    and product.stock_quantity >= quantity
                ),
            })

    summary = {
        "has_prediction": False,
        "progress": 0,
        "history": history,
        "recommended_items": recommended_items,
        "total_cylinders": total_cylinders,
        "latest_delivered": latest_delivered,
        "reminder_dates": [],
    }

    if recommendation:

        interval = recommendation.average_interval_days

        remaining = (
            recommendation.predicted_date - today
        ).days

        elapsed = max(0, interval - remaining)

        progress = (
            min(100, max(0, round(
                elapsed / interval * 100
            )))
            if interval > 0 else 0
        )

        summary.update({
            "has_prediction": True,
            "predicted_date": recommendation.predicted_date,
            "interval": interval,
            "remaining": remaining,
            "progress": progress,
            "reminder_dates": [
                {
                    "days": days,
                    "date": (
                        recommendation.predicted_date
                        - timedelta(days=days)
                    ),
                }
                for days in (3, 2, 1)
            ],
        })

    return summary
