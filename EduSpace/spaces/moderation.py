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

from .models import Space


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

@login_required
@require_GET
def all_spaces(request):
    if not can_review(request.user):
        raise PermissionDenied

    spaces = Space.objects.select_related("owner").order_by("-created_at", "-pk")
    query = request.GET.get("q", "").strip()[:100]
    if query:
        spaces = spaces.filter(
            Q(name__icontains=query)
            | Q(city__icontains=query)
            | Q(district__icontains=query)
            | Q(owner__username__icontains=query)
            | Q(owner__email__icontains=query)
        )

    selected_status = request.GET.get("status", "")
    if selected_status == "published":
        spaces = spaces.filter(is_published=True, pending_approval=False)
    elif selected_status == "pending":
        spaces = spaces.filter(pending_approval=True)
    elif selected_status == "declined":
        spaces = spaces.filter(rejection_reason__gt="", pending_approval=False)
    elif selected_status == "hidden":
        spaces = spaces.filter(is_published=False, pending_approval=False, rejection_reason="")

    page = Paginator(spaces, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "spaces/admin_spaces.html",
        {"page": page, "query": query, "selected_status": selected_status},
    )


@login_required
@require_POST
@transaction.atomic
def admin_space_delete(request, pk):
    if not can_review(request.user) or not request.user.has_perm("spaces.delete_space"):
        raise PermissionDenied
    space = get_object_or_404(Space.objects.select_for_update(), pk=pk)
    space.delete()
    messages.success(request, "The space has been deleted.")
    return redirect("spaces:all_spaces")
