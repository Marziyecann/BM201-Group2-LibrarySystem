from django.core.management.base import BaseCommand

from ceza.services import askidaki_durumlari_guncelle


class Command(BaseCommand):
    help = "Gece komutu: borcu limite ulasan uyeleri askiya alir, borcu dusenleri aktiflestirir (10.4, C-3)."

    def handle(self, *args, **options):
        changed = askidaki_durumlari_guncelle()
        self.stdout.write(f"{changed} uyenin durumu degisti.")
