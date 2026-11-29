from django.conf import settings
from django.db import models
from django.utils import timezone


class Member(models.Model):
    """Uyenin kisisel bilgileri yalnizca burada tutulur; User sadece giris icindir."""

    class Status(models.TextChoices):
        AKTIF = "AKTIF", "Aktif"
        ASKIDA = "ASKIDA", "Askıda"

    class SuspensionReason(models.TextChoices):
        BORC = "BORC", "Borç"
        ELLE = "ELLE", "Elle"

    # Seed edilen uyelerde id = goodbooks-10k user_id; giris hesabi yoktur (user bos).
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="member")
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=6, choices=Status.choices, default=Status.AKTIF)
    suspension_reason = models.CharField(max_length=4, choices=SuspensionReason.choices, blank=True)
    join_date = models.DateField(default=timezone.localdate)
    categories = models.ManyToManyField("katalog.Category", blank=True, related_name="members")  # MemberCategory

    def __str__(self):
        return self.name
