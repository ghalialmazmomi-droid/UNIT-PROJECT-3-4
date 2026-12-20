from django.urls import path

from . import moderation, views

app_name = "bookings"

urlpatterns = [
    path("spaces/<int:pk>/book/", views.booking_create, name="book"),
    path("management/bookings/", moderation.booking_overview, name="admin_bookings"),
    path("my-bookings/", views.my_bookings, name="my_bookings"),
    path("bookings/<int:pk>/", views.booking_detail, name="booking_detail"),
    path("bookings/<int:pk>/clock/", views.booking_clock, name="booking_clock"),
    path("owner/bookings/<int:pk>/check-in/", views.booking_check_in, name="booking_check_in"),
    path("owner/bookings/", views.owner_bookings, name="owner_bookings"),
    path("bookings/<int:pk>/cancel/", views.booking_cancel, name="booking_cancel"),
    path("owner/bookings/<int:pk>/decision/", views.booking_decision, name="booking_decision"),
]
