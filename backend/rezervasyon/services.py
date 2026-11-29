"""Rezervasyon servis katmani (R-1, R-2).

Diger modullerin cagirdigi arayuz (oneri raporu 12.2):
- siradakine_ayir(nusha): iade servisi, iade transaction'i icinde cagirir.
- tamamla(nusha, uye): odunc servisi, ayrilmis nushayi uyeye verirken cagirir.
"""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from config.api import IsKuraliHatasi
from katalog import services as nusha
from katalog.models import Copy
from uyelik.models import Member

from .models import Reservation

# shortcut: Ayarlar ekrani (Y-1, 3. hafta) gelince Setting tablosundan okunacak (Tablo 9).
AZAMI_AKTIF_REZERVASYON = 3
ALMA_SURESI_GUN = 3


class RezervasyonHatasi(IsKuraliHatasi):
    pass


@transaction.atomic
def rezervasyon_yap(member, book):
    """R-1: Kurallar sirayla kontrol edilir; biri bile tutmazsa RezervasyonHatasi."""
    if member.status != Member.Status.AKTIF:
        raise RezervasyonHatasi("Askıdaki üye rezervasyon yapamaz.")
    if not book.is_active:
        raise RezervasyonHatasi("Hizmet dışı kitap rezerve edilemez.")
    if not book.copies.exclude(status=Copy.Status.HIZMET_DISI).exists():
        raise RezervasyonHatasi("Kitabın nüshası yok.")
    if book.copies.filter(status=Copy.Status.MUSAIT).exists():
        raise RezervasyonHatasi("Kitabın müsait nüshası var; doğrudan ödünç alınabilir.")
    if member.loans.active().filter(copy__book=book).exists():
        raise RezervasyonHatasi("Bu kitap zaten sizde ödünçte.")
    aktif = member.reservations.filter(status__in=Reservation.AKTIF)
    if aktif.filter(book=book).exists():
        raise RezervasyonHatasi("Bu kitap için zaten aktif rezervasyonunuz var.")
    if aktif.count() >= AZAMI_AKTIF_REZERVASYON:
        raise RezervasyonHatasi(f"En fazla {AZAMI_AKTIF_REZERVASYON} aktif rezervasyon yapılabilir.")
    try:
        with transaction.atomic():
            return Reservation.objects.create(member=member, book=book)
    except IntegrityError:  # esanli iki istek: kosullu unique kisit korur
        raise RezervasyonHatasi("Bu kitap için zaten aktif rezervasyonunuz var.")


def sira_no(reservation):
    """Bekleyen rezervasyonun sirasi (1 = siradaki); bekliyor degilse None."""
    return Reservation.objects.with_queue_position().get(pk=reservation.pk).queue_position


@transaction.atomic
def siradakine_ayir(copy):
    """R-2: Iade edilen (ya da serbest kalan) nushayi kitabi bekleyen ilk uyeye ayirir.
    Bekleyen yoksa nusha Musait olur. Ayrilan rezervasyonu ya da None dondurur.
    Askidaki uyenin rezervasyonu atlanmaz; alma suresi dolarsa sira ilerler (R-4)."""
    siradaki = Reservation.objects.filter(book_id=copy.book_id, status=Reservation.Status.BEKLIYOR).first()
    hedef = Copy.Status.AYRILDI if siradaki else Copy.Status.MUSAIT
    nusha.durum_degistir(copy, [Copy.Status.ODUNCTE, Copy.Status.AYRILDI, Copy.Status.MUSAIT], hedef)
    if siradaki is None:
        return None
    siradaki.copy = copy
    siradaki.status = Reservation.Status.HAZIR
    siradaki.pickup_deadline = timezone.now() + timedelta(days=ALMA_SURESI_GUN)
    siradaki.save(update_fields=["copy", "status", "pickup_deadline"])
    # todo: B-1 (Taha) gelince "nusha ayrildi" olayi yayinlanip uyeye bildirim gidecek.
    return siradaki


def tamamla(copy, member):
    """Uye ayrilan nushayi aldiginda rezervasyon Tamamlandi olur.
    Nusha bu uyeye ayrilmis degilse False (odunc kurali 10.2/5 icin)."""
    return bool(
        Reservation.objects.filter(copy=copy, member=member, status=Reservation.Status.HAZIR).update(
            status=Reservation.Status.TAMAMLANDI
        )
    )
