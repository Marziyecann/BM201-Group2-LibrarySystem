"""O-1 odunc verme (5 kontrol), O-2 iade alma, O-3 sure uzatma."""
from datetime import date, timedelta
from decimal import Decimal

import pytest

from katalog.models import Book, Copy
from odunc import services
from odunc.models import Loan
from odunc.services import OduncHatasi, iade_al, odunc_ver, sure_uzat
from rezervasyon.models import Reservation
from uyelik.models import Member

pytestmark = pytest.mark.django_db
TODAY = date(2026, 11, 29)


@pytest.fixture
def member():
    return Member.objects.create(name="Ayşe")


def new_copy(title="Dune", barcode=None, **kw):
    book = Book.objects.create(title=title)
    return Copy.objects.create(book=book, barcode=barcode or f"{title}-1", **kw)


def lend(member, copy=None, day=TODAY):
    return odunc_ver(member, copy or new_copy(f"Kitap{Copy.objects.count()}"), today=day)


# --- O-1 ---------------------------------------------------------------------

def test_lend_creates_active_loan_and_marks_copy(member):
    copy = new_copy()
    loan = odunc_ver(member, copy, today=TODAY)
    copy.refresh_from_db()
    assert (loan.status, loan.loan_date, loan.due_date) == (Loan.Status.AKTIF, TODAY, TODAY + timedelta(14))
    assert copy.status == Copy.Status.ODUNCTE


def test_check1_suspended_member(member):
    member.status = Member.Status.ASKIDA
    with pytest.raises(OduncHatasi, match="Askıdaki"):
        lend(member)


def test_check2_overdue_loan_blocks(member):
    lend(member, day=TODAY - timedelta(20))  # son tarih 6 gun once gecti
    with pytest.raises(OduncHatasi, match="geciken"):
        lend(member)


def test_check3_debt_limit(member, monkeypatch):
    monkeypatch.setattr(services, "uye_borcu", lambda m: Decimal(50))
    with pytest.raises(OduncHatasi, match="limit"):
        lend(member)
    monkeypatch.setattr(services, "uye_borcu", lambda m: Decimal("49.99"))
    lend(member)  # limitin altinda: verilir


def test_check4_at_most_five_active_loans(member):
    for _ in range(5):
        lend(member)
    with pytest.raises(OduncHatasi, match="en fazla 5"):
        lend(member)


@pytest.mark.parametrize("status", [Copy.Status.ODUNCTE, Copy.Status.KAYIP, Copy.Status.HASARLI, Copy.Status.HIZMET_DISI])
def test_check5_copy_must_be_available(member, status):
    copy = new_copy(status=status)
    with pytest.raises(OduncHatasi, match="ödünç verilemez"):
        odunc_ver(member, copy, today=TODAY)
    assert not Loan.objects.exists()


def test_check5_reserved_copy_goes_only_to_its_member(member):
    copy = new_copy(status=Copy.Status.AYRILDI)
    other = Member.objects.create(name="Mehmet")
    res = Reservation.objects.create(book=copy.book, member=member, copy=copy, status=Reservation.Status.HAZIR)
    with pytest.raises(OduncHatasi, match="başka bir üyenin"):
        odunc_ver(other, copy, today=TODAY)
    odunc_ver(member, copy, today=TODAY)
    res.refresh_from_db()
    assert res.status == Reservation.Status.TAMAMLANDI


def test_stale_copy_is_rejected_by_conditional_update(member):
    """Iki kutuphaneci ayni nushayi ekranda Musait goruyor; ilki verdikten sonra ikincisi reddedilir."""
    copy = new_copy()
    stale = Copy.objects.get(pk=copy.pk)
    odunc_ver(member, copy, today=TODAY)
    with pytest.raises(OduncHatasi, match="Ödünçte"):
        odunc_ver(Member.objects.create(name="Mehmet"), stale, today=TODAY)
    assert Loan.objects.count() == 1


def test_inactive_book_cannot_be_lent(member):
    copy = new_copy()
    Book.objects.filter(pk=copy.book_id).update(is_active=False)
    copy.refresh_from_db()
    with pytest.raises(OduncHatasi, match="Hizmet dışı"):
        odunc_ver(member, copy, today=TODAY)


# --- O-2 ---------------------------------------------------------------------

def test_return_closes_loan_and_frees_copy(member):
    loan = lend(member)
    returned = iade_al(loan, today=TODAY + timedelta(3))
    loan.copy.refresh_from_db()
    assert (returned.status, returned.return_date) == (Loan.Status.IADE_EDILDI, TODAY + timedelta(3))
    assert loan.copy.status == Copy.Status.MUSAIT
    with pytest.raises(OduncHatasi, match="aktif değil"):
        iade_al(loan, today=TODAY + timedelta(4))


def test_return_assigns_copy_to_next_reservation(member):
    loan = lend(member)
    waiting = Reservation.objects.create(book=loan.copy.book, member=Member.objects.create(name="Mehmet"))
    iade_al(loan, today=TODAY + timedelta(1))
    loan.copy.refresh_from_db()
    waiting.refresh_from_db()
    assert loan.copy.status == Copy.Status.AYRILDI
    assert (waiting.status, waiting.copy) == (Reservation.Status.HAZIR, loan.copy)


def test_late_return_creates_late_fee(member, monkeypatch):
    calls = []
    monkeypatch.setattr(services, "gecikme_cezasi_olustur", calls.append)
    loan = lend(member)
    iade_al(loan, today=loan.due_date)  # son gun: gecikme yok
    loan2 = lend(member)
    iade_al(loan2, today=loan2.due_date + timedelta(1))
    assert [x.pk for x in calls] == [loan2.pk]


# --- O-3 ---------------------------------------------------------------------

def test_renew_once_adds_14_days_to_due_date(member):
    loan = lend(member)
    renewed = sure_uzat(loan, today=TODAY + timedelta(10))
    assert (renewed.due_date, renewed.renew_count) == (TODAY + timedelta(28), 1)
    with pytest.raises(OduncHatasi, match="en fazla 1"):
        sure_uzat(renewed, today=TODAY + timedelta(11))


def test_overdue_loan_cannot_be_renewed(member):
    loan = lend(member)
    with pytest.raises(OduncHatasi, match="Geciken"):
        sure_uzat(loan, today=loan.due_date + timedelta(1))
    sure_uzat(loan, today=loan.due_date)  # son gun hala uzatilabilir


def test_waiting_reservation_blocks_renewal(member):
    loan = lend(member)
    Reservation.objects.create(book=loan.copy.book, member=Member.objects.create(name="Mehmet"))
    with pytest.raises(OduncHatasi, match="rezervasyon"):
        sure_uzat(loan, today=TODAY)


def test_suspended_member_cannot_renew(member):
    loan = lend(member)
    Member.objects.filter(pk=member.pk).update(status=Member.Status.ASKIDA, suspension_reason="ELLE")
    loan.refresh_from_db()
    with pytest.raises(OduncHatasi, match="Askıdaki"):
        sure_uzat(loan, today=TODAY)
