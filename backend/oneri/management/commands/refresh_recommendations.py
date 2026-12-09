import time

from django.core.management.base import BaseCommand

from oneri.services import onerileri_yenile


class Command(BaseCommand):
    help = ("Gece komutu: aktif ALS ve item-kNN modelleriyle Recommendation ve SimilarBook tablolarini yeniden yazar. "
            "Model egitmez (haftalik egitim: retrain); aktif model yoksa bir kez egitir.")

    def handle(self, *args, **options):
        t0 = time.perf_counter()
        runs = onerileri_yenile()
        if runs is None:
            self.stdout.write("Odunc verisi yok; oneri hesaplanmadi.")
            return
        als_run, knn_run = runs
        self.stdout.write(
            f"{als_run} ({als_run.recommendations.count()} oneri), {knn_run} ({knn_run.similar_books.count()} benzer kitap) "
            f"{time.perf_counter() - t0:.1f} sn"
        )
