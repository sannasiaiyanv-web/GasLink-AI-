
import os
from decimal import Decimal

import requests


# =====================================================
# 1. BILLPLZ ERROR HANDLER
# =====================================================

class BillplzError(Exception):
    pass


# =====================================================
# 2. BILLPLZ API CONNECTION
# =====================================================

def billplz_request(method, endpoint, data=None):

    base_url = os.environ["BILLPLZ_BASE_URL"].strip().rstrip("/")
    secret_key = os.environ["BILLPLZ_SECRET_KEY"].strip()

    # Prevent accidental real-money transactions
    if base_url != "https://www.billplz-sandbox.com/api":
        raise BillplzError("Only sandbox payments are allowed.")

    try:
        response = requests.request(
            method=method,
            url=f"{base_url}/{endpoint.lstrip('/')}",
            auth=(secret_key, ""),
            data=data,
            timeout=20,
            allow_redirects=False,
        )

    except requests.RequestException as exc:
        raise BillplzError(
            "Billplz connection failed."
        ) from exc

    if not 200 <= response.status_code < 300:
        raise BillplzError(
            f"Billplz returned HTTP {response.status_code}"
        )

    try:
        return response.json()

    except ValueError as exc:
        raise BillplzError(
            "Invalid Billplz response."
        ) from exc


# =====================================================
# 3. CREATE PAYMENT BILL
# =====================================================

def create_bill(transaction, callback_url, redirect_url):

    order = transaction.order
    customer = order.customer

    if transaction.bill_id:
        raise BillplzError("A payment bill already exists.")

    if transaction.environment != "SANDBOX":
        raise BillplzError("Invalid payment environment.")

    if transaction.amount != order.total_amount:
        raise BillplzError("Payment amount mismatch.")

    if order.payment_status != "PENDING":
        raise BillplzError("Order is not awaiting payment.")

    if order.payment_method == "COD":
        raise BillplzError(
            "COD orders do not require Billplz."
        )

    amount_sen = int(
        transaction.amount * Decimal("100")
    )

    if amount_sen <= 0:
        raise BillplzError("Invalid payment amount.")

    if not customer.email:
        raise BillplzError("Customer email is required.")

    data = {
        "collection_id": os.environ[
            "BILLPLZ_COLLECTION_ID"
        ].strip(),

        "email": customer.email,

        "name": (
            customer.get_full_name()
            or customer.get_username()
        ),

        "amount": amount_sen,

        "description": f"GasLink AI - Order #{order.id}",

        "callback_url": callback_url,

        "redirect_url": redirect_url,

        "deliver": "false",
    }

    return billplz_request("POST", "v3/bills", data)


# =====================================================
# 4. RETRIEVE PAYMENT BILL
# =====================================================

def get_bill(bill_id):

    return billplz_request(
        "GET",
        f"v3/bills/{bill_id}"
    )


# =====================================================
# 5. TEST BILLPLZ AUTHENTICATION
# =====================================================

def test_connection():

    return billplz_request(
        "GET",
        "v4/webhook_rank"
    )
