
import json
import urllib.error
import urllib.request

from django.conf import settings

from pywebpush import webpush, WebPushException

from .models import (
    NotificationTrigger,
    NotificationTemplate,
    NotificationLog,
    PushSubscription,
)

from .services import send_whatsapp_message


def get_user_phone(user):
    """
    Try common phone-number field names.
    Adjust this helper if your user model stores phone elsewhere.
    """
    possible_fields = [
        "phone",
        "phone_number",
        "mobile",
        "mobile_number",
    ]

    for field in possible_fields:
        value = getattr(user, field, "")
        if value:
            return str(value).strip()

    try:
        profile = user.profile

        for field in possible_fields:
            value = getattr(profile, field, "")
            if value:
                return str(value).strip()

    except Exception:
        pass

    return ""


def format_notification_message(template, user, event_name):
    """
    Replace simple template variables with user information.
    """
    message = template.message or ""

    replacements = {
        "{user}": getattr(user, "username", ""),
        "{email}": getattr(user, "email", ""),
        "{event}": event_name.title(),
    }

    for key, value in replacements.items():
        message = message.replace(key, str(value))

    return message


def create_notification_log(
    user,
    template,
    recipient,
    message,
):
    return NotificationLog.objects.create(
        user=user,
        trigger=template.trigger,
        channel=template.channel,
        recipient=recipient,
        message=message,
        status="pending",
    )


def send_event_email(user, template, message, event_name):
    recipient = getattr(user, "email", "")

    if not recipient:
        log = create_notification_log(
            user,
            template,
            "No email address",
            message,
        )
        log.status = "failed"
        log.error_message = "User does not have an email address."
        log.save()
        return

    log = create_notification_log(
        user,
        template,
        recipient,
        message,
    )

    api_key = getattr(settings, "RESEND_API_KEY", "")
    from_email = getattr(settings, "RESEND_FROM_EMAIL", "")

    if not api_key or not from_email:
        log.status = "failed"
        log.error_message = "Resend is not configured."
        log.save()
        return

    payload = {
        "from": from_email,
        "to": [recipient],
        "subject": (
            template.subject
            or template.title
            or f"{event_name.title()} Notification"
        ),
        "text": message,
    }

    email_request = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "StarclinchNotificationSystem/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            email_request,
            timeout=30,
        ) as response:
            response.read()

        log.status = "sent"
        log.error_message = ""

    except urllib.error.HTTPError as error:
        log.status = "failed"
        log.error_message = error.read().decode(
            "utf-8",
            errors="replace",
        )

    except Exception as error:
        log.status = "failed"
        log.error_message = str(error)

    log.save()


def send_event_whatsapp(user, template, message):
    recipient = get_user_phone(user)

    if not recipient:
        log = create_notification_log(
            user,
            template,
            "No WhatsApp number",
            message,
        )
        log.status = "failed"
        log.error_message = (
            "User phone number was not found. "
            "Add a phone field or update get_user_phone()."
        )
        log.save()
        return

    log = create_notification_log(
        user,
        template,
        recipient,
        message,
    )

    try:
        send_whatsapp_message(
            recipient=recipient,
            message=message,
        )

        log.status = "sent"
        log.error_message = ""

    except Exception as error:
        log.status = "failed"
        log.error_message = str(error)

    log.save()


def send_event_web_push(user, template, message):
    subscriptions = PushSubscription.objects.all()

    if not subscriptions.exists():
        log = create_notification_log(
            user,
            template,
            "No browser subscription",
            message,
        )
        log.status = "failed"
        log.error_message = (
            "No browser push subscription is saved."
        )
        log.save()
        return

    private_key_path = getattr(
        settings,
        "VAPID_PRIVATE_KEY_PATH",
        "",
    )

    public_key = getattr(settings, "VAPID_PUBLIC_KEY", "")
    vapid_email = getattr(settings, "VAPID_EMAIL", "")

    if not (
        public_key
        and vapid_email
        and private_key_path
    ):
        log = create_notification_log(
            user,
            template,
            "Web Push configuration",
            message,
        )
        log.status = "failed"
        log.error_message = "VAPID settings are incomplete."
        log.save()
        return

    payload = json.dumps({
        "title": template.title or template.trigger.name,
        "body": message,
    })

    for subscription in subscriptions:
        log = create_notification_log(
            user,
            template,
            subscription.endpoint,
            message,
        )

        subscription_info = {
            "endpoint": subscription.endpoint,
            "keys": {
                "p256dh": subscription.p256dh,
                "auth": subscription.auth,
            },
        }

        try:
            webpush(
                subscription_info=subscription_info,
                data=payload,
                vapid_private_key=private_key_path,
                vapid_claims={
                    "sub": vapid_email,
                },
            )

            log.status = "sent"
            log.error_message = ""

        except WebPushException as error:
            log.status = "failed"
            log.error_message = str(error)

            response = getattr(error, "response", None)

            if response and response.status_code in [404, 410]:
                subscription.delete()

        except Exception as error:
            log.status = "failed"
            log.error_message = str(error)

        log.save()


def dispatch_auth_notification(user, event_name):
    """
    Send enabled templates for Login or Logout.
    event_name must be 'login' or 'logout'.
    """
    if not user or not getattr(user, "is_authenticated", False):
        return

    trigger = NotificationTrigger.objects.filter(
        slug__iexact=event_name,
        is_active=True,
    ).first()

    if not trigger:
        return

    templates = NotificationTemplate.objects.filter(
        trigger=trigger,
        is_enabled=True,
    )

    for template in templates:
        message = format_notification_message(
            template,
            user,
            event_name,
        )

        if template.channel == "email":
            send_event_email(
                user,
                template,
                message,
                event_name,
            )

        elif template.channel == "whatsapp":
            send_event_whatsapp(
                user,
                template,
                message,
            )

        elif template.channel == "web_push":
            send_event_web_push(
                user,
                template,
                message,
            )
