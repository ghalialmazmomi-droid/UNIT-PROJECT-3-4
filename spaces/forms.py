from django import forms
from datetime import time
from django.forms import inlineformset_factory
from django.utils import timezone

from .models import Booking, Space, SpacePhoto


# Editable venue fields excluding ownership
class SpaceForm(forms.ModelForm):
    class Meta:
        model = Space
        fields = [
            "name",
            "category",
            "description",
            "city",
            "district",
            "address",
            "capacity",
            "layout",
            "amenities",
            "price_per_hour",
            "cover_image",
            "photo_url",
            "photo_credit",
            "photo_credit_url",
            "is_published",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "amenities": forms.TextInput(
                attrs={"placeholder": "Whiteboard, projector, Wi-Fi"}
            ),
        }


# Fields for one gallery image
class SpacePhotoForm(forms.ModelForm):
    class Meta:
        model = SpacePhoto
        fields = [
            "image",
            "photo_url",
            "caption",
            "photo_credit",
            "photo_credit_url",
            "sort_order",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault(
                "class",
                (
                    "form-check-input"
                    if isinstance(field.widget, forms.CheckboxInput)
                    else "form-control"
                ),
            )


# Allow up to eight gallery images
SpacePhotoFormSet = inlineformset_factory(
    Space,
    SpacePhoto,
    form=SpacePhotoForm,
    extra=2,
    can_delete=True,
    max_num=8,
    validate_max=True,
)


# Validate date, time, capacity, and booking conflicts
class BookingForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = ["date", "start_time", "end_time", "attendees", "activity", "notes"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(
                attrs={"type": "time", "min": "08:00", "max": "21:00", "step": 3600}
            ),
            "end_time": forms.TimeInput(
                attrs={"type": "time", "min": "09:00", "max": "22:00", "step": 3600}
            ),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, space=None, **kwargs):
        self.space = space
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        date = cleaned.get("date")
        start = cleaned.get("start_time")
        end = cleaned.get("end_time")
        attendees = cleaned.get("attendees")
        if date and date < timezone.localdate():
            self.add_error("date", "Choose today or a future date.")
        if date == timezone.localdate() and start:
            current_time = timezone.localtime().time().replace(second=0, microsecond=0)
            if start <= current_time:
                self.add_error("start_time", "Choose a future time today.")
        if start and end and end <= start:
            self.add_error("end_time", "End time must be later than start time.")
        if start and start.minute:
            self.add_error("start_time", "Choose a full-hour start time.")
        if end and end.minute:
            self.add_error("end_time", "Choose a full-hour end time.")
        if start and start < time(8, 0):
            self.add_error("start_time", "Choose a start time from 8:00 AM onward.")
        if end and end > time(22, 0):
            self.add_error("end_time", "Choose an end time by 10:00 PM.")
        if self.space and attendees and attendees > self.space.capacity:
            self.add_error(
                "attendees", f"This space can host up to {self.space.capacity} people."
            )
        if self.space and date and start and end and end > start:
            conflicts = Booking.objects.filter(
                space=self.space,
                date=date,
                status__in=[Booking.Status.PENDING, Booking.Status.APPROVED],
                start_time__lt=end,
                end_time__gt=start,
            )
            if self.instance.pk:
                conflicts = conflicts.exclude(pk=self.instance.pk)
            if conflicts.exists():
                self.add_error(
                    None,
                    "This time overlaps with an existing request or booking. Choose another time.",
                )
        return cleaned
