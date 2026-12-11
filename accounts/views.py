from django.contrib import messages
from django.contrib.auth import login, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core import signing
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST


from orders.models import Order
from recommendations.views import calculate_refill_recommendation
from recommendations.consumption_service import build_consumption_summary

from .forms import CustomerRegisterForm
from .models import CustomerProfile

from .email_verification import (
    read_verification_token,
    send_verification_email,
)


# =====================================================
# 1. HOME PAGE
# =====================================================

def home_view(request):
    return render(request, "home.html")


# =====================================================
# 2. CUSTOMER REGISTRATION
# =====================================================

def register_view(request):

    if request.method == "POST":

        form = CustomerRegisterForm(request.POST)

        if form.is_valid():

            try:

                with transaction.atomic():

                    user = form.save()
                    user.is_active = False
                    user.save(update_fields=["is_active"])

                    send_verification_email(request, user)

            except Exception:

                form.add_error(
                    None,
                    "Unable to send verification email. "
                    "Please try again shortly."
                )

            else:

                messages.success(
                    request,
                    "Registration successful. Check your email "
                    "for the verification link."
                )

                return redirect("verification_pending")

    else:

        form = CustomerRegisterForm()
    return render(
        request,
        "accounts/register.html",
        {"form": form},
    )


# =====================================================
# 3. EMAIL VERIFICATION PENDING
# =====================================================

def verification_pending(request):

    return render(
        request,
        "accounts/verification_pending.html"
    )


# =====================================================
# 4. VERIFY CUSTOMER EMAIL
# =====================================================

def verify_email(request, token):

    try:

        payload = read_verification_token(token)

    except (
        signing.BadSignature,
        signing.SignatureExpired
    ):

        return HttpResponse(
            "Verification link is invalid or expired. "
            "Please request a new verification email.",
            status=400,
        )

    User = get_user_model()

    user = User.objects.filter(
        pk=payload.get("user_id")
    ).first()

    if (
        user is None
        or user.email != payload.get("email")
        or user.password != payload.get("password_hash")
    ):

        return HttpResponse(
            "Verification link is no longer valid.",
            status=400,
        )

    if not user.is_active:

        with transaction.atomic():

            profile, _ = CustomerProfile.objects.get_or_create(
                user=user
            )

            profile.email_verified_at = timezone.now()

            profile.save(
                update_fields=["email_verified_at"]
            )

            user.is_active = True

            user.save(
                update_fields=["is_active"]
            )

    messages.success(
        request,
        "Email verified successfully. You can now log in."
    )

    return redirect("login")


# =====================================================
# 5. RESEND EMAIL VERIFICATION
# =====================================================

@require_POST
def resend_verification(request):

    email = request.POST.get("email", "").strip()

    User = get_user_model()

    user = User.objects.filter(
        email__iexact=email,
        is_active=False,
        is_staff=False,
        is_superuser=False,
    ).first()

    if user:

        try:

            send_verification_email(request, user)

        except Exception:

            # Do not reveal account existence or SMTP details.
            pass

    messages.info(
        request,
        "If an unverified account exists for this email, "
        "a verification link will be sent."
    )

    return redirect("verification_pending")


# =====================================================
# 6. CUSTOMER LOGIN
# =====================================================

def login_view(request):

    # Redirect users with an existing authenticated session.
    if request.user.is_authenticated:

        if request.user.is_staff:

            return redirect("admin_dashboard")

        if request.user.is_superuser:

            return HttpResponse(
                "This account requires administrator review.",
                status=403
            )

        return redirect("customer_dashboard")

    if request.method == "POST":

        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():

            user = form.get_user()

            # Administrators cannot use customer login.
            if user.is_staff or user.is_superuser:

                form.add_error(
                    None,
                    "Please use the Admin Login portal."
                )

            elif not user.is_active:

                form.add_error(
                    None,
                    "This account is not active."
                )

            else:

                login(request, user)

                messages.success(
                    request,
                    f"Welcome back, {user.get_username()}!"
                )

                return redirect("customer_dashboard")

    else:

        form = AuthenticationForm(request)

    return render(
        request,
        "accounts/login.html",
        {
            "form": form
        }
    )


# =====================================================
# 7. ADMIN LOGIN
# =====================================================

def admin_login_view(request):

    # Handle an existing authenticated session.
    if request.user.is_authenticated:

        if request.user.is_staff:

            return redirect("admin_dashboard")

        messages.error(
            request,
            "Please log out before accessing the Admin Portal."
        )

        return redirect("customer_dashboard")

    if request.method == "POST":

        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():

            user = form.get_user()

            # Only active staff accounts can use Admin Login.
            if user.is_staff and user.is_active:

                login(request, user)

                messages.success(
                    request,
                    f"Welcome, Administrator {user.get_username()}."
                )

                return redirect("admin_dashboard")

            else:

                form.add_error(
                    None,
                    "This account is not authorized "
                    "for administrator access."
                )

    else:

        form = AuthenticationForm(request)

    return render(
        request,
        "accounts/admin_login.html",
        {
            "form": form
        }
    )


# =====================================================
# 8. CUSTOMER DASHBOARD
# =====================================================

@login_required
def customer_dashboard(request):

    # Administrators should use the supplier dashboard.
    if request.user.is_staff:

        return redirect("admin_dashboard")

    if request.user.is_superuser:

        return HttpResponse(
            "Customer access is not available for this account.",
            status=403
        )

    orders = Order.objects.filter(
        customer=request.user
    ).order_by("-order_date")

    total_orders = orders.count()

    latest_order = orders.first()

    active_orders = orders.filter(
        current_status__in=[
            "RECEIVED",
            "PROCESSING",
            "OUT_FOR_DELIVERY"
        ]
    ).count()

    delivered_orders = orders.filter(
        current_status="DELIVERED"
    ).count()

    cart = request.session.get("cart", {})

    cart_count = sum(
        int(qty) for qty in cart.values()
    )

    recommendation = calculate_refill_recommendation(
        request.user
    )

    consumption = build_consumption_summary(
        request.user,
        recommendation,
    )

    refill_message = (
        "Complete at least two distinct dated delivered "
        "orders to generate your LPG refill prediction."
    )
    refill_status = "No prediction available"
    refill_days_remaining = None
    refill_progress = consumption["progress"]

    if recommendation:
        refill_days_remaining = (
            recommendation.predicted_date - timezone.localdate()
        ).days
        predicted_date = recommendation.predicted_date.strftime("%b %d, %Y")

        if refill_days_remaining < 0:
            refill_status = "Refill may be needed now"
            refill_message = f"Your predicted refill date was {predicted_date}."
        elif refill_days_remaining == 0:
            refill_status = "Refill recommended today"
            refill_message = "Your LPG refill is recommended today."
        else:
            refill_status = (
                "Refill coming soon"
                if refill_days_remaining <= 7
                else "Refill is not urgent yet"
            )
            refill_message = (
                f"Your next LPG refill may be needed on {predicted_date}."
            )

    return render(
        request,
        "customer/dashboard.html",
        {
            "orders": orders[:5],
            "total_orders": total_orders,
            "latest_order": latest_order,
            "active_orders": active_orders,
            "delivered_orders": delivered_orders,
            "cart_count": cart_count,

            "recommendation": recommendation,
            "consumption": consumption,
            "refill_message": refill_message,
            "refill_status": refill_status,
            "refill_days_remaining": refill_days_remaining,
            "refill_progress": refill_progress,
        }
    )


# =====================================================
# 9. CUSTOMER PROFILE
# =====================================================

@login_required
def customer_profile(request):

    # Prevent administrator accounts from creating
    # or editing customer profiles through this page.
    if request.user.is_staff:

        return redirect("admin_dashboard")

    if request.user.is_superuser:

        return HttpResponse(
            "Customer access is not available for this account.",
            status=403
        )

    profile, created = CustomerProfile.objects.get_or_create(
        user=request.user
    )

    if request.method == "POST":

        first_name = request.POST.get(
            "first_name", ""
        )

        last_name = request.POST.get(
            "last_name", ""
        )

        email = request.POST.get(
            "email", ""
        )

        phone_number = request.POST.get(
            "phone_number", ""
        )

        address = request.POST.get(
            "address", ""
        )

        request.user.first_name = first_name
        request.user.last_name = last_name
        request.user.email = email

        request.user.save()

        profile.phone_number = phone_number
        profile.address = address

        profile.save()

        return redirect("customer_profile")

    return render(
        request,
        "customer/profile.html",
        {
            "profile": profile
        }
    )
