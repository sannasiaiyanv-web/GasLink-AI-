
from django.contrib import admin
from .models import Order, OrderItem, OrderStatusHistory


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False

    readonly_fields = (
        'product',
        'quantity',
        'subtotal',
    )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'customer',
        'current_status',
        'total_amount',
        'payment_method',
        'payment_status',
        'order_date',
    )

    list_filter = (
        'current_status',
        'payment_method',
        'payment_status',
        'order_date',
    )

    search_fields = (
        'customer__username',
        'customer__email',
        'delivery_address',
    )

    readonly_fields = (
        'customer',
        'total_amount',
        'payment_method',
        'payment_status',
        'order_date',
    )

    inlines = [OrderItemInline]

    def get_readonly_fields(self, request, obj=None):
        fields = list(self.readonly_fields)

        if obj and obj.payment_method != 'COD':
            if obj.payment_status != 'PAID':
                fields.append('current_status')

        return fields

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'order',
        'product',
        'quantity',
        'subtotal',
    )

    readonly_fields = (
        'order',
        'product',
        'quantity',
        'subtotal',
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(admin.ModelAdmin):

    list_display = (
        'order',
        'status_name',
        'updated_at',
    )

    list_filter = (
        'status_name',
        'updated_at',
    )

    readonly_fields = (
        'order',
        'status_name',
        'remarks',
        'updated_at',
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
