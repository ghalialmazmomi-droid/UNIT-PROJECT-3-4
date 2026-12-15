from django.urls import path

from . import views

app_name = "accounts"

# Routes for signup, login, and logout
urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
]
