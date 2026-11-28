


from django.contrib import admin
from .models import (
    NotificationTrigger,
    NotificationTemplate,
    NotificationLog,
)



from .models import UserProfile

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


from .models import PushSubscription

admin.site.register(PushSubscription)