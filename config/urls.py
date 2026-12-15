from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

# Mount admin and application routes
urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("spaces.urls")),
]

# Serve uploads during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
