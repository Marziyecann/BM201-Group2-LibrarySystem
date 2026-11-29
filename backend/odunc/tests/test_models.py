from datetime import date

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from katalog.models import Book, Copy
from odunc.models import Loan
from uyelik.models import Member

pytestmark = pytest.mark.django_db
D = date(2026, 11, 1)


@pytest.fixture
def copy():
    return Copy.objects.create(book=Book.objects.create(title="Animal Farm"), barcode="KB1")


@pytest.fixture
def member():
    return Member.objects.create(name="Ayşe")


def loan(copy, member, **kw):
    kw = {"loan_date": D, "due_date": date(2026, 11, 15), **kw}
    return Loan.objects.create(copy=copy, member=member, **kw)


def test_copy_has_at_most_one_active_loan(copy, member):
    first = loan(copy, member)
    with pytest.raises(IntegrityError), transaction.atomic():
        loan(copy, Member.objects.create(name="Mehmet"))
    first.status, first.return_date = Loan.Status.IADE_EDILDI, date(2026, 11, 5)
    first.save()
    loan(copy, member, loan_date=date(2026, 11, 5), due_date=date(2026, 11, 19))  # iade sonrasi tekrar verilebilir
    assert Loan.objects.active().count() == 1


@pytest.mark.parametrize("kw", [
    {"due_date": date(2026, 10, 31)},                                     # son tarih odunc tarihinden once
    {"status": "IADE_EDILDI", "return_date": date(2026, 10, 31)},         # iade odunc tarihinden once
    {"status": "IADE_EDILDI"},                                            # iade edildi ama iade tarihi yok
    {"return_date": date(2026, 11, 3)},                                   # aktif ama iade tarihi var
])
def test_invalid_dates_rejected_by_database(copy, member, kw):
    with pytest.raises(IntegrityError):
        loan(copy, member, **kw)


def test_overdue_lists_only_unreturned_past_due(copy, member):
    late = loan(copy, member)
    loan(Copy.objects.create(book=copy.book, barcode="KB2"), member, status="IADE_EDILDI", return_date=date(2026, 11, 20))
    assert list(Loan.objects.overdue(today=date(2026, 11, 15))) == []  # son gun henuz gecikme degil
    assert list(Loan.objects.overdue(today=date(2026, 11, 16))) == [late]


def test_loan_history_protects_copy_and_member(copy, member):
    loan(copy, member)
    with pytest.raises(ProtectedError):
        copy.delete()
    with pytest.raises(ProtectedError):
        member.delete()
