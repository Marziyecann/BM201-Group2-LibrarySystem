from django.db import models
from django.db.models import Q
from django.utils import timezone


class ModelRun(models.Model):
    """Her model egitiminin kaydi: surum, ayarlar ve metrikler (oneri raporu 7.5 adim 4)."""

    class Name(models.TextChoices):
        ALS = "ALS", "ALS"
        ITEM_KNN = "ITEM_KNN", "Item-kNN"

    model_name = models.CharField(max_length=8, choices=Name.choices)
    version = models.PositiveIntegerField()
    trained_at = models.DateTimeField(default=timezone.now)
    params = models.JSONField(default=dict)
    metrics = models.JSONField(default=dict)
    is_active = models.BooleanField(default=False)
    # Yayin modeli dosyasi (ml/artifacts/oneri altinda); degerlendirme modeli ayni adin _eval ekli halidir.
    artifact = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-trained_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["model_name", "version"], name="modelrun_unique_version"),
            models.UniqueConstraint(fields=["model_name"], condition=Q(is_active=True), name="modelrun_one_active"),
        ]

    def __str__(self):
        return f"{self.get_model_name_display()} v{self.version}"


class Recommendation(models.Model):
    """ML-1 "Sana onerilenler": ALS ciktisi, gece yeniden yazilir."""

    member = models.ForeignKey("uyelik.Member", on_delete=models.CASCADE, related_name="recommendations")
    book = models.ForeignKey("katalog.Book", on_delete=models.CASCADE, related_name="+")
    score = models.FloatField()
    rank = models.PositiveSmallIntegerField()
    model_run = models.ForeignKey(ModelRun, on_delete=models.CASCADE, related_name="recommendations")

    class Meta:
        ordering = ["member", "rank"]
        constraints = [models.UniqueConstraint(fields=["member", "book"], name="recommendation_unique")]


class SimilarBook(models.Model):
    """ML-2 "Bu kitabi alanlar sunlari da aldi": item-kNN ciktisi."""

    book = models.ForeignKey("katalog.Book", on_delete=models.CASCADE, related_name="similar_books")
    similar_book = models.ForeignKey("katalog.Book", on_delete=models.CASCADE, related_name="+")
    score = models.FloatField()
    rank = models.PositiveSmallIntegerField()
    model_run = models.ForeignKey(ModelRun, on_delete=models.CASCADE, related_name="similar_books")

    class Meta:
        ordering = ["book", "rank"]
        constraints = [models.UniqueConstraint(fields=["book", "similar_book"], name="similarbook_unique")]
