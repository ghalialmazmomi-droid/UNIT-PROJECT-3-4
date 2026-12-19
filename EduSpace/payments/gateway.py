import base64
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request as URLRequest, urlopen

from django.conf import settings


# Fetch payment status from Moyasar on the server
def fetch_moyasar_payment(gateway_payment_id):
    """Fetch payment details from Moyasar using the server-only secret key."""
    credentials = base64.b64encode(
        f"{settings.MOYASAR_SECRET_KEY}:".encode("utf-8")
    ).decode("ascii")
    api_request = URLRequest(
        f"https://api.moyasar.com/v1/payments/{gateway_payment_id}",
        headers={
            "Authorization": f"Basic {credentials}",
            "Accept": "application/json",
            "User-Agent": "EduSpace/1.0 (Django payment verification)",
        },
        method="GET",
    )
    with urlopen(api_request, timeout=12) as response:
        return json.loads(response.read().decode("utf-8"))


# Request the refund and verify the gateway total
def refund_moyasar_payment(
    gateway_payment_id, refund_amount_minor, expected_total_refunded_minor
):
    """Issue a server-side Moyasar refund and verify its cumulative refunded amount."""
    credentials = base64.b64encode(
        f"{settings.MOYASAR_SECRET_KEY}:".encode("utf-8")
    ).decode("ascii")
    payload = json.dumps({"amount": refund_amount_minor}).encode("utf-8")
    api_request = URLRequest(
        f"https://api.moyasar.com/v1/payments/{gateway_payment_id}/refund",
        data=payload,
        headers={
            "Authorization": f"Basic {credentials}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(api_request, timeout=12) as response:
            gateway_payment = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
        # A timeout can happen after Moyasar accepted the refund. Re-fetch before
        # allowing a retry, so the app never blindly issues a second refund.
        gateway_payment = fetch_moyasar_payment(gateway_payment_id)
    if (
        gateway_payment.get("id") != gateway_payment_id
        or int(gateway_payment.get("refunded", 0)) < expected_total_refunded_minor
    ):
        raise ValueError("Moyasar did not confirm the requested refund amount.")
    return gateway_payment
