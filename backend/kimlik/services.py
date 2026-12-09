"""Hesap servisleri: giris hesabi acma (K-3, U-1), rol degistirme, parola degistirme (K-4)
ve e-postayla parola sifirlama (K-5).

Gecici parola yalnizca bir kez, hesabi acan personelin ekraninda gosterilir; sistemde
yalnizca hash'i saklanir. Uye ilk giriste parolasini degistirmek zorundadir (oneri raporu 9).
"""
import logging
import secrets

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from config.api import IsKuraliHatasi
from yonetim.services import audit_yaz

from .models import PasswordState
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
def hesap_olustur(*, username, role, email="", first_name="", last_name="", yapan=None):
    """Rolu verilmis yeni giris hesabi acar. Dondurur: (user, gecici_parola). yapan: hesabi acan personel (audit)."""
    if User.objects.filter(username__iexact=username).exists():
        raise HesapHatasi(f"“{username}” kullanıcı adı zaten kullanılıyor.")
    parola = gecici_parola()
    user = User(username=username, email=email, first_name=first_name, last_name=last_name)
    validate_password(parola, user)
    user.set_password(parola)
    user.save()
    PasswordState.objects.create(user=user, must_change=True)  # K-4: ilk giriste degistirilecek
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    audit_yaz("HESAP_ACILDI", "User", user.pk, user=yapan, detail=f"{username} ({role})")
    logger.info("Hesap acildi: %s (%s)", username, role)
    return user, parola


def rol_degistir(user, yeni_rol, yapan=None):
    """Personelin rolunu Admin <-> Kutuphaneci degistirir."""
    if yeni_rol not in STAFF_ROLES:
        raise HesapHatasi("Personel rolü Admin ya da Kütüphaneci olmalı.")
    user.groups.remove(*Group.objects.filter(name__in=STAFF_ROLES))
    user.groups.add(Group.objects.get_or_create(name=yeni_rol)[0])
    audit_yaz("ROL_DEGISTIRILDI", "User", user.pk, user=yapan, detail=f"{user.username} → {yeni_rol}")


# --------------------------------------------------------------------------- K-4
def parola_degismeli(user):
    """Gecici parolayla acilmis ve henuz degistirilmemis hesap mi?"""
    return PasswordState.objects.filter(user=user, must_change=True).exists()


def parola_ayarla(user, yeni):
    """Yeni parolayi Django dogrulayicilarindan (en az 8 karakter, yaygin ya da tamamen sayisal
    olamaz, kullanici bilgisine benzeyemez) gecirip kaydeder; zorunlu degistirme isareti kalkar."""
    try:
        validate_password(yeni, user)
    except ValidationError as e:
        raise HesapHatasi(" ".join(e.messages))
    user.set_password(yeni)
    user.save(update_fields=["password"])
    PasswordState.objects.update_or_create(user=user, defaults={"must_change": False, "changed_at": timezone.now()})


@transaction.atomic
def parola_degistir(user, eski, yeni):
    """K-4: Kullanici mevcut parolasini yazarak yenisini belirler."""
    if not user.check_password(eski):
        raise HesapHatasi("Mevcut parola hatalı.")
    if eski == yeni:
        raise HesapHatasi("Yeni parola mevcut paroladan farklı olmalı.")
    parola_ayarla(user, yeni)
    audit_yaz("PAROLA_DEGISTIRILDI", "User", user.pk, user=user, detail=user.username)
    logger.info("Parola degistirildi: %s", user.username)


# --------------------------------------------------------------------------- K-5
def sifirlama_baglantisi_gonder(email):
    """K-5: E-postaya bagli aktif hesap varsa tek kullanimlik sifirlama baglantisi gonderir.
    Hesap olsa da olmasa da ayni sonuc doner; boylece kayitli e-postalar disaridan anlasilamaz.
    Token Django'nun PasswordResetTokenGenerator'idir: parola degisince ve PASSWORD_RESET_TIMEOUT
    dolunca gecersiz olur, veritabaninda saklanmaz."""
    email = (email or "").strip()
    if not email:
        return
    for user in User.objects.filter(email__iexact=email, is_active=True):
        if not user.has_usable_password():
            continue
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        link = f"{settings.FRONTEND_URL}/parola-sifirla/{uid}/{token}"
        dakika = settings.PASSWORD_RESET_TIMEOUT // 60
        send_mail(
            "Kütüphane: parola sıfırlama",
            f"Merhaba {user.first_name or user.username},\n\n"
            f"Parolanızı sıfırlamak için aşağıdaki bağlantıyı açın ({dakika} dakika geçerlidir):\n{link}\n\n"
            "Bu isteği siz yapmadıysanız bu e-postayı yok sayabilirsiniz; parolanız değişmez.",
            None,
            [user.email],
        )
        audit_yaz("PAROLA_SIFIRLAMA_ISTENDI", "User", user.pk, detail=f"{user.username}: bağlantı e-postayla gönderildi")
        logger.info("Parola sifirlama baglantisi gonderildi: %s", user.username)


@transaction.atomic
def parolayi_sifirla(uid, token, yeni):
    """K-5: Baglantidaki uid ve token dogruysa yeni parolayi kaydeder."""
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        user = None
    if user is None or not default_token_generator.check_token(user, token):
        raise HesapHatasi("Sıfırlama bağlantısı geçersiz ya da süresi dolmuş. Yeni bağlantı isteyin.")
    parola_ayarla(user, yeni)
    audit_yaz("PAROLA_SIFIRLANDI", "User", user.pk, user=user, detail=f"{user.username}: e-posta bağlantısıyla")
    logger.info("Parola sifirlandi: %s", user.username)
    return user
