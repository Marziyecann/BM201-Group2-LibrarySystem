"""Roller (K-2). Rol = Django grubu (oneri raporu 9: Group tablosu, User ile N-N).

Superuser (createsuperuser ile acilan ilk hesap) Admin sayilir.
"""
ADMIN, KUTUPHANECI, UYE = "Admin", "Kütüphaneci", "Üye"
ROLES = (ADMIN, KUTUPHANECI, UYE)
STAFF_ROLES = (ADMIN, KUTUPHANECI)


def roles_of(user):
    """Kullanicinin rolleri, ROLES sirasiyla."""
    if not user.is_authenticated:
        return []
    names = set(user.groups.values_list("name", flat=True))
    if user.is_superuser:
        names.add(ADMIN)
    return [r for r in ROLES if r in names]


def has_role(user, *roles):
    if not user.is_authenticated:
        return False
    return (user.is_superuser and ADMIN in roles) or user.groups.filter(name__in=roles).exists()


def is_admin(user):
    return has_role(user, ADMIN)


def is_staff_user(user):
    return has_role(user, *STAFF_ROLES)


def own_records(queryset, user, member_field="member"):
    """Kayit seviyesinde yetki (oneri raporu 11): uye yalnizca kendi kayitlarini gorur,
    baskasininkine erisirse kayit sorguya hic girmedigi icin 404 alir. Personel hepsini gorur."""
    if is_staff_user(user):
        return queryset
    return queryset.filter(**{f"{member_field}__user": user})
