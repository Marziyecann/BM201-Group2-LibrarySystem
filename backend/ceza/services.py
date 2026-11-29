"""Ceza servis katmani: C-1 gecikme cezasi ve borc, C-2 tahsilat, C-3 borc limitinde askiya alma,
C-4 gerekceli iptal (oneri raporu 10.1, 10.3, 10.4).

Diger modullerin cagirdigi arayuz (12.2):
- gecikme_cezasi_olustur(odunc): iade servisi (O-2, Guray), iade transaction'i icinde cagirir.
- uye_borcu(uye): odunc verme servisinin 3. kontrolu (O-1, Guray).
- kayip_hasar_cezasi_olustur(odunc, tur): kayip/hasar islemleri (N-3, Marziye).
- borc_durumunu_guncelle(uye): borc degisen her islemden sonra askiya alma/aktiflestirme.
"""
import logging
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from config.api import IsKuraliHatasi
from odunc.models import Loan
from uyelik.models import Member

from .models import Fine

logger = logging.getLogger(__name__)

# Tablo 9. shortcut: Ayarlar ekrani (Y-1, Marziye) gelince Setting tablosundan okunacak.
GUNLUK_GECIKME_CEZASI = Decimal("2")
GECIKME_CEZASI_TAVANI = Decimal("60")
BORC_LIMITI = Decimal("50")
KAYIP_HASAR_BEDELI = Decimal("200")


class CezaHatasi(IsKuraliHatasi):
    pass


# --------------------------------------------------------------------------- C-1
def gecikme_tutari(loan, today=None):
    """Gecikme gunu x gunluk ceza, odunc basina tavanla sinirli. Iade edilmisse iade gunune,
    edilmemisse bugune kadar sayilir; gecikme yoksa 0."""
    end = loan.return_date or today or timezone.localdate()
    days = (end - loan.due_date).days
    if days <= 0:
        return Decimal(0)
    return min(days * GUNLUK_GECIKME_CEZASI, GECIKME_CEZASI_TAVANI)


def biriken_gecikme(member, today=None):
    """Iade edilmemis geciken oduncterde bugune kadar biriken (henuz yazilmamis) gecikme cezasi."""
    today = today or timezone.localdate()
    return sum((gecikme_tutari(loan, today) for loan in member.loans.overdue(today)), Decimal(0))


def odenmemis_ceza(member):
    total = Fine.objects.filter(loan__member=member, status=Fine.Status.ODENMEDI).aggregate(t=Sum("amount"))["t"]
    return total or Decimal(0)


def uye_borcu(member, today=None):
    """Borc = odenmemis cezalar + iade edilmemis geciken oduncterde biriken gecikme cezasi (10.1).
    Boylece kitabi hic iade etmeyen uyenin borcu da gorunur."""
    return odenmemis_ceza(member) + biriken_gecikme(member, today)


@transaction.atomic
def gecikme_cezasi_olustur(loan, today=None):
    """Iade edilen ya da kayip sayilan geciken odunc icin tavanli gecikme cezasi yazar.
    Gecikme yoksa ya da cezasi zaten yazilmissa None doner."""
    amount = gecikme_tutari(loan, today)
    if amount == 0:
        return None
    try:
        with transaction.atomic():
            fine = Fine.objects.create(loan=loan, type=Fine.Type.GECIKME, amount=amount)
    except IntegrityError:  # odunc basina tek gecikme cezasi kisiti
        return None
    logger.info("Gecikme cezasi: odunc=%s tutar=%s", loan.pk, amount)
    borc_durumunu_guncelle(loan.member, today)
    return fine


@transaction.atomic
def kayip_hasar_cezasi_olustur(loan, fine_type, today=None):
    """N-3 icin: kayip ya da hasarli nusha bedeli ayri bir ceza kaydi olarak yazilir (10.3)."""
    if fine_type not in (Fine.Type.KAYIP, Fine.Type.HASAR):
        raise CezaHatasi("Tür Kayıp ya da Hasar olmalı.")
    fine = Fine.objects.create(loan=loan, type=fine_type, amount=KAYIP_HASAR_BEDELI)
    borc_durumunu_guncelle(loan.member, today)
    return fine


# --------------------------------------------------------------------------- C-3
def borc_durumunu_guncelle(member, today=None):
    """Borc limite ulasan aktif uye "Borc" nedeniyle askiya alinir; borc limitin altina inince
    YALNIZCA askı nedeni "Borc" ise otomatik aktiflesir. "Elle" askiya alinan uyeye dokunulmaz (10.4).
    Durum degistiyse True doner."""
    borc = uye_borcu(member, today)
    if member.status == Member.Status.AKTIF and borc >= BORC_LIMITI:
        member.status, member.suspension_reason = Member.Status.ASKIDA, Member.SuspensionReason.BORC
    elif (member.status == Member.Status.ASKIDA and member.suspension_reason == Member.SuspensionReason.BORC
          and borc < BORC_LIMITI):
        member.status, member.suspension_reason = Member.Status.AKTIF, ""
    else:
        return False
    member.save(update_fields=["status", "suspension_reason"])
    # shortcut: Audit log (Y-2, Marziye) ve bildirim (B-1) gelince "uye durum degisikligi" yayinlanacak.
    logger.info("Uye durumu borc nedeniyle degisti: uye=%s durum=%s borc=%s", member.pk, member.status, borc)
    return True


def askidaki_durumlari_guncelle(today=None):
    """Gece komutu (update_suspensions): geciken oduncte biriken ceza her gun arttigi icin
    borcu limite ulasan uyeler askiya alinir, borcu dusenler aktiflesir. Degisen uye sayisini dondurur."""
    today = today or timezone.localdate()
    adaylar = (
        Member.objects.filter(loans__in=Loan.objects.overdue(today))
        | Member.objects.filter(loans__fines__status=Fine.Status.ODENMEDI)
        | Member.objects.filter(status=Member.Status.ASKIDA, suspension_reason=Member.SuspensionReason.BORC)
    ).distinct()
    return sum(borc_durumunu_guncelle(m, today) for m in adaylar)


# --------------------------------------------------------------------------- C-2, C-4
@transaction.atomic
def tahsil_et(fine, today=None):
    """C-2: Odenmemis ceza Odendi olur (yalnizca kayit; cevrimici odeme yok)."""
    today = today or timezone.localdate()
    if not Fine.objects.filter(pk=fine.pk, status=Fine.Status.ODENMEDI).update(status=Fine.Status.ODENDI, paid_date=today):
        raise CezaHatasi("Bu ceza ödenmemiş durumda değil; zaten ödenmiş ya da iptal edilmiş.")
    fine.refresh_from_db()
    # shortcut: Audit log (Y-2, Marziye) gelince "ceza tahsil edildi" yazilacak (11).
    logger.info("Ceza tahsil edildi: ceza=%s tutar=%s", fine.pk, fine.amount)
    borc_durumunu_guncelle(fine.loan.member, today)
    return fine


@transaction.atomic
def iptal_et(fine, reason, today=None):
    """C-4: Yalnizca Admin, gerekce yazarak iptal eder (yetki view'da). Odenmis ceza iptal edilmez."""
    reason = (reason or "").strip()
    if not reason:
        raise CezaHatasi("İptal için gerekçe yazılmalı.")
    if not Fine.objects.filter(pk=fine.pk, status=Fine.Status.ODENMEDI).update(status=Fine.Status.IPTAL, cancel_reason=reason):
        raise CezaHatasi("Yalnızca ödenmemiş ceza iptal edilebilir.")
    fine.refresh_from_db()
    # shortcut: Audit log (Y-2, Marziye) gelince "ceza iptal edildi" yazilacak (11).
    logger.info("Ceza iptal edildi: ceza=%s gerekce=%s", fine.pk, reason)
    borc_durumunu_guncelle(fine.loan.member, today)
    return fine
