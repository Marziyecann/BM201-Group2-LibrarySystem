from rest_framework import serializers

from .models import Member


class MemberSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    suspension_reason_display = serializers.CharField(source="get_suspension_reason_display", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True, default=None)

    class Meta:
        model = Member
        fields = [
            "id", "name", "email", "phone", "categories", "status", "status_display",
            "suspension_reason", "suspension_reason_display", "join_date", "username",
        ]
        # Durum yalnizca askiya alma / aktiflestirme islemleriyle degisir (U-3, C-3).
        read_only_fields = ["status", "suspension_reason", "join_date"]

    def validate(self, attrs):
        if self.instance is None and not attrs.get("email"):
            raise serializers.ValidationError({"email": "Giriş hesabı için e-posta zorunlu."})
        return attrs
