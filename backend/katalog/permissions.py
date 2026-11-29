"""Rol bazli yetki kimlik modulunde (K-2). Katalog ve rezervasyon modullerinin mevcut
import'lari bozulmasin diye ayni adlar buradan da veriliyor."""
from kimlik.permissions import IsStaffOrReadOnly  # noqa: F401
from kimlik.roles import STAFF_ROLES as STAFF_GROUPS  # noqa: F401
from kimlik.roles import is_staff_user  # noqa: F401
