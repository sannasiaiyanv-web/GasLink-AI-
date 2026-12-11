from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .forecast_service import build_inventory_forecast

from orders.models import Order, OrderStatusHistory
from products.models import Product

# =====================================================
# 1. SUPPLIER ACCESS CONTROL
# =====================================================

def is_admin_user(user):
    return user.is_authenticated and user.is_staff



# =====================================================
# 2. SUPPLIER DASHBOARD
# =====================================================

@login_required
@user_passes_test(is_admin_user, login_url="login")
def admin_dashboard(request):

    # ==========================================
    # CUSTOMER ORDER STATISTICS
    # ==========================================

    orders = Order.objects.select_related(
        "customer"
    ).order_by("-order_date", "-id")

    total_orders = orders.count()

    received_orders = orders.filter(
        current_status="RECEIVED"
    ).count()

    processing_orders = orders.filter(
        current_status="PROCESSING"
    ).count()

    out_for_delivery_orders = orders.filter(
        current_status="OUT_FOR_DELIVERY"
    ).count()

    delivered_orders = orders.filter(
        current_status="DELIVERED"
    ).count()

    paid_orders = orders.filter(
        payment_status="PAID"
    ).count()

    pending_payment_orders = orders.filter(
        payment_status="PENDING"
    ).count()

    # ==========================================
    # FINANCIAL STATISTICS
    # ==========================================

    total_sales = (
        orders.aggregate(
            Sum("total_amount")
        )["total_amount__sum"] or 0
    )

    paid_sales = (
        orders.filter(
            payment_status="PAID"
        ).aggregate(
            Sum("total_amount")
        )["total_amount__sum"] or 0
    )

    recent_orders = orders[:8]

    # ==========================================
    # AI PREDICTIVE INVENTORY MANAGEMENT
    # ==========================================

    forecast = build_inventory_forecast()

    # ==========================================
    # RENDER SUPPLIER DASHBOARD
    # ==========================================

    return render(
        request,
        "supplier/dashboard.html",
        {
            # Customer order statistics
            "total_orders": total_orders,
            "received_orders": received_orders,
            "processing_orders": processing_orders,
            "out_for_delivery_orders": out_for_delivery_orders,
            "delivered_orders": delivered_orders,

            # Payment statistics
            "paid_orders": paid_orders,
            "pending_payment_orders": pending_payment_orders,
            "total_sales": total_sales,
            "paid_sales": paid_sales,

            # Recent customer orders
            "recent_orders": recent_orders,

            # AI predictive inventory intelligence
            "forecast": forecast,
        }
    )

# =====================================================
# 3. UPDATE CUSTOMER ORDER STATUS
# =====================================================

@login_required
@user_passes_test(is_admin_user, login_url="login")
def update_order_status(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id
    )

    if request.method == "POST":
        if (
            order.payment_method != "COD"
            and order.payment_status != "PAID"
        ):
            messages.error(
                request,
                "This order is awaiting online payment. "
                "Order status cannot be updated until payment is verified."
            )
            return redirect("admin_dashboard")
        

        new_status = request.POST.get(
            "current_status"
        )

        remarks = request.POST.get(
            "remarks", ""
        )

        valid_statuses = dict(
            Order.STATUS_CHOICES
        )

        if new_status in valid_statuses:

            if order.current_status != new_status:

                order.current_status = new_status

                order.save(
                    update_fields=["current_status"]
                )

                OrderStatusHistory.objects.create(
                    order=order,
                    status_name=new_status,
                    remarks=remarks
                )

                messages.success(
                    request,
                    "Order status updated successfully."
                )

            else:

                messages.info(
                    request,
                    "The order already has this status."
                )

        else:

            messages.error(
                request,
                "Please select a valid order status."
            )

        return redirect("admin_dashboard")

    return render(
        request,
        "supplier/update_order_status.html",
        {
            "order": order
        }
    )



# =====================================================
# 4. SALES AND ORDER REPORTS
# =====================================================

@login_required
@user_passes_test(is_admin_user, login_url="login")
def report_dashboard(request):

    all_orders = Order.objects.select_related(
        "customer"
    ).order_by("-order_date")

    # Overall dashboard statistics
    total_orders = all_orders.count()

    received_orders = all_orders.filter(
        current_status="RECEIVED"
    ).count()

    processing_orders = all_orders.filter(
        current_status="PROCESSING"
    ).count()

    out_for_delivery_orders = all_orders.filter(
        current_status="OUT_FOR_DELIVERY"
    ).count()

    delivered_orders = all_orders.filter(
        current_status="DELIVERED"
    ).count()

    pending_orders = all_orders.exclude(
        current_status="DELIVERED"
    ).count()

    paid_orders = all_orders.filter(
        payment_status="PAID"
    ).count()

    pending_payment_orders = all_orders.filter(
        payment_status="PENDING"
    ).count()

    total_sales = (
        all_orders.aggregate(
            Sum("total_amount")
        )["total_amount__sum"] or 0
    )

    paid_sales = (
        all_orders.filter(
            payment_status="PAID"
        ).aggregate(
            Sum("total_amount")
        )["total_amount__sum"] or 0
    )

    # Search and filter parameters
    search = request.GET.get("search", "").strip()[:150]

    delivery_status = request.GET.get(
        "delivery_status", ""
    ).strip()

    payment_status = request.GET.get(
        "payment_status", ""
    ).strip()

    orders = all_orders

    # Search by order ID or customer username
    if search:

        search_id = search.lstrip("#").strip()

        search_query = Q(
            customer__username__icontains=search
        )

        if search_id.isascii() and search_id.isdecimal():
            if len(search_id) <= 18:
                search_query |= Q(pk=int(search_id))

        orders = orders.filter(search_query)

    # Filter delivery status
    if delivery_status in dict(Order.STATUS_CHOICES):

        orders = orders.filter(
            current_status=delivery_status
        )

    else:
        delivery_status = ""

    # Filter payment status
    if payment_status in ("PAID", "PENDING"):

        orders = orders.filter(
            payment_status=payment_status
        )

    else:
        payment_status = ""

    return render(
        request,
        "supplier/reports.html",
        {
            "orders": orders,
            "total_orders": total_orders,
            "received_orders": received_orders,
            "processing_orders": processing_orders,
            "out_for_delivery_orders": out_for_delivery_orders,
            "delivered_orders": delivered_orders,
            "pending_orders": pending_orders,
            "paid_orders": paid_orders,
            "pending_payment_orders": pending_payment_orders,
            "total_sales": total_sales,
            "paid_sales": paid_sales,
            "filtered_count": orders.count(),
            "search": search,
            "delivery_status": delivery_status,
            "payment_status": payment_status,
        }
    )


# =====================================================
# 5. SUPPLIER PRODUCT INVENTORY
# =====================================================

@login_required
@user_passes_test(is_admin_user, login_url="login")
def supplier_products(request):

    products = Product.objects.all().order_by(
        "id"
    )

    total_products = products.count()

    available_products = products.filter(
        availability=True,
        stock_quantity__gt=0
    ).count()

    out_of_stock_products = products.filter(
        stock_quantity=0
    ).count()

    total_stock = (
        products.aggregate(
            Sum("stock_quantity")
        )["stock_quantity__sum"] or 0
    )

    return render(
        request,
        "supplier/products.html",
        {
            "products": products,
            "total_products": total_products,
            "available_products": available_products,
            "out_of_stock_products": out_of_stock_products,
            "total_stock": total_stock,
        }
    )


# =====================================================
# 6. PRODUCT INPUT VALIDATION
# =====================================================

def _product_values(request):

    cylinder_type = request.POST.get(
        "cylinder_type", ""
    ).strip()

    try:

        price = Decimal(
            request.POST.get("price", "")
        )

        stock_quantity = int(
            request.POST.get(
                "stock_quantity", ""
            )
        )

    except (
        ValueError,
        TypeError,
        InvalidOperation
    ):

        raise ValueError(
            "Please enter a valid price and stock quantity."
        )

    if (
        not cylinder_type
        or not price.is_finite()
        or price < 0
        or stock_quantity < 0
    ):

        raise ValueError(
            "Please enter valid product details."
        )

    availability = request.POST.get(
        "availability", ""
    ).lower() in (
        "on",
        "true",
        "1",
        "yes"
    )

    return {
        "cylinder_type": cylinder_type,
        "price": price,
        "stock_quantity": stock_quantity,
        "availability": availability,
    }


# =====================================================
# 7. ADD LPG PRODUCT
# =====================================================

@login_required
@user_passes_test(is_admin_user, login_url="login")
@require_POST
def supplier_add_product(request):

    try:

        product_data = _product_values(
            request
        )

        Product.objects.create(
            **product_data
        )

        messages.success(
            request,
            "Product added successfully."
        )

    except ValueError as error:

        messages.error(
            request,
            str(error)
        )

    return redirect(
        "supplier_products"
    )


# =====================================================
# 8. EDIT LPG PRODUCT
# =====================================================

@login_required
@user_passes_test(is_admin_user, login_url="login")
@require_POST
def supplier_edit_product(request, product_id):

    product = get_object_or_404(
        Product,
        pk=product_id
    )

    try:

        product_data = _product_values(
            request
        )

        for field, value in product_data.items():
            setattr(
                product,
                field,
                value
            )

        product.save(
            update_fields=list(
                product_data
            )
        )

        messages.success(
            request,
            "Product updated successfully."
        )

    except ValueError as error:

        messages.error(
            request,
            str(error)
        )

    return redirect(
        "supplier_products"
    )


# =====================================================
# 9. DISABLE LPG PRODUCT
# =====================================================

@login_required
@user_passes_test(is_admin_user, login_url="login")
@require_POST
def supplier_delete_product(request, product_id):

    product = get_object_or_404(
        Product,
        pk=product_id
    )

    # Keep product records in the database
    # to preserve historical order information.
    product.availability = False

    product.save(
        update_fields=["availability"]
    )

    messages.success(
        request,
        "Product marked as unavailable."
    )

    return redirect(
        "supplier_products"
    )


# =====================================================
# 10. EXISTING URL COMPATIBILITY
# =====================================================

# The current URL configuration references:
#
# report_views.update_supplier_product
#
# Reuse the existing product editing function.
# This preserves its login, staff and POST checks.
#
# The existing URL must pass product_id as
# the parameter name.

update_supplier_product = supplier_edit_product

# =====================================================
# CONFIRM CASH ON DELIVERY PAYMENT
# =====================================================

@login_required
@user_passes_test(is_admin_user, login_url="login")
@require_POST
def confirm_cod_payment(request, order_id):
    order = get_object_or_404(Order, id=order_id)

    if order.payment_method != "COD":
        messages.error(
            request,
            "Only Cash on Delivery payments can be confirmed here."
        )

    elif order.current_status != "DELIVERED":
        messages.error(
            request,
            "The order must be delivered before confirming payment."
        )

    elif order.payment_status == "PAID":
        messages.info(
            request,
            "Payment has already been confirmed."
        )

    else:
        updated = Order.objects.filter(
            id=order.id,
            payment_method="COD",
            current_status="DELIVERED",
            payment_status="PENDING"
        ).update(payment_status="PAID")

        if updated:
            messages.success(
                request,
                f"RM{order.total_amount:.2f} cash payment "
                f"confirmed for Order #{order.id}."
            )
        else:
            messages.info(
                request,
                "Payment was already processed or the order changed."
            )

    return redirect("update_order_status", order_id=order.id)
