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

from bildirim.olaylar import UYE_AKTIFLESTI, UYE_ASKIYA_ALINDI, yayinla
from config.api import IsKuraliHatasi
from odunc.models import Loan
from uyelik.models import Member
from yonetim.services import audit_yaz, ayar_decimal

from .models import Fine

logger = logging.getLogger(__name__)


# Tablo 9 degerleri Setting tablosundan (Y-1) okunur; Admin degistirince sonraki islemde gecerli olur.
def gunluk_gecikme_cezasi():
    return ayar_decimal("daily_late_fee")


def gecikme_cezasi_tavani():
    return ayar_decimal("max_late_fee")


def borc_limiti():
    return ayar_decimal("debt_limit")


def kayip_hasar_bedeli():
    return ayar_decimal("lost_or_damaged_fee")


class CezaHatasi(IsKuraliHatasi):
    pass


# --------------------------------------------------------------------------- C-1
def gecikme_tutari(loan, today=None, oranlar=None):
    """Gecikme gunu x gunluk ceza, odunc basina tavanla sinirli. Iade edilmisse iade gunune,
    edilmemisse bugune kadar sayilir; gecikme yoksa 0.
    oranlar: (gunluk, tavan); cok odunc icin hesaplanirken ayarlar bir kez okunsun diye."""
    end = loan.return_date or today or timezone.localdate()
    days = (end - loan.due_date).days
    if days <= 0:
        return Decimal(0)
    gunluk, tavan = oranlar or (gunluk_gecikme_cezasi(), gecikme_cezasi_tavani())
    return min(days * gunluk, tavan)


def biriken_gecikme(member, today=None):
    """Iade edilmemis geciken oduncterde bugune kadar biriken (henuz yazilmamis) gecikme cezasi."""
    today = today or timezone.localdate()
    loans = list(member.loans.overdue(today))
    if not loans:
        return Decimal(0)
    oranlar = (gunluk_gecikme_cezasi(), gecikme_cezasi_tavani())
    return sum((gecikme_tutari(loan, today, oranlar) for loan in loans), Decimal(0))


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
    bedel = kayip_hasar_bedeli()
    if bedel <= 0:  # Fine.amount > 0 kisiti; ayar 0 yapilmissa 500 yerine anlasilir hata
        raise CezaHatasi("Kayıp/hasar bedeli ayarı 0 TL; ceza yazılamaz. Ayarlardan bedeli güncelleyin.")
    fine = Fine.objects.create(loan=loan, type=fine_type, amount=bedel)
    borc_durumunu_guncelle(loan.member, today)
    return fine


# --------------------------------------------------------------------------- C-3
def borc_durumunu_guncelle(member, today=None):
    """Borc limite ulasan aktif uye "Borc" nedeniyle askiya alinir; borc limitin altina inince
    YALNIZCA askı nedeni "Borc" ise otomatik aktiflesir. "Elle" askiya alinan uyeye dokunulmaz (10.4).
    Durum degistiyse True doner. Degisiklik sistem tarafindan yapildigi icin audit kaydinda kullanici yoktur."""
    borc, limit = uye_borcu(member, today), borc_limiti()
    if member.status == Member.Status.AKTIF and borc >= limit:
        member.status, member.suspension_reason = Member.Status.ASKIDA, Member.SuspensionReason.BORC
        action, detail = "UYE_ASKIYA_ALINDI", f"{member.name}: Aktif → Askıda (borç {borc} TL ≥ limit {limit} TL)"
    elif (member.status == Member.Status.ASKIDA and member.suspension_reason == Member.SuspensionReason.BORC
          and borc < limit):
        member.status, member.suspension_reason = Member.Status.AKTIF, ""
        action, detail = "UYE_AKTIFLESTI", f"{member.name}: Askıda → Aktif (borç {borc} TL < limit {limit} TL)"
    else:
        return False
    member.save(update_fields=["status", "suspension_reason"])
    audit_yaz(action, "Member", member.pk, detail=detail)
    if member.status == Member.Status.ASKIDA:
        yayinla(UYE_ASKIYA_ALINDI, member=member, borc=borc, limit=limit)
    else:
        yayinla(UYE_AKTIFLESTI, member=member)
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
def tahsil_et(fine, today=None, user=None):
    """C-2: Odenmemis ceza Odendi olur (yalnizca kayit; cevrimici odeme yok)."""
    today = today or timezone.localdate()
    if not Fine.objects.filter(pk=fine.pk, status=Fine.Status.ODENMEDI).update(status=Fine.Status.ODENDI, paid_date=today):
        raise CezaHatasi("Bu ceza ödenmemiş durumda değil; zaten ödenmiş ya da iptal edilmiş.")
    fine.refresh_from_db()
    audit_yaz("CEZA_TAHSIL_EDILDI", "Fine", fine.pk, user=user,
              detail=f"{fine.loan.member.name} · {fine.get_type_display()} · {fine.amount} TL (ödünç #{fine.loan_id})")
    logger.info("Ceza tahsil edildi: ceza=%s tutar=%s", fine.pk, fine.amount)
    borc_durumunu_guncelle(fine.loan.member, today)
    return fine


@transaction.atomic
def iptal_et(fine, reason, today=None, user=None):
    """C-4: Yalnizca Admin, gerekce yazarak iptal eder (yetki view'da). Odenmis ceza iptal edilmez."""
    reason = (reason or "").strip()
    if not reason:
        raise CezaHatasi("İptal için gerekçe yazılmalı.")
    if not Fine.objects.filter(pk=fine.pk, status=Fine.Status.ODENMEDI).update(status=Fine.Status.IPTAL, cancel_reason=reason):
        raise CezaHatasi("Yalnızca ödenmemiş ceza iptal edilebilir.")
    fine.refresh_from_db()
    audit_yaz("CEZA_IPTAL_EDILDI", "Fine", fine.pk, user=user,
              detail=f"{fine.loan.member.name} · {fine.get_type_display()} · {fine.amount} TL · gerekçe: {reason}")
    logger.info("Ceza iptal edildi: ceza=%s gerekce=%s", fine.pk, reason)
    borc_durumunu_guncelle(fine.loan.member, today)
    return fine
