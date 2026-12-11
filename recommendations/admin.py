from django.contrib import admin
from .models import RefillRecommendation


@admin.register(RefillRecommendation)
class RefillRecommendationAdmin(admin.ModelAdmin):
    list_display = ('customer', 'predicted_date', 'average_interval_days', 'recommendation_status')
    list_filter = ('recommendation_status', 'predicted_date')
    search_fields = ('customer__username',)