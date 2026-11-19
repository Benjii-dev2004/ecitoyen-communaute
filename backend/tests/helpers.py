"""Outils partagés des tests."""

from django.test import Client
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.users.models import User


def login_with_totp(client: Client, user: User) -> TOTPDevice:
    """Session du back-office déjà vérifiée par un appareil TOTP (AUTH-08)."""
    device = TOTPDevice.objects.create(user=user, name="Test", confirmed=True)
    client.force_login(user)
    session = client.session
    session[DEVICE_ID_SESSION_KEY] = device.persistent_id
    session.save()
    return device
