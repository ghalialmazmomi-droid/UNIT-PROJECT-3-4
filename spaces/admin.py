from django.contrib import admin

from .models import Booking, Payment, PaymentAttempt, RefundRequest, Space, SpacePhoto

# English admin titles
admin.site.site_header = "EduSpace Administration"
admin.site.site_title = "EduSpace Admin"
admin.site.index_title = "Manage spaces and bookings"


# Inline gallery editor
class SpacePhotoInline(admin.TabularInline):
    model = SpacePhoto
    extra = 1


# Venue admin
@admin.register(Space)
class SpaceAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "city", "capacity", "owner", "is_published")
    list_filter = ("category", "city", "is_published")
    search_fields = ("name", "city", "district", "owner__username")
    inlines = [SpacePhotoInline]


# Booking admin
@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("space", "organizer", "date", "start_time", "status")
    list_filter = ("status", "activity", "date")
    search_fields = ("space__name", "organizer__username")


# Payment admin
@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "booking",
        "amount",
        "currency",
        "status",
        "payment_method",
        "paid_at",
    )
    list_filter = ("status", "currency", "payment_method")
    search_fields = (
        "transaction_reference",
        "booking__space__name",
        "booking__organizer__username",
    )
    readonly_fields = ("created_at", "updated_at", "paid_at")


# Payment attempt admin
@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(admin.ModelAdmin):
    list_display = ("reference", "payment", "method", "status", "created_at")
    list_filter = ("method", "status")
    search_fields = ("reference", "payment__transaction_reference")
    readonly_fields = ("reference", "created_at")


# Refund request admin
@admin.register(RefundRequest)
class RefundRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "payment",
        "amount",
        "requested_by",
        "status",
        "created_at",
        "processed_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("reason", "payment__transaction_reference", "requested_by__username")
    readonly_fields = ("created_at", "processed_at")
