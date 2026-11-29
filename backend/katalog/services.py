"""Nusha servis fonksiyonlari (N-1, N-2). Nusha durumu yalnizca buradan degisir.

Diger moduller (odunc, rezervasyon) nusha durumunu bu fonksiyonlarla degistirir.
"""
from django.utils import timezone

from config.api import IsKuraliHatasi

from .models import Copy

BARCODE_PREFIX = "KB"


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


def nusha_ekle(book, barcode="", acquired_date=None):
    """N-1: Kitaba barkodlu nusha ekler; barkod verilmezse siradaki uretilir."""
    if not book.is_active:
        raise IsKuraliHatasi("Hizmet dışı kitaba nüsha eklenemez.")
    return Copy.objects.create(
        book=book,
        barcode=barkod_normalize(barcode) or sonraki_barkod(),
        acquired_date=acquired_date or timezone.localdate(),
    )


def durum_degistir(copy, beklenen, yeni):
    """Kosullu guncelleme (oneri raporu 10.6): nusha hala `beklenen` durumlardan
    birindeyse `yeni` duruma gecer. Etkilenen satir yoksa DurumHatasi.
    SQLite satir kilidi desteklemedigi icin SELECT ... FOR UPDATE yerine bu yol kullanilir."""
    if not Copy.objects.filter(pk=copy.pk, status__in=beklenen).update(status=yeni):
        raise DurumHatasi(f"{copy.barcode} nüshası beklenen durumda değil.")
    copy.status = yeni
