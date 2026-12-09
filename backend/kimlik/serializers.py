from django.contrib.auth.models import User
from rest_framework import serializers

from . import services
from .roles import ADMIN, STAFF_ROLES, roles_of


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


class MeSerializer(serializers.ModelSerializer):
    """Arayuzun oturumdaki kullanici icin bildigi her sey: rolleri ve (varsa) uye kaydi."""

    roles = serializers.SerializerMethodField()
    member = serializers.SerializerMethodField()
    must_change_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "roles", "member", "must_change_password"]

    def get_roles(self, user):
        return roles_of(user)

    def get_member(self, user):
        member = getattr(user, "member", None)
        if member is None:
            return None
        return {"id": member.id, "name": member.name, "status": member.status}

    def get_must_change_password(self, user):
        """K-4: true ise arayuz kullaniciyi parola degistirme ekranina goturur."""
        return services.parola_degismeli(user)


class StaffSerializer(serializers.ModelSerializer):
    """K-3 personel hesabi. Parola hicbir zaman donmez; yalnizca olusturmada gecici parola doner."""

    role = serializers.ChoiceField(choices=STAFF_ROLES, write_only=True)  # okurken to_representation ekler

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "role", "is_active", "last_login", "date_joined"]
        read_only_fields = ["last_login", "date_joined"]

    def to_representation(self, user):
        data = super().to_representation(user)
        roles = roles_of(user)
        data["role"] = ADMIN if ADMIN in roles else (roles[0] if roles else None)
        return data


class PasswordChangeSerializer(serializers.Serializer):
    """K-4. Kurallar (mevcut parola, dogrulayicilar) servis katmanindadir."""

    old_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(trim_whitespace=False)
