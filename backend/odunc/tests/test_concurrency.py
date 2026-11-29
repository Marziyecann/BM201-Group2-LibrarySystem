"""Esanli odunc testi (oneri raporu 14): iki kutuphaneci ayni nushayi ayni anda vermeye calisir.

Bellek ici SQLite test veritabani gercek esanliligi sinayamaz (paylasilan onbellek kilidi
"database table is locked" hatasi verir). Raporda yazdigi gibi dosya tabanli SQLite gerekir;
bu yuzden senaryo ayri bir Python surecinde, gecici bir dosya veritabaninda calisir.
Iki is parcacigi Barrier ile ayni anda baslar. IMMEDIATE transaction + kosullu guncelleme
(10.6) sayesinde her turda yalnizca biri basarili olur, digeri anlasilir bir hatayla reddedilir.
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
from odunc.models import Loan
from odunc.services import OduncHatasi, odunc_ver
from uyelik.models import Member

rounds = []
for n in range({ROUNDS}):
    copy = Copy.objects.create(book=Book.objects.create(title=f"Dune {{n}}"), barcode=f"KB{{n:06d}}")
    members = [Member.objects.create(name=f"Uye {{n}}-{{i}}") for i in range(2)]
    barrier, results = threading.Barrier(2), []

    def worker(member):
        try:
            barrier.wait()
            odunc_ver(member, Copy.objects.get(pk=copy.pk))
            results.append("ok")
        except OduncHatasi as e:
            results.append(str(e))
        finally:
            connection.close()

    threads = [threading.Thread(target=worker, args=(m,)) for m in members]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    copy.refresh_from_db()
    rounds.append({{"results": results, "loans": Loan.objects.filter(copy=copy).count(), "status": copy.status}})
print(json.dumps(rounds))
"""


def test_same_copy_lent_twice_at_once_only_one_wins(tmp_path):
    db = tmp_path / "esanli.sqlite3"
    (tmp_path / "esanli_settings.py").write_text(
        f"from config.settings import *  # noqa\nDATABASES['default']['NAME'] = {str(db)!r}\n", encoding="utf-8")
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "esanli_settings",
           "PYTHONPATH": os.pathsep.join([str(tmp_path), str(BACKEND)])}
    out = subprocess.run([sys.executable, "-c", SCRIPT], env=env, cwd=BACKEND, capture_output=True, text=True, timeout=180, check=False)
    assert out.returncode == 0, out.stderr

    for r in json.loads(out.stdout.strip().splitlines()[-1]):
        assert len(r["results"]) == 2 and r["results"].count("ok") == 1, r
        loser = next(x for x in r["results"] if x != "ok")
        assert "ödünç verilemez" in loser, r
        assert (r["loans"], r["status"]) == (1, "ODUNCTE"), r
