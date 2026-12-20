"""Nusha servis fonksiyonlari (N-1..N-4). Nusha durumu yalnizca buradan degisir.

Diger moduller (odunc, rezervasyon) nusha durumunu bu fonksiyonlarla degistirir.
"""
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from config.api import IsKuraliHatasi
from yonetim.services import audit_yaz

from .models import Book, Copy

BARCODE_PREFIX = "KB"
ALLOWED_COVER_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_COVER_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB
_TR_FOLD = str.maketrans("çğıöşü", "cgiosu")


def turkce_kucult(text: str) -> str:
    """Turkce karakter kurallarina gore kucuk harfe cevirir (I->ı, İ->i)."""
    return (text or "").replace("İ", "i").replace("I", "ı").lower().strip()


def turkce_sade(text: str) -> str:
    """Arama icin Turkce aksanlari da sadeleştirir (UÇURTMA -> ucurtma)."""
    return turkce_kucult(text).translate(_TR_FOLD)


@transaction.atomic
def kitap_hizmet_disi_birak(book: Book, user=None) -> Book:
    """KT-1 / Y-2: Kitabi silmez, hizmet disi birakir, aktif rezervasyonlari iptal eder ve audit log'a yazar.

    Once BEKLIYOR, sonra HAZIR rezervasyonlar iptal edilir; boylece HAZIR iptalinde cagirilan
    siradakine_ayir bekleyen baska uye bulamaz ve gereksiz ayirma/bildirim olusmaz.
    """
    if book.is_active:
        from rezervasyon import services as rezervasyon_servis
        from rezervasyon.models import Reservation

        book.is_active = False
        book.save(update_fields=["is_active"])

        bekleyenler = list(
            Reservation.objects.filter(book=book, status=Reservation.Status.BEKLIYOR).select_related("member", "book")
        )
        for res in bekleyenler:
            rezervasyon_servis.iptal_et(res, user=user)

        hazirlar = list(
            Reservation.objects.filter(book=book, status=Reservation.Status.HAZIR).select_related("member", "book", "copy")
        )
        for res in hazirlar:
            rezervasyon_servis.iptal_et(res, user=user)

        iptal_sayisi = len(bekleyenler) + len(hazirlar)
        ek = f" ({iptal_sayisi} aktif rezervasyon iptal edildi)" if iptal_sayisi else ""
        audit_yaz("KITAP_HIZMET_DISI", "Book", book.pk, user=user, detail=f"{book.title}{ek}")
    return book


def kitap_aktiflestir(book: Book, user=None) -> Book:
    """KT-1 / Y-2: Hizmet disi birakilmis kitabi tekrar aktiflestirir."""
    if not book.is_active:
        book.is_active = True
        book.save(update_fields=["is_active"])
        audit_yaz("KITAP_AKTIFLESTIRILDI", "Book", book.pk, user=user, detail=book.title)
    return book


def kapak_uzanti_gecerli_mi(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_COVER_EXTENSIONS


class DurumHatasi(IsKuraliHatasi):
    """Nusha beklenen durumda degil (or. baska bir islem once davrandi)."""


def barkod_normalize(barcode):
    return barcode.strip().upper()


def sonraki_barkod():
    """Seed barkodlari sabit genislikte (KB000001); en buyugu tek indeksli sorguyla bulunur."""
    last = (
        Copy.objects.filter(barcode__regex=rf"^{BARCODE_PREFIX}[0-9]{{6}}$")
        .order_by("-barcode").values_list("barcode", flat=True).first()
    )
    return f"{BARCODE_PREFIX}{int(last[len(BARCODE_PREFIX):]) + 1 if last else 1:06d}"


@transaction.atomic
def nusha_ekle(book, barcode="", acquired_date=None, user=None):
    """N-1: Kitaba barkodlu nusha ekler; barkod verilmezse siradaki uretilir."""
    if not book.is_active:
        raise IsKuraliHatasi("Hizmet dışı kitaba nüsha eklenemez.")
    copy = Copy.objects.create(
        book=book,
        barcode=barkod_normalize(barcode) or sonraki_barkod(),
        acquired_date=acquired_date or timezone.localdate(),
    )
    audit_yaz("NUSHA_EKLENDI", "Copy", copy.pk, user=user, detail=f"{copy.barcode} ({book.title})")
    # Kitabi bekleyen varsa yeni nusha sirayi atlamaz, siradaki uyeye ayrilir.
    _musait_nushayi_siradakine_ver(book.pk)
    copy.refresh_from_db(fields=["status"])
    return copy


def durum_degistir(copy, beklenen, yeni):
    """Kosullu guncelleme (oneri raporu 10.6): nusha hala `beklenen` durumlardan
    birindeyse `yeni` duruma gecer. Etkilenen satir yoksa DurumHatasi.
    SQLite satir kilidi desteklemedigi icin SELECT ... FOR UPDATE yerine bu yol kullanilir."""
    if not Copy.objects.filter(pk=copy.pk, status__in=beklenen).update(status=yeni):
        raise DurumHatasi(f"{copy.barcode} nüshası beklenen durumda değil.")
    copy.status = yeni


def _ayrilmis_rezervasyonu_siraya_al(copy):
    """Ayrilmis nusha kayip/hasarli/hizmet disi olursa Hazir rezervasyon siradaki yerini koruyarak Bekliyor'a doner."""
    from rezervasyon.models import Reservation

    Reservation.objects.filter(copy=copy, status=Reservation.Status.HAZIR).update(
        status=Reservation.Status.BEKLIYOR,
        copy=None,
        pickup_deadline=None,
    )
    _musait_nushayi_siradakine_ver(copy.book_id)


def _musait_nushayi_siradakine_ver(book_id):
    """Kitabi bekleyen varken Musait nusha kalmasin (10.5): varsa ilk Musait nusha siradakine ayrilir."""
    from rezervasyon import services as rezervasyon_servis

    musait = Copy.objects.filter(book_id=book_id, status=Copy.Status.MUSAIT).order_by("id").first()
    if musait is not None:
        rezervasyon_servis.siradakine_ayir(musait)


@transaction.atomic
def kayip_bildir(copy, user=None, today=None):
    """N-3 (10.3): Aktif oduncteki nusha kayip bildirilirse odunc ve nusha Kayip olur;
    o gune kadar biriken gecikme cezasi ve kayip bedeli ayri cezalar olarak yazilir.
    Raftaki (Musait/Ayrildi/Hasarli) nusha da kayip bildirilebilir."""
    from ceza import services as ceza_servis
    from ceza.models import Fine
    from odunc.models import Loan

    today = today or timezone.localdate()
    copy.refresh_from_db(fields=["status"])
    eski = copy.status

    if eski in (Copy.Status.KAYIP, Copy.Status.HIZMET_DISI):
        raise DurumHatasi(f"{copy.barcode} nüshası zaten {copy.get_status_display().lower()}.")

    fines = []
    if eski == Copy.Status.ODUNCTE:
        loan = Loan.objects.active().select_related("member").filter(copy=copy).first()
        if loan is None:
            raise DurumHatasi(f"{copy.barcode} için aktif ödünç kaydı bulunamadı.")
        if not Loan.objects.filter(pk=loan.pk, status=Loan.Status.AKTIF).update(status=Loan.Status.KAYIP):
            raise DurumHatasi("Ödünç kaydı bu arada değişti; tekrar deneyin.")
        loan.status = Loan.Status.KAYIP
        durum_degistir(copy, [Copy.Status.ODUNCTE], Copy.Status.KAYIP)
        late_fine = ceza_servis.gecikme_cezasi_olustur(loan, today=today)
        if late_fine is not None:
            fines.append(late_fine)
        fines.append(ceza_servis.kayip_hasar_cezasi_olustur(loan, Fine.Type.KAYIP, today=today))
        detail = f"{copy.barcode}: Ödünçte → Kayıp (ödünç #{loan.pk}, {len(fines)} ceza)"
    else:
        if eski == Copy.Status.AYRILDI:
            _ayrilmis_rezervasyonu_siraya_al(copy)
        durum_degistir(copy, [Copy.Status.MUSAIT, Copy.Status.AYRILDI, Copy.Status.HASARLI], Copy.Status.KAYIP)
        detail = f"{copy.barcode}: {Copy.Status(eski).label} → Kayıp"

    audit_yaz("NUSHA_KAYIP", "Copy", copy.pk, user=user, detail=detail)
    return copy, fines


@transaction.atomic
def bulundu_bildir(copy, user=None, today=None):
    """N-3 (10.3): Kayip nusha bulunursa Musait olur ya da siradaki rezervasyona ayrilir.
    Odenmemis kayip bedeli 'bulundu' gerekcesiyle iptal edilir; odenmisse iade edilmez,
    gecikme cezasi gecerli kalir."""
    from ceza import services as ceza_servis
    from ceza.models import Fine
    from odunc.models import Loan
    from rezervasyon import services as rezervasyon_servis

    today = today or timezone.localdate()
    copy.refresh_from_db(fields=["status"])
    if copy.status != Copy.Status.KAYIP:
        raise DurumHatasi("Yalnızca kayıp nüsha için bulundu işlemi yapılabilir.")

    durum_degistir(copy, [Copy.Status.KAYIP], Copy.Status.MUSAIT)

    cancelled_count = 0
    lost_loan = Loan.objects.filter(copy=copy, status=Loan.Status.KAYIP).order_by("-loan_date", "-id").first()
    if lost_loan is not None:
        unpaid_lost = Fine.objects.filter(
            loan=lost_loan, type=Fine.Type.KAYIP, status=Fine.Status.ODENMEDI
        )
        for fine in unpaid_lost:
            ceza_servis.iptal_et(fine, "bulundu", today=today)
            cancelled_count += 1

    reserved = rezervasyon_servis.siradakine_ayir(copy)
    copy.refresh_from_db(fields=["status"])
    hedef_label = copy.get_status_display()
    ek = f", {cancelled_count} kayıp cezası iptal" if cancelled_count else ""
    audit_yaz("NUSHA_BULUNDU", "Copy", copy.pk, user=user, detail=f"{copy.barcode}: Kayıp → {hedef_label}{ek}")
    return copy, reserved


@transaction.atomic
def hasar_bildir(copy, user=None, today=None, loan=None):
    """N-3 (10.3): Iade sirasinda hasar tespit edilirse odunc iade edilir, nusha Hasarli olur,
    gecikme varsa gecikme cezasi ve hasar bedeli yazilir. Raftaki nusha da hasarli isaretlenebilir."""
    from ceza import services as ceza_servis
    from ceza.models import Fine
    from odunc.models import Loan

    today = today or timezone.localdate()
    copy.refresh_from_db(fields=["status"])
    eski = copy.status

    if eski in (Copy.Status.HASARLI, Copy.Status.KAYIP, Copy.Status.HIZMET_DISI):
        raise DurumHatasi(f"{copy.barcode} nüshası şu durumda hasarlı bildirilemez ({copy.get_status_display()}).")

    fines = []
    if eski == Copy.Status.ODUNCTE:
        active_loan = Loan.objects.active().select_related("member").filter(copy=copy).first()
        if active_loan is None:
            raise DurumHatasi(f"{copy.barcode} için aktif ödünç kaydı bulunamadı.")
        if not Loan.objects.filter(pk=active_loan.pk, status=Loan.Status.AKTIF).update(
            status=Loan.Status.IADE_EDILDI, return_date=today
        ):
            raise DurumHatasi("Ödünç kaydı bu arada değişti; tekrar deneyin.")
        active_loan.refresh_from_db()
        durum_degistir(copy, [Copy.Status.ODUNCTE], Copy.Status.HASARLI)
        if active_loan.return_date > active_loan.due_date:
            late_fine = ceza_servis.gecikme_cezasi_olustur(active_loan, today=today)
            if late_fine is not None:
                fines.append(late_fine)
        fines.append(ceza_servis.kayip_hasar_cezasi_olustur(active_loan, Fine.Type.HASAR, today=today))
        detail = f"{copy.barcode}: Ödünçte → Hasarlı (ödünç #{active_loan.pk}, {len(fines)} ceza)"
    else:
        if eski == Copy.Status.AYRILDI:
            _ayrilmis_rezervasyonu_siraya_al(copy)
        durum_degistir(copy, [Copy.Status.MUSAIT, Copy.Status.AYRILDI], Copy.Status.HASARLI)
        if loan is not None:
            if loan.copy_id != copy.pk:
                raise IsKuraliHatasi("Seçilen ödünç kaydı bu nüshaya ait değil.")
            fines.append(ceza_servis.kayip_hasar_cezasi_olustur(loan, Fine.Type.HASAR, today=today))
        detail = f"{copy.barcode}: {Copy.Status(eski).label} → Hasarlı"

    audit_yaz("NUSHA_HASARLI", "Copy", copy.pk, user=user, detail=detail)
    return copy, fines


@transaction.atomic
def onarildi_bildir(copy, user=None):
    """Hasarli nusha onarilinca tekrar dolasima alinir (Musait ya da siradaki rezervasyona Ayrildi)."""
    from rezervasyon import services as rezervasyon_servis

    copy.refresh_from_db(fields=["status"])
    if copy.status != Copy.Status.HASARLI:
        raise DurumHatasi("Yalnızca hasarlı nüsha onarıldı olarak işaretlenebilir.")
    durum_degistir(copy, [Copy.Status.HASARLI], Copy.Status.MUSAIT)
    reserved = rezervasyon_servis.siradakine_ayir(copy)
    copy.refresh_from_db(fields=["status"])
    audit_yaz("NUSHA_ONARILDI", "Copy", copy.pk, user=user, detail=f"{copy.barcode}: Hasarlı → {copy.get_status_display()}")
    return copy, reserved


@transaction.atomic
def hizmet_disi_birak(copy, user=None):
    """N-4: Nushayi kalici olarak hizmet disi birakir (silme yok; odunc gecmisi korunur)."""
    copy.refresh_from_db(fields=["status"])
    eski = copy.status
    if eski == Copy.Status.ODUNCTE:
        raise DurumHatasi("Ödünçteki nüsha hizmet dışı bırakılamaz; önce iade alınmalı ya da kayıp bildirilmeli.")
    if eski == Copy.Status.HIZMET_DISI:
        raise DurumHatasi("Bu nüsha zaten hizmet dışı.")
    if eski == Copy.Status.AYRILDI:
        _ayrilmis_rezervasyonu_siraya_al(copy)
    durum_degistir(
        copy,
        [Copy.Status.MUSAIT, Copy.Status.HASARLI, Copy.Status.KAYIP, Copy.Status.AYRILDI],
        Copy.Status.HIZMET_DISI,
    )
    audit_yaz(
        "NUSHA_HIZMET_DISI",
        "Copy",
        copy.pk,
        user=user,
        detail=f"{copy.barcode}: {Copy.Status(eski).label} → Hizmet dışı",
    )
    return copy
