"""Rezervasyon servis katmani (R-1..R-4).

Diger modullerin cagirdigi arayuz (oneri raporu 12.2):
- siradakine_ayir(nusha): iade servisi, iade transaction'i icinde cagirir.
- tamamla(nusha, uye): odunc servisi, ayrilmis nushayi uyeye verirken cagirir.
- suresi_dolanlari_kapat(): expire_reservations gece komutu cagirir (R-4).

Yayinlanan olay: bildirim.olaylar.NUSHA_AYRILDI (nusha siradaki uyeye ayrildiginda, B-1).
"""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from bildirim.olaylar import NUSHA_AYRILDI, yayinla
from config.api import IsKuraliHatasi
from katalog import services as nusha
from katalog.models import Copy
from uyelik.models import Member
from yonetim.services import audit_yaz, ayar_int

from .models import Reservation

# Tablo 9 varsayilan sabitleri (geriye uyumluluk icin korunur; canli degerler Setting tablosundan okunur).
AZAMI_AKTIF_REZERVASYON = 3
ALMA_SURESI_GUN = 3


class RezervasyonHatasi(IsKuraliHatasi):
    pass


@transaction.atomic
def rezervasyon_yap(member, book, user=None):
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
    limit = ayar_int("max_active_reservations")
    if aktif.count() >= limit:
        raise RezervasyonHatasi(f"En fazla {limit} aktif rezervasyon yapılabilir.")
    try:
        with transaction.atomic():
            res = Reservation.objects.create(member=member, book=book)
    except IntegrityError:  # esanli iki istek: kosullu unique kisit korur
        raise RezervasyonHatasi("Bu kitap için zaten aktif rezervasyonunuz var.")
    audit_yaz("REZERVASYON_OLUSTURULDU", "Reservation", res.pk, user=user, detail=f"{member.name} · {book.title}")
    return res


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
    alma_suresi = ayar_int("reservation_pickup_days")
    siradaki.copy = copy
    siradaki.status = Reservation.Status.HAZIR
    siradaki.pickup_deadline = timezone.now() + timedelta(days=alma_suresi)
    siradaki.save(update_fields=["copy", "status", "pickup_deadline"])
    audit_yaz(
        "REZERVASYON_AYRILDI",
        "Reservation",
        siradaki.pk,
        user=None,
        detail=f"{copy.barcode} → {siradaki.member.name}",
    )
    # Observer (6.3): bildirim modulu uyeye "Rezervasyonunuz hazir" bildirimi ve e-postasi gonderir.
    yayinla(NUSHA_AYRILDI, reservation=siradaki)
    return siradaki


def tamamla(copy, member):
    """Uye ayrilan nushayi aldiginda rezervasyon Tamamlandi olur.
    Nusha bu uyeye ayrilmis degilse False (odunc kurali 10.2/5 icin)."""
    return bool(
        Reservation.objects.filter(copy=copy, member=member, status=Reservation.Status.HAZIR).update(
            status=Reservation.Status.TAMAMLANDI
        )
    )


@transaction.atomic
def iptal_et(reservation, user=None):
    """R-3 (10.5): Bekleyen ya da Hazir rezervasyonu iptal eder.
    Hazir durumdaki iptal edilirse ayrilan nusha siradaki uyeye ayrilir, sira yoksa Musait olur.
    Bekleyen rezervasyonun iptali yalnizca sirayi gunceller."""
    reservation.refresh_from_db(fields=["status", "copy"])
    eski_durum = reservation.status
    copy = reservation.copy
    if eski_durum not in Reservation.AKTIF:
        raise RezervasyonHatasi("Yalnızca bekleyen ya da hazır rezervasyon iptal edilebilir.")
    updated = Reservation.objects.filter(pk=reservation.pk, status__in=Reservation.AKTIF).update(
        status=Reservation.Status.IPTAL
    )
    if not updated:
        raise RezervasyonHatasi("Rezervasyon durumu bu arada değişti; tekrar deneyin.")
    reservation.status = Reservation.Status.IPTAL
    if eski_durum == Reservation.Status.HAZIR and copy is not None:
        siradakine_ayir(copy)
    audit_yaz(
        "REZERVASYON_IPTAL",
        "Reservation",
        reservation.pk,
        user=user,
        detail=f"{reservation.member.name} · {reservation.book.title} ({Reservation.Status(eski_durum).label} → İptal)",
    )
    return reservation


def suresi_dolanlari_kapat(now=None):
    """R-4 (10.5): Alma suresi dolmus Hazir rezervasyonlari 'Suresi doldu' yapar ve nushayi
    siradaki bekleyen uyeye ayirir (sira yoksa Musait). Kapatilan rezervasyon sayisini doner."""
    now = now or timezone.now()
    expired_ids = list(
        Reservation.objects.filter(
            status=Reservation.Status.HAZIR,
            pickup_deadline__lte=now,
        )
        .order_by("pickup_deadline", "id")
        .values_list("id", flat=True)
    )
    closed = 0
    for res_id in expired_ids:
        with transaction.atomic():
            res = Reservation.objects.select_related("copy", "book", "member").filter(pk=res_id).first()
            if res is None:
                continue
            updated = Reservation.objects.filter(
                pk=res.pk,
                status=Reservation.Status.HAZIR,
                pickup_deadline__lte=now,
            ).update(status=Reservation.Status.SURESI_DOLDU)
            if not updated:
                continue
            if res.copy is not None:
                siradakine_ayir(res.copy)
            audit_yaz(
                "REZERVASYON_SURESI_DOLDU",
                "Reservation",
                res.pk,
                user=None,
                detail=f"{res.member.name} · {res.book.title}",
            )
            closed += 1
    return closed
