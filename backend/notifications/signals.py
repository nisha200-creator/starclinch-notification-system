
import logging

from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
)
from django.dispatch import receiver

from .event_dispatcher import dispatch_auth_notification


logger = logging.getLogger(__name__)


@receiver(user_logged_in)
def handle_user_login(sender, request, user, **kwargs):
    try:
        dispatch_auth_notification(
            user=user,
            event_name="login",
        )
    except Exception:
        logger.exception(
            "Failed to dispatch Login notification."
        )


@receiver(user_logged_out)
def handle_user_logout(sender, request, user, **kwargs):
    if user is None:
        return

    try:
        dispatch_auth_notification(
            user=user,
            event_name="logout",
        )
    except Exception:
        logger.exception(
            "Failed to dispatch Logout notification."
        )
