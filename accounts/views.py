from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import SignUpForm


# Validate and create accounts in one transaction
@transaction.atomic
def signup(request):
    if request.user.is_authenticated:
        return redirect("spaces:home")

    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        # No User row is written unless every required field validates.
        user = User.objects.create_user(
            username=form.cleaned_data["username"],
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password1"],
            first_name=form.cleaned_data["first_name"],
            last_name=form.cleaned_data["last_name"],
        )
        login(request, user)
        messages.success(request, "Account created successfully.")
        return redirect("spaces:home")

    return render(request, "accounts/signup.html", {"form": form})


# Authenticate and validate the return URL
def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_staff and request.user.has_perm("spaces.change_space"):
            return redirect("spaces:space_reviews")
        return redirect("spaces:home")

    error = ""
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            if user.is_staff and user.has_perm("spaces.change_space"):
                return redirect("spaces:space_reviews")
            return redirect("spaces:home")
        error = "اسم المستخدم أو كلمة المرور غير صحيحة."

    return render(
        request,
        "accounts/login.html",
        {"error": error, "next": request.GET.get("next", "")},
    )


# End the session on POST
def logout_view(request):
    if request.method == "POST":
        logout(request)
        messages.success(request, "Signed out successfully.")
    return redirect("spaces:home")
