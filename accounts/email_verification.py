
from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.urls import reverse

VERIFICATION_SALT = "gaslink-email-verification-v1"
VERIFICATION_MAX_AGE = 24 * 60 * 60


def create_verification_token(user):
    return signing.dumps(
        {
            "user_id": user.pk,
            "email": user.email,
            "password_hash": user.password,
        },
        salt=VERIFICATION_SALT,
    )


def read_verification_token(token):
    return signing.loads(
        token,
        salt=VERIFICATION_SALT,
        max_age=VERIFICATION_MAX_AGE,
    )


def send_verification_email(request, user):
    token = create_verification_token(user)

    url = request.build_absolute_uri(
        reverse("verify_email", kwargs={"token": token})
    )

    send_mail(
        subject="GasLink AI - Verify Your Email",
        message=(
            f"Hello {user.username},\n\n"
            "Welcome to GasLink AI!\n\n"
            "Please verify your email address using this link:\n\n"
            f"{url}\n\n"
            "This link expires after 24 hours.\n"
            "If you did not register, ignore this email.\n\n"
            "GasLink AI Team"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
