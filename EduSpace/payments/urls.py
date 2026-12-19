from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("my-payments/", views.my_payments, name="my_payments"),
    path("owner/payments/", views.owner_payments, name="owner_payments"),
    # Checkout, callbacks, and refund requests
    path(
        "bookings/<int:booking_id>/checkout/",
        views.payment_checkout,
        name="payment_checkout",
    ),
    path(
        "bookings/<int:booking_id>/moyasar-return/",
        views.moyasar_callback,
        name="moyasar_callback",
    ),
    path("payments/<int:payment_id>/", views.payment_detail, name="payment_detail"),
    path("payments/<int:payment_id>/refund/", views.refund_request, name="refund_request"),
    path("owner/refunds/", views.owner_refunds, name="owner_refunds"),
    path(
        "owner/refunds/<int:refund_id>/decision/",
        views.refund_decision,
        name="refund_decision",
    ),
]
