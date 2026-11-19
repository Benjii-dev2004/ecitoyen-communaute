"""URL de test : le back-office monté quel que soit le réglage ADMIN_ENABLED."""

from django.contrib import admin
from django.urls import path

urlpatterns = [path("admin/", admin.site.urls)]
