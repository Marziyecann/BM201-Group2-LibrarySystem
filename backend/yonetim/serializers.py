from rest_framework import serializers

from .models import AuditLog


class SettingItemSerializer(serializers.Serializer):
    key = serializers.CharField(read_only=True)
    label = serializers.CharField(read_only=True)
    unit = serializers.CharField(read_only=True)
    value_type = serializers.CharField(read_only=True)
    default = serializers.CharField(read_only=True)
    value = serializers.CharField()


class AuditLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = ["id", "user", "username", "action", "entity", "entity_id", "detail", "timestamp"]
        read_only_fields = fields
