"""Historical LPG refill timing using customer-owned delivered orders.

This predicts the likely *reordering interval*, not actual gas remaining.
It requires at least two dated events; it never invents a 30-day default.
"""

from datetime import timedelta
from statistics import median

from django.utils import timezone

from orders.models import Order, OrderStatusHistory
from .models import RefillRecommendation


def build_refill_prediction(customer):
    """Return (RefillRecommendation | None, evidence_dict).

    Preference order:
      1. Recorded DELIVERED status timestamps for at least two dates.
      2. Order placement dates of DELIVERED orders as a weaker proxy.

    Multiple orders on one day count as one historical event.
    """
    orders = list(
        Order.objects.filter(
            customer=customer,
            current_status="DELIVERED",
        ).order_by("order_date", "id")
    )

    insufficient = {
        "method": "insufficient_history",
        "observation_count": 0,
        "observed_intervals_days": [],
        "confidence": "unavailable",
        "description": (
            "At least two distinct delivered-order events are needed "
            "for a history-based refill timing estimate."
        ),
    }

    if not orders:
        return None, insufficient

    # Earliest recorded DELIVERED event per order, to avoid double-counting
    # repeated updates to the same order's delivery status.
    delivery_by_order = {}
    delivery_events = OrderStatusHistory.objects.filter(
        order_id__in=[order.id for order in orders],
        status_name="DELIVERED",
    ).order_by("updated_at", "id").values_list("order_id", "updated_at")

    for order_id, updated_at in delivery_events:
        if order_id not in delivery_by_order:
            delivery_by_order[order_id] = timezone.localtime(updated_at).date()

    confirmed_dates = sorted(set(delivery_by_order.values()))
    order_dates = sorted(set(
        timezone.localtime(order.order_date).date()
        for order in orders
    ))

    if len(confirmed_dates) >= 2:
        event_dates = confirmed_dates
        method = "recorded_delivery_status_dates"
        description = "Based on recorded DELIVERED status timestamps."
    else:
        event_dates = order_dates
        method = "order_dates_of_delivered_orders"
        description = (
            "Based on order placement dates for orders now marked DELIVERED; "
            "these are not confirmed delivery dates."
        )

    if len(event_dates) < 2:
        insufficient["observation_count"] = len(event_dates)
        return None, insufficient

    # Recent intervals are more relevant than very old ordering habits.
    intervals = [
        (later - earlier).days
        for earlier, later in zip(event_dates, event_dates[1:])
        if later > earlier
    ][-6:]

    if not intervals:
        insufficient["observation_count"] = len(event_dates)
        return None, insufficient

    interval_days = max(1, int(median(intervals) + 0.5))
    predicted_date = event_dates[-1] + timedelta(days=interval_days)

    if len(intervals) < 3:
        confidence = "limited"
    else:
        # This reflects consistency of historical *orders*, not a
        # statistical guarantee about fuel depletion.
        spread = max(intervals) - min(intervals)
        confidence = (
            "moderate" if spread <= interval_days * 0.5 else "limited"
        )

    rec = RefillRecommendation.objects.filter(
        customer=customer,
        recommendation_status="PENDING",
    ).order_by("-created_at", "-id").first()

    if rec is None:
        rec = RefillRecommendation.objects.create(
            customer=customer,
            predicted_date=predicted_date,
            average_interval_days=interval_days,
            recommendation_status="PENDING",
        )
    else:
        if (
            rec.predicted_date != predicted_date
            or rec.average_interval_days != interval_days
        ):
            rec.predicted_date = predicted_date
            rec.average_interval_days = interval_days
            rec.save(update_fields=[
                "predicted_date", "average_interval_days",
            ])

    evidence = {
        "method": method,
        "observation_count": len(event_dates),
        "observed_intervals_days": intervals,
        "confidence": confidence,
        "description": description,
        "meaning": (
            "Estimated timing of the customer's next order based on past "
            "ordering cadence. NOT a measurement of remaining LPG."
        ),
    }
   
    # Record when the prediction was actually recalculated
    rec.last_calculated_at = timezone.now()
    rec.save(update_fields=["last_calculated_at"])

    return rec, evidence
