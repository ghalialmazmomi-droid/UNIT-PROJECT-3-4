import json
import logging
import uuid
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..bookings.models import Booking
from .gateway import fetch_moyasar_payment, refund_moyasar_payment
from .models import Payment, PaymentAttempt, RefundRequest

logger = logging.getLogger(__name__)


# Prepare the amount in halalas and the Moyasar return URL
@login_required
def payment_checkout(request, booking_id):
    booking = get_object_or_404(
        Booking.objects.select_related("space", "organizer"),
        pk=booking_id,
        organizer=request.user,
    )
    if booking.status not in {Booking.Status.PENDING, Booking.Status.APPROVED}:
        messages.info(
            request,
            "Payment is available only while your booking request is awaiting approval.",
        )
        return redirect("bookings:my_bookings")
    payment, _ = Payment.objects.get_or_create(
        booking=booking, defaults={"amount": booking.estimated_cost}
    )
    if payment.status != Payment.Status.UNPAID:
        return redirect("payments:payment_detail", payment_id=payment.pk)
    amount_minor = int((payment.amount * Decimal("100")).quantize(Decimal("1")))
    gateway_ready = bool(
        settings.MOYASAR_PUBLISHABLE_KEY
        and settings.MOYASAR_SECRET_KEY
        and amount_minor >= 100
    )
    if not settings.MOYASAR_PUBLISHABLE_KEY:
        gateway_message = "Add your Moyasar test publishable key and secret key to .env before accepting payments."
    elif not settings.MOYASAR_SECRET_KEY:
        gateway_message = (
            "Add the Moyasar test secret key to .env before accepting payments."
        )
    elif amount_minor < 100:
        gateway_message = "Moyasar card payments require a minimum of 1.00 SAR."
    else:
        gateway_message = "Moyasar test payment is ready. No real money will be charged."
    return render(
        request,
        "payments/payment_checkout.html",
        {
            "booking": booking,
            "payment": payment,
            "booking_expired": booking.has_ended,
            "amount_minor": amount_minor,
            "moyasar_ready": gateway_ready,
            "moyasar_test_mode": settings.MOYASAR_PUBLISHABLE_KEY.startswith("pk_test_"),
            "moyasar_message": gateway_message,
            "moyasar_publishable_configured": bool(settings.MOYASAR_PUBLISHABLE_KEY),
            "moyasar_secret_configured": bool(settings.MOYASAR_SECRET_KEY),
            "moyasar_publishable_key": settings.MOYASAR_PUBLISHABLE_KEY,
            "moyasar_callback_url": request.build_absolute_uri(
                reverse("payments:moyasar_callback", kwargs={"booking_id": booking.pk})
            ),
            "moyasar_language": "ar" if request.LANGUAGE_CODE == "ar" else "en",
        },
    )


# Verify payment after the organizer returns
@login_required
def moyasar_callback(request, booking_id):
    """Verify the browser return with Moyasar before recording a booking as paid."""
    booking = get_object_or_404(
        Booking.objects.select_related("space", "organizer"),
        pk=booking_id,
        organizer=request.user,
    )
    if booking.status not in {Booking.Status.PENDING, Booking.Status.APPROVED}:
        messages.error(request, "This booking is no longer awaiting approval.")
        return redirect("bookings:my_bookings")
    payment, _ = Payment.objects.get_or_create(
        booking=booking, defaults={"amount": booking.estimated_cost}
    )
    raw_payment_id = request.GET.get("id", "")
    try:
        gateway_payment_id = str(uuid.UUID(raw_payment_id))
    except (ValueError, AttributeError, TypeError):
        messages.error(request, "Moyasar did not return a valid payment reference.")
        return redirect("payments:payment_detail", payment_id=payment.pk)

    if payment.status != Payment.Status.UNPAID:
        if payment.transaction_reference == gateway_payment_id:
            messages.success(request, "This Moyasar payment was already verified.")
        else:
            messages.info(request, "This booking already has a recorded payment.")
        return redirect("payments:payment_detail", payment_id=payment.pk)
    if not settings.MOYASAR_SECRET_KEY:
        messages.error(
            request,
            "Payment was not recorded because the Moyasar secret key is not configured on the server.",
        )
        return redirect("payments:payment_checkout", booking_id=booking.pk)

    try:
        gateway_payment = fetch_moyasar_payment(gateway_payment_id)
    except HTTPError as error:
        logger.warning("Moyasar payment verification returned HTTP %s.", error.code)
        messages.error(
            request,
            "We could not verify the payment with Moyasar. Please retry or contact the site administrator.",
        )
        return redirect("payments:payment_checkout", booking_id=booking.pk)
    except URLError as error:
        logger.warning("Moyasar payment verification network error: %s", error.reason)
        messages.error(
            request,
            "We could not verify the payment with Moyasar. Please retry or contact the site administrator.",
        )
        return redirect("payments:payment_checkout", booking_id=booking.pk)
    except (TimeoutError, OSError) as error:
        logger.warning("Moyasar payment verification connection error: %s", error)
        messages.error(
            request,
            "We could not verify the payment with Moyasar. Please retry or contact the site administrator.",
        )
        return redirect("payments:payment_checkout", booking_id=booking.pk)
    except (ValueError, json.JSONDecodeError):
        logger.exception("Moyasar payment verification returned an invalid response.")
        messages.error(
            request,
            "We could not verify the payment with Moyasar. Please retry or contact the site administrator.",
        )
        return redirect("payments:payment_checkout", booking_id=booking.pk)

    # Match gateway metadata to the booking, user, and amount before saving.
    metadata = gateway_payment.get("metadata") or {}
    expected_amount = int((payment.amount * Decimal("100")).quantize(Decimal("1")))
    valid_payment = (
        gateway_payment.get("id") == gateway_payment_id
        and gateway_payment.get("amount") == expected_amount
        and str(gateway_payment.get("currency", "")).upper() == payment.currency.upper()
        and metadata.get("eduspace_payment_id") == str(payment.pk)
        and metadata.get("eduspace_booking_id") == str(booking.pk)
        and metadata.get("eduspace_user_id") == str(request.user.pk)
    )
    gateway_status = gateway_payment.get("status", "")
    if not valid_payment:
        messages.error(
            request,
            "The payment details do not match this booking, so it was not recorded.",
        )
        return redirect("payments:payment_checkout", booking_id=booking.pk)

    attempt_status = {
        "paid": PaymentAttempt.Status.SUCCEEDED,
        "failed": PaymentAttempt.Status.FAILED,
        "expired": PaymentAttempt.Status.CANCELLED,
    }.get(gateway_status, PaymentAttempt.Status.PENDING)
    status_messages = {
        PaymentAttempt.Status.SUCCEEDED: "Moyasar confirmed the payment.",
        PaymentAttempt.Status.FAILED: "Moyasar reported that the payment failed.",
        PaymentAttempt.Status.CANCELLED: "The Moyasar payment expired.",
        PaymentAttempt.Status.PENDING: "Moyasar payment is still being processed.",
    }
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status != Payment.Status.UNPAID:
            return redirect("payments:payment_detail", payment_id=payment.pk)
        attempt = PaymentAttempt.objects.filter(reference=gateway_payment_id).first()
        if attempt and attempt.payment_id != payment.pk:
            messages.error(
                request, "This Moyasar transaction is linked to a different booking."
            )
            return redirect("payments:payment_checkout", booking_id=booking.pk)
        if attempt:
            attempt.method = PaymentAttempt.Method.MOYASAR
            attempt.status = attempt_status
            attempt.message = status_messages[attempt_status]
            attempt.save(update_fields=["method", "status", "message"])
        else:
            PaymentAttempt.objects.create(
                payment=payment,
                method=PaymentAttempt.Method.MOYASAR,
                status=attempt_status,
                reference=gateway_payment_id,
                message=status_messages[attempt_status],
            )
        if gateway_status == "paid":
            payment.status = Payment.Status.PAID
            payment.payment_method = PaymentAttempt.Method.MOYASAR
            payment.transaction_reference = gateway_payment_id
            payment.paid_at = timezone.now()
            payment.save(
                update_fields=[
                    "status",
                    "payment_method",
                    "transaction_reference",
                    "paid_at",
                    "updated_at",
                ]
            )

    booking_waiting_approval = booking.status == Booking.Status.PENDING
    if gateway_status == "paid":
        messages.success(request, "Moyasar confirmed your payment. Your receipt is ready.")
        if booking_waiting_approval:
            messages.info(
                request, "Your paid request is now waiting for the space owner's approval."
            )
            return redirect("bookings:my_bookings")
        return redirect("payments:payment_detail", payment_id=payment.pk)
    if gateway_status in {"failed", "expired"}:
        messages.error(request, status_messages[attempt_status])
    else:
        messages.info(request, status_messages[attempt_status])
    return redirect("payments:payment_checkout", booking_id=booking.pk)


def demo_refunds():
    return settings.MOYASAR_PUBLISHABLE_KEY.startswith("pk_test_") and (
        not settings.MOYASAR_SECRET_KEY or settings.MOYASAR_SECRET_KEY.startswith("sk_test_")
    )


# Restrict invoice access to authorized users
@login_required
def payment_detail(request, payment_id):
    payment = get_object_or_404(
        Payment.objects.select_related("booking__space", "booking__organizer"),
        pk=payment_id,
    )
    if (
        payment.booking.organizer_id != request.user.id
        and payment.booking.space.owner_id != request.user.id
        and not request.user.is_staff
    ):
        return redirect("bookings:my_bookings")
    refunds = payment.refund_requests.select_related("requested_by")
    return render(
        request,
        "payments/payment_detail.html",
        {
            "payment": payment,
            "booking_expired": payment.booking.has_ended,
            "attempts": payment.attempts.all(),
            "refunds": refunds,
            "demo_refunds": demo_refunds(),
            "demo_accepted": refunds.filter(status=RefundRequest.Status.ACCEPTED).exists(),
            "has_pending_refund": refunds.filter(
                status=RefundRequest.Status.PENDING
            ).exists(),
        },
    )


# List the current user's payments
@login_required
def my_payments(request):
    for booking in Booking.objects.filter(
        organizer=request.user, status=Booking.Status.APPROVED
    ).select_related("space"):
        Payment.objects.get_or_create(
            booking=booking, defaults={"amount": booking.estimated_cost}
        )
    payments = Payment.objects.filter(booking__organizer=request.user).select_related(
        "booking__space"
    )
    return render(request, "payments/my_payments.html", {"payments": payments})


# Summarize payments for the host's venues
@login_required
def owner_payments(request):
    for booking in Booking.objects.filter(
        space__owner=request.user, status=Booking.Status.APPROVED
    ).select_related("space"):
        Payment.objects.get_or_create(
            booking=booking, defaults={"amount": booking.estimated_cost}
        )
    payments = Payment.objects.filter(booking__space__owner=request.user).select_related(
        "booking__space", "booking__organizer"
    )
    totals = payments.filter(
        status__in=[Payment.Status.PAID, Payment.Status.PARTIAL, Payment.Status.REFUNDED]
    ).aggregate(paid_total=Sum("amount"), refund_total=Sum("refunded_amount"))
    totals["paid_total"] = (totals["paid_total"] or Decimal("0.00")) - (
        totals["refund_total"] or Decimal("0.00")
    )
    return render(
        request, "payments/owner_payments.html", {"payments": payments, "totals": totals}
    )


# Check eligibility for a refund
@login_required
@require_POST
@transaction.atomic
def refund_request(request, payment_id):
    payment = get_object_or_404(
        Payment.objects.select_related("booking__space"),
        pk=payment_id,
        booking__organizer=request.user,
    )
    try:
        amount = Decimal(request.POST.get("amount", ""))
    except (InvalidOperation, TypeError):
        amount = Decimal("0.00")
    reason = request.POST.get("reason", "").strip()[:500]
    if (
        payment.status not in {Payment.Status.PAID, Payment.Status.PARTIAL}
        or amount <= 0
        or amount > payment.remaining_refundable
    ):
        messages.error(
            request, "Enter a refund amount up to the remaining refundable balance."
        )
    elif not reason:
        messages.error(request, "Add a reason for the refund request.")
    elif payment.refund_requests.filter(status=RefundRequest.Status.ACCEPTED).exists():
        messages.info(request, "Request accepted.")
    elif payment.refund_requests.filter(status=RefundRequest.Status.PENDING).exists():
        messages.info(request, "A refund request is already waiting for the host.")
    else:
        RefundRequest.objects.create(
            payment=payment, requested_by=request.user, amount=amount, reason=reason
        )
        messages.success(request, "Your refund request was sent to the host for review.")
    return redirect("payments:payment_detail", payment_id=payment.pk)


# Show refunds for venues owned by the host
@login_required
def owner_refunds(request):
    refunds = RefundRequest.objects.filter(
        payment__booking__space__owner=request.user
    ).exclude(status=RefundRequest.Status.ACCEPTED).select_related(
        "payment__booking__space", "payment__booking__organizer", "requested_by"
    )
    return render(request, "payments/owner_refunds.html", {
        "refunds": refunds, "demo_refunds": demo_refunds(),
    })


# Process the refund decision and update the refunded amount
@login_required
@require_POST
def refund_decision(request, refund_id):
    with transaction.atomic():
        refund = get_object_or_404(
            RefundRequest.objects.select_for_update().select_related("payment"),
            pk=refund_id,
            payment__booking__space__owner=request.user,
        )
        if refund.status != RefundRequest.Status.PENDING:
            messages.info(request, "This refund request has already been processed.")
        elif request.POST.get("action") == "approve":
            payment = Payment.objects.select_for_update().get(pk=refund.payment_id)
            if refund.amount > payment.remaining_refundable:
                messages.error(
                    request,
                    "The remaining refundable amount has changed. Review the request.",
                )
            elif demo_refunds():
                # Record the host decision only. No gateway call or balance change.
                refund.status = RefundRequest.Status.ACCEPTED
                refund.processed_at = timezone.now()
                refund.host_note = request.POST.get("note", "").strip()[:500]
                refund.save(update_fields=["status", "processed_at", "host_note"])
                messages.success(request, "Request accepted.")
            elif not payment.transaction_reference or not settings.MOYASAR_SECRET_KEY:
                messages.error(
                    request,
                    "The Moyasar secret key or payment reference is missing, so no refund was sent.",
                )
            else:
                requested_minor = int(
                    (refund.amount * Decimal("100")).quantize(Decimal("1"))
                )
                expected_total_refunded_minor = int(
                    ((payment.refunded_amount + refund.amount) * Decimal("100")).quantize(
                        Decimal("1")
                    )
                )
                try:
                    gateway_refund = refund_moyasar_payment(
                        payment.transaction_reference,
                        requested_minor,
                        expected_total_refunded_minor,
                    )
                except HTTPError as exc:
                    if exc.code == 403:
                        messages.error(
                            request,
                            "Moyasar rejected the refund (HTTP 403). Confirm that this payment belongs to the configured Moyasar account and that the test or live keys match.",
                        )
                    else:
                        messages.error(
                            request,
                            "Moyasar could not confirm the refund. The request remains pending; retry after checking the transaction.",
                        )
                except (
                    URLError,
                    TimeoutError,
                    OSError,
                    ValueError,
                    json.JSONDecodeError,
                ):
                    messages.error(
                        request,
                        "Moyasar could not confirm the refund. The request remains pending; retry after checking the transaction.",
                    )
                else:
                    payment.refunded_amount = min(
                        payment.amount,
                        Decimal(int(gateway_refund.get("refunded", 0))) / Decimal("100"),
                    )
                    payment.status = (
                        Payment.Status.REFUNDED
                        if payment.refunded_amount >= payment.amount
                        else Payment.Status.PARTIAL
                    )
                    payment.save(update_fields=["refunded_amount", "status", "updated_at"])
                    refund.status = RefundRequest.Status.APPROVED
                    refund.processed_at = timezone.now()
                    refund.host_note = request.POST.get("note", "").strip()[:500]
                    refund.save(update_fields=["status", "processed_at", "host_note"])
                    messages.success(
                        request,
                        "Refund approved. Moyasar confirmed the refund, and the renter can see the update in payment details.",
                    )
        elif request.POST.get("action") == "decline":
            refund.status = RefundRequest.Status.DECLINED
            refund.processed_at = timezone.now()
            refund.host_note = request.POST.get("note", "").strip()[:500]
            refund.save(update_fields=["status", "processed_at", "host_note"])
            messages.success(request, "The refund request was declined.")
        else:
            messages.error(request, "Unknown refund action.")
    return redirect("payments:owner_refunds")
