from django.db import models
from django.db.models import F, Q
from django.utils import timezone

# Odunc suresi (oneri raporu Tablo 9).
# Seed (gecmis odunc verisi) icin Tablo 9 varsayilani. Yeni odunclerde sure Setting tablosundan
# (loan_period_days, Y-1) okunur: odunc.services.odunc_suresi().
LOAN_PERIOD_DAYS = 14


class LoanQuerySet(models.QuerySet):
    def active(self):
        return self.filter(status=Loan.Status.AKTIF)

    def overdue(self, today=None):
        """Iade edilmemis ve son teslim tarihi gecmis oduncler (O-4, odunc kontrolu 2, C-1)."""
        return self.active().filter(due_date__lt=today or timezone.localdate())


class Loan(models.Model):
    """Odunc kitaba degil nushaya baglanir (oneri raporu 9)."""

    class Status(models.TextChoices):
        AKTIF = "AKTIF", "Aktif"
        IADE_EDILDI = "IADE_EDILDI", "İade edildi"
        KAYIP = "KAYIP", "Kayıp"

    # PROTECT: odunc gecmisi oneri modelinin egitim verisidir, nusha/uye silinirken kaybolmasin.
    copy = models.ForeignKey("katalog.Copy", on_delete=models.PROTECT, related_name="loans")
    member = models.ForeignKey("uyelik.Member", on_delete=models.PROTECT, related_name="loans")
    loan_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    renew_count = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=11, choices=Status.choices, default=Status.AKTIF)

    objects = LoanQuerySet.as_manager()

    class Meta:
        ordering = ["-loan_date", "-id"]
        indexes = [models.Index(fields=["member", "status"]), models.Index(fields=["status", "due_date"])]
        constraints = [
            # Nusha basina en fazla bir aktif odunc (10.6): ayni nushayi iki kutuphaneci ayni anda veremez.
            models.UniqueConstraint(fields=["copy"], condition=Q(status="AKTIF"), name="loan_one_active_per_copy"),
            models.CheckConstraint(condition=Q(due_date__gte=F("loan_date")), name="loan_due_after_loan_date"),
            models.CheckConstraint(
                condition=Q(return_date__isnull=True) | Q(return_date__gte=F("loan_date")),
                name="loan_return_after_loan_date",
            ),
            # Aktif oduncun iade tarihi olmaz, iade edilmis oduncun olur.
            models.CheckConstraint(
                condition=Q(status="AKTIF", return_date__isnull=True)
                | Q(status="IADE_EDILDI", return_date__isnull=False)
                | Q(status="KAYIP"),
                name="loan_status_matches_return_date",
            ),
        ]

    def __str__(self):
        return f"{self.copy} → {self.member} ({self.loan_date})"
