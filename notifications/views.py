from django.contrib.auth.decorators import login_required
from django.db.models import QuerySet
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .models import Notification
from .services import sync_customer_orders


def _mine(request):
    return Notification.objects.filter(user=request.user)


@login_required
@require_GET
def notification_list(request):
    sync_customer_orders(request.user)
    scope = request.GET.get("filter", "all")
    if scope not in {"all", "unread"}:
        scope = "all"
    all_items = _mine(request)
    count = all_items.filter(is_read=False).count()
    visible = all_items.filter(is_read=False) if scope == "unread" else all_items
    return render(request, "notifications/list.html", {
        "notifications": visible[:100],
        "unread_count": count,
        "current_filter": scope,
    })


@login_required
@require_POST
def mark_read(request, pk):
    item = get_object_or_404(_mine(request), pk=pk)
    if not item.is_read:
        item.is_read = True
        item.read_at = timezone.now()
        item.save(update_fields=["is_read", "read_at"])
    return redirect("notifications")


@login_required
@require_POST
def mark_unread(request, pk):
    item = get_object_or_404(_mine(request), pk=pk)
    if item.is_read:
        item.is_read = False
        item.read_at = None
        item.save(update_fields=["is_read", "read_at"])
    return redirect("notifications")


@login_required
@require_POST
def mark_all_read(request):
    _mine(request).filter(is_read=False).update(is_read=True, read_at=timezone.now())
    return redirect("notifications")


@login_required
@require_POST
def clear_read(request):
    _mine(request).filter(is_read=True).delete()
    return redirect("notifications")


@login_required
@require_GET
def notification_status(request):
    sync_customer_orders(request.user)
    mine = _mine(request)
    return JsonResponse({
        "unread_count": mine.filter(is_read=False).count(),
        "latest_id": mine.order_by("-id").values_list("id", flat=True).first() or 0,
    })
