from django.contrib import admin

from .models import Booking, BookingCheckIn


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("space", "organizer", "date", "start_time", "status")
    list_filter = ("status", "activity", "date")
    search_fields = ("space__name", "organizer__username")


@admin.register(BookingCheckIn)
class BookingCheckInAdmin(admin.ModelAdmin):
    list_display = ("booking", "entered_at")
    search_fields = ("booking__space__name", "booking__organizer__username")
