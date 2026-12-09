"""Esanli rezervasyon testi: ayni uye ayni kitaba ayni anda iki rezervasyon istegi gonderir.

Dosya tabanli gecici SQLite veritabaninda iki is parcacigi Barrier ile ayni anda baslar.
IMMEDIATE transaction + kosullu UniqueConstraint (10.5, 10.6) sayesinde her turda yalnizca
biri basarili olur, digeri RezervasyonHatasi ile reddedilir.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
ROUNDS = 3

SCRIPT = f"""
import json, threading
import django
django.setup()
from django.core.management import call_command
from django.db import connection
call_command("migrate", verbosity=0)
from katalog.models import Book, Copy
from rezervasyon.models import Reservation
from rezervasyon.services import RezervasyonHatasi, rezervasyon_yap
from uyelik.models import Member

rounds = []
for n in range({ROUNDS}):
    book = Book.objects.create(title=f"Kitap {{n}}")
    Copy.objects.create(book=book, barcode=f"RZ{{n:06d}}", status=Copy.Status.ODUNCTE)
    member = Member.objects.create(name=f"Uye {{n}}")
    barrier, results = threading.Barrier(2), []

    def worker():
        try:
            barrier.wait()
            rezervasyon_yap(Member.objects.get(pk=member.pk), Book.objects.get(pk=book.pk))
            results.append("ok")
        except RezervasyonHatasi as e:
            results.append(str(e))
        finally:
            connection.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    rounds.append({{"results": results, "count": Reservation.objects.filter(book=book, member=member).count()}})
print(json.dumps(rounds))
"""


def test_same_member_reserves_same_book_concurrently_only_one_wins(tmp_path):
    db = tmp_path / "esanli_rez.sqlite3"
    (tmp_path / "esanli_rez_settings.py").write_text(
        f"from config.settings import *  # noqa\nDATABASES['default']['NAME'] = {str(db)!r}\n", encoding="utf-8"
    )
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "esanli_rez_settings",
        "PYTHONPATH": os.pathsep.join([str(tmp_path), str(BACKEND)]),
    }
    out = subprocess.run([sys.executable, "-c", SCRIPT], env=env, cwd=BACKEND, capture_output=True, text=True, timeout=180, check=False)
    assert out.returncode == 0, out.stderr

    for r in json.loads(out.stdout.strip().splitlines()[-1]):
        assert len(r["results"]) == 2 and r["results"].count("ok") == 1, r
        loser = next(x for x in r["results"] if x != "ok")
        assert "aktif rezervasyonunuz var" in loser, r
        assert r["count"] == 1, r
