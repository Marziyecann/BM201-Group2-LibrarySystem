"""Bildirim servis katmani: B-1 uygulama ici bildirim, B-2 e-posta bildirimi (console backend).

Diger modullerin cagirdigi arayuz (12.2): dogrudan cagri yerine bildirim.olaylar.yayinla(...).
Buradaki abone fonksiyonlar apps.BildirimConfig.ready() icinde olaylara kaydolur.
"""
import logging
from datetime import datetime

from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import Notification

logger = logging.getLogger(__name__)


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


def eposta_gonder(email, konu, mesaj):
    """B-2: gercek e-posta gonderilmez; Django console backend'i iletileri terminale yazar."""
    if not email:
        return False
    try:
        send_mail(konu, mesaj + "\n\nKütüphane Yönetim Sistemi", None, [email])
    except Exception:
        logger.exception("E-posta gonderilemedi: %s", email)
        return False
    return True


# --------------------------------------------------------------------------- olay aboneleri
def _tl(tutar):
    """Decimal("64.00") -> "64,00 TL" """
    return f"{tutar:.2f} TL".replace(".", ",")


def _tarih(d):
    if isinstance(d, datetime):
        d = timezone.localtime(d)
    return d.strftime("%d.%m.%Y")


def _bildir(member, tur, konu, mesaj):
    bildirim_olustur(member.user, tur, mesaj)
    eposta_gonder(member.email, konu, mesaj)


@transaction.atomic
def odunc_verildi(loan):
    mesaj = f"«{loan.copy.book.title}» size ödünç verildi. Son iade tarihi: {_tarih(loan.due_date)}."
    _bildir(loan.member, Notification.Type.ODUNC_VERILDI, f"Ödünç verildi: «{loan.copy.book.title}»", mesaj)


@transaction.atomic
def nusha_ayrildi(reservation):
    son = reservation.pickup_deadline
    ek = f" {_tarih(son)} tarihine kadar kütüphaneden alabilirsiniz." if son else ""
    mesaj = f"Rezervasyonunuz hazır: «{reservation.book.title}» sizin için ayrıldı.{ek}"
    _bildir(reservation.member, Notification.Type.NUSHA_AYRILDI, f"Rezervasyonunuz hazır: «{reservation.book.title}»", mesaj)


@transaction.atomic
def uye_askiya_alindi(member, borc, limit):
    mesaj = (
        f"Borcunuz ({_tl(borc)}) {_tl(limit)} limitine ulaştığı için üyeliğiniz askıya alındı. "
        "Borcunuzu ödediğinizde üyeliğiniz otomatik olarak yeniden açılır."
    )
    _bildir(member, Notification.Type.UYE_ASKIYA_ALINDI, "Üyeliğiniz askıya alındı", mesaj)


@transaction.atomic
def uye_aktiflesti(member):
    mesaj = "Borcunuz limitin altına indi; üyeliğiniz yeniden aktif."
    _bildir(member, Notification.Type.UYE_AKTIFLESTI, "Üyeliğiniz yeniden aktif", mesaj)
