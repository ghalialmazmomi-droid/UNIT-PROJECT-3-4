from django.urls import path

from . import moderation, views

app_name = "spaces"

urlpatterns = [
    path("", views.home, name="home"),
    path("spaces/", views.space_list, name="list"),
    path("spaces/add/", views.space_create, name="create"),
    path("spaces/<int:pk>/", views.space_detail, name="detail"),
    path("spaces/<int:pk>/edit/", views.space_update, name="update"),
    path("spaces/<int:pk>/delete/", views.space_delete, name="delete"),
    path("management/spaces/", moderation.queue, name="space_reviews"),
    path("management/all-spaces/", moderation.all_spaces, name="all_spaces"),
    path("management/spaces/<int:pk>/delete/", moderation.admin_space_delete, name="admin_space_delete"),
    path("management/spaces/<int:pk>/", moderation.preview, name="review_space"),
    path("management/spaces/<int:pk>/decision/", moderation.decide, name="review_decision"),
    path("owner/", views.owner_dashboard, name="owner_dashboard"),
    path("spaces/host/", views.owner_dashboard, name="host_spaces"),
    path("spaces/host/new/", views.space_create),
    path("language/", views.set_language, name="set_language"),
]
