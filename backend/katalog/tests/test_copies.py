"""N-1 barkodlu nusha ekleme, N-2 nusha durum takibi."""
import pytest
from katalog import services
from katalog.models import Book, Copy

pytestmark = pytest.mark.django_db
URL = "/api/katalog/copies/"


@pytest.fixture
def book():
    b = Book.objects.create(title="Animal Farm")
    Copy.objects.create(book=b, barcode="KB000007")
    return b


def test_librarian_adds_copy_with_next_barcode(book, api_client):
    r = api_client("Kütüphaneci").post(URL, {"book": book.id}, format="json")
    assert r.status_code == 201, r.data
    assert r.data["barcode"] == "KB000008" and r.data["status"] == "MUSAIT"


def test_given_barcode_is_normalized_and_must_be_unique(book, api_client):
    c = api_client("Kütüphaneci")
    r = c.post(URL, {"book": book.id, "barcode": " ek-1 "}, format="json")
    assert r.status_code == 201 and r.data["barcode"] == "EK-1"
    assert c.post(URL, {"book": book.id, "barcode": "kb000007"}, format="json").status_code == 400


def test_copy_cannot_be_added_to_inactive_book(book, api_client):
    book.is_active = False
    book.save()
    assert api_client("Admin").post(URL, {"book": book.id}, format="json").status_code == 400


def test_member_can_read_but_not_add(book, api_client):
    c = api_client()
    assert c.get(URL).status_code == 200
    assert c.post(URL, {"book": book.id}, format="json").status_code == 403


def test_status_is_read_only_and_copy_is_not_deleted(book, api_client):
    c = api_client("Admin")
    copy = book.copies.get()
    r = c.patch(f"{URL}{copy.id}/", {"status": "KAYIP", "barcode": "KB000099"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "MUSAIT" and r.data["barcode"] == "KB000099"
    assert c.patch(f"{URL}{copy.id}/", {"barcode": ""}, format="json").status_code == 400
    assert c.delete(f"{URL}{copy.id}/").status_code == 405


def test_filter_by_book_and_status(book, api_client):
    other = Book.objects.create(title="Other")
    Copy.objects.create(book=book, barcode="KB000010", status=Copy.Status.ODUNCTE)
    Copy.objects.create(book=other, barcode="KB000011", status=Copy.Status.KAYIP)
    c = api_client()
    assert [x["barcode"] for x in c.get(URL, {"book": book.id}).data["results"]] == ["KB000007", "KB000010"]
    r = c.get(URL, {"status": "oduncte,kayip"})
    assert {x["status_display"] for x in r.data["results"]} == {"Ödünçte", "Kayıp"}
    assert c.get(URL, {"search": "000011"}).data["count"] == 1


def test_conditional_status_change(book, api_client):
    copy = book.copies.get()
    services.durum_degistir(copy, [Copy.Status.MUSAIT], Copy.Status.ODUNCTE)
    copy.refresh_from_db()
    assert copy.status == Copy.Status.ODUNCTE
    # Ikinci islem nushayi hala musait saniyor: reddedilir (10.6)
    stale = Copy.objects.get(pk=copy.pk)
    stale.status = Copy.Status.MUSAIT
    with pytest.raises(services.DurumHatasi):
        services.durum_degistir(stale, [Copy.Status.MUSAIT], Copy.Status.ODUNCTE)


def test_invalid_filter_values_rejected(api_client):
    c = api_client()
    assert c.get(URL, {"status": "yok"}).status_code == 400
    assert c.get(URL, {"book": "abc"}).status_code == 400
