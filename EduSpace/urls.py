from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from .accounts.views import my_account

# Mount admin and application routes
urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("EduSpace.accounts.urls")),
    path("my-account/", my_account, name="my_account"),
    path("", include("EduSpace.payments.urls")),
    path("", include("EduSpace.spaces.urls")),
    path("", include("EduSpace.bookings.urls")),
    path("", include("EduSpace.reviews.urls")),
]

# Serve uploads during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
