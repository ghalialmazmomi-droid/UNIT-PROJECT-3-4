from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


# Payment amount, gateway reference, and refunds
class Payment(models.Model):
    class Status(models.TextChoices):
        UNPAID = "unpaid", "Awaiting payment"
        PAID = "paid", "Paid"
        PARTIAL = "partial", "Partially refunded"
        REFUNDED = "refunded", "Refunded"
        CANCELLED = "cancelled", "Cancelled"

    booking = models.OneToOneField(
        "bookings.Booking", on_delete=models.CASCADE, related_name="payment"
    )
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )
    currency = models.CharField(max_length=3, default="SAR")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.UNPAID)
    payment_method = models.CharField(max_length=30, blank=True)
    transaction_reference = models.CharField(
        max_length=64, unique=True, blank=True, null=True
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    refunded_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "spaces_payment"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.booking_id} · {self.amount} {self.currency} · {self.get_status_display()}"

    # Subtract amounts already refunded
    @property
    def remaining_refundable(self):
        return max(Decimal("0.00"), self.amount - self.refunded_amount)

    @property
    def payment_method_label(self):
        return dict(PaymentAttempt.Method.choices).get(
            self.payment_method, self.payment_method
        )


# Record each payment attempt
class PaymentAttempt(models.Model):
    class Method(models.TextChoices):
        MOYASAR = "moyasar", "Moyasar"
        MADA = "mada", "mada"
        CARD = "card", "Visa / Mastercard"
        APPLE_PAY = "apple_pay", "Apple Pay"
        BANK_TRANSFER = "bank_transfer", "Bank transfer"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="attempts")
    method = models.CharField(max_length=30, choices=Method.choices)
    status = models.CharField(max_length=12, choices=Status.choices)
    reference = models.CharField(max_length=64, unique=True)
    message = models.CharField(max_length=180, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "spaces_paymentattempt"
        ordering = ["-created_at"]


# Refund request and host decision
class RefundRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        ACCEPTED = "accepted", "Accepted (demo)"
        APPROVED = "approved", "Refunded"
        DECLINED = "declined", "Declined"

    payment = models.ForeignKey(
        Payment, on_delete=models.CASCADE, related_name="refund_requests"
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="refund_requests"
    )
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    reason = models.CharField(max_length=500)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    host_note = models.CharField(max_length=500, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "spaces_refundrequest"
        ordering = ["-created_at"]
