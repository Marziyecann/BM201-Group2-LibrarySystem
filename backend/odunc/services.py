"""Odunc servisleri: O-1 odunc verme, O-2 iade alma, O-3 sure uzatma (oneri raporu 10.2, 10.3).

Diger modullerle yalnizca su fonksiyonlar uzerinden konusulur (12.2):
- katalog.services.durum_degistir: nusha durumunu kosullu gunceller (10.6, Marziye)
- rezervasyon.services.tamamla / siradakine_ayir: ayrilmis nusha ve iade sirasi (R-2, Marziye)
- ceza.services.uye_borcu / gecikme_cezasi_olustur: borc kontrolu ve iadede gecikme cezasi (C-1, Taha)
- yonetim.services.ayar_int / audit_yaz: Tablo 9 kurallari (Y-1) ve kritik islem kaydi (Y-2, Marziye)
- bildirim.olaylar.yayinla(ODUNC_VERILDI): uyeye bildirim ve onerilerden cikarma (B-1, Taha)
"""
import logging
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from bildirim.olaylar import ODUNC_VERILDI, yayinla
from ceza import services as ceza
from config.api import IsKuraliHatasi
from katalog import services as nusha
from katalog.models import Copy
from rezervasyon import services as rezervasyon
from rezervasyon.models import Reservation
from uyelik.models import Member
from yonetim.services import audit_yaz, ayar_int

from .models import Loan

logger = logging.getLogger(__name__)

# Tablo 9 kurallari Setting tablosundan (Y-1) okunur; Admin Ayarlar ekranindan degistirince
# sonraki islemde gecerli olur. Borc limiti ceza modulundedir (ceza.borc_limiti), burada tekrar tutulmaz.
def odunc_suresi():
    return ayar_int("loan_period_days")


def azami_aktif_odunc():
    return ayar_int("max_active_loans")


def azami_uzatma():
    return ayar_int("max_renewals")


def uzatma_suresi():
    return ayar_int("renew_days")


class OduncHatasi(IsKuraliHatasi):
    pass


def uye_engelleri(member, today=None):
    """O-1'in uyeye bagli ilk dort kontrolu, sirayla (10.2). Bos liste: uye odunc alabilir.
    Hizli odunc ekrani (O-5) ve uye ozeti (U-4), barkod okutulmadan once bunu gosterir."""
    today = today or timezone.localdate()
    engeller = []
    if member.status != Member.Status.AKTIF:
        engeller.append("Askıdaki üye ödünç alamaz.")
    if member.loans.overdue(today).exists():
        engeller.append("Üyenin geciken ödüncü var; önce iade edilmeli.")
    if (borc := ceza.uye_borcu(member, today)) >= (limit := ceza.borc_limiti()):
        engeller.append(f"Üyenin borcu ({borc} TL) {limit} TL limitine ulaştı.")
    if member.loans.active().count() >= (azami := azami_aktif_odunc()):
        engeller.append(f"Üye aynı anda en fazla {azami} kitap ödünç alabilir.")
    return engeller


@transaction.atomic
def odunc_ver(member, copy, today=None, user=None):
    """O-1: Bes kontrol sirayla yapilir; biri bile tutmazsa OduncHatasi (10.2). user: islemi yapan personel (audit)."""
    today = today or timezone.localdate()
    copy.refresh_from_db(fields=["status"])
    if engeller := uye_engelleri(member, today):
        raise OduncHatasi(engeller[0])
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
                                       due_date=today + timedelta(days=odunc_suresi()))
    except IntegrityError:  # ikinci guvence: nusha basina tek aktif odunc kisiti
        raise OduncHatasi(f"{copy.barcode} nüshası zaten ödünçte.")
    audit_yaz("ODUNC_VERILDI", "Loan", loan.pk, user=user,
              detail=f"{copy.barcode} ({copy.book.title}) → {member.name}, son teslim {loan.due_date:%d.%m.%Y}")
    # Transaction basariyla bitince: uyeye bildirim, kitap uyenin onerilerinden cikar (aboneler B-1, ML-1).
    yayinla(ODUNC_VERILDI, loan=loan)
    logger.info("Odunc verildi: nusha=%s uye=%s", copy.barcode, member.pk)
    return loan


@transaction.atomic
def iade_al(loan, today=None, user=None):
    """O-2: Odunc Iade edildi olur; gecikme varsa ceza yazilir (borc limite ulasirsa uye askiya
    alinir); nusha siradaki rezervasyona ayrilir, sira yoksa Musait olur. Hepsi ayni transaction'da (6.3).
    Donen odunce iki bilgi eklenir: late_fee (yazilan ceza ya da None), reserved_for (rezervasyon ya da None)."""
    today = today or timezone.localdate()
    # Kosullu guncelleme: ayni odunc iki kez iade alinamaz.
    if not Loan.objects.filter(pk=loan.pk, status=Loan.Status.AKTIF).update(status=Loan.Status.IADE_EDILDI, return_date=today):
        raise OduncHatasi("Bu ödünç aktif değil; zaten iade edilmiş ya da kayıp.")
    loan.refresh_from_db()
    loan.late_fee = ceza.gecikme_cezasi_olustur(loan, today)  # gecikme yoksa None
    loan.reserved_for = rezervasyon.siradakine_ayir(loan.copy)
    ek = [f"gecikme cezası {loan.late_fee.amount:.2f} TL"] if loan.late_fee else []
    ek += [f"nüsha {loan.reserved_for.member.name} için ayrıldı"] if loan.reserved_for else []
    audit_yaz("IADE_ALINDI", "Loan", loan.pk, user=user,
              detail=f"{loan.copy.barcode} ← {loan.member.name}" + (f" ({'; '.join(ek)})" if ek else ""))
    logger.info("Iade alindi: nusha=%s uye=%s", loan.copy.barcode, loan.member_id)
    return loan


@transaction.atomic
def barkodla_iade_al(barcode, today=None, user=None):
    """O-5: Kutuphaneci yalnizca barkodu okutur; nushanin aktif oduncu bulunup iade alinir."""
    barcode = nusha.barkod_normalize(barcode)
    loan = Loan.objects.active().select_related("copy__book", "member").filter(copy__barcode=barcode).first()
    if loan is None:
        if not Copy.objects.filter(barcode=barcode).exists():
            raise OduncHatasi(f"{barcode} barkodlu bir nüsha yok.")
        raise OduncHatasi(f"{barcode} nüshası şu an ödünçte değil.")
    return iade_al(loan, today, user)


def gecikenler(today=None):
    """O-4: Iade edilmemis ve son teslim tarihi gecmis oduncler, en cok geciken once.
    Her kayda gecikme gunu ve o gune kadar biriken (tavanli) gecikme cezasi eklenir."""
    today = today or timezone.localdate()
    return Loan.objects.overdue(today).select_related("copy__book", "member").order_by("due_date", "id")


def gecikme_bilgisi(loan, today=None):
    """O-4 listesindeki bir satir icin: kac gun gecikti, simdiye kadar ne kadar ceza birikti."""
    today = today or timezone.localdate()
    return {"days_overdue": max((today - loan.due_date).days, 0), "accrued_fee": ceza.gecikme_tutari(loan, today)}


@transaction.atomic
def sure_uzat(loan, today=None, user=None):
    """O-3: Gecikmemis, daha once uzatilmamis ve kitapta bekleyen rezervasyon olmayan odunc
    bir kez uzatilir; yeni son tarih = mevcut son tarih + 14 gun (10.2)."""
    today = today or timezone.localdate()
    if loan.status != Loan.Status.AKTIF:
        raise OduncHatasi("Yalnızca aktif ödünç uzatılabilir.")
    if loan.member.status != Member.Status.AKTIF:
        raise OduncHatasi("Askıdaki üye süre uzatamaz.")
    if loan.due_date < today:
        raise OduncHatasi("Geciken ödünç uzatılamaz; önce iade edilmeli.")
    if loan.renew_count >= (azami := azami_uzatma()):
        raise OduncHatasi(f"Süre en fazla {azami} kez uzatılabilir.")
    if Reservation.objects.filter(book_id=loan.copy.book_id, status=Reservation.Status.BEKLIYOR).exists():
        raise OduncHatasi("Kitabı bekleyen bir rezervasyon var; süre uzatılamaz.")
    new_due = loan.due_date + timedelta(days=uzatma_suresi())
    updated = Loan.objects.filter(
        pk=loan.pk, status=Loan.Status.AKTIF, renew_count=loan.renew_count, due_date=loan.due_date,
    ).update(due_date=new_due, renew_count=loan.renew_count + 1)
    if not updated:  # ayni anda baska bir islem odunc kaydini degistirdi
        raise OduncHatasi("Ödünç kaydı bu arada değişti; sayfayı yenileyip tekrar deneyin.")
    loan.refresh_from_db()
    audit_yaz("SURE_UZATILDI", "Loan", loan.pk, user=user,
              detail=f"{loan.copy.barcode}: yeni son teslim {loan.due_date:%d.%m.%Y}")
    return loan
