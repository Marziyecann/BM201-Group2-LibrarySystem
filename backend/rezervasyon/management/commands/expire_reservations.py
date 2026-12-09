"""Gece komutu (R-4, oneri raporu 8.3): alma suresi dolmus rezervasyonlari kapatir."""
from django.core.management.base import BaseCommand

from rezervasyon.services import suresi_dolanlari_kapat


class Command(BaseCommand):
    help = "Alma süresi dolmuş Hazır rezervasyonları kapatır ve nüshaları sıradaki üyelere ayırır (R-4)."

    def handle(self, *args, **options):
        count = suresi_dolanlari_kapat()
        self.stdout.write(self.style.SUCCESS(f"{count} rezervasyonun süresi doldu olarak kapatıldı."))
