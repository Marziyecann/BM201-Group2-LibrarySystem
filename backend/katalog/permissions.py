from rest_framework.permissions import SAFE_METHODS, BasePermission

STAFF_GROUPS = ("Admin", "Kütüphaneci")


def is_staff_user(user):
    return user.is_superuser or user.groups.filter(name__in=STAFF_GROUPS).exists()


class IsStaffOrReadOnly(BasePermission):
    """Okuma: giris yapmis herkes. Yazma: Admin ve Kutuphaneci.
    shortcut: K-2 rol sistemi (Guray) gelince onun yetki sinifiyla degistirilecek."""

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.method in SAFE_METHODS or is_staff_user(request.user)
