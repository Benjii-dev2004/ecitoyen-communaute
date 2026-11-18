from django.conf import settings
from django.contrib import admin
from django.urls import path

from config.api import api

urlpatterns = [path("api/v1/", api.urls)]
if settings.ADMIN_ENABLED:
    urlpatterns.append(path("admin/", admin.site.urls))
handler404 = "apps.core.errors.not_found"
handler500 = "apps.core.errors.server_error"
