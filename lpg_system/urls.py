
from django.contrib import admin
from django.urls import path, include
from django.contrib.auth.views import LogoutView
from accounts import views as account_views
from products import views as product_views
from orders import views as order_views
from reports import views as report_views
from recommendations import views as recommendation_views


urlpatterns = [
    # ==========================================
    # Django Admin
    # ==========================================
    path('admin/', admin.site.urls),
    path('notifications/', include('notifications.urls')),

    # ==========================================
    # Authentication
    # ==========================================
    path('', account_views.home_view, name='home'),
    path('register/', account_views.register_view, name='register'),
    path('payments/', include('payments.urls')),

path(
    "verify-email/pending/",
    account_views.verification_pending,
    name="verification_pending",
),
path(
    "verify-email/<str:token>/",
    account_views.verify_email,
    name="verify_email",
),
path(
    "verify-email/resend/",
    account_views.resend_verification,
    name="resend_verification",
),

path('login/', account_views.login_view, name='login'),
path('admin-login/', account_views.admin_login_view, name='admin_login'),
path('logout/', LogoutView.as_view(), name='logout'),

    # ==========================================
    # Customer Dashboard & Profile
    # ==========================================
    path(
        'dashboard/',
        account_views.customer_dashboard,
        name='customer_dashboard'
    ),
    path(
        'profile/',
        account_views.customer_profile,
        name='customer_profile'
    ),

    # ==========================================
    # Products & Shopping Cart
    # ==========================================
    path('products/', product_views.product_list, name='product_list'),
    path(
        'products/order/<int:product_id>/',
        product_views.place_order,
        name='place_order'
    ),
    path('cart/', product_views.view_cart, name='view_cart'),
    path(
        'cart/update/<int:product_id>/',
        product_views.update_cart_item,
        name='update_cart_item'
    ),
    path(
        'cart/remove/<int:product_id>/',
        product_views.remove_cart_item,
        name='remove_cart_item'
    ),
    path(
        'cart/checkout/',
        product_views.checkout_cart,
        name='checkout_cart'
    ),

    # ==========================================
    # Orders & Notifications
    # ==========================================
    path(
        'orders/tracking/',
        order_views.order_tracking,
        name='order_tracking'
    ),
    path(
        'orders/history/',
        order_views.order_history,
        name='order_history'
    ),
    path(
        'orders/receipt/<int:order_id>/',
        order_views.order_receipt,
        name='order_receipt'
    ),
    path(
        'notifications/',
        order_views.notification_history,
        name='notification_history'
    ),

    # ==========================================
    # Refill Intelligence & AI Chatbot
    # ==========================================
    path(
        'refill-recommendation/',
        recommendation_views.refill_recommendation_page,
        name='refill_recommendation'
    ),
    path(
        'ai-assistant/',
        recommendation_views.ai_assistant_page,
        name='ai_assistant'
    ),

    # ==========================================
    # Supplier Dashboard & Management
    # ==========================================
    path(
        'supplier/dashboard/',
        report_views.admin_dashboard,
        name='admin_dashboard'
    ),
    path(
        'supplier/orders/<int:order_id>/update-status/',
        report_views.update_order_status,
        name='update_order_status'
    ),
    path(
        'supplier/reports/',
        report_views.report_dashboard,
        name='report_dashboard'
    ),
    path(
        'supplier/products/',
        report_views.supplier_products,
        name='supplier_products'
    ),
    path(
        'supplier/products/<int:product_id>/update/',
        report_views.update_supplier_product,
        name='update_supplier_product'
    ),
    path(
    "supplier/orders/<int:order_id>/confirm-payment/",
    report_views.confirm_cod_payment,
    name="confirm_cod_payment"
),
]
