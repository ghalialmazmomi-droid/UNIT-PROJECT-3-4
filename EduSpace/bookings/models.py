from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from ..spaces.models import Space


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
        db_table = "spaces_booking"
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

    @property
    def has_ended(self):
        """Return whether the booking's end time has passed in the site timezone."""
        now = timezone.localtime()
        return self.date < now.date() or (
            self.date == now.date()
            and self.end_time <= now.time().replace(tzinfo=None)
        )


class BookingCheckIn(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="check_in")
    entered_at = models.DateTimeField()

    class Meta:
        db_table = "spaces_bookingcheckin"

