import calendar
from datetime import date, datetime, time as datetime_time, timedelta
from decimal import Decimal
import json
from urllib.error import HTTPError, URLError

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_time
from django.views.decorators.http import require_POST

from ..payments.gateway import refund_moyasar_payment
from ..payments.models import Payment
from .forms import BookingForm, SpaceForm, SpacePhotoFormSet, SpaceReviewForm
from .models import Booking, BookingCheckIn, Space, SpaceReview


# Store the language in the session and prevent external redirects
@require_POST
def set_language(request):
    language = request.POST.get("language", "")
    allowed = {code for code, _label in settings.LANGUAGES}
    if language not in allowed:
        return HttpResponseBadRequest("Unsupported language.")
    request.session["site_language"] = language
    next_url = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = request.META.get("HTTP_REFERER", "/")
        if not url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}
        ):
            next_url = "/"
    return redirect(next_url)


# Load six recent venues and homepage statistics
def home(request):
    featured = Space.objects.filter(is_published=True).select_related("owner")[:6]
    categories = Space.Category.choices
    cities = (
        Space.objects.filter(is_published=True)
        .exclude(city__exact="")
        .order_by("city")
        .values_list("city", flat=True)
        .distinct()
    )
    return render(
        request,
        "spaces/home.html",
        {
            "featured": featured,
            "categories": categories,
            "cities": cities,
            "space_count": Space.objects.filter(is_published=True).count(),
        },
    )


# Apply filters to published venues
def space_list(request):
    spaces = Space.objects.filter(is_published=True).select_related("owner")
    cities = (
        Space.objects.filter(is_published=True)
        .exclude(city__exact="")
        .order_by("city")
        .values_list("city", flat=True)
        .distinct()
    )
    available_capacities = list(
        Space.objects.filter(is_published=True)
        .exclude(capacity__isnull=True)
        .values_list("capacity", flat=True)
        .distinct()
    )
    capacity_bands = [
        ("1-9", 1, 9, "1–9 people"),
        ("10-12", 10, 12, "10–12 people"),
        ("13-16", 13, 16, "13–16 people"),
        ("17-20", 17, 20, "17–20 people"),
        ("21-30", 21, 30, "21–30 people"),
        ("31-50", 31, 50, "31–50 people"),
        ("51+", 51, None, "51+ people"),
    ]
    capacity_options = [
        {"value": value, "label": label}
        for value, minimum, maximum, label in capacity_bands
        if any(
            count >= minimum and (maximum is None or count <= maximum)
            for count in available_capacities
        )
    ]
    equipment = sorted(
        {
            item.strip()
            for amenities_text in Space.objects.filter(is_published=True).values_list(
                "amenities", flat=True
            )
            for item in amenities_text.replace("،", ",").split(",")
            if item.strip()
        },
        key=str.casefold,
    )
    query = request.GET.get("q", "").strip()
    city = request.GET.get("city", "").strip()
    category = request.GET.get("category", "")
    capacity = request.GET.get("capacity", "").strip()
    selected_amenities = [
        item.strip() for item in request.GET.getlist("amenities") if item.strip()
    ]
    # Search multiple text fields with Q
    if query:
        spaces = spaces.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(name_translation__icontains=query)
            | Q(description_translation__icontains=query)
            | Q(layout_translation__icontains=query)
            | Q(amenities_translation__icontains=query)
            | Q(city__icontains=query)
            | Q(district__icontains=query)
            | Q(amenities__icontains=query)
        )
    if city:
        spaces = spaces.filter(city__iexact=city)
    if category in dict(Space.Category.choices):
        spaces = spaces.filter(category=category)
    selected_capacity = next(
        (band for band in capacity_bands if band[0] == capacity), None
    )
    if selected_capacity:
        _value, minimum, maximum, _label = selected_capacity
        spaces = spaces.filter(capacity__gte=minimum)
        if maximum is not None:
            spaces = spaces.filter(capacity__lte=maximum)
    for amenity in selected_amenities:
        spaces = spaces.filter(amenities__icontains=amenity)

    # Exclude venues booked during the requested time range
    booking_date = request.GET.get("date", "")
    start_time = request.GET.get("start_time", "")
    end_time = request.GET.get("end_time", "")
    availability_error = ""
    now = timezone.localtime()
    try:
        parsed_booking_date = parse_date(booking_date)
        parsed_start_time = parse_time(start_time)
        parsed_end_time = parse_time(end_time)
    except ValueError:
        parsed_booking_date = None
    if start_time or end_time:
        if (
            not parsed_booking_date
            or parsed_booking_date < now.date()
            or not parsed_start_time
            or not parsed_end_time
            or start_time != parsed_start_time.strftime("%H:00")
            or end_time != parsed_end_time.strftime("%H:00")
            or (parsed_booking_date == now.date() and parsed_start_time <= now.time())
            or parsed_end_time <= parsed_start_time
            or parsed_start_time < datetime_time(8, 0)
            or parsed_end_time > datetime_time(22, 0)
        ):
            availability_error = (
                "Choose a time from 8:00 AM to 10:00 PM, with the end after the start."
            )
            spaces = spaces.none()
        else:
            conflicts = Booking.objects.filter(
                date=parsed_booking_date,
                status__in=[Booking.Status.PENDING, Booking.Status.APPROVED],
                start_time__lt=end_time,
                end_time__gt=start_time,
            ).values_list("space_id", flat=True)
            spaces = spaces.exclude(pk__in=conflicts)

    spaces = spaces.annotate(
        active_bookings=Count(
            "bookings", filter=Q(bookings__status=Booking.Status.APPROVED)
        )
    )
    return render(
        request,
        "spaces/list.html",
        {
            "spaces": spaces,
            "cities": cities,
            "capacity_options": capacity_options,
            "equipment": equipment,
            "categories": Space.Category.choices,
            "filters": {
                "q": query,
                "city": city,
                "category": category,
                "capacity": capacity,
                "amenities": selected_amenities,
                "date": booking_date,
                "start_time": start_time,
                "end_time": end_time,
                "today": timezone.localdate(),
                "availability_error": availability_error,
            },
        },
    )


# Show photos and upcoming confirmed bookings
def space_detail(request, pk):
    space = get_object_or_404(
        Space.objects.select_related("owner"), pk=pk, is_published=True
    )
    today = timezone.localdate()
    requested_date = parse_date(request.GET.get("date", ""))
    selected_date = (
        requested_date if requested_date and requested_date >= today else today
    )
    requested_month = request.GET.get("month", "")
    try:
        month_year, month_number = (int(part) for part in requested_month.split("-", 1))
        display_month = date(month_year, month_number, 1)
    except (ValueError, TypeError):
        display_month = selected_date.replace(day=1)
    current_month = today.replace(day=1)
    if display_month < current_month:
        display_month = current_month

    next_month = (display_month.replace(day=28) + timedelta(days=4)).replace(day=1)
    previous_month = (display_month - timedelta(days=1)).replace(day=1)
    booked_dates = set(
        space.bookings.filter(
            date__gte=display_month,
            date__lt=next_month,
            status__in=[Booking.Status.PENDING, Booking.Status.APPROVED],
        ).values_list("date", flat=True)
    )
    calendar_weeks = []
    for week in calendar.Calendar(firstweekday=6).monthdatescalendar(
        display_month.year, display_month.month
    ):
        calendar_weeks.append(
            [
                {
                    "date": calendar_day,
                    "in_month": calendar_day.month == display_month.month,
                    "is_past": calendar_day < today,
                    "is_today": calendar_day == today,
                    "is_selected": calendar_day == selected_date,
                    "has_bookings": calendar_day in booked_dates,
                }
                for calendar_day in week
            ]
        )

    day_bookings = list(
        space.bookings.filter(
            date=selected_date,
            status__in=[Booking.Status.PENDING, Booking.Status.APPROVED],
        ).order_by("start_time", "end_time")
    )
    schedule = []
    current_time = timezone.localtime().time().replace(second=0, microsecond=0)
    opening_minutes = 8 * 60
    closing_minutes = 22 * 60
    availability_cutoff = opening_minutes
    if selected_date == today:
        current_minutes = current_time.hour * 60 + current_time.minute
        next_full_hour = (current_minutes // 60 + 1) * 60
        availability_cutoff = max(opening_minutes, next_full_hour)

    def add_available_range(start_minute, end_minute):
        if end_minute <= start_minute:
            return
        if start_minute < availability_cutoff:
            past_end = min(end_minute, availability_cutoff)
            if past_end > start_minute:
                schedule.append(
                    {
                        "kind": "past",
                        "start": datetime_time(start_minute // 60, start_minute % 60),
                        "end": datetime_time(past_end // 60, past_end % 60),
                    }
                )
            start_minute = past_end
        if end_minute > start_minute:
            first_hour = (start_minute + 59) // 60
            last_hour = end_minute // 60
            if last_hour > first_hour:
                schedule.append(
                    {
                        "kind": "available",
                        "start": datetime_time(
                            start_minute // 60, start_minute % 60
                        ),
                        "end": datetime_time(end_minute // 60, end_minute % 60),
                        "hours": [
                            datetime_time(hour, 0)
                            for hour in range(first_hour, last_hour + 1)
                        ],
                    }
                )

    cursor = opening_minutes
    for booking in day_bookings:
        booked_start = booking.start_time.hour * 60 + booking.start_time.minute
        booked_end = booking.end_time.hour * 60 + booking.end_time.minute
        if booked_end <= opening_minutes or booked_start >= closing_minutes:
            continue
        visible_start = min(max(booked_start, opening_minutes), closing_minutes)
        visible_end = min(booked_end, closing_minutes)
        if visible_end <= cursor:
            continue
        if visible_start > cursor:
            add_available_range(cursor, visible_start)
        booked_visible_start = max(cursor, visible_start)
        schedule.append(
            {
                "kind": (
                    "booked"
                    if booking.status == Booking.Status.APPROVED
                    else "pending"
                ),
                "start": datetime_time(
                    booked_visible_start // 60, booked_visible_start % 60
                ),
                "end": datetime_time(visible_end // 60, visible_end % 60),
            }
        )
        cursor = max(cursor, visible_end)

    add_available_range(cursor, closing_minutes)
    photos = space.photos.all()
    return render(
        request,
        "spaces/detail.html",
        {
            "space": space,
            "photos": photos,
            "selected_date": selected_date,
            "display_month": display_month,
            "previous_month": previous_month,
            "next_month": next_month,
            "can_go_previous": display_month > current_month,
            "calendar_open": request.GET.get("calendar") == "1",
            "calendar_weeks": calendar_weeks,
            "schedule": schedule,
            "day_bookings": day_bookings,
            "today": today,
            "activity_choices": Booking.Activity.choices,
            **space_review_context(space, request.user),
        },
    )


# Share review history and the signed-in user's editable review with detail pages.
def space_review_context(space, user):
    reviews = space.reviews.select_related("author").all()
    summary = reviews.aggregate(average=Avg("rating"), count=Count("id"))
    user_review = reviews.filter(author=user).first() if user.is_authenticated else None
    return {
        "reviews": reviews,
        "review_count": summary["count"],
        "rating_average": summary["average"],
        "user_review": user_review,
        "review_form": SpaceReviewForm(instance=user_review),
        "star_values": range(1, 6),
    }


# Create or update the signed-in user's review for one published space.
@login_required
@require_POST
def space_review_save(request, pk):
    space = get_object_or_404(Space, pk=pk, is_published=True)
    if space.owner_id == request.user.id:
        messages.error(request, "You cannot review your own space.")
        return redirect(space.get_absolute_url())

    review = SpaceReview.objects.filter(space=space, author=request.user).first()
    form = SpaceReviewForm(request.POST, instance=review)
    if form.is_valid():
        review = form.save(commit=False)
        review.space = space
        review.author = request.user
        review.save()
        messages.success(request, "Your review was saved.")
    else:
        for field_errors in form.errors.values():
            for error in field_errors:
                messages.error(request, error)
    return redirect(space.get_absolute_url())


# Save the booking and unpaid payment together
@login_required
@transaction.atomic
def booking_create(request, pk):
    space = get_object_or_404(Space, pk=pk, is_published=True)
    if space.owner_id == request.user.id:
        messages.info(request, "You cannot book a space that you own.")
        return redirect(space.get_absolute_url())
    if request.method == "GET":
        selected_date = parse_date(request.GET.get("date", ""))
        destination = space.get_absolute_url()
        if selected_date:
            destination = f"{destination}?date={selected_date.isoformat()}"
        return redirect(destination)

    form = BookingForm(request.POST, space=space)
    if not form.is_valid():
        for field_errors in form.errors.values():
            for error in field_errors:
                messages.error(request, error)
        selected_date = parse_date(request.POST.get("date", ""))
        destination = space.get_absolute_url()
        if selected_date:
            destination = f"{destination}?date={selected_date.isoformat()}"
        return redirect(destination)

    booking = form.save(commit=False)
    booking.space = space
    booking.organizer = request.user
    # Use the published venue capacity as the booking's attendee count.
    if space.capacity is not None:
        booking.attendees = space.capacity
    booking.save()
    Payment.objects.create(booking=booking, amount=booking.estimated_cost)
    messages.info(
        request, "Complete the payment to send your request for the host's approval."
    )
    return redirect("payments:payment_checkout", booking_id=booking.pk)


def booking_window(booking):
    return tuple(
        timezone.make_aware(datetime.combine(booking.date, t))
        for t in (booking.start_time, booking.end_time)
    )


def confirmed(booking):
    return (booking.status == Booking.Status.APPROVED
            and hasattr(booking, "payment")
            and booking.payment.status == Payment.Status.PAID)


def organizer_booking(user, pk):
    return get_object_or_404(
        Booking.objects.select_related("space", "payment", "check_in"),
        pk=pk, organizer=user,
    )


def clock_data(booking):
    start, end = booking_window(booking)
    entry = getattr(booking, "check_in", None)
    return {
        "start": start, "end": end, "now": timezone.now(),
        "entered": entry.entered_at if entry else None,
        "active": confirmed(booking),
    }


@login_required
def booking_detail(request, pk):
    booking = organizer_booking(request.user, pk)
    return render(request, "spaces/detail.html", {
        "reservation": booking, "space": booking.space,
        "photos": booking.space.photos.all(), "clock": clock_data(booking),
        **space_review_context(booking.space, request.user),
    })


@login_required
def booking_clock(request, pk):
    response = JsonResponse(clock_data(organizer_booking(request.user, pk)))
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_POST
@transaction.atomic
def booking_check_in(request, pk):
    booking = get_object_or_404(
        Booking.objects.select_for_update().select_related("space"),
        pk=pk, space__owner=request.user,
    )
    start, end = booking_window(booking)
    now = timezone.now()
    if not confirmed(booking) or not start <= now < end:
        messages.error(request, "Check-in requires a paid, approved booking during its scheduled time.")
    else:
        BookingCheckIn.objects.get_or_create(booking=booking, defaults={"entered_at": now})
    return redirect("spaces:owner_bookings")


# Attach payment records to organizer bookings
@login_required
def my_bookings(request):
    bookings = Booking.objects.filter(organizer=request.user).select_related(
        "space", "space__owner"
    )
    payments = {
        payment.booking_id: payment
        for payment in Payment.objects.filter(booking__in=bookings)
    }
    for booking in bookings:
        if booking.status == Booking.Status.APPROVED and booking.pk not in payments:
            payments[booking.pk] = Payment.objects.create(
                booking=booking, amount=booking.estimated_cost
            )
        booking.payment_record = payments.get(booking.pk)
    return render(request, "spaces/my_bookings.html", {"bookings": bookings})


# Personal overview of a user's bookings and space reviews.
@login_required
def my_account(request):
    bookings = Booking.objects.filter(organizer=request.user).select_related("space")
    reviews = SpaceReview.objects.filter(author=request.user).select_related("space")
    for booking in bookings.filter(status=Booking.Status.APPROVED):
        Payment.objects.get_or_create(
            booking=booking, defaults={"amount": booking.estimated_cost}
        )
    payments = Payment.objects.filter(booking__organizer=request.user).select_related(
        "booking__space"
    )
    today = timezone.localdate()
    upcoming_count = bookings.filter(
        date__gte=today,
        status__in=[Booking.Status.PENDING, Booking.Status.APPROVED],
    ).count()
    context = {
        "booking_count": bookings.count(),
        "upcoming_count": upcoming_count,
        "pending_count": bookings.filter(status=Booking.Status.PENDING).count(),
        "review_count": reviews.count(),
        "payment_count": payments.count(),
        "recent_bookings": bookings.order_by("-date", "-start_time", "-created_at")[:6],
        "recent_payments": payments[:6],
        "recent_reviews": reviews.order_by("-updated_at")[:6],
    }
    return render(request, "spaces/my_account.html", context)


def upcoming_booking_times(prefix=""):
    now = timezone.localtime()
    return Q(**{f"{prefix}date__gt": now.date()}) | Q(
        **{f"{prefix}date": now.date(), f"{prefix}start_time__gt": now.time()}
    )


# Summarize activity across the host's venues
@login_required
def owner_dashboard(request):
    confirmed_filter = Q(
        bookings__status=Booking.Status.APPROVED,
        bookings__payment__status=Payment.Status.PAID,
    )
    owned_spaces = list(Space.objects.filter(owner=request.user).annotate(
        booking_count=Count("bookings", filter=confirmed_filter),
        upcoming_count=Count(
            "bookings", filter=confirmed_filter & upcoming_booking_times("bookings__")
        ),
    ))
    pending = (
        Booking.objects.filter(
            space__owner=request.user,
            status=Booking.Status.PENDING,
            payment__status__in=[Payment.Status.PAID, Payment.Status.PARTIAL],
        )
        .select_related("space", "organizer", "payment")
        .order_by("date", "start_time")[:8]
    )
    return render(
        request,
        "spaces/host_spaces.html",
        {
            "spaces": owned_spaces,
            "confirmed_count": sum(space.booking_count for space in owned_spaces),
            "upcoming_count": sum(space.upcoming_count for space in owned_spaces),
            "pending": pending,
            "pending_count": Booking.objects.filter(
                space__owner=request.user,
                status=Booking.Status.PENDING,
                payment__status__in=[Payment.Status.PAID, Payment.Status.PARTIAL],
            ).count(),
        },
    )


# Share validation and gallery saving between create and edit
def _space_editor(request, space):
    creating = space.pk is None
    resubmitting = bool(space.rejection_reason)
    data = request.POST if request.method == "POST" else None
    files = request.FILES if data is not None else None
    form = SpaceForm(data, files, instance=space)
    # An omitted gallery leaves existing photos intact. Validate any submitted gallery.
    gallery_submitted = data is not None and any(
        key.startswith("photos-") for source in (data, files) for key in source
    )
    photos = (
        SpacePhotoFormSet(data, files, instance=space)
        if gallery_submitted else SpacePhotoFormSet(instance=space)
    )
    # Associate every field with the venue editor, including hidden gallery counts.
    for editor_form in (form, photos.management_form, *photos.forms):
        for field in editor_form.fields.values():
            field.widget.attrs["form"] = "space-editor"
    for bound_field in form:
        if bound_field.errors:
            bound_field.field.widget.attrs["class"] = (
                bound_field.field.widget.attrs.get("class", "") + " is-invalid"
            ).strip()
            bound_field.field.widget.attrs["aria-invalid"] = "true"
    gallery_incomplete = gallery_submitted and not photos.management_form.is_valid()
    if data is not None and all([form.is_valid(), not gallery_submitted or photos.is_valid()]):
        # Track only fresh uploads so rollback never removes an existing file.
        uploads = [space.cover_image]
        if gallery_submitted:
            uploads.extend(entry.instance.image for entry in photos.forms)
        uploads = [upload for upload in uploads if upload and not upload._committed]
        try:
            with transaction.atomic():
                if creating or resubmitting:
                    space.is_published = False
                    space.pending_approval = True
                    space.rejection_reason = ""
                form.save()
                if gallery_submitted:
                    photos.save()
        except Exception:
            for file in uploads:
                if file._committed:
                    file.delete(save=False)
            raise
        messages.success(
            request,
            "Your space was submitted for approval."
            if creating or resubmitting else "Your changes have been saved.",
        )
        return redirect("spaces:owner_dashboard")
    if data is not None:
        if gallery_incomplete:
            messages.error(request, "The gallery upload was incomplete. Select your additional photos again.")
            photos = SpacePhotoFormSet(instance=space)
            for editor_form in (photos.management_form, *photos.forms):
                for field in editor_form.fields.values():
                    field.widget.attrs["form"] = "space-editor"
    return render(
        request,
        "spaces/space_form.html",
        {
            "form": form,
            "photo_formset": photos,
            "save_attempted": data is not None,
            "space": None if creating else space,
            "title": "List a learning space" if creating else "Edit space",
        },
    )


# Assign the new venue to the current user
@login_required
def space_create(request):
    if request.user.is_staff and request.user.has_perm("spaces.change_space"):
        raise PermissionDenied
    return _space_editor(request, Space(owner=request.user))


# Verify ownership before editing
@login_required
def space_update(request, pk):
    return _space_editor(request, get_object_or_404(Space, pk=pk, owner=request.user))


# Confirm before deleting the venue
@login_required
def space_delete(request, pk):
    space = get_object_or_404(Space, pk=pk, owner=request.user)
    if request.method == "POST":
        space.delete()
        messages.success(request, "The space has been deleted.")
        return redirect("spaces:owner_dashboard")
    return render(request, "spaces/space_confirm_delete.html", {"space": space})


# Filter host bookings and attach their payment records
@login_required
def owner_bookings(request):
    bookings = (
        Booking.objects.filter(space__owner=request.user)
        .select_related("space", "organizer", "check_in", "payment")
        .order_by("date", "start_time")
    )
    selected_space = None
    space_id = request.GET.get("space", "")
    if space_id:
        if not space_id.isascii() or not space_id.isdecimal() or len(space_id) > 18:
            return HttpResponseBadRequest("Invalid space.")
        selected_space = get_object_or_404(Space, pk=int(space_id), owner=request.user)
        bookings = bookings.filter(space=selected_space)
    upcoming = request.GET.get("upcoming") == "1"
    if upcoming:
        bookings = bookings.filter(
            upcoming_booking_times(),
            status=Booking.Status.APPROVED,
            payment__status=Payment.Status.PAID,
        )
    status = request.GET.get("status", "")
    if status in dict(Booking.Status.choices):
        bookings = bookings.filter(status=status)
    now = timezone.now()
    for booking in bookings:
        booking.payment_record = getattr(booking, "payment", None)
        start, end = booking_window(booking)
        booking.can_check_in = confirmed(booking) and start <= now < end
    return render(
        request,
        "spaces/owner_bookings.html",
        {
            "bookings": bookings,
            "statuses": Booking.Status.choices,
            "selected_space": selected_space,
            "upcoming": upcoming,
            "selected_status": status,
        },
    )


# Check payment status and scheduling conflicts
@login_required
@require_POST
@transaction.atomic
def booking_decision(request, pk):
    booking = get_object_or_404(
        Booking.objects.select_related("space"), pk=pk, space__owner=request.user
    )
    action = request.POST.get("action")
    if booking.status != Booking.Status.PENDING:
        messages.error(request, "This request has already been processed.")
        return redirect("spaces:owner_bookings")
    payment = Payment.objects.filter(booking=booking).first()
    if not payment or payment.status not in {Payment.Status.PAID, Payment.Status.PARTIAL}:
        messages.info(
            request,
            "The customer must complete payment before you can review this request.",
        )
        return redirect("spaces:owner_bookings")
    if action == "approve":
        conflict = (
            Booking.objects.filter(
                space=booking.space,
                date=booking.date,
                status=Booking.Status.APPROVED,
                start_time__lt=booking.end_time,
                end_time__gt=booking.start_time,
            )
            .exclude(pk=booking.pk)
            .exists()
        )
        if conflict:
            messages.error(request, "This request overlaps with another approved booking.")
            return redirect("spaces:owner_bookings")
        booking.status = Booking.Status.APPROVED
        booking.rejection_reason = ""
        booking.save(update_fields=["status", "rejection_reason"])
        messages.success(request, "The booking request has been approved.")
    elif action == "reject":
        if not payment.transaction_reference:
            messages.error(
                request,
                "This payment has no Moyasar reference, so the request cannot be rejected automatically.",
            )
            return redirect("spaces:owner_bookings")
        try:
            if not settings.MOYASAR_SECRET_KEY:
                raise ValueError("Moyasar secret key is not configured.")
            gateway_refund = refund_moyasar_payment(
                payment.transaction_reference,
                int((payment.remaining_refundable * Decimal("100")).quantize(Decimal("1"))),
                int((payment.amount * Decimal("100")).quantize(Decimal("1"))),
            )
        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            json.JSONDecodeError,
        ):
            messages.error(
                request,
                "Moyasar could not confirm the refund. The request remains pending; retry after checking the transaction.",
            )
            return redirect("spaces:owner_bookings")
        if int(gateway_refund.get("refunded", 0)) < int(
            (payment.amount * Decimal("100")).quantize(Decimal("1"))
        ):
            messages.error(
                request,
                "Moyasar has not confirmed the full refund. The request remains pending.",
            )
            return redirect("spaces:owner_bookings")
        booking.status = Booking.Status.REJECTED
        booking.rejection_reason = request.POST.get("reason", "").strip()[:250]
        booking.save(update_fields=["status", "rejection_reason"])
        payment.refunded_amount = payment.amount
        payment.status = Payment.Status.REFUNDED
        payment.save(update_fields=["refunded_amount", "status", "updated_at"])
        messages.success(
            request,
            "The request was declined and the customer was refunded through Moyasar.",
        )
    else:
        messages.error(request, "Unknown action.")
    return redirect("spaces:owner_bookings")


# Verify that the organizer can cancel the booking
@login_required
@require_POST
@transaction.atomic
def booking_cancel(request, pk):
    booking = get_object_or_404(
        Booking.objects.select_related("space"), pk=pk, organizer=request.user
    )
    payment = Payment.objects.filter(booking=booking).first()
    if payment and payment.status in {Payment.Status.PAID, Payment.Status.PARTIAL}:
        messages.info(
            request,
            "This booking has a payment record. Use its payment details to request a refund.",
        )
        return redirect("payments:payment_detail", payment_id=payment.pk)
    if booking.status not in [Booking.Status.PENDING, Booking.Status.APPROVED]:
        messages.error(request, "This request cannot be cancelled in its current state.")
    else:
        booking.status = Booking.Status.CANCELLED
        booking.save(update_fields=["status"])
        if payment and payment.status == Payment.Status.UNPAID:
            payment.status = Payment.Status.CANCELLED
            payment.save(update_fields=["status", "updated_at"])
        messages.success(request, "The booking has been cancelled.")
    return redirect("spaces:my_bookings")
