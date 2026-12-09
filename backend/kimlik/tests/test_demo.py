"""4. hafta demo hesaplari komutu."""
from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.utils import timezone

from katalog.models import Book, Copy
from kimlik.models import PasswordState
from kimlik.roles import ADMIN, KUTUPHANECI, UYE, roles_of
from odunc.models import Loan
from uyelik.models import Member

pytestmark = pytest.mark.django_db
PAROLA = "Demo-Parola-2026"


@pytest.fixture
def seed():
    for i in range(3):
        Member.objects.create(name=f"Seed Üye {i}", email=f"seed{i}@ornek.test")
    book = Book.objects.create(title="Dune")
    for i in range(4):
        Copy.objects.create(book=book, barcode=f"KB00000{i}")


def run(**kw):
    out = StringIO()
    call_command("demo_hesaplari", stdout=out, **kw)
    return out.getvalue()


def test_creates_one_account_per_role_with_loans(seed):
    out = run(password=PAROLA)
    users = {u.username: u for u in User.objects.all()}
    assert {n: roles_of(u) for n, u in users.items()} == {
        "admin": [ADMIN], "kutuphaneci": [KUTUPHANECI], "uye1@kutuphane.test": [UYE], "uye2@kutuphane.test": [UYE],
    }
    assert all(u.check_password(PAROLA) for u in users.values())
    assert not PasswordState.objects.filter(must_change=True).exists()  # demo hesabi parola ekranina takilmaz
    assert PAROLA not in out  # verilen parola ekrana yazilmaz

    uye2 = Member.objects.get(user__username="uye2@kutuphane.test")
    assert uye2.email == "uye2@kutuphane.test"
    assert uye2.loans.overdue(timezone.localdate()).count() == 1  # geciken listesi ve borc icin
    assert Member.objects.get(user__username="uye1@kutuphane.test").loans.active().count() == 1


def test_rerun_only_updates_passwords(seed):
    run(password=PAROLA)
    out = run()
    assert "Parola (yalnizca simdi gosteriliyor)" in out
    assert User.objects.count() == 4 and Member.objects.filter(user__isnull=False).count() == 2
    assert Loan.objects.count() == 2  # ikinci calismada yeni odunc yok
    assert not User.objects.get(username="admin").check_password(PAROLA)


def test_weak_password_and_missing_seed_are_clear_errors(seed):
    with pytest.raises(CommandError, match="sayısal"):
        run(password="12345678")
    Member.objects.all().delete()
    with pytest.raises(CommandError, match="seed_demo"):
        run(password=PAROLA)
