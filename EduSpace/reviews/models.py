from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from ..spaces.models import Space


class SpaceReview(models.Model):
    space = models.ForeignKey(Space, on_delete=models.CASCADE, related_name="reviews")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="space_reviews"
    )
    rating = models.PositiveSmallIntegerField(
        choices=[(value, f"{value} stars") for value in range(1, 6)],
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "spaces_spacereview"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["space", "author"], name="unique_space_review_per_author"
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1) & models.Q(rating__lte=5),
                name="space_review_rating_between_1_and_5",
            ),
        ]

    def __str__(self):
        return f"{self.rating}/5 · {self.space.name} · {self.author}"

