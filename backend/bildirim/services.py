"""Bildirim servis katmani: B-1 uygulama ici bildirim.

Diger modullerin cagirdigi arayuz (12.2): dogrudan cagri yerine bildirim.olaylar.yayinla(...).
Buradaki abone fonksiyonlar apps.BildirimConfig.ready() icinde olaylara kaydolur.
"""
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from .models import Notification


def bildirim_olustur(user, tur, mesaj):
    """Hesabi olmayan (yalnizca kutuphanede kaydi olan) uyeye bildirim yazilmaz; None doner."""
    if user is None:
        return None
    return Notification.objects.create(user=user, type=tur, message=mesaj[:500])


def okundu_isaretle(notification):
    Notification.objects.filter(pk=notification.pk).update(is_read=True)
    notification.is_read = True
    return notification


def hepsini_okundu_isaretle(user):
    return Notification.objects.filter(user=user, is_read=False).update(is_read=True)


def okunmamis_sayisi(user):
    return Notification.objects.filter(user=user, is_read=False).count()


# --------------------------------------------------------------------------- olay aboneleri
def _tl(tutar):
    """Decimal("64.00") -> "64,00 TL" """
    return f"{tutar:.2f} TL".replace(".", ",")


def _tarih(d):
    if isinstance(d, datetime):
        d = timezone.localtime(d)
    return d.strftime("%d.%m.%Y")


@transaction.atomic
def odunc_verildi(loan):
    bildirim_olustur(
        loan.member.user, Notification.Type.ODUNC_VERILDI,
        f"«{loan.copy.book.title}» size ödünç verildi. Son iade tarihi: {_tarih(loan.due_date)}.",
    )


@transaction.atomic
def nusha_ayrildi(reservation):
    son = reservation.pickup_deadline
    ek = f" {_tarih(son)} tarihine kadar kütüphaneden alabilirsiniz." if son else ""
    bildirim_olustur(
        reservation.member.user, Notification.Type.NUSHA_AYRILDI,
        f"Rezervasyonunuz hazır: «{reservation.book.title}» sizin için ayrıldı.{ek}",
    )


@transaction.atomic
def uye_askiya_alindi(member, borc, limit):
    bildirim_olustur(
        member.user, Notification.Type.UYE_ASKIYA_ALINDI,
        f"Borcunuz ({_tl(borc)}) {_tl(limit)} limitine ulaştığı için üyeliğiniz askıya alındı. "
        "Borcunuzu ödediğinizde üyeliğiniz otomatik olarak yeniden açılır.",
    )


@transaction.atomic
def uye_aktiflesti(member):
    bildirim_olustur(
        member.user, Notification.Type.UYE_AKTIFLESTI,
        "Borcunuz limitin altına indi; üyeliğiniz yeniden aktif.",
    )
