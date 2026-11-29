import pytest
from django.core.management import CommandError, call_command

from katalog.models import Book, Copy
from odunc.models import Loan
from uyelik.models import Member

pytestmark = pytest.mark.django_db


@pytest.fixture
def data_dir(tmp_path):
    (tmp_path / "processed").mkdir()
    (tmp_path / "processed" / "books.csv").write_text(
        "id,title,original_title,authors,isbn,year,categories,loan_count,copies,created_at\n"
        '24,Harry Potter and the Goblet of Fire,x,"J.K. Rowling, Mary GrandPré",0439139600,2000.0,Fantastik|Çocuk,835,3,2024-11-18\n'
        "7,Poems,,Anon,,,Şiir,0,1,2024-01-01\n", encoding="utf-8")
    (tmp_path / "processed" / "members.csv").write_text("id,categories,first_loan\n5,Fantastik,2025-01-02\n", encoding="utf-8")
    (tmp_path / "processed" / "loans.csv").write_text(
        "member_id,book_id,loan_date,return_date\n5,24,2025-01-02,2025-01-10\n", encoding="utf-8")
    (tmp_path / "turkish_titles.csv").write_text("id,turkish_title\n24,Harry Potter ve Ateş Kadehi\n", encoding="utf-8")
    return tmp_path


def test_seed_loads_and_requires_reset(data_dir):
    call_command("seed_demo", data_dir=data_dir)
    hp = Book.objects.get(id=24)
    assert hp.turkish_title == "Harry Potter ve Ateş Kadehi"
    assert sorted(hp.authors.values_list("name", flat=True)) == ["J.K. Rowling", "Mary GrandPré"]
    assert sorted(hp.categories.values_list("name", flat=True)) == ["Fantastik", "Çocuk"]
    assert hp.copies.count() == 3 and Copy.objects.count() == 4
    assert Book.objects.get(id=7).year is None
    m = Member.objects.get(id=5)
    assert m.user is None and m.name and list(m.categories.values_list("name", flat=True)) == ["Fantastik"]
    loan = Loan.objects.get()
    assert loan.member == m and loan.copy.book == hp and loan.status == Loan.Status.IADE_EDILDI

    with pytest.raises(CommandError):
        call_command("seed_demo", data_dir=data_dir)
    call_command("seed_demo", data_dir=data_dir, reset=True)  # oduncler nushaya bagli, reset once onlari silmeli
    assert Book.objects.count() == 2 and Copy.objects.count() == 4 and Member.objects.count() == 1
    assert Loan.objects.count() == 1
