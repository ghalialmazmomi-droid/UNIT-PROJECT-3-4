from django import forms
from datetime import time
from decimal import Decimal
from django.forms import inlineformset_factory
from django.utils import timezone, translation

from .middleware import UI_AR

from .models import Booking, Space, SpacePhoto, SpaceReview


# Editable venue fields excluding ownership
class SpaceForm(forms.ModelForm):
    NAME_CHOICES = (
        ("Computer lab", "Computer lab"),
        ("Classroom", "Classroom"),
        ("Training hall", "Training hall"),
        ("Workshop room", "Workshop room"),
        ("Creative studio", "Creative studio"),
        ("Lecture hall", "Lecture hall"),
        ("Meeting room", "Meeting room"),
    )
    LAYOUT_CHOICES = (
        ("Classroom rows", "Classroom rows"),
        ("Theater style", "Theater style"),
        ("U-shape", "U-shape"),
        ("Boardroom", "Boardroom"),
        ("Workshop tables", "Workshop tables"),
        ("Computer lab rows", "Computer lab rows"),
        ("Flexible layout", "Flexible layout"),
    )
    SAUDI_CITIES = (
        "Riyadh", "Jeddah", "Mecca", "Medina", "Dammam", "Khobar", "Dhahran",
        "Taif", "Tabuk", "Abha", "Khamis Mushait", "Jazan", "Najran",
        "Hail", "Al Baha", "Buraydah", "Unaizah", "Jubail", "Yanbu", "Sakaka",
        "Arar", "Al Ahsa", "Qatif", "Ras Tanura",
    )
    CITY_DISTRICTS = {
        "Riyadh": ("Al Olaya", "Al Malqa", "Al Yasmin", "Al Narjis", "Al Wurud", "Al Muruj", "Al Rabwah"),
        "Jeddah": ("Al Hamra", "Al Rawdah", "Al Salamah", "Al Zahra", "Al Shati", "Al Safa"),
        "Mecca": ("Al Aziziyah", "Al Shawqiyah", "Al Awali", "Al Rusayfah"),
        "Medina": ("Qurban", "Al Aqiq", "Al Iskan", "Al Jamawat"),
        "Dammam": ("Al Faisaliyah", "Al Shati", "Al Badiyah", "Al Nada"),
        "Khobar": ("Al Aqrabiyah", "Al Ulaya", "Al Rakah", "Al Hamra"),
    }

    @property
    def district_options(self):
        arabic = translation.get_language() == "ar"
        return {
            city: [(name, UI_AR.get(name, name) if arabic else name) for name in names]
            for city, names in self.CITY_DISTRICTS.items()
        }

    CAPACITY_CHOICES = (
        (10, "1–10 people"), (12, "11–12 people"), (16, "13–16 people"),
        (20, "17–20 people"), (30, "21–30 people"), (50, "31–50 people"),
        (75, "51–75 people"), (100, "76–100 people"), (150, "101–150 people"),
        (200, "151–200 people"), (300, "201–300 people"),
    )
    name = forms.ChoiceField(
        label="Space name",
        choices=(),
        required=True,
        widget=forms.Select,
    )
    city = forms.ChoiceField(label="City", choices=(), required=True)
    district = forms.ChoiceField(
        label="District / neighborhood", choices=(), required=False,
        widget=forms.Select(attrs={"data-district-select": ""}),
    )
    capacity = forms.TypedChoiceField(
        label="Capacity", choices=(), coerce=int, required=False,
        empty_value=None, widget=forms.Select,
    )
    layout = forms.ChoiceField(
        label="Room layout", choices=(), required=True, widget=forms.Select
    )
    amenities = forms.MultipleChoiceField(
        label="Amenities",
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    price_per_hour = forms.TypedChoiceField(
        label="Price per hour", coerce=Decimal, widget=forms.Select
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].help_text = "Choose a space name from the list or select Other name to type your own."
        self.fields["layout"].help_text = "Select a room arrangement from the list."
        stored_city = self.instance.city if self.instance.pk else ""
        city_choices = [("", "Select a city")]
        city_choices.extend((city, city) for city in self.SAUDI_CITIES)
        self.fields["city"].widget.attrs.update({
            "class": "form-select",
            "data-saudi-city": "",
        })
        self.fields["district"].widget.attrs.update({
            "class": "form-select",
            "data-district-select": "",
        })
        self.fields["capacity"].widget.attrs["class"] = "form-select"
        self.fields["name"].widget.attrs.update({
            "class": "form-select",
            "data-space-name-select": "",
        })
        self.fields["layout"].widget.attrs["class"] = "form-select"
        name_choices = [("", "Choose a space name from the list"), *self.NAME_CHOICES]
        stored_name = self.instance.name if self.instance.pk else ""
        if stored_name and stored_name not in dict(self.NAME_CHOICES):
            name_choices.append((stored_name, stored_name))
        name_choices.append(("__other__", "Other name"))
        self.fields["name"].choices = name_choices
        if stored_city and stored_city not in self.SAUDI_CITIES:
            city_choices.append((stored_city, stored_city))
        self.fields["city"].choices = city_choices
        self.fields["district"].choices = [("", "Select a district"), ("__other__", "Other")]
        stored_district = self.instance.district if self.instance.pk else ""
        if stored_district:
            self.fields["district"].choices.insert(1, (stored_district, stored_district))
        submitted_city = self.data.get(self.add_prefix("city"), stored_city) if self.is_bound else stored_city
        districts = list(self.CITY_DISTRICTS.get(submitted_city, ()))
        if stored_district and stored_district not in districts:
            districts.insert(0, stored_district)
        self.fields["district"].choices = [("", "Select a district")] + [
            (district, district) for district in districts
        ] + [("__other__", "Other")]
        capacity_choices = [("", "Select capacity")]
        capacity_choices.extend(self.CAPACITY_CHOICES)
        if self.instance.pk and self.instance.capacity and self.instance.capacity not in dict(self.CAPACITY_CHOICES):
            capacity_choices.append((self.instance.capacity, f"{self.instance.capacity} people"))
        self.fields["capacity"].choices = capacity_choices
        if self.instance.pk and self.instance.capacity:
            self.initial["capacity"] = self.instance.capacity
        layout_choices = [("", "Choose a layout from the list"), *self.LAYOUT_CHOICES]
        stored_layout = self.instance.layout if self.instance.pk else ""
        if stored_layout and stored_layout not in dict(self.LAYOUT_CHOICES):
            layout_choices.append((stored_layout, stored_layout))
        self.fields["layout"].choices = layout_choices
        if self.instance._state.adding or self.instance.pending_approval or self.instance.rejection_reason:
            self.fields.pop("is_published")
        # Keep existing amenities and prices selectable when editing a venue.
        amenities = dict.fromkeys([
            "Wi-Fi", "Projector", "Whiteboard", "Computers", "Microphone",
            "Speakers", "Air conditioning", "Parking", "Accessible entrance",
            *self.instance.amenity_list,
        ])
        self.fields["amenities"].choices = [(item, item) for item in amenities]
        self.initial["amenities"] = self.instance.amenity_list
        prices = {Decimal(value) for value in (*range(50, 501, 10), 600, 750, 1000)}
        if self.instance.price_per_hour is not None:
            prices.add(Decimal(self.instance.price_per_hour))
            self.initial["price_per_hour"] = f"{self.instance.price_per_hour:.2f}"
        self.fields["price_per_hour"].choices = [
            ("", "Select an hourly rate"),
            *((f"{price:.2f}", f"{price:f}".removesuffix(".00") + " SAR") for price in sorted(prices)),
        ]
        # Normalize decimal formatting from existing clients before validation.
        if self.is_bound and self.data.get(self.add_prefix("price_per_hour")):
            key = self.add_prefix("price_per_hour")
            try:
                amount = Decimal(self.data[key])
            except ArithmeticError:
                return
            if amount.is_finite() and amount in prices:
                self.data = self.data.copy()
                self.data[key] = f"{amount:.2f}"

    def clean_amenities(self):
        return ", ".join(self.cleaned_data["amenities"])

    def clean_name(self):
        name = self.cleaned_data["name"]
        if name == "__other__":
            name = self.data.get(self.add_prefix("name_other"), "").strip()
            if not name:
                raise forms.ValidationError("Enter a custom space name.")
        return name

    def clean_district(self):
        district = self.cleaned_data["district"]
        if district == "__other__":
            district = self.data.get(self.add_prefix("district_other"), "").strip()
        return district

    class Meta:
        model = Space
        labels = {"address": "Address (National Address)"}
        fields = [
            "name",
            "category",
            "description",
            "city",
            "district",
            "address",
            "maps_url",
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
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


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
        if self.space and self.space.capacity is not None and attendees and attendees > self.space.capacity:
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


# Validate a review's star value and keep the comment within the model limit.
class SpaceReviewForm(forms.ModelForm):
    rating = forms.TypedChoiceField(
        choices=[(value, f"{value} stars") for value in range(5, 0, -1)],
        coerce=int,
        empty_value=None,
        widget=forms.RadioSelect,
    )
    comment = forms.CharField(
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 4, "maxlength": 1000}),
    )

    class Meta:
        model = SpaceReview
        fields = ["rating", "comment"]
