"""Hesap servisleri: giris hesabi acma (K-3, U-1) ve rol degistirme.

Gecici parola yalnizca bir kez, hesabi acan personelin ekraninda gosterilir; sistemde
yalnizca hash'i saklanir (oneri raporu 9). Ilk giriste degistirme zorunlulugu K-4 (3. hafta).
"""
import logging
import secrets

from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from config.api import IsKuraliHatasi

from .roles import STAFF_ROLES

logger = logging.getLogger(__name__)

# Karistirilabilen karakterler (0/O, 1/l/I) yok; parola kutuphanede elden verilir.
_ALPHABET = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class HesapHatasi(IsKuraliHatasi):
    pass


def gecici_parola(length=10):
    while True:
        parola = "".join(secrets.choice(_ALPHABET) for _ in range(length))
        if any(c.isdigit() for c in parola) and any(c.isalpha() for c in parola):
            return parola


@transaction.atomic
def hesap_olustur(*, username, role, email="", first_name="", last_name=""):
    """Rolu verilmis yeni giris hesabi acar. Dondurur: (user, gecici_parola)."""
    if User.objects.filter(username__iexact=username).exists():
        raise HesapHatasi(f"“{username}” kullanıcı adı zaten kullanılıyor.")
    parola = gecici_parola()
    user = User(username=username, email=email, first_name=first_name, last_name=last_name)
    validate_password(parola, user)
    user.set_password(parola)
    user.save()
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    # shortcut: Audit log (Y-2, Marziye) gelince "personel/uye hesabi acildi" oraya yazilacak (11).
    logger.info("Hesap acildi: %s (%s)", username, role)
    return user, parola


def rol_degistir(user, yeni_rol):
    """Personelin rolunu Admin <-> Kutuphaneci degistirir."""
    if yeni_rol not in STAFF_ROLES:
        raise HesapHatasi("Personel rolü Admin ya da Kütüphaneci olmalı.")
    user.groups.remove(*Group.objects.filter(name__in=STAFF_ROLES))
    user.groups.add(Group.objects.get_or_create(name=yeni_rol)[0])
