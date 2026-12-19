from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, URLValidator
from django.db import models
from django.urls import reverse


# Venue details, owner, pricing, and publication status
class Space(models.Model):
    class Category(models.TextChoices):
        TRAINING = "training", "Training hall"
        CLASSROOM = "classroom", "Classroom"
        LAB = "lab", "Computer & science lab"
        STUDIO = "studio", "Creative studio"
        WORKSHOP = "workshop", "Workshop space"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="spaces",
        verbose_name="Owner",
    )
    name = models.CharField("Space name", max_length=120)
    category = models.CharField("Category", max_length=20, choices=Category.choices)
    description = models.TextField("Description")
    city = models.CharField("City", max_length=80)
    district = models.CharField("District", max_length=80, blank=True)
    address = models.CharField("Address", max_length=180)
    maps_url = models.CharField("Google Maps link", blank=True, max_length=500)
    capacity = models.PositiveIntegerField(
        "Capacity", blank=True, null=True, validators=[MinValueValidator(1)]
    )
    layout = models.CharField("Room layout", max_length=120, blank=True)
    amenities = models.CharField(
        "Amenities",
        max_length=250,
        blank=True,
        help_text="Separate each amenity with a comma",
    )
    price_per_hour = models.DecimalField(
        "Price per hour", max_digits=8, decimal_places=2, validators=[MinValueValidator(0)]
    )
    cover_image = models.ImageField("Cover image", upload_to="spaces/covers/", blank=True)

    # Prefer the uploaded cover image
    @property
    def display_url(self):
        return self.cover_image.url if self.cover_image else self.photo_url

    photo_url = models.URLField("Photo URL", blank=True)
    photo_credit = models.CharField("Photo credit", max_length=100, blank=True)
    photo_credit_url = models.URLField("Photo credit URL", blank=True)
    is_published = models.BooleanField("Published", default=True)
    pending_approval = models.BooleanField("Pending approval", default=False)
    rejection_reason = models.CharField("Space rejection reason", max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    name_translation = models.TextField("Other language: name", blank=True)
    description_translation = models.TextField("Other language: description", blank=True)
    layout_translation = models.TextField("Other language: layout", blank=True)
    amenities_translation = models.TextField("Other language: amenities", blank=True)

    def save(self, *args, **kwargs):
        from .venue_translation import FIELDS
        update = kwargs.get("update_fields")
        if self.pk and not self._state.adding:
            previous = Space.objects.filter(pk=self.pk).values().first()
            for field in FIELDS:
                if previous and (update is None or field in update) and previous[field] != getattr(self, field):
                    dest = field + "_translation"
                    if getattr(self, dest) == previous[dest]:
                        setattr(self, dest, "")
                        if update is not None:
                            kwargs["update_fields"] = set(kwargs["update_fields"]) | {dest}
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        from .venue_translation import display
        return display(self, "name")

    @property
    def display_description(self):
        from .venue_translation import display
        return display(self, "description")

    @property
    def display_layout(self):
        from .venue_translation import display
        return display(self, "layout")

    @property
    def display_amenities(self):
        from .venue_translation import display
        return display(self, "amenities")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Learning space"
        verbose_name_plural = "Learning spaces"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("spaces:detail", kwargs={"pk": self.pk})

    @property
    def maps_link(self):
        try:
            URLValidator(schemes=["http", "https"])(self.maps_url)
        except ValidationError:
            return ""
        return self.maps_url

    # Split amenities on Arabic and English commas
    @property
    def amenity_list(self):
        return self.split_amenities(self.amenities)

    @property
    def display_amenity_list(self):
        return self.split_amenities(self.display_amenities)

    @staticmethod
    def split_amenities(text):
        return [
            item.strip()
            for item in text.replace("،", ",").split(",")
            if item.strip()
        ]


# Gallery images, display order, and credits
class SpacePhoto(models.Model):
    space = models.ForeignKey(Space, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField("Gallery image", upload_to="spaces/gallery/", blank=True)
    photo_url = models.URLField("Photo URL", max_length=500, blank=True)

    # Prefer the uploaded gallery image
    @property
    def display_url(self):
        return self.image.url if self.image else self.photo_url

    def clean(self):
        from django.core.exceptions import ValidationError

        if not self.image and not self.photo_url:
            raise ValidationError("Upload a photo or enter its URL.")

    caption = models.CharField("Caption", max_length=140, blank=True)
    photo_credit = models.CharField("Photo credit", max_length=100, blank=True)
    photo_credit_url = models.URLField("Photo credit URL", blank=True, max_length=500)
    sort_order = models.PositiveSmallIntegerField("Display order", default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Space photo"
        verbose_name_plural = "Space photos"

    def __str__(self):
        return self.caption or f"Photo for {self.space.name}"


# Booking schedule, participants, and status
class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Declined"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    class Activity(models.TextChoices):
        COURSE = "course", "Training course"
        WORKSHOP = "workshop", "Workshop"
        LECTURE = "lecture", "Lecture"

    space = models.ForeignKey(Space, on_delete=models.CASCADE, related_name="bookings")
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings"
    )
    date = models.DateField("Booking date")
    start_time = models.TimeField("Start time")
    end_time = models.TimeField("End time")
    attendees = models.PositiveIntegerField("Attendees", validators=[MinValueValidator(1)])
    activity = models.CharField("Activity type", max_length=20, choices=Activity.choices)
    notes = models.TextField("Notes", blank=True)
    status = models.CharField(
        "Status", max_length=12, choices=Status.choices, default=Status.PENDING
    )
    rejection_reason = models.CharField("Rejection reason", max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "start_time"]
        verbose_name = "Booking request"
        verbose_name_plural = "Booking requests"
        indexes = [models.Index(fields=["space", "date", "status"])]

    def __str__(self):
        return f"{self.space.name} - {self.date} ({self.get_status_display()})"

    # Calculate the duration in hours
    @property
    def duration_hours(self):
        start = self.start_time.hour * 60 + self.start_time.minute
        end = self.end_time.hour * 60 + self.end_time.minute
        return max(0, (end - start) / 60)

    # Calculate cost from duration and hourly rate
    @property
    def estimated_cost(self):
        return self.space.price_per_hour * Decimal(str(self.duration_hours))


class BookingCheckIn(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="check_in")
    entered_at = models.DateTimeField()


# Payment amount, gateway reference, and refunds
class Payment(models.Model):
    class Status(models.TextChoices):
        UNPAID = "unpaid", "Awaiting payment"
        PAID = "paid", "Paid"
        PARTIAL = "partial", "Partially refunded"
        REFUNDED = "refunded", "Refunded"
        CANCELLED = "cancelled", "Cancelled"

    booking = models.OneToOneField(
        Booking, on_delete=models.CASCADE, related_name="payment"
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
        ordering = ["-created_at"]


# Refund request and host decision
class RefundRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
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
        ordering = ["-created_at"]
