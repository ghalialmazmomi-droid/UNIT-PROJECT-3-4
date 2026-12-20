from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.db.models import Avg, Count
from django.views.decorators.http import require_POST

from ..spaces.models import Space
from .forms import SpaceReviewForm
from .models import SpaceReview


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

