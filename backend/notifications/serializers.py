from rest_framework import serializers
from .models import (
    NotificationTrigger,
    NotificationTemplate,
    NotificationLog,
)


class NotificationTriggerSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationTrigger
        fields = "__all__"


class NotificationTemplateSerializer(serializers.ModelSerializer):
    trigger_name = serializers.CharField(
        source="trigger.name",
        read_only=True
    )

    class Meta:
        model = NotificationTemplate
        fields = "__all__"


class NotificationLogSerializer(serializers.ModelSerializer):
    trigger_name = serializers.CharField(
        source="trigger.name",
        read_only=True
    )

    class Meta:
        model = NotificationLog
        fields = "__all__"