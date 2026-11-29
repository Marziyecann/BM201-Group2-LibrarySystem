"""Seed odunclerini (ml/data/processed/loans.csv) nushalara cakismasiz dagitip yukler.

loans.csv kitap bazindadir (member_id, book_id, loan_date, return_date); hangi nushanin
verildigi yazmaz. Odunc ise nushaya baglanir (oneri raporu 9), bu yuzden her odunce bir
nusha secilir. Kural (7.1 adim 6): ayni nushaya tarih araligi cakisan iki odunc dusmez.

Tarih araliklari [odunc tarihi, iade tarihi) olarak yari aciktir: X gunu iade edilen
nusha ayni gun baskasina verilebilir.
"""
import csv
import heapq
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import groupby, pairwise

from django.core.management.base import CommandError

from katalog.models import Copy
from uyelik.models import Member

from .models import LOAN_PERIOD_DAYS, Loan


@dataclass
class SeedLoan:
    member_id: int
    book_id: int
    loan_date: date
    return_date: date
    copy_id: int | None = None
    shortened: bool = False  # iade tarihi cakismayi onlemek icin one cekildi mi


@dataclass
class SeedResult:
    total: int
    shortened: int


def read_loans(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [
            SeedLoan(int(r["member_id"]), int(r["book_id"]), date.fromisoformat(r["loan_date"]), date.fromisoformat(r["return_date"]))
            for r in csv.DictReader(f)
        ]


def assign_copies(loans, copies_by_book):
    """Her odunce cakismayacak bir nusha atar; gerekirse bir onceki oduncun iade tarihini one ceker.

    Kitap kitap, odunc tarihine gore ilerlenir. Kitabin nushalari "bosalacagi gune" gore bir
    min-heap'te durur; en ustte en erken bosalan nusha vardir:
      - O nusha odunc gunu bossa odunc ona verilir (en uzun suredir rafta bekleyen nusha).
      - Bossa degilse kitabin butun nushalari doludur (populer kitapta nusha yetmez). O zaman
        en erken donecek nushanin son oduncu bu gune cekilir: o uye kitabi birkac gun erken
        getirmis sayilir. Bu, iade tarihlerinde yapilabilecek en kucuk degisikliktir.
    Odunc tarihleri ve sirasi hic degismez (oneri modeli bu siraya gore egitilir); iade
    tarihleri prepare_data.py'de zaten rastgele uretilmistir (7.6, "tarihler yapaydir").
    Dondurur: iade tarihi one cekilen odunc sayisi.
    """
    order = sorted(range(len(loans)), key=lambda i: (loans[i].book_id, loans[i].loan_date, i))
    shortened = 0
    for book_id, indexes in groupby(order, key=lambda i: loans[i].book_id):
        heap = [(date.min, copy_id, None) for copy_id in copies_by_book[book_id]]  # (bosalacagi gun, nusha, son odunc)
        heapq.heapify(heap)
        for i in indexes:
            loan = loans[i]
            free_from, copy_id, previous = heapq.heappop(heap)
            if free_from > loan.loan_date:  # butun nushalar dolu
                previous.return_date = loan.loan_date
                previous.shortened = True
                shortened += 1
            loan.copy_id = copy_id
            heapq.heappush(heap, (loan.return_date, copy_id, loan))
    return shortened


def find_overlaps(loans):
    """Ayni nushada cakisan odunc ciftlerini dondurur; bos liste = sorun yok.

    Baslangica gore siralanmis araliklarda bir cakisma varsa mutlaka ardisik iki aralik
    arasinda da vardir, bu yuzden yalnizca komsu ciftlere bakmak yeterlidir.
    """
    by_copy = sorted(loans, key=lambda x: (x.copy_id, x.loan_date, x.return_date))
    return [(a, b) for a, b in pairwise(by_copy) if a.copy_id == b.copy_id and b.loan_date < a.return_date]


def load_seed_loans(path):
    """loans.csv'yi okur, nushalara dagitir, cakisma olmadigini dogrular ve kapanmis odunc olarak yazar."""
    loans = read_loans(path)
    copies_by_book = defaultdict(list)
    for book_id, copy_id in Copy.objects.order_by("id").values_list("book_id", "id"):
        copies_by_book[book_id].append(copy_id)

    no_copy = {x.book_id for x in loans} - copies_by_book.keys()
    unknown_members = {x.member_id for x in loans} - set(Member.objects.values_list("id", flat=True))
    if no_copy or unknown_members:
        raise CommandError(f"loans.csv uyumsuz: nushasi olmayan kitaplar {sorted(no_copy)[:5]}, "
                           f"bilinmeyen uyeler {sorted(unknown_members)[:5]}")

    shortened = assign_copies(loans, copies_by_book)
    if overlaps := find_overlaps(loans):
        raise CommandError(f"{len(overlaps)} cakisan odunc kaldi, ilk ornek: {overlaps[0]}")

    # CSV sirasiyla yazilir: id sirasi = dosya sirasi, yani her uyenin kendi odunc sirasi
    # (oneri modelinin egitim/test ayirmasi buna dayanir) id'lerden de okunabilir.
    Loan.objects.bulk_create(
        Loan(copy_id=x.copy_id, member_id=x.member_id, loan_date=x.loan_date,
             due_date=x.loan_date + timedelta(days=LOAN_PERIOD_DAYS), return_date=x.return_date,
             status=Loan.Status.IADE_EDILDI)
        for x in loans
    )
    return SeedResult(total=len(loans), shortened=shortened)
