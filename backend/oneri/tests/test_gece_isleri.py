"""Gece isleri yonetim komutu testleri."""
import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from oneri.management.commands import gece_isleri


def test_gece_isleri_uc_komutu_sirayla_cagirir(monkeypatch):
    cagrilan = []

    def sahte(ad, **kwargs):
        cagrilan.append(ad)

    monkeypatch.setattr(gece_isleri, "call_command", sahte)
    call_command("gece_isleri")
    assert cagrilan == ["update_suspensions", "expire_reservations", "refresh_recommendations"]


def test_gece_isleri_bir_hata_digerlerini_durdurmaz_ve_command_error_verir(monkeypatch):
    cagrilan = []

    def sahte(ad, **kwargs):
        cagrilan.append(ad)
        if ad == "expire_reservations":
            raise RuntimeError("rezervasyon hatasi")

    monkeypatch.setattr(gece_isleri, "call_command", sahte)
    with pytest.raises(CommandError, match="expire_reservations"):
        call_command("gece_isleri")
    assert cagrilan == ["update_suspensions", "expire_reservations", "refresh_recommendations"]


@pytest.mark.django_db
def test_gece_isleri_bos_veritabaninda_entegrasyon():
    out = io.StringIO()
    err = io.StringIO()
    call_command("gece_isleri", stdout=out, stderr=err)
    satirlar = [s for s in out.getvalue().splitlines() if s.startswith("[TAMAM]")]
    assert len(satirlar) == 3
