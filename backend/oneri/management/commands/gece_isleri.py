"""Gece calisan zamanlanmis komutlarin tek giris noktasi (oneri raporu 8).

Bu komut Windows Gorev Zamanlayici ile her gece calistirilir; gorevler
scripts/zamanlayici_kur.ps1 betigi ile kurulur.
"""
import time

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

GECE_KOMUTLARI = ["update_suspensions", "expire_reservations", "refresh_recommendations"]


class Command(BaseCommand):
    help = (
        "Gece isleri: update_suspensions, expire_reservations ve refresh_recommendations "
        "komutlarini sirayla calistirir."
    )

    def handle(self, *args, **options):
        basarisiz = []
        for ad in GECE_KOMUTLARI:
            t0 = time.perf_counter()
            try:
                call_command(ad, stdout=self.stdout, stderr=self.stderr)
            except Exception as exc:
                basarisiz.append(ad)
                sure = time.perf_counter() - t0
                self.stderr.write(f"[HATA] {ad} ({sure:.1f} sn): {exc}")
            else:
                sure = time.perf_counter() - t0
                self.stdout.write(f"[TAMAM] {ad} ({sure:.1f} sn)")
        if basarisiz:
            raise CommandError(f"Başarısız gece işleri: {', '.join(basarisiz)}")
