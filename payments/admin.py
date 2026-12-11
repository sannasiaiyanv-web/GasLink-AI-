
from django.contrib import admin
from .models import PaymentTransaction


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):

    list_display = (
        'order',
        'gateway',
        'amount',
        'currency',
        'status',
        'verified',
        'environment',
        'created_at',
    )

    list_filter = (
        'status',
        'gateway',
        'environment',
        'verified',
    )

    search_fields = (
        'reference',
        'bill_id',
        'order__id',
    )

    readonly_fields = (
        'reference',
        'order',
        'gateway',
        'environment',
        'amount',
        'currency',
        'bill_id',
        'payment_url',
        'status',
        'verified',
        'paid_at',
        'created_at',
        'updated_at',
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
