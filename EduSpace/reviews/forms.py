from django import forms

from .models import SpaceReview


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

