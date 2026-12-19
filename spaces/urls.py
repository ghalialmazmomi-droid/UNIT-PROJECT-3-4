from django.urls import path

from . import moderation, views

app_name = "spaces"

# Venue browsing and management
urlpatterns = [
    path("", views.home, name="home"),
    path("spaces/", views.space_list, name="list"),
    path("spaces/add/", views.space_create, name="create"),
    path("spaces/<int:pk>/", views.space_detail, name="detail"),
    path("spaces/<int:pk>/edit/", views.space_update, name="update"),
    path("spaces/<int:pk>/delete/", views.space_delete, name="delete"),
    path("spaces/<int:pk>/book/", views.booking_create, name="book"),
    # Staff review of new listings
    path("management/spaces/", moderation.queue, name="space_reviews"),
    path("management/bookings/", moderation.booking_overview, name="admin_bookings"),
    path("management/spaces/<int:pk>/", moderation.preview, name="review_space"),
    path("management/spaces/<int:pk>/decision/", moderation.decide, name="review_decision"),
    # Organizer bookings and payments
    path("my-bookings/", views.my_bookings, name="my_bookings"),
    path("bookings/<int:pk>/", views.booking_detail, name="booking_detail"),
    path("bookings/<int:pk>/clock/", views.booking_clock, name="booking_clock"),
    path("owner/bookings/<int:pk>/check-in/", views.booking_check_in, name="booking_check_in"),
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
    # Host dashboard and booking decisions
    path("owner/", views.owner_dashboard, name="owner_dashboard"),
    path("owner/bookings/", views.owner_bookings, name="owner_bookings"),
    path("bookings/<int:pk>/cancel/", views.booking_cancel, name="booking_cancel"),
    path(
        "owner/bookings/<int:pk>/decision/", views.booking_decision, name="booking_decision"
    ),
    path("owner/refunds/", views.owner_refunds, name="owner_refunds"),
    path(
        "owner/refunds/<int:refund_id>/decision/",
        views.refund_decision,
        name="refund_decision",
    ),
    path("spaces/host/", views.owner_dashboard, name="host_spaces"),
    path("spaces/host/new/", views.space_create),
    path("language/", views.set_language, name="set_language"),
]
