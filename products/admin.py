from django.contrib import admin
from .models import Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('cylinder_type', 'price', 'availability', 'stock_quantity')
    search_fields = ('cylinder_type',)
    list_filter = ('availability',)