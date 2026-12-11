
from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path(
        "billplz/callback/",
        views.billplz_callback,
        name="billplz_callback",
    ),

    path(
        "billplz/start/<int:order_id>/",
        views.initiate_payment,
        name="initiate_payment",
    ),

    path(
        "billplz/return/",
        views.billplz_return,
        name="billplz_return",
    ),

    # Backward compatibility for existing Billplz bills
    path(
        "result/",
        views.billplz_return,
        name="billplz_result_legacy",
    ),
]
