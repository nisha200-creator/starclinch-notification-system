
from django.contrib import admin

from .models import (
    NotificationTrigger,
    NotificationTemplate,
    NotificationLog,
    UserProfile,
    PushSubscription,
)


admin.site.register(UserProfile)


@admin.register(NotificationTrigger)
class NotificationTriggerAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = (
        "trigger",
        "channel",
        "is_enabled",
        "updated_at",
    )
    list_filter = ("channel", "is_enabled")


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = (
        "trigger",
        "channel",
        "recipient",
        "status",
        "created_at",
    )
    list_filter = ("channel", "status")


@admin.register(PushSubscription)
class PushSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("id", "endpoint_preview", "created_at")
    search_fields = ("endpoint",)
    readonly_fields = ("endpoint", "p256dh", "auth", "created_at")

    @admin.display(description="Endpoint")
    def endpoint_preview(self, obj):
        return obj.endpoint[:80] + "..."
