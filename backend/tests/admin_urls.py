"""URL de test : le back-office monté quel que soit DEBUG (il ne l'est qu'en développement)."""

from django.contrib import admin
from django.urls import path

urlpatterns = [path("admin/", admin.site.urls)]
