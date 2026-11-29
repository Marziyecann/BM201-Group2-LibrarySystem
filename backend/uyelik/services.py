"""Uyelik servisleri: U-1 uye kaydi ve giris hesabi, U-2 duzenleme, U-3 elle askiya alma/aktiflestirme."""
import logging

from django.db import transaction

from config.api import IsKuraliHatasi
from kimlik import services as hesap
from kimlik.roles import UYE

from .models import Member

logger = logging.getLogger(__name__)


class UyelikHatasi(IsKuraliHatasi):
    pass


def email_kullanimda(email, exclude=None):
    return Member.objects.filter(email__iexact=email).exclude(pk=getattr(exclude, "pk", None)).exists()


@transaction.atomic
def uye_kaydet(*, name, email, phone="", categories=()):
    """U-1: Uye kaydi ve giris hesabi birlikte acilir. Dondurur: (uye, gecici_parola)."""
    if email_kullanimda(email):
        raise UyelikHatasi("Bu e-posta ile kayıtlı bir üye var.")
    member = Member.objects.create(name=name, email=email, phone=phone)
    member.categories.set(categories)
    return member, hesap_ac(member)


@transaction.atomic
def hesap_ac(member):
    """Giris hesabi olmayan uyeye (or. seed uyesi) hesap acar; kullanici adi e-postadir.
    Dondurur: gecici parola (yalnizca bir kez gosterilir)."""
    if member.user_id:
        raise UyelikHatasi("Üyenin zaten giriş hesabı var.")
    if not member.email:
        raise UyelikHatasi("Giriş hesabı için üyenin e-postası olmalı.")
    first, _, last = member.name.rpartition(" ")
    user, parola = hesap.hesap_olustur(
        username=member.email.lower(), role=UYE, email=member.email, first_name=first or last, last_name=last if first else "",
    )
    member.user = user
    member.save(update_fields=["user"])
    return parola


@transaction.atomic
def uye_guncelle(member, **fields):
    """U-2: Ad, e-posta, telefon, tur tercihleri. E-posta degisirse giris hesabi da guncellenir."""
    categories = fields.pop("categories", None)
    new_email = fields.get("email")
    if new_email is not None and new_email.lower() != member.email.lower():
        if email_kullanimda(new_email, exclude=member):
            raise UyelikHatasi("Bu e-posta ile kayıtlı başka bir üye var.")
        if member.user_id:
            user = member.user
            if type(user).objects.filter(username__iexact=new_email).exclude(pk=user.pk).exists():
                raise UyelikHatasi("Bu e-posta başka bir hesabın kullanıcı adı.")
            user.username, user.email = new_email.lower(), new_email
            user.save(update_fields=["username", "email"])
    for name, value in fields.items():
        setattr(member, name, value)
    member.save()
    if categories is not None:
        member.categories.set(categories)
    return member


def askiya_al(member):
    """U-3: Elle askiya alma. Neden "Elle" olur; boyle bir uye yalnizca elle aktiflesir (10.4).
    Borc nedeniyle askidaki uye elle de askiya alinirsa neden "Elle"ye doner: borc odense bile acilmaz."""
    if member.status == Member.Status.ASKIDA and member.suspension_reason == Member.SuspensionReason.ELLE:
        raise UyelikHatasi("Üye zaten elle askıya alınmış.")
    member.status, member.suspension_reason = Member.Status.ASKIDA, Member.SuspensionReason.ELLE
    member.save(update_fields=["status", "suspension_reason"])
    # shortcut: Audit log (Y-2, Marziye) gelince "uye durum degisikligi" oraya yazilacak (11).
    logger.info("Uye askiya alindi: %s", member.pk)
    return member


def aktiflestir(member):
    """U-3: Yalnizca elle askiya alinmis uye elle aktiflesir. Borc nedeniyle askidaki uye,
    borcu limitin altina inince otomatik aktiflesir (10.4, C-3 Taha)."""
    if member.status == Member.Status.AKTIF:
        raise UyelikHatasi("Üye zaten aktif.")
    if member.suspension_reason == Member.SuspensionReason.BORC:
        raise UyelikHatasi("Borç nedeniyle askıya alınan üye, borcu limitin altına inince otomatik aktifleşir.")
    member.status, member.suspension_reason = Member.Status.AKTIF, ""
    member.save(update_fields=["status", "suspension_reason"])
    logger.info("Uye aktiflestirildi: %s", member.pk)
    return member
