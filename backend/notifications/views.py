import json
import os
import urllib.error
import urllib.request

from django.conf import settings

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from pywebpush import webpush, WebPushException

from .models import (
    NotificationTrigger,
    NotificationTemplate,
    NotificationLog,
    PushSubscription,
)

from .serializers import (
    NotificationTriggerSerializer,
    NotificationTemplateSerializer,
    NotificationLogSerializer,
)

from .services import send_whatsapp_message


# ============================================================
# NOTIFICATION TRIGGERS
# ============================================================

class NotificationTriggerViewSet(viewsets.ModelViewSet):
    queryset = NotificationTrigger.objects.all().order_by("id")
    serializer_class = NotificationTriggerSerializer
    permission_classes = [AllowAny]

    @action(detail=True, methods=["get"])
    def templates(self, request, pk=None):
        trigger = self.get_object()

        templates = NotificationTemplate.objects.filter(
            trigger=trigger
        ).order_by("id")

        serializer = NotificationTemplateSerializer(
            templates,
            many=True
        )

        return Response(serializer.data)


# ============================================================
# NOTIFICATION TEMPLATES
# ============================================================

class NotificationTemplateViewSet(viewsets.ModelViewSet):
    queryset = NotificationTemplate.objects.select_related(
        "trigger"
    ).all().order_by("id")

    serializer_class = NotificationTemplateSerializer
    permission_classes = [AllowAny]

    @action(
        detail=True,
        methods=["post"],
        url_path="test-send"
    )
    def test_send(self, request, pk=None):
        template = self.get_object()

        channel = template.channel
        title = template.title or template.trigger.name
        message = template.message or ""

        if not message.strip():
            return Response(
                {"detail": "Template message is empty."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # ====================================================
        # EMAIL TEST - RESEND
        # ====================================================

        if channel == "email":
            recipient = request.data.get("recipient", "").strip()

            if not recipient:
                return Response(
                    {"detail": "Please provide an email recipient."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            api_key = getattr(settings, "RESEND_API_KEY", "")
            from_email = getattr(settings, "RESEND_FROM_EMAIL", "")

            if not api_key or not from_email:
                return Response(
                    {
                        "detail": (
                            "Resend is not configured. Check "
                            "RESEND_API_KEY and RESEND_FROM_EMAIL."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            log = NotificationLog.objects.create(
                trigger=template.trigger,
                channel=channel,
                recipient=recipient,
                message=message,
                status="pending",
            )

            payload = {
                "from": from_email,
                "to": [recipient],
                "subject": (
                    template.subject
                    or title
                    or "Starclinch Notification"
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
                    timeout=30
                ) as response:
                    response_body = response.read().decode(
                        "utf-8",
                        errors="replace"
                    )

                log.status = "sent"
                log.error_message = ""
                log.save(update_fields=["status", "error_message"])

                try:
                    provider_response = json.loads(response_body)
                except json.JSONDecodeError:
                    provider_response = {"response": response_body}

                return Response({
                    "detail": "Test email sent successfully.",
                    "log": NotificationLogSerializer(log).data,
                    "provider_response": provider_response,
                })

            except urllib.error.HTTPError as error:
                error_body = error.read().decode(
                    "utf-8",
                    errors="replace"
                )

                log.status = "failed"
                log.error_message = error_body
                log.save(update_fields=["status", "error_message"])

                return Response(
                    {
                        "detail": "Email provider rejected the request.",
                        "error": error_body,
                        "log": NotificationLogSerializer(log).data,
                    },
                    status=status.HTTP_502_BAD_GATEWAY
                )

            except Exception as error:
                log.status = "failed"
                log.error_message = str(error)
                log.save(update_fields=["status", "error_message"])

                return Response(
                    {
                        "detail": "Email test failed.",
                        "error": str(error),
                        "log": NotificationLogSerializer(log).data,
                    },
                    status=status.HTTP_502_BAD_GATEWAY
                )

        # ====================================================
        # WHATSAPP TEST - TWILIO
        # ====================================================

        elif channel == "whatsapp":
            recipient = request.data.get("recipient", "").strip()

            if not recipient:
                return Response(
                    {
                        "detail": (
                            "Please provide a WhatsApp number "
                            "with country code."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            log = NotificationLog.objects.create(
                trigger=template.trigger,
                channel=channel,
                recipient=recipient,
                message=message,
                status="pending",
            )

            try:
                message_sid = send_whatsapp_message(
                    recipient=recipient,
                    message=message
                )

                log.status = "sent"
                log.error_message = ""
                log.save(update_fields=["status", "error_message"])

                return Response({
                    "detail": "Test WhatsApp message sent successfully.",
                    "log": NotificationLogSerializer(log).data,
                    "provider_response": {
                        "message_sid": message_sid
                    },
                })

            except Exception as error:
                log.status = "failed"
                log.error_message = str(error)
                log.save(update_fields=["status", "error_message"])

                return Response(
                    {
                        "detail": "WhatsApp test failed.",
                        "error": str(error),
                        "log": NotificationLogSerializer(log).data,
                    },
                    status=status.HTTP_502_BAD_GATEWAY
                )

        # ====================================================
        # WEB PUSH TEST
        # ====================================================

        elif channel == "web_push":
            subscriptions = PushSubscription.objects.all()

            if not subscriptions.exists():
                return Response(
                    {
                        "detail": (
                            "No browser subscriptions found. "
                            "Enable browser notifications first."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            private_key = getattr(
                settings,
                "VAPID_PRIVATE_KEY",
                ""
            )

            missing = []

            if not settings.VAPID_PUBLIC_KEY:
                missing.append("VAPID_PUBLIC_KEY")

            if not settings.VAPID_PRIVATE_KEY:
                missing.append("VAPID_PRIVATE_KEY")

            if not settings.VAPID_EMAIL:
                missing.append("VAPID_EMAIL")

            if missing:
                return Response(
                    {
                        "detail": "Web Push configuration is incomplete.",
                        "missing": missing,
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )            

            sent_count = 0
            failed_count = 0
            errors = []

            for subscription in subscriptions:
                log = NotificationLog.objects.create(
                    trigger=template.trigger,
                    channel=channel,
                    recipient=subscription.endpoint,
                    message=message,
                    status="pending",
                )

                subscription_info = {
                    "endpoint": subscription.endpoint,
                    "keys": {
                        "p256dh": subscription.p256dh,
                        "auth": subscription.auth,
                    },
                }

                payload = json.dumps({
                    "title": title,
                    "body": message,
                })

                try:
                    webpush(
                        subscription_info=subscription_info,
                        data=payload,
                        vapid_private_key=private_key,
                        vapid_claims={
                            "sub": settings.VAPID_EMAIL
                        },
                    )

                    log.status = "sent"
                    log.error_message = ""
                    log.save(update_fields=["status", "error_message"])

                    sent_count += 1

                except WebPushException as error:
                    error_message = str(error)

                    log.status = "failed"
                    log.error_message = error_message
                    log.save(update_fields=["status", "error_message"])

                    failed_count += 1
                    errors.append(error_message)

                    response = getattr(error, "response", None)

                    if response and response.status_code in [404, 410]:
                        subscription.delete()

                except Exception as error:
                    log.status = "failed"
                    log.error_message = str(error)
                    log.save(update_fields=["status", "error_message"])

                    failed_count += 1
                    errors.append(str(error))

            if sent_count == 0:
                return Response(
                    {
                        "detail": "Web Push test failed.",
                        "sent": sent_count,
                        "failed": failed_count,
                        "errors": errors,
                    },
                    status=status.HTTP_502_BAD_GATEWAY
                )

            return Response({
                "detail": "Web Push test completed.",
                "sent": sent_count,
                "failed": failed_count,
                "errors": errors,
            })

        # ====================================================
        # UNSUPPORTED CHANNEL
        # ====================================================

        return Response(
            {
                "detail": f"Unsupported notification channel: {channel}"
            },
            status=status.HTTP_400_BAD_REQUEST
        )


# ============================================================
# NOTIFICATION LOGS
# ============================================================

class NotificationLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = NotificationLog.objects.select_related(
        "trigger"
    ).all().order_by("-created_at")

    serializer_class = NotificationLogSerializer
    permission_classes = [AllowAny]


# ============================================================
# NOTIFICATION SETTINGS
# ============================================================

class NotificationSettingsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        whatsapp_configured = bool(
            getattr(settings, "TWILIO_ACCOUNT_SID", "")
            and getattr(settings, "TWILIO_AUTH_TOKEN", "")
            and getattr(settings, "TWILIO_WHATSAPP_FROM", "")
        )

        email_configured = bool(
            getattr(settings, "RESEND_API_KEY", "")
            and getattr(settings, "RESEND_FROM_EMAIL", "")
        )

        private_key = getattr(
            settings,
            "VAPID_PRIVATE_KEY",
            ""
        )

        web_push_configured = bool(
            getattr(settings, "VAPID_PUBLIC_KEY", "")
            and getattr(settings, "VAPID_EMAIL", "")
            and private_key
        )

        return Response({
            "whatsapp": {
                "configured": whatsapp_configured,
                "status": (
                    "Configured"
                    if whatsapp_configured
                    else "Configuration required"
                ),
            },
            "email": {
                "configured": email_configured,
                "status": (
                    "Configured"
                    if email_configured
                    else "Configuration required"
                ),
            },
            "web_push": {
                "configured": web_push_configured,
                "status": (
                    "Configured"
                    if web_push_configured
                    else "Configuration required"
                ),
            },
        })


# ============================================================
# WEB PUSH - GET PUBLIC VAPID KEY
# ============================================================

class VapidPublicKeyView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        public_key = getattr(settings, "VAPID_PUBLIC_KEY", "")

        if not public_key:
            return Response(
                {"detail": "VAPID public key is not configured."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return Response({
            "publicKey": public_key
        })


# ============================================================
# WEB PUSH - SAVE BROWSER SUBSCRIPTION
# ============================================================

class PushSubscriptionView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        subscription_data = request.data

        endpoint = subscription_data.get("endpoint")
        keys = subscription_data.get("keys", {})

        p256dh = keys.get("p256dh")
        auth = keys.get("auth")

        if not endpoint or not p256dh or not auth:
            return Response(
                {"detail": "Invalid browser push subscription."},
                status=status.HTTP_400_BAD_REQUEST
            )

        PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            defaults={
                "p256dh": p256dh,
                "auth": auth,
            }
        )

        return Response(
            {"detail": "Browser subscription saved successfully."},
            status=status.HTTP_201_CREATED
        )