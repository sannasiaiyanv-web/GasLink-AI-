
from collections import defaultdict
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from orders.models import Order, OrderItem
from products.models import Product
from recommendations.refill_engine import build_refill_prediction


ACTIVE_ORDER_STATUSES = (
    "RECEIVED",
    "PROCESSING",
    "OUT_FOR_DELIVERY",
)


def build_inventory_forecast():

    today = timezone.localdate()
    end_date = today + timedelta(days=6)

    products = list(
        Product.objects.all().order_by("id")
    )

    demand = defaultdict(int)
    daily_demand = defaultdict(int)
    daily_product_demand = defaultdict(lambda: defaultdict(int))

    predicted_customers = 0
    due_customers = 0
    skipped_active = 0
    insufficient_history = 0
    overdue_customers = 0
    missing_items = 0

    customers = get_user_model().objects.filter(
        is_active=True,
        is_staff=False,
        is_superuser=False,
    )

    # ==========================================
    # 1. ANALYSE CUSTOMER REFILL PREDICTIONS
    # ==========================================

    for customer in customers.iterator():

        recommendation, evidence = (
            build_refill_prediction(customer)
        )

        if recommendation is None:
            insufficient_history += 1
            continue

        predicted_customers += 1

        predicted_date = recommendation.predicted_date

        if predicted_date < today:
            overdue_customers += 1
            continue

        if predicted_date > end_date:
            continue

        # Exclude existing orders because inventory
        # is already reserved during checkout.

        if Order.objects.filter(
            customer=customer,
            current_status__in=ACTIVE_ORDER_STATUSES,
        ).exists():

            skipped_active += 1
            continue

        latest_order = Order.objects.filter(
            customer=customer,
            current_status="DELIVERED",
        ).order_by(
            "-order_date", "-id"
        ).first()

        if latest_order is None:
            missing_items += 1
            continue

        items = list(
            OrderItem.objects.filter(
                order=latest_order
            ).select_related("product")
        )

        if not items:
            missing_items += 1
            continue

        due_customers += 1

        for item in items:

            demand[item.product_id] += item.quantity

            daily_demand[predicted_date] += item.quantity
            daily_product_demand[predicted_date][item.product_id] += item.quantity

    # ==========================================
    # 2. CALCULATE PRODUCT-LEVEL STOCK SHORTAGES
    # ==========================================

    rows = []

    for product in products:

        forecast_quantity = demand[product.pk]

        available_stock = (
            product.stock_quantity
            if product.availability
            and product.price > 0
            else 0
        )

        shortage = max(
            0,
            forecast_quantity - available_stock
        )

        # Suggested minimum safety stock.
        safety_stock = 5

        recommended_restock = max(
            0,
            forecast_quantity
            + safety_stock
            - available_stock
        )

        # ======================================
        # 3. INTELLIGENT STOCK ALERTS
        # ======================================

        if not product.availability or product.price <= 0:

            alert_level = "UNAVAILABLE"
            alert_message = "Review product availability"

        elif shortage > 0:

            alert_level = "CRITICAL"
            alert_message = (
                f"Forecast shortage: {shortage} cylinders"
            )

        elif available_stock == 0:

            alert_level = "CRITICAL"
            alert_message = "Product out of stock"

        elif available_stock - forecast_quantity < safety_stock:

            alert_level = "WARNING"
            alert_message = "Stock below suggested safety level"

        else:

            alert_level = "HEALTHY"
            alert_message = "Sufficient inventory"

        rows.append({
            "product_id": product.pk,
            "name": product.cylinder_type,
            "stock": product.stock_quantity,
            "available_stock": available_stock,
            "demand": forecast_quantity,
            "shortage": shortage,
            "safety_stock": safety_stock,
            "recommended_restock": recommended_restock,
            "alert_level": alert_level,
            "alert_message": alert_message,
            "available": (
                product.availability
                and product.price > 0
            ),
        })

    # ==========================================
    # 4. BUILD SEVEN-DAY DEMAND CHART
    # ==========================================

    daily_rows = []

    max_daily = max(
        daily_demand.values(),
        default=1,
    ) or 1

    for offset in range(7):

        date = today + timedelta(days=offset)
        quantity = daily_demand[date]

        daily_rows.append({
            "date": date,
            "quantity": quantity,
            "width": round(
                quantity / max_daily * 100
            ),
        })

    # ==========================================
    # 5. GENERATE STOCK ALERT SUMMARY
    # ==========================================

    critical_alerts = [
        row for row in rows
        if row["alert_level"] == "CRITICAL"
    ]

    warning_alerts = [
        row for row in rows
        if row["alert_level"] == "WARNING"
    ]

    unavailable_products = [
        row for row in rows
        if row["alert_level"] == "UNAVAILABLE"
    ]

    healthy_products = [
        row for row in rows
        if row["alert_level"] == "HEALTHY"
    ]

    # ==========================================
    # 6. RETURN SUPPLIER INTELLIGENCE
    # ==========================================
    # ==========================================
    # AI INVENTORY ADVISOR
    # ==========================================

    restock_actions = []

    for row in rows:

        if row["available"] and row["recommended_restock"] > 0:

            restock_actions.append({
                **row,
                "target_stock": (
                    row["demand"] + row["safety_stock"]
                ),
            })

    restock_actions.sort(
        key=lambda row: (
            row["alert_level"] != "CRITICAL",
            -row["recommended_restock"],
        )
    )

    product_lookup = {
        row["product_id"]: row for row in rows
    }

    upcoming_demand = []

    for date, product_quantities in sorted(
        daily_product_demand.items()
    ):

        for product_id, quantity in product_quantities.items():

            row = product_lookup[product_id]

            upcoming_demand.append({
                "date": date,
                "name": row["name"],
                "quantity": quantity,
                "stock": row["available_stock"],
                "sufficient": (
                    row["available_stock"] >= row["demand"]
                ),
            })
    return {
        "restock_actions": restock_actions,
        "upcoming_demand": upcoming_demand,
        "start_date": today,
        "end_date": end_date,

        "rows": rows,
        "daily_rows": daily_rows,

        "total_stock": sum(
            row["stock"] for row in rows
        ),

        "total_available_stock": sum(
            row["available_stock"] for row in rows
        ),

        "total_demand": sum(
            row["demand"] for row in rows
        ),

        "total_shortage": sum(
            row["shortage"] for row in rows
        ),

        "total_restock": sum(
            row["recommended_restock"]
            for row in rows
            if row["available"]
        ),

        "total_customers": customers.count(),
        "predicted_customers": predicted_customers,
        "due_customers": due_customers,
        "skipped_active": skipped_active,
        "insufficient_history": insufficient_history,
        "overdue_customers": overdue_customers,
        "missing_items": missing_items,

        "critical_alerts": critical_alerts,
        "warning_alerts": warning_alerts,
        "unavailable_products": unavailable_products,
        "healthy_products": healthy_products,

        "critical_count": len(critical_alerts),
        "warning_count": len(warning_alerts),
        "unavailable_count": len(unavailable_products),
        "healthy_count": len(healthy_products),
    }
