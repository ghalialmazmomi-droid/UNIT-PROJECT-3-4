"""Staff-only moderation of space submissions on the public site."""
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from ..payments.models import Payment
from .models import Booking, Space


def can_review(user):
    return user.is_active and user.is_staff and user.has_perm("spaces.change_space")


def review_badge(request):
    if not can_review(request.user):
        return {}
    return {"can_review_spaces": True,
            "space_review_count": Space.objects.filter(pending_approval=True).count()}


def pending_spaces(user):
    if not can_review(user):
        raise PermissionDenied
    return Space.objects.filter(pending_approval=True).select_related("owner")


@login_required
@require_GET
def queue(request):
    spaces = pending_spaces(request.user).order_by("created_at", "pk")
    page = Paginator(spaces, 12).get_page(request.GET.get("page"))
    return render(request, "spaces/space_reviews.html", {"page": page})


@login_required
@require_GET
def booking_overview(request):
    """Show platform-wide booking details to space reviewers only."""
    if not can_review(request.user):
        raise PermissionDenied

    # Load the booking list with its related records for the admin table.
    bookings = Booking.objects.select_related(
        "space", "organizer", "payment"
    ).order_by("-date", "-start_time", "-created_at")
    selected_status = request.GET.get("status", "")
    if selected_status in dict(Booking.Status.choices):
        bookings = bookings.filter(status=selected_status)

    search_query = request.GET.get("q", "").strip()[:100]
    if search_query:
        bookings = bookings.filter(
            Q(space__name__icontains=search_query)
            | Q(organizer__username__icontains=search_query)
            | Q(organizer__first_name__icontains=search_query)
            | Q(organizer__last_name__icontains=search_query)
            | Q(organizer__email__icontains=search_query)
        )

    page = Paginator(bookings, 20).get_page(request.GET.get("page"))
    # Build monthly booking counts for the current month and five preceding months.
    today = timezone.localdate()
    month_starts = []
    for offset in range(5, -1, -1):
        month_index = today.year * 12 + today.month - 1 - offset
        year, month_index = divmod(month_index, 12)
        month = month_index + 1
        month_starts.append(date(year, month, 1))

    # Use month labels that match the active interface language.
    month_names = {
        "ar": ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
        "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    }
    chart_language = "ar" if getattr(request, "LANGUAGE_CODE", "en") == "ar" else "en"
    month_labels = month_names[chart_language]
    monthly_values = []
    monthly_labels = []
    for index, month_start in enumerate(month_starts):
        if index + 1 < len(month_starts):
            next_month = month_starts[index + 1]
        elif month_start.month == 12:
            next_month = date(month_start.year + 1, 1, 1)
        else:
            next_month = date(month_start.year, month_start.month + 1, 1)
        monthly_values.append(
            Booking.objects.filter(date__gte=month_start, date__lt=next_month).count()
        )
        monthly_labels.append(f"{month_labels[month_start.month - 1]} {month_start.year}")

    # Position line-chart points within a fixed responsive SVG coordinate system.
    line_max = max(max(monthly_values, default=0), 1)
    line_points = []
    for index, (label, value) in enumerate(zip(monthly_labels, monthly_values)):
        x = 64 + index * 126
        y = 205 - round(value / line_max * 150)
        line_points.append({"x": x, "y": y, "label": label, "value": value})
    line_path = " ".join(
        ("M" if index == 0 else "L") + f" {point['x']} {point['y']}"
        for index, point in enumerate(line_points)
    )

    # Count each booking status for the column chart.
    status_items = []
    status_max = 1
    for index, (value, label) in enumerate(Booking.Status.choices):
        count = Booking.objects.filter(status=value).count()
        status_max = max(status_max, count)
        status_items.append({"label": label, "value": count, "index": index})
    for item in status_items:
        item["height"] = max(round(item["value"] / status_max * 145), 3)
        item["y"] = 205 - item["height"]
        item["x"] = 82 + item["index"] * 128

    # Calculate collected payments after subtracting confirmed refunds.
    payment_totals = Payment.objects.filter(
        status__in=[Payment.Status.PAID, Payment.Status.PARTIAL, Payment.Status.REFUNDED]
    ).aggregate(gross=Sum("amount"), refunded=Sum("refunded_amount"))
    gross_total = payment_totals["gross"] or 0
    refunded_total = payment_totals["refunded"] or 0
    return render(
        request,
        "spaces/admin_bookings.html",
        {
            "page": page,
            "statuses": Booking.Status.choices,
            "selected_status": selected_status,
            "search_query": search_query,
            "booking_count": Booking.objects.count(),
            "pending_count": Booking.objects.filter(status=Booking.Status.PENDING).count(),
            "approved_count": Booking.objects.filter(status=Booking.Status.APPROVED).count(),
            "paid_count": Booking.objects.filter(payment__status=Payment.Status.PAID).count(),
            # Provide platform-wide totals for the admin metric cards.
            "user_count": get_user_model().objects.count(),
            "space_count": Space.objects.count(),
            "published_space_count": Space.objects.filter(is_published=True, pending_approval=False).count(),
            "refund_pending_count": Payment.objects.filter(refund_requests__status="pending").distinct().count(),
            "net_revenue": gross_total - refunded_total,
            "monthly_points": line_points,
            "monthly_line_path": line_path,
            "status_chart": status_items,
        },
    )


@login_required
@require_GET
def preview(request, pk):
    space = get_object_or_404(pending_spaces(request.user), pk=pk)
    return render(request, "spaces/detail.html", {
        "space": space, "photos": space.photos.all(), "reviewing": True,
    })


@login_required
@require_POST
@transaction.atomic
def decide(request, pk):
    pending = pending_spaces(request.user).select_for_update()
    space = get_object_or_404(pending, pk=pk)
    action = request.POST.get("action")
    if action not in {"approve", "reject"}:
        return HttpResponseBadRequest("Invalid decision")
    reason = request.POST.get("reason", "").strip() if action == "reject" else ""
    if action == "reject" and not 1 <= len(reason) <= 500:
        messages.warning(request, "Enter a rejection reason of up to 500 characters.")
        return redirect("spaces:review_space", pk=pk)

    space.pending_approval = False
    space.is_published = action == "approve"
    space.rejection_reason = reason
    space.save(update_fields=["pending_approval", "is_published", "rejection_reason"])
    messages.success(request, "Space approved and published." if space.is_published
                     else "Space declined. The host can now edit and resubmit it.")
    return redirect("spaces:space_reviews")
