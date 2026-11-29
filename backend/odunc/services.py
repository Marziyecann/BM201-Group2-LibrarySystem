"""Odunc servisleri: O-1 odunc verme, O-2 iade alma, O-3 sure uzatma (oneri raporu 10.2, 10.3).

Diger modullerle yalnizca su fonksiyonlar uzerinden konusulur (12.2):
- katalog.services.durum_degistir: nusha durumunu kosullu gunceller (10.6, Marziye)
- rezervasyon.services.tamamla / siradakine_ayir: ayrilmis nusha ve iade sirasi (R-2, Marziye)
- ceza: borc ve gecikme cezasi (C-1, Taha) henuz yok; asagidaki iki fonksiyon onun yerini tutar.
"""
import logging
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from config.api import IsKuraliHatasi
from katalog import services as nusha
from katalog.models import Copy
from rezervasyon import services as rezervasyon
from rezervasyon.models import Reservation
from uyelik.models import Member

from .models import LOAN_PERIOD_DAYS, Loan

logger = logging.getLogger(__name__)

# Tablo 9. shortcut: Ayarlar ekrani (Y-1, Marziye) gelince Setting tablosundan okunacak.
MAX_ACTIVE_LOANS = 5
MAX_RENEWALS = 1
RENEW_DAYS = 14
DEBT_LIMIT = Decimal(50)


class OduncHatasi(IsKuraliHatasi):
    pass


def uye_borcu(member):
    """Odenmemis cezalar + geciken oduncte biriken gecikme cezasi (10.1).
    shortcut: Ceza modulu (C-1, Taha) gelince onun borc fonksiyonu cagrilacak. Simdilik 0:
    geciken oduncu olan uye zaten 2. kontrolde reddedildigi icin eksik kalan yalnizca odenmemis cezalar."""
    return Decimal(0)


def gecikme_cezasi_olustur(loan):
    """shortcut: Ceza modulu (C-1, Taha) gelince ceza.gecikme_cezasi_olustur(odunc) cagrilacak (12.2)."""


@transaction.atomic
def odunc_ver(member, copy, today=None):
    """O-1: Bes kontrol sirayla yapilir; biri bile tutmazsa OduncHatasi (10.2)."""
    today = today or timezone.localdate()
    copy.refresh_from_db(fields=["status"])
    if member.status != Member.Status.AKTIF:
        raise OduncHatasi("Askıdaki üye ödünç alamaz.")
    if member.loans.overdue(today).exists():
        raise OduncHatasi("Üyenin geciken ödüncü var; önce iade edilmeli.")
    if (borc := uye_borcu(member)) >= DEBT_LIMIT:
        raise OduncHatasi(f"Üyenin borcu ({borc} TL) {DEBT_LIMIT} TL limitine ulaştı.")
    if member.loans.active().count() >= MAX_ACTIVE_LOANS:
        raise OduncHatasi(f"Üye aynı anda en fazla {MAX_ACTIVE_LOANS} kitap ödünç alabilir.")
    if not copy.book.is_active:
        raise OduncHatasi("Hizmet dışı kitap ödünç verilemez.")
    # 5. kontrol: nusha Musait ya da rezervasyonla bu uyeye Ayrildi olmali.
    if copy.status == Copy.Status.AYRILDI:
        if not rezervasyon.tamamla(copy, member):
            raise OduncHatasi("Bu nüsha başka bir üyenin rezervasyonu için ayrılmış.")
        beklenen = [Copy.Status.AYRILDI]
    else:
        beklenen = [Copy.Status.MUSAIT]
    try:
        # Kosullu guncelleme: baska bir kutuphaneci ayni anda verdiyse burada reddedilir (10.6).
        nusha.durum_degistir(copy, beklenen, Copy.Status.ODUNCTE)
    except nusha.DurumHatasi:
        raise OduncHatasi(f"{copy.barcode} nüshası şu an ödünç verilemez ({copy.get_status_display()}).")
    try:
        with transaction.atomic():
            loan = Loan.objects.create(copy=copy, member=member, loan_date=today,
                                       due_date=today + timedelta(days=LOAN_PERIOD_DAYS))
    except IntegrityError:  # ikinci guvence: nusha basina tek aktif odunc kisiti
        raise OduncHatasi(f"{copy.barcode} nüshası zaten ödünçte.")
    # shortcut: Olay yayincisi / bildirim (B-1, Taha) ve audit log (Y-2, Marziye) gelince "odunc verildi" yayinlanacak.
    logger.info("Odunc verildi: nusha=%s uye=%s", copy.barcode, member.pk)
    return loan


@transaction.atomic
def iade_al(loan, today=None):
    """O-2: Odunc Iade edildi olur; gecikme varsa ceza yazilir; nusha siradaki rezervasyona
    ayrilir, sira yoksa Musait olur. Hepsi ayni transaction'da (6.3)."""
    today = today or timezone.localdate()
    # Kosullu guncelleme: ayni odunc iki kez iade alinamaz.
    if not Loan.objects.filter(pk=loan.pk, status=Loan.Status.AKTIF).update(status=Loan.Status.IADE_EDILDI, return_date=today):
        raise OduncHatasi("Bu ödünç aktif değil; zaten iade edilmiş ya da kayıp.")
    loan.refresh_from_db()
    if loan.return_date > loan.due_date:
        gecikme_cezasi_olustur(loan)
    rezervasyon.siradakine_ayir(loan.copy)
    logger.info("Iade alindi: nusha=%s uye=%s", loan.copy.barcode, loan.member_id)
    return loan


@transaction.atomic
def sure_uzat(loan, today=None):
    """O-3: Gecikmemis, daha once uzatilmamis ve kitapta bekleyen rezervasyon olmayan odunc
    bir kez uzatilir; yeni son tarih = mevcut son tarih + 14 gun (10.2)."""
    today = today or timezone.localdate()
    if loan.status != Loan.Status.AKTIF:
        raise OduncHatasi("Yalnızca aktif ödünç uzatılabilir.")
    if loan.member.status != Member.Status.AKTIF:
        raise OduncHatasi("Askıdaki üye süre uzatamaz.")
    if loan.due_date < today:
        raise OduncHatasi("Geciken ödünç uzatılamaz; önce iade edilmeli.")
    if loan.renew_count >= MAX_RENEWALS:
        raise OduncHatasi(f"Süre en fazla {MAX_RENEWALS} kez uzatılabilir.")
    if Reservation.objects.filter(book_id=loan.copy.book_id, status=Reservation.Status.BEKLIYOR).exists():
        raise OduncHatasi("Kitabı bekleyen bir rezervasyon var; süre uzatılamaz.")
    new_due = loan.due_date + timedelta(days=RENEW_DAYS)
    updated = Loan.objects.filter(
        pk=loan.pk, status=Loan.Status.AKTIF, renew_count=loan.renew_count, due_date=loan.due_date,
    ).update(due_date=new_due, renew_count=loan.renew_count + 1)
    if not updated:  # ayni anda baska bir islem odunc kaydini degistirdi
        raise OduncHatasi("Ödünç kaydı bu arada değişti; sayfayı yenileyip tekrar deneyin.")
    loan.refresh_from_db()
    return loan
