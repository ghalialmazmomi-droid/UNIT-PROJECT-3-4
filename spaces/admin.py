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
    list_display = ("name", "category", "city", "capacity", "owner", "pending_approval", "is_published")
    list_filter = ("pending_approval", "is_published", "category", "city")
    readonly_fields = ("pending_approval", "rejection_reason")
    actions = ("approve_spaces",)
    search_fields = ("name", "name_translation", "city", "district", "owner__username")
    inlines = [SpacePhotoInline]

    def has_add_permission(self, request):
        # Spaces are submitted by hosts; staff can review and edit existing ones.
        return False

    @admin.action(permissions=["change"], description="Approve and publish selected spaces")
    def approve_spaces(self, request, queryset):
        count = 0
        for space in queryset.filter(pending_approval=True):
            space.pending_approval = False
            space.is_published = True
            space.save(update_fields=["pending_approval", "is_published"])
            count += 1
        self.message_user(request, f"Spaces approved and published: {count}")

    def save_model(self, request, obj, form, change):
        if obj.is_published:
            obj.pending_approval = False
            obj.rejection_reason = ""
        super().save_model(request, obj, form, change)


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
