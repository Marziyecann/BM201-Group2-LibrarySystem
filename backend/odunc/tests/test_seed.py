import random
from datetime import date, timedelta

import pytest
from django.core.management import CommandError

from katalog.models import Book, Copy
from odunc.models import Loan
from odunc.seed import SeedLoan, assign_copies, find_overlaps, load_seed_loans
from uyelik.models import Member

D0 = date(2025, 1, 1)
HEADER = "member_id,book_id,loan_date,return_date\n"


def L(start, end, book=1, member=1):
    """Gun numarasiyla kisa odunc: L(0, 5) = 1 Ocak'ta alindi, 6 Ocak'ta iade edildi."""
    return SeedLoan(member, book, D0 + timedelta(start), D0 + timedelta(end))


def test_free_copy_is_reused_and_same_day_return_is_not_overlap():
    loans = [L(0, 5), L(5, 9), L(9, 12)]  # her biri digerinin iade gunu aliniyor
    assert assign_copies(loans, {1: [10]}) == 0
    assert [x.copy_id for x in loans] == [10, 10, 10] and not find_overlaps(loans)


def test_overlapping_loans_go_to_different_copies():
    loans = [L(0, 10), L(2, 8), L(9, 12)]
    assert assign_copies(loans, {1: [10, 11]}) == 0
    # 3. odunc 9. gunde: 11 numara 8'de bosaldi, 10 numara hala dolu
    assert [x.copy_id for x in loans] == [10, 11, 11]
    assert not find_overlaps(loans)


def test_when_all_copies_busy_the_earliest_return_is_pulled_forward():
    loans = [L(0, 10), L(1, 6), L(3, 7)]  # 3. gunde iki nusha da dolu
    assert assign_copies(loans, {1: [10, 11]}) == 1
    assert loans[1].shortened and loans[1].return_date == D0 + timedelta(3)  # 6 -> 3 (en az degisiklik)
    assert loans[2].copy_id == loans[1].copy_id == 11
    assert loans[0].return_date == D0 + timedelta(10) and not loans[0].shortened
    assert not find_overlaps(loans)


def test_books_are_independent():
    loans = [L(0, 10, book=1), L(0, 10, book=2)]
    assert assign_copies(loans, {1: [10], 2: [20]}) == 0
    assert [x.copy_id for x in loans] == [10, 20]


def test_find_overlaps_detects_conflict():
    a, b = L(0, 10), L(4, 12)
    a.copy_id = b.copy_id = 10
    assert find_overlaps([a, b]) == [(a, b)]


def test_most_popular_book_scenario_has_no_overlap_and_keeps_loan_dates():
    """Alt kumedeki en populer kitap gibi: 835 odunc, 730 gun, 3 nusha, 1-14 gun sure.
    Ortalama 8 kisi ayni anda okuyor, nusha 3; cakisma kacinilmaz, cozum sart."""
    rng = random.Random(42)
    starts = sorted(rng.randrange(730) for _ in range(835))
    loans = [L(s, s + rng.randint(1, 14), member=i) for i, s in enumerate(starts)]
    original = [(x.loan_date, x.return_date) for x in loans]

    shortened = assign_copies(loans, {1: [10, 11, 12]})

    assert not find_overlaps(loans)
    assert shortened == sum(x.shortened for x in loans) > 0
    for x, (loan_date, return_date) in zip(loans, original):
        assert x.loan_date == loan_date                        # odunc tarihi ve sirasi degismez
        assert loan_date <= x.return_date <= return_date       # iade yalnizca one cekilir, gecikme olusmaz
        assert x.shortened == (x.return_date != return_date)


@pytest.mark.django_db
def test_load_seed_loans_writes_closed_loans_without_overlap(tmp_path):
    copy = Copy.objects.create(book=Book.objects.create(id=7, title="Poems"), barcode="KB1")  # tek nusha
    Member.objects.create(id=5, name="Ayşe")
    Member.objects.create(id=6, name="Mehmet")
    path = tmp_path / "loans.csv"
    path.write_text(HEADER + "5,7,2025-01-05,2025-01-12\n6,7,2025-01-08,2025-01-15\n", encoding="utf-8")

    result = load_seed_loans(path)

    assert (result.total, result.shortened) == (2, 1)
    first, second = Loan.objects.order_by("id")  # id sirasi = dosya sirasi
    assert (first.member_id, first.return_date, first.due_date) == (5, date(2025, 1, 8), date(2025, 1, 19))
    assert (second.member_id, second.return_date) == (6, date(2025, 1, 15))
    assert {x.status for x in (first, second)} == {Loan.Status.IADE_EDILDI}
    assert first.copy == second.copy == copy


@pytest.mark.django_db
def test_load_seed_loans_rejects_unknown_member_or_book(tmp_path):
    Copy.objects.create(book=Book.objects.create(id=7, title="Poems"), barcode="KB1")
    path = tmp_path / "loans.csv"
    path.write_text(HEADER + "99,7,2025-01-05,2025-01-12\n", encoding="utf-8")
    with pytest.raises(CommandError, match="99"):
        load_seed_loans(path)
    assert not Loan.objects.exists()
