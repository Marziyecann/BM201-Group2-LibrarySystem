import pytest
from django.contrib.auth.models import Group, User
from rest_framework.test import APIClient

from katalog.models import Author, Book, Copy, Publisher

pytestmark = pytest.mark.django_db
URL = "/api/katalog/books/"


def client_for(group=None):
    user = User.objects.create_user(f"u_{group or 'uye'}", password="x")
    if group:
        user.groups.add(Group.objects.get_or_create(name=group)[0])
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def book():
    orwell = Author.objects.create(name="George Orwell")
    b = Book.objects.create(title="Nineteen Eighty-Four", turkish_title="Bin Dokuz Yüz Seksen Dört", isbn="0451524934")
    b.authors.add(orwell)
    Copy.objects.create(book=b, barcode="B1")
    Copy.objects.create(book=b, barcode="B2", status=Copy.Status.ODUNCTE)
    return b


def test_anonymous_rejected():
    assert APIClient().get(URL).status_code == 403


def test_member_can_read_but_not_write(book):
    c = client_for()
    r = c.get(URL)
    assert r.status_code == 200 and r.data["results"][0]["available_copies"] == 1
    assert c.post(URL, {"title": "X"}).status_code == 403
    assert c.delete(f"{URL}{book.id}/").status_code == 403


def test_librarian_creates_book_with_validation():
    c = client_for("Kütüphaneci")
    a = Author.objects.create(name="Sabahattin Ali")
    p = Publisher.objects.create(name="YKY")
    r = c.post(URL, {"title": "Kürk Mantolu Madonna", "authors": [a.id], "publisher": p.id, "isbn": "978-975-08-0645-4"}, format="json")
    assert r.status_code == 201, r.data
    assert r.data["isbn"] == "9789750806454" and r.data["author_names"] == ["Sabahattin Ali"]
    assert c.post(URL, {"title": "Y", "authors": [a.id], "isbn": "123"}, format="json").status_code == 400
    assert c.post(URL, {"title": "Z", "authors": []}, format="json").status_code == 400


@pytest.mark.parametrize("q", ["eighty", "bin dokuz", "orwell", "0451524934"])
def test_search_by_title_turkish_title_author_isbn(book, q):
    Book.objects.create(title="Other")
    r = client_for().get(URL, {"search": q})
    assert [b["id"] for b in r.data["results"]] == [book.id]


def test_delete_deactivates_and_hides_from_members(book):
    staff = client_for("Admin")
    assert staff.delete(f"{URL}{book.id}/").status_code == 204
    book.refresh_from_db()
    assert book.is_active is False
    assert client_for().get(URL).data["count"] == 0
    assert staff.get(URL, {"include_inactive": 1}).data["count"] == 1


def test_author_with_books_cannot_be_deleted(book):
    c = client_for("Admin")
    author = book.authors.get()
    assert c.delete(f"/api/katalog/authors/{author.id}/").status_code == 400
    free = Author.objects.create(name="Nobody")
    assert c.delete(f"/api/katalog/authors/{free.id}/").status_code == 204
