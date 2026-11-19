"""B17 — les connexions du staff au back-office sont inscrites au journal d'audit."""

import logging
from typing import Any

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.http import HttpRequest

from apps.audit import services as audit
from apps.core.ratelimit import client_ip
from apps.users.models import User

logger = logging.getLogger(__name__)


@receiver(user_logged_in)
def audit_staff_login(sender: Any, request: HttpRequest | None, user: User, **kwargs: Any) -> None:
    if not user.is_staff:
        return
    ip = client_ip(request.META) if request is not None else None
    audit.record(
        "staff.login",
        "users.User",
        str(user.pk),
        actor_id=user.pk,
        after={"twoFactor": bool(getattr(user, "otp_device", None))},
        ip=ip if ip and ip != "unknown" else None,
    )
    logger.info("staff.login")
