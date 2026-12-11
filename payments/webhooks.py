
import os
import hmac
import hashlib


def generate_signature(data, secret_key):
    elements = [
        f"{key}{value}"
        for key, value in data.items()
        if key != "x_signature"
    ]

    source = "|".join(
        sorted(elements, key=str.lower)
    )

    return hmac.new(
        secret_key.encode("utf-8"),
        source.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


def verify_signature(data):
    received_signature = data.get("x_signature")

    if not received_signature:
        return False

    secret_key = os.getenv(
        "BILLPLZ_X_SIGNATURE_KEY", ""
    ).strip()

    if not secret_key:
        return False

    expected_signature = generate_signature(
        data,
        secret_key
    )

    return hmac.compare_digest(
        expected_signature,
        received_signature
    )
