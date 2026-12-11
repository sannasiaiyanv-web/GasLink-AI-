from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404

from .models import Order, OrderStatusHistory


@login_required
def order_tracking(request):
    orders = Order.objects.filter(customer=request.user).order_by('-order_date')

    return render(request, 'orders/order_tracking.html', {
        'orders': orders
    })


@login_required
def order_history(request):
    orders = Order.objects.filter(customer=request.user).order_by('-order_date')

    return render(request, 'orders/order_history.html', {
        'orders': orders
    })


@login_required
def order_receipt(request, order_id):
    if request.user.is_staff:
        order = get_object_or_404(Order, id=order_id)
    else:
        order = get_object_or_404(
            Order,
            id=order_id,
            customer=request.user
        )

    return render(request, 'orders/receipt.html', {
        'order': order
    })


@login_required
def notification_history(request):
    notifications = OrderStatusHistory.objects.filter(
        order__customer=request.user
    ).select_related(
        'order'
    ).order_by('-updated_at')

    return render(request, 'orders/notifications.html', {
        'notifications': notifications
    })