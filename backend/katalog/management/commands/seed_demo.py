"""Gercek veriyle (goodbooks-10k alt kumesi) veritabanini doldurur.

Once: python ml/training/prepare_data.py   (ml/data/processed/ uretir)
Sonra: python manage.py seed_demo [--reset]
"""
import csv
from datetime import date
from pathlib import Path

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from faker import Faker

from katalog.models import Author, Book, Category, Copy
from odunc.models import Loan
from odunc.seed import load_seed_loans
from uyelik.models import Member

DEFAULT_DATA = Path(__file__).resolve().parents[4] / "ml" / "data"
GROUPS = ["Admin", "Kütüphaneci", "Üye"]


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def aware(day):
    return timezone.make_aware(timezone.datetime.combine(date.fromisoformat(day), timezone.datetime.min.time()))


class Command(BaseCommand):
    help = "Kitap, yazar, kategori, nusha, uye ve odunc seed verisini yukler."

    def add_arguments(self, parser):
        parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
        parser.add_argument("--reset", action="store_true", help="Mevcut katalog ve uye verisini silip yeniden yukle")

    @transaction.atomic
    def handle(self, data_dir, reset, **opts):
        processed = data_dir / "processed"
        missing = [n for n in ("books.csv", "members.csv", "loans.csv") if not (processed / n).exists()]
        if missing:
            raise CommandError(f"{processed} icinde {', '.join(missing)} yok. Once ml/training/prepare_data.py calistirin.")
        if Book.objects.exists():
            if not reset:
                raise CommandError("Veritabaninda kitap var. Yeniden yuklemek icin --reset kullanin.")
            Loan.objects.all().delete()  # odunc nushaya ve uyeye PROTECT ile bagli, once o silinir
            Copy.objects.all().delete()
            Member.objects.filter(user__isnull=True).delete()  # giris hesabi olan uyelere dokunma
            Book.objects.all().delete()
            Author.objects.all().delete()

        for name in GROUPS:
            Group.objects.get_or_create(name=name)

        books = read(processed / "books.csv")
        members = read(processed / "members.csv")
        turkish = {r["id"]: r["turkish_title"] for r in read(data_dir / "turkish_titles.csv")}

        cat_names = sorted({c for r in books + members for c in r["categories"].split("|")})
        cats = {n: Category.objects.get_or_create(name=n)[0] for n in cat_names}

        author_names = sorted({a.strip() for r in books for a in r["authors"].split(",") if a.strip()})
        authors = {a.name: a for a in Author.objects.bulk_create(Author(name=n) for n in author_names)}

        Book.objects.bulk_create(
            Book(
                id=int(r["id"]),
                title=r["title"].strip()[:300],
                turkish_title=turkish.get(r["id"], ""),
                isbn=r["isbn"],
                year=int(float(r["year"])) if r["year"] else None,
                created_at=aware(r["created_at"]),
            )
            for r in books
        )
        BookAuthor, BookCategory = Book.authors.through, Book.categories.through
        BookAuthor.objects.bulk_create(
            BookAuthor(book_id=int(r["id"]), author_id=authors[a].id)
            for r in books for a in dict.fromkeys(x.strip() for x in r["authors"].split(",")) if a
        )
        BookCategory.objects.bulk_create(
            BookCategory(book_id=int(r["id"]), category_id=cats[c].id) for r in books for c in r["categories"].split("|")
        )

        barcodes = (f"KB{n:06d}" for n in range(1, 10**6))
        Copy.objects.bulk_create(
            Copy(book_id=int(r["id"]), barcode=next(barcodes), acquired_date=date.fromisoformat(r["created_at"]))
            for r in books for _ in range(int(r["copies"]))
        )

        # Kisisel alanlar Faker ile uretilir; veri setinde yalnizca anonim numaralar var (KVKK).
        fake = Faker("tr_TR")
        Faker.seed(42)
        existing = set(Member.objects.values_list("id", flat=True))
        Member.objects.bulk_create(
            Member(id=int(r["id"]), name=fake.name(), email=fake.unique.email(), phone="05" + fake.numerify("#########"),
                   join_date=date.fromisoformat(r["first_loan"]))
            for r in members if int(r["id"]) not in existing
        )
        MemberCategory = Member.categories.through
        MemberCategory.objects.bulk_create(
            (MemberCategory(member_id=int(r["id"]), category_id=cats[c].id) for r in members for c in r["categories"].split("|")),
            ignore_conflicts=True,
        )
        # Oduncler nushalara cakismasiz dagitilarak kapanmis (Iade edildi) kayit olarak yazilir (7.1 adim 6).
        loans = load_seed_loans(processed / "loans.csv")
        self.stdout.write(self.style.SUCCESS(
            f"{len(books)} kitap, {len(authors)} yazar, {len(cats)} kategori, "
            f"{Copy.objects.count()} nusha, {Member.objects.count()} uye, {loans.total} odunc yuklendi "
            f"({loans.shortened} oduncun iade tarihi nusha cakismasini onlemek icin one cekildi)."
        ))
