"""Iade akisinin ortak entegrasyon testi (oneri raporu 12.2 ve Tablo 12, "Modüller arası akışlar").

Iade, dort module dokunur: odunc (Guray) -> ceza (Taha) -> rezervasyon (Marziye) -> uye durumu.
Hicbir fonksiyon taklit (mock) edilmez; her modulun gercek servis fonksiyonu calisir.
"""
from datetime import date, timedelta
from decimal import Decimal

import pytest

from ceza import services as ceza
from ceza.models import Fine
from katalog.models import Book, Copy
from odunc.models import Loan
from odunc.services import OduncHatasi, iade_al, odunc_ver
from rezervasyon import services as rezervasyon
from rezervasyon.models import Reservation
from uyelik.models import Member

pytestmark = pytest.mark.django_db
NOV1 = date(2026, 11, 1)


def kitap(title, barcode):
    return Copy.objects.create(book=Book.objects.create(title=title), barcode=barcode)


def test_gec_iade_ceza_yazar_nushayi_siradakine_ayirir_ve_borc_askiya_alir():
    ayse, mehmet = Member.objects.create(name="Ayşe"), Member.objects.create(name="Mehmet")
    dune = kitap("Dune", "KB000001")

    # 1) Ayse tek nushayi alir; kitap musait olmadigi icin Mehmet rezervasyon yapabilir.
    loan = odunc_ver(ayse, dune, today=NOV1)                      # son teslim 15 Kasim
    bekleyen = rezervasyon.rezervasyon_yap(mehmet, dune.book)

    # 2) Iade edilmeden borc gorunur (10.1): 16 gun x 2 TL = 32 TL birikmis; yeni odunc engellenir.
    dec1 = NOV1 + timedelta(30)
    assert ceza.uye_borcu(ayse, dec1) == Decimal(32)
    with pytest.raises(OduncHatasi, match="geciken"):
        odunc_ver(ayse, kitap("Solaris", "KB000002"), today=dec1)

    # 3) Iade: odunc kapanir, 32 TL gecikme cezasi yazilir, nusha Mehmet'e ayrilir.
    returned = iade_al(loan, today=dec1)
    dune.refresh_from_db()
    bekleyen.refresh_from_db()
    assert (returned.status, returned.late_fee.amount, returned.late_fee.type) == (Loan.Status.IADE_EDILDI, Decimal(32), Fine.Type.GECIKME)
    assert returned.reserved_for == bekleyen
    assert (dune.status, bekleyen.status, bekleyen.copy) == (Copy.Status.AYRILDI, Reservation.Status.HAZIR, dune)
    ayse.refresh_from_db()
    assert ayse.status == Member.Status.AKTIF                     # 32 TL < 50 TL limit

    # 4) Ayrilan nushayi baskasi alamaz; Mehmet alinca rezervasyon tamamlanir.
    with pytest.raises(OduncHatasi, match="başka bir üyenin"):
        odunc_ver(ayse, dune, today=dec1)
    odunc_ver(mehmet, dune, today=dec1)
    bekleyen.refresh_from_db()
    assert bekleyen.status == Reservation.Status.TAMAMLANDI

    # 5) Ikinci gec iade borcu 52 TL'ye cikarir: uye "Borc" nedeniyle otomatik askiya alinir (C-3).
    solaris = Copy.objects.get(barcode="KB000002")
    loan2 = odunc_ver(ayse, solaris, today=dec1)                  # son teslim 15 Aralik
    iade_al(loan2, today=dec1 + timedelta(24))                    # 10 gun gecikme = 20 TL
    ayse.refresh_from_db()
    assert ceza.uye_borcu(ayse, dec1 + timedelta(24)) == Decimal(52)
    assert (ayse.status, ayse.suspension_reason) == (Member.Status.ASKIDA, Member.SuspensionReason.BORC)
    with pytest.raises(OduncHatasi, match="Askıdaki"):
        odunc_ver(ayse, solaris, today=dec1 + timedelta(24))

    # 6) Ilk ceza tahsil edilince borc 20 TL'ye iner, uye otomatik aktiflesir ve yeniden odunc alabilir.
    ceza.tahsil_et(returned.late_fee, today=dec1 + timedelta(24))
    ayse.refresh_from_db()
    assert ayse.status == Member.Status.AKTIF and ayse.suspension_reason == ""
    assert odunc_ver(ayse, solaris, today=dec1 + timedelta(24)).status == Loan.Status.AKTIF


def test_elle_askiya_alinan_uye_borc_odense_de_acilmaz():
    """10.4: Askı nedeni "Elle" ise ceza tahsil edilse bile uye otomatik aktiflesmez."""
    ayse = Member.objects.create(name="Ayşe")
    loan = odunc_ver(ayse, kitap("Dune", "KB000001"), today=NOV1)
    fine = iade_al(loan, today=NOV1 + timedelta(44)).late_fee     # 30 gun -> 60 TL tavan -> Borc askisi
    ayse.refresh_from_db()
    assert ayse.suspension_reason == Member.SuspensionReason.BORC
    Member.objects.filter(pk=ayse.pk).update(suspension_reason=Member.SuspensionReason.ELLE)
    ceza.tahsil_et(fine, today=NOV1 + timedelta(45))
    ayse.refresh_from_db()
    assert (ayse.status, ayse.suspension_reason) == (Member.Status.ASKIDA, Member.SuspensionReason.ELLE)
