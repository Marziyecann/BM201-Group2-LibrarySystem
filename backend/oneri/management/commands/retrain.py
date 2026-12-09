import time

from django.core.management.base import BaseCommand

from oneri.services import yeniden_egit
from yonetim.services import audit_yaz


class Command(BaseCommand):
    help = ("Haftalik komut (7.5): ALS ve item-kNN'i guncel odunc verisiyle yeniden egitir; yeni model aktif modelle "
            "ayni dogrulama kumesinde NDCG@10 ile karsilastirilir, en az onun kadar iyiyse aktif olur.")

    def add_arguments(self, parser):
        parser.add_argument("--zorla", action="store_true", help="Karsilastirma sonucuna bakmadan yeni modeli aktif yap")

    def handle(self, *args, zorla=False, **options):
        t0 = time.perf_counter()
        runs = yeniden_egit(zorla=zorla)
        if runs is None:
            self.stdout.write("Odunc verisi yok; model egitilmedi.")
            return
        for run in runs:
            self.stdout.write(f"{run}: {run.metrics['decision']}")
        audit_yaz(
            "MODEL_YENIDEN_EGITILDI", "ModelRun", ",".join(str(r.pk) for r in runs),
            detail=" | ".join(f"{r}: {r.metrics['decision']}" for r in runs),
        )
        self.stdout.write(f"{time.perf_counter() - t0:.1f} sn")
