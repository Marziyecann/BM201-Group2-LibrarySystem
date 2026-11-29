from django.db import models
from django.db.models import Q
from django.utils import timezone


class Fine(models.Model):
    """Ceza odunce baglidir (oneri raporu 9, Tablo 8). Odeme yalnizca kayit olarak tutulur."""

    class Type(models.TextChoices):
        GECIKME = "GECIKME", "Gecikme"
        KAYIP = "KAYIP", "Kayıp"
        HASAR = "HASAR", "Hasar"

    class Status(models.TextChoices):
        ODENMEDI = "ODENMEDI", "Ödenmedi"
        ODENDI = "ODENDI", "Ödendi"
        IPTAL = "IPTAL", "İptal"

    loan = models.ForeignKey("odunc.Loan", on_delete=models.PROTECT, related_name="fines")
    type = models.CharField(max_length=7, choices=Type.choices)
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.ODENMEDI)
    created_at = models.DateTimeField(default=timezone.now)
    paid_date = models.DateField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status"])]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="fine_amount_positive"),
            # Bir oduncun en fazla bir gecikme cezasi olur (iade ve kayip ayni anda yazamaz).
            models.UniqueConstraint(fields=["loan"], condition=Q(type="GECIKME"), name="fine_one_late_fee_per_loan"),
            models.CheckConstraint(
                condition=Q(status="ODENDI", paid_date__isnull=False) | (~Q(status="ODENDI") & Q(paid_date__isnull=True)),
                name="fine_paid_date_matches_status",
            ),
            models.CheckConstraint(condition=~Q(status="IPTAL") | ~Q(cancel_reason=""), name="fine_cancel_needs_reason"),
        ]

    def __str__(self):
        return f"{self.get_type_display()} {self.amount} TL ({self.get_status_display()})"
