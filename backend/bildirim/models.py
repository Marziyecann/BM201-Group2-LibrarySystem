from django.conf import settings
from django.db import models


class Notification(models.Model):
    """B-1 uygulama ici bildirim (oneri raporu Tablo 8: Notification)."""

    class Type(models.TextChoices):
        ODUNC_VERILDI = "ODUNC_VERILDI", "Ödünç verildi"
        NUSHA_AYRILDI = "NUSHA_AYRILDI", "Rezervasyon hazır"
        UYE_ASKIYA_ALINDI = "UYE_ASKIYA_ALINDI", "Üyelik askıya alındı"
        UYE_AKTIFLESTI = "UYE_AKTIFLESTI", "Üyelik aktifleşti"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=20, choices=Type.choices)
    message = models.CharField(max_length=500)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "is_read"])]

    def __str__(self):
        return f"{self.user} · {self.get_type_display()}"
