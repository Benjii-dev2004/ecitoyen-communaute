"""AUTH-08 — associe une application d'authentification (TOTP) à un compte du staff.

La clé secrète s'affiche une seule fois dans ce terminal, jamais dans les journaux ni dans le
back-office. L'appareil n'est activé qu'après la saisie d'un premier code correct.
"""

from base64 import b32encode
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.users.models import User
from apps.users.phones import InvalidPhone, normalize_phone

MAX_TRIES = 3


class Command(BaseCommand):
    help = "Associe une application d'authentification (TOTP) à un compte du staff."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--phone", help="Téléphone du compte du staff, au format international."
        )
        parser.add_argument(
            "--reset", action="store_true", help="Remplace l'application déjà associée."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        raw = options["phone"] or input("Téléphone du compte du staff : ")
        try:
            phone = normalize_phone(raw)
        except InvalidPhone:
            raise CommandError("Numéro invalide.") from None
        user = User.objects.filter(phone=phone, is_staff=True).first()
        if user is None:
            raise CommandError("Aucun compte du staff avec ce numéro.")
        devices = TOTPDevice.objects.filter(user=user)
        if devices.filter(confirmed=True).exists() and not options["reset"]:
            raise CommandError(
                "Une application est déjà associée. Ajoutez --reset pour la remplacer."
            )
        devices.delete()
        device = TOTPDevice.objects.create(
            user=user, name="Application d'authentification", confirmed=False
        )
        key = b32encode(device.bin_key).decode()
        self.stdout.write(
            "Dans votre application d'authentification (Aegis, Google Authenticator…), ajoutez "
            "un compte avec cette clé :\n"
        )
        self.stdout.write(self.style.WARNING(f"  {key}\n"))
        self.stdout.write(f"Ou ouvrez ce lien sur le téléphone :\n  {device.config_url}\n")
        for _ in range(MAX_TRIES):
            code = input("Code à 6 chiffres affiché par l'application : ").strip()
            if device.verify_token(code):
                device.confirmed = True
                device.save(update_fields=["confirmed"])
                self.stdout.write(self.style.SUCCESS("Double authentification activée."))
                return
            self.stdout.write(self.style.ERROR("Code incorrect."))
        device.delete()
        raise CommandError("Trop d'essais : rien n'a été activé. Relancez la commande.")
