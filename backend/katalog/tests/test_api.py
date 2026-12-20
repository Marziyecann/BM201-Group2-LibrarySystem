from datetime import timedelta
from io import BytesIO

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from bildirim.models import Notification
from katalog.models import Author, Book, Category, Copy, Publisher
from odunc import services as odunc_servis
from odunc.models import Loan
from rezervasyon.models import Reservation
from uyelik.models import Member
from yonetim.models import AuditLog

pytestmark = pytest.mark.django_db
URL = "/api/katalog/books/"


@pytest.fixture
def client_for(api_client):
    return api_client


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


def test_member_can_read_but_not_write(book, client_for):
    c = client_for()
    r = c.get(URL)
    assert r.status_code == 200 and r.data["results"][0]["available_copies"] == 1
    assert c.post(URL, {"title": "X"}).status_code == 403
    assert c.delete(f"{URL}{book.id}/").status_code == 403


def test_librarian_creates_book_with_validation(client_for):
    c = client_for("Kütüphaneci")
    a = Author.objects.create(name="Sabahattin Ali")
    p = Publisher.objects.create(name="YKY")
    r = c.post(URL, {"title": "Kürk Mantolu Madonna", "authors": [a.id], "publisher": p.id, "isbn": "978-975-08-0645-4"}, format="json")
    assert r.status_code == 201, r.data
    assert r.data["isbn"] == "9789750806454" and r.data["author_names"] == ["Sabahattin Ali"]
    assert c.post(URL, {"title": "Y", "authors": [a.id], "isbn": "123"}, format="json").status_code == 400
    assert c.post(URL, {"title": "Z", "authors": []}, format="json").status_code == 400


@pytest.mark.parametrize("q", ["eighty", "bin dokuz", "orwell", "0451524934"])
def test_search_by_title_turkish_title_author_isbn(book, q, client_for):
    Book.objects.create(title="Other")
    r = client_for().get(URL, {"search": q})
    assert [b["id"] for b in r.data["results"]] == [book.id]


def test_delete_deactivates_and_hides_from_members(book, client_for):
    staff = client_for("Admin")
    assert staff.delete(f"{URL}{book.id}/").status_code == 204
    book.refresh_from_db()
    assert book.is_active is False
    assert client_for().get(URL).data["count"] == 0
    assert staff.get(URL, {"include_inactive": 1}).data["count"] == 1


def test_staff_can_manage_inactive_book_detail_without_query_param(book, client_for):
    staff = client_for("Kütüphaneci")
    member = client_for()
    assert staff.delete(f"{URL}{book.id}/").status_code == 204

    assert member.get(f"{URL}{book.id}/").status_code == 404
    r_get = staff.get(f"{URL}{book.id}/")
    assert r_get.status_code == 200 and r_get.data["is_active"] is False

    r_patch = staff.patch(f"{URL}{book.id}/", {"title": "Nineteen Eighty-Four (Updated)"}, format="json")
    assert r_patch.status_code == 200 and r_patch.data["title"] == "Nineteen Eighty-Four (Updated)"

    assert staff.delete(f"{URL}{book.id}/cover/").status_code == 204


def test_author_with_books_cannot_be_deleted(book, client_for):
    c = client_for("Admin")
    author = book.authors.get()
    assert c.delete(f"/api/katalog/authors/{author.id}/").status_code == 400
    free = Author.objects.create(name="Nobody")
    assert c.delete(f"/api/katalog/authors/{free.id}/").status_code == 204


def test_deactivate_writes_audit_log_and_can_reactivate(book, client_for):
    staff = client_for("Admin")
    assert staff.delete(f"{URL}{book.id}/").status_code == 204
    log = AuditLog.objects.get(action="KITAP_HIZMET_DISI", entity="Book", entity_id=str(book.id))
    assert log.user == staff.user
    r = staff.post(f"{URL}{book.id}/aktiflestir/")
    assert r.status_code == 200 and r.data["is_active"] is True
    assert AuditLog.objects.filter(action="KITAP_AKTIFLESTIRILDI", entity="Book", entity_id=str(book.id)).exists()


@pytest.mark.parametrize("q", ["UÇURTMA", "uçurtma", "ucurtma", "İSTANBUL", "istanbul"])
def test_turkish_case_insensitive_search(q, client_for):
    b = Book.objects.create(title="The Kite Runner", turkish_title="Uçurtma Avcısı")
    a = Author.objects.create(name="İstanbul Yayınevi Yazarı")
    b.authors.add(a)
    Book.objects.create(title="Other Book", turkish_title="Başka Kitap")
    r = client_for().get(URL, {"search": q})
    assert [x["id"] for x in r.data["results"]] == [b.id]


def test_category_crud_permissions_and_protections(book, client_for):
    cat_url = "/api/katalog/categories/"
    member = client_for()
    staff = client_for("Kütüphaneci")

    assert member.post(cat_url, {"name": "Bilim Kurgu"}).status_code == 403
    r = staff.post(cat_url, {"name": "Bilim Kurgu"})
    assert r.status_code == 201
    parent_id = r.data["id"]

    child = staff.post(cat_url, {"name": "Distopya", "parent": parent_id})
    assert child.status_code == 201 and child.data["parent_name"] == "Bilim Kurgu"
    child_id = child.data["id"]

    # Kendi ust kategorisi ve dongusel ust kategori reddedilir
    assert staff.patch(f"{cat_url}{parent_id}/", {"parent": parent_id}).status_code == 400
    assert staff.patch(f"{cat_url}{parent_id}/", {"parent": child_id}).status_code == 400

    # Alt kategorisi olan kategori silinemez
    assert staff.delete(f"{cat_url}{parent_id}/").status_code == 400

    # Kitabi olan kategori silinemez
    book.categories.add(child_id)
    assert staff.delete(f"{cat_url}{child_id}/").status_code == 400

    # Baglantilar kalkinca silinebilir
    book.categories.clear()
    assert staff.delete(f"{cat_url}{child_id}/").status_code == 204
    assert staff.delete(f"{cat_url}{parent_id}/").status_code == 204


def test_book_advanced_filtering(book, client_for):
    c = client_for()
    sci = Category.objects.create(name="Bilim Kurgu")
    rom = Category.objects.create(name="Romantik")
    book.year = 1949
    book.save()
    book.categories.add(sci)

    b2 = Book.objects.create(title="Unavailable Romance", year=2020)
    b2.categories.add(rom)
    Copy.objects.create(book=b2, barcode="B3", status=Copy.Status.ODUNCTE)

    assert [x["id"] for x in c.get(URL, {"category": sci.id}).data["results"]] == [book.id]
    assert [x["id"] for x in c.get(URL, {"year_min": 2000, "year_max": 2025}).data["results"]] == [b2.id]
    assert [x["id"] for x in c.get(URL, {"available": "1"}).data["results"]] == [book.id]
    assert [x["id"] for x in c.get(URL, {"available": "0"}).data["results"]] == [b2.id]

    assert c.get(URL, {"category": "abc"}).status_code == 400
    assert c.get(URL, {"year_min": "xyz"}).status_code == 400
    assert c.get(URL, {"year_min": 2022, "year_max": 2000}).status_code == 400
    assert c.get(URL, {"available": "maybe"}).status_code == 400


def test_cover_image_upload_and_validation(book, client_for, tmp_path):
    staff = client_for("Kütüphaneci")
    buf = BytesIO()
    Image.new("RGB", (20, 20), color=(30, 80, 160)).save(buf, format="PNG")
    valid_img = SimpleUploadedFile("cover.png", buf.getvalue(), content_type="image/png")

    with override_settings(MEDIA_ROOT=tmp_path):
        r = staff.patch(f"{URL}{book.id}/", {"cover_image": valid_img}, format="multipart")
        assert r.status_code == 200, r.data
        assert r.data["cover_image"] and "covers/cover" in r.data["cover_image"]

        bad_ext = SimpleUploadedFile("cover.txt", b"hello", content_type="text/plain")
        assert staff.patch(f"{URL}{book.id}/", {"cover_image": bad_ext}, format="multipart").status_code == 400

        big_file = SimpleUploadedFile("big.png", b"0" * (2 * 1024 * 1024 + 10), content_type="image/png")
        assert staff.patch(f"{URL}{book.id}/", {"cover_image": big_file}, format="multipart").status_code == 400

        assert staff.delete(f"{URL}{book.id}/cover/").status_code == 204
        book.refresh_from_db()
        assert not book.cover_image


def test_deactivate_cancels_active_reservations_without_reassigning(client_for):
    staff = client_for("Kütüphaneci")
    b = Book.objects.create(title="Dune")
    copy_ready = Copy.objects.create(book=b, barcode="DN01", status=Copy.Status.AYRILDI)
    Copy.objects.create(book=b, barcode="DN02", status=Copy.Status.ODUNCTE)

    m_ready = Member.objects.create(name="Hazır Üye")
    u_wait = User.objects.create_user("bekleyen_uye", password="x")
    m_wait = Member.objects.create(user=u_wait, name="Bekleyen Üye")
    m_done = Member.objects.create(name="Eski Üye")

    r_ready = Reservation.objects.create(
        book=b,
        member=m_ready,
        copy=copy_ready,
        status=Reservation.Status.HAZIR,
        pickup_deadline=timezone.now() + timedelta(days=3),
    )
    r_wait = Reservation.objects.create(book=b, member=m_wait, status=Reservation.Status.BEKLIYOR)
    r_done = Reservation.objects.create(book=b, member=m_done, status=Reservation.Status.TAMAMLANDI)

    resp = staff.delete(f"{URL}{b.id}/")
    assert resp.status_code == 204

    b.refresh_from_db()
    r_ready.refresh_from_db()
    r_wait.refresh_from_db()
    r_done.refresh_from_db()
    copy_ready.refresh_from_db()

    assert b.is_active is False
    assert r_ready.status == Reservation.Status.IPTAL
    assert r_wait.status == Reservation.Status.IPTAL
    assert r_done.status == Reservation.Status.TAMAMLANDI
    assert copy_ready.status == Copy.Status.MUSAIT

    # Bekleyen uye icin gereksiz ayirma logu veya bildirim uretilmemeli
    assert not AuditLog.objects.filter(action="REZERVASYON_AYRILDI").exists()
    assert not Notification.objects.filter(user=u_wait, type=Notification.Type.NUSHA_AYRILDI).exists()

    book_log = AuditLog.objects.get(action="KITAP_HIZMET_DISI", entity="Book", entity_id=str(b.id))
    assert "2 aktif rezervasyon iptal edildi" in book_log.detail
    assert AuditLog.objects.filter(action="REZERVASYON_IPTAL", entity="Reservation").count() == 2


def test_returned_copy_of_deactivated_book_stays_available(client_for):
    staff = client_for("Admin")
    b = Book.objects.create(title="Vakıf")
    copy_loaned = Copy.objects.create(book=b, barcode="VK01", status=Copy.Status.ODUNCTE)
    m_borrower = Member.objects.create(name="Ödünç Alan")
    m_wait = Member.objects.create(name="Sıradaki Üye")
    today = timezone.localdate()

    loan = Loan.objects.create(
        copy=copy_loaned,
        member=m_borrower,
        loan_date=today - timedelta(days=5),
        due_date=today + timedelta(days=9),
    )
    r_wait = Reservation.objects.create(book=b, member=m_wait, status=Reservation.Status.BEKLIYOR)

    assert staff.delete(f"{URL}{b.id}/").status_code == 204
    r_wait.refresh_from_db()
    assert r_wait.status == Reservation.Status.IPTAL

    # Oduncteki nusha sonradan iade edilirse kimseye ayrilmadan Musait kalmali
    odunc_servis.iade_al(loan, today=today, user=staff.user)
    copy_loaned.refresh_from_db()
    assert copy_loaned.status == Copy.Status.MUSAIT
    assert not AuditLog.objects.filter(action="REZERVASYON_AYRILDI").exists()
