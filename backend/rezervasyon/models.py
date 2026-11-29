from django.db import models
from django.db.models import Case, Count, OuterRef, Q, Subquery, When
from django.utils import timezone

# Bekliyor ve Hazir: aktif rezervasyon. Hem servis kurali hem veritabani kisiti bunu kullanir.
AKTIF_DURUMLAR = ("BEKLIYOR", "HAZIR")


class ReservationQuerySet(models.QuerySet):
    def with_queue_position(self):
        """Bekleyen her kayda sirasini (1 = siradaki) tek sorguda ekler; digerlerinde None."""
        earlier = Reservation.objects.filter(
            Q(created_at__lt=OuterRef("created_at")) | Q(created_at=OuterRef("created_at"), id__lte=OuterRef("id")),
            book_id=OuterRef("book_id"), status=Reservation.Status.BEKLIYOR,
        ).values("book_id").annotate(n=Count("id")).values("n")
        return self.annotate(queue_position=Case(
            When(status=Reservation.Status.BEKLIYOR, then=Subquery(earlier)), default=None,
        ))


class Reservation(models.Model):
    class Status(models.TextChoices):
        BEKLIYOR = "BEKLIYOR", "Bekliyor"
        HAZIR = "HAZIR", "Hazır"
        TAMAMLANDI = "TAMAMLANDI", "Tamamlandı"
        IPTAL = "IPTAL", "İptal"
        SURESI_DOLDU = "SURESI_DOLDU", "Süresi doldu"

    AKTIF = AKTIF_DURUMLAR
    objects = ReservationQuerySet.as_manager()

    book = models.ForeignKey("katalog.Book", on_delete=models.PROTECT, related_name="reservations")
    member = models.ForeignKey("uyelik.Member", on_delete=models.PROTECT, related_name="reservations")
    # Nusha yalnizca iadede siradaki uyeye ayrilinca dolar (R-2).
    copy = models.ForeignKey("katalog.Copy", null=True, blank=True, on_delete=models.PROTECT, related_name="reservations")
    created_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.BEKLIYOR)
    pickup_deadline = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]  # Ilk gelen once (10.1)
        constraints = [
            # Bir uyenin ayni kitap icin en fazla bir aktif rezervasyonu olabilir (10.5).
            models.UniqueConstraint(
                fields=["book", "member"],
                condition=Q(status__in=AKTIF_DURUMLAR),
                name="tek_aktif_rezervasyon",
            ),
        ]

    def __str__(self):
        return f"{self.member} - {self.book} ({self.get_status_display()})"
