"""Installe le site d'administration à double authentification à la place de celui d'Unfold.

Remplace `"unfold"` dans `INSTALLED_APPS` : mêmes gabarits et fichiers statiques, mais le site
par défaut devient `StaffAdminSite` avant que Django ne découvre les fichiers `admin.py`.
"""

from django.apps import AppConfig


class StaffUnfoldConfig(AppConfig):
    name = "unfold"
    label = "unfold"

    def ready(self) -> None:
        from django.contrib import admin
        from django.contrib.admin import sites

        from apps.core.admin_site import StaffAdminSite

        site = StaffAdminSite()
        admin.site = site
        sites.site = site
