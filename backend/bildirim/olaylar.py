"""Olay yayincisi (Observer, oneri raporu 6.3).

Servis, is kuralini transaction icinde tamamladiktan sonra bir olay yayinlar; abone fonksiyonlar
yalnizca yan isleri yapar (bildirim, onerilerden cikarma). Django signals kullanilmaz: olay model
kaydina degil servis cagrisina baglidir, boylece admin panelinden ya da script'ten yapilan kayitlar
bu isleri tetiklemez.

Kullanim (yayinlayan servis):
    from bildirim.olaylar import ODUNC_VERILDI, yayinla
    yayinla(ODUNC_VERILDI, loan=loan)

Aboneler AppConfig.ready() icinde abone_ol(...) ile kaydolur.
"""
import logging
from collections import defaultdict

from django.db import transaction

logger = logging.getLogger(__name__)

# Olay adlari ve abonelere giden anahtar argumanlar.
ODUNC_VERILDI = "odunc_verildi"          # loan
NUSHA_AYRILDI = "nusha_ayrildi"          # reservation (durum Hazir, copy ve pickup_deadline dolu)
UYE_ASKIYA_ALINDI = "uye_askiya_alindi"  # member, borc, limit
UYE_AKTIFLESTI = "uye_aktiflesti"        # member

OLAYLAR = {ODUNC_VERILDI, NUSHA_AYRILDI, UYE_ASKIYA_ALINDI, UYE_AKTIFLESTI}

_aboneler = defaultdict(list)


def abone_ol(olay, fonksiyon):
    if olay not in OLAYLAR:
        raise ValueError(f"Bilinmeyen olay: {olay}")
    if fonksiyon not in _aboneler[olay]:  # ready() iki kez calisirsa cift kayit olmasin
        _aboneler[olay].append(fonksiyon)


def yayinla(olay, **veri):
    """Abonelere transaction basariyla bittikten sonra haber verir; transaction geri alinirsa
    hicbir abone calismaz. Bir abonenin hatasi digerlerini ve ana islemi etkilemez."""
    if olay not in OLAYLAR:
        raise ValueError(f"Bilinmeyen olay: {olay}")
    transaction.on_commit(lambda: _dagit(olay, veri))


def _dagit(olay, veri):
    for fonksiyon in list(_aboneler[olay]):
        try:
            fonksiyon(**veri)
        except Exception:
            logger.exception("Olay abonesi hata verdi: olay=%s abone=%s", olay, fonksiyon.__qualname__)
