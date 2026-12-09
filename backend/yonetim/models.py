from django.conf import settings
from django.db import models
from django.utils import timezone


class Setting(models.Model):
    """Y-1: Is kurallarinin ayarlanabilir degerleri (oneri raporu 9, Tablo 8 ve 10.1, Tablo 9)."""

    key = models.CharField(max_length=64, primary_key=True)
    value = models.CharField(max_length=255)

    class Meta:
        ordering = ["key"]

    def __str__(self):
        return f"{self.key}={self.value}"


class AuditLog(models.Model):
    """Y-2/Y-3: Sistemdeki kritik islemlerin izlenebilirlik kaydi (oneri raporu 9 ve 11)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=64, db_index=True)
    entity = models.CharField(max_length=64, db_index=True)
    entity_id = models.CharField(max_length=64, blank=True)
    detail = models.CharField(max_length=500, blank=True)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-timestamp", "-id"]
        indexes = [
            models.Index(fields=["entity", "entity_id"]),
            models.Index(fields=["action", "timestamp"]),
        ]

    def __str__(self):
        actor = self.user.username if self.user_id else "sistem"
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {actor} {self.action} {self.entity}#{self.entity_id}"
