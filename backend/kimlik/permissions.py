"""Rol bazli yetki siniflari (K-2). Butun moduller bunlari kullanir."""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from .roles import is_admin, is_staff_user


class IsAdmin(BasePermission):
    message = "Bu işlem için Admin yetkisi gerekir."

    def has_permission(self, request, view):
        return is_admin(request.user)


class IsStaff(BasePermission):
    """Admin veya Kutuphaneci."""

    message = "Bu işlem için personel (Admin veya Kütüphaneci) yetkisi gerekir."

    def has_permission(self, request, view):
        return is_staff_user(request.user)


class IsStaffOrReadOnly(BasePermission):
    """Okuma: giris yapmis herkes. Yazma: Admin ve Kutuphaneci."""

    message = IsStaff.message

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.method in SAFE_METHODS or is_staff_user(request.user)
