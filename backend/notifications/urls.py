from django.urls import path
from rest_framework.routers import DefaultRouter
from django.urls import path, include

from .views import (
    NotificationTriggerViewSet,
    NotificationTemplateViewSet,
    NotificationLogViewSet,
    NotificationSettingsView,
    VapidPublicKeyView,
    PushSubscriptionView,
)

router = DefaultRouter()

router.register(
    "triggers",
    NotificationTriggerViewSet,
    basename="trigger"
)

router.register(
    "templates",
    NotificationTemplateViewSet,
    basename="template"
)

router.register(
    "logs",
    NotificationLogViewSet,
    basename="notification-logs"
)

urlpatterns = router.urls

urlpatterns += [
    path(
        "settings/",
        NotificationSettingsView.as_view(),
        name="notification-settings"
    ),

    path(
        "vapid-public-key/",
        VapidPublicKeyView.as_view(),
        name="vapid-public-key"
    ),

    path(
        "push-subscription/",
        PushSubscriptionView.as_view(),
        name="push-subscription"
    ),

    path("api/auth/", include("notifications.auth_urls")),
]