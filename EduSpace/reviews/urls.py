from django.urls import path

from . import views

app_name = "reviews"

urlpatterns = [
    path("spaces/<int:pk>/review/", views.space_review_save, name="save"),
]
