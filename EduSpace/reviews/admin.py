from django.contrib import admin

from .models import SpaceReview


@admin.register(SpaceReview)
class SpaceReviewAdmin(admin.ModelAdmin):
    list_display = ("space", "author", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("space__name", "author__username", "comment")
    readonly_fields = ("space", "author", "rating", "comment", "created_at", "updated_at")
