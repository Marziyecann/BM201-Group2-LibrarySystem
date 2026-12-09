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


# --------------------------------------------------------------------------- N-3, N-4
def test_lost_on_overdue_loan_creates_late_and_lost_fines_and_audit(book, api_client):
    from datetime import timedelta
    from decimal import Decimal
    from django.utils import timezone
    from ceza.models import Fine
    from odunc.models import Loan
    from uyelik.models import Member
    from yonetim.models import AuditLog

    copy = book.copies.get()
    member = Member.objects.create(name="Ali", email="ali@test.com")
    Copy.objects.filter(pk=copy.pk).update(status=Copy.Status.ODUNCTE)
    today = timezone.localdate()
    loan = Loan.objects.create(copy=copy, member=member, loan_date=today - timedelta(days=20), due_date=today - timedelta(days=5))

    lib = api_client("Kütüphaneci")
    r = lib.post(f"{URL}{copy.id}/kayip/", format="json")
    assert r.status_code == 200, r.data
    assert r.data["status"] == "KAYIP"
    assert len(r.data["created_fines"]) == 2

    loan.refresh_from_db()
    member.refresh_from_db()
    assert loan.status == Loan.Status.KAYIP
    fines = {f.type: f for f in Fine.objects.filter(loan=loan)}
    assert fines[Fine.Type.GECIKME].amount == Decimal("10")
    assert fines[Fine.Type.KAYIP].amount == Decimal("200")
    assert member.status == Member.Status.ASKIDA and member.suspension_reason == Member.SuspensionReason.BORC
    assert AuditLog.objects.filter(action="NUSHA_KAYIP", entity="Copy", entity_id=str(copy.id)).exists()


def test_found_cancels_unpaid_lost_fine_keeps_late_fine_and_assigns_queue(book, api_client):
    from datetime import timedelta
    from django.utils import timezone
    from ceza.models import Fine
    from odunc.models import Loan
    from rezervasyon import services as rez_servis
    from rezervasyon.models import Reservation
    from uyelik.models import Member

    copy = book.copies.get()
    m1 = Member.objects.create(name="Ali", email="ali2@test.com")
    m2 = Member.objects.create(name="Veli", email="veli@test.com")
    Copy.objects.filter(pk=copy.pk).update(status=Copy.Status.ODUNCTE)
    today = timezone.localdate()
    loan = Loan.objects.create(copy=copy, member=m1, loan_date=today - timedelta(days=20), due_date=today - timedelta(days=3))
    res = rez_servis.rezervasyon_yap(m2, book)

    lib = api_client("Kütüphaneci")
    assert lib.post(f"{URL}{copy.id}/kayip/").status_code == 200

    r = lib.post(f"{URL}{copy.id}/bulundu/")
    assert r.status_code == 200, r.data
    assert r.data["status"] == "AYRILDI"
    assert r.data["assigned_reservation_id"] == res.id

    fines = {f.type: f for f in Fine.objects.filter(loan=loan)}
    assert fines[Fine.Type.KAYIP].status == Fine.Status.IPTAL
    assert fines[Fine.Type.KAYIP].cancel_reason == "bulundu"
    assert fines[Fine.Type.GECIKME].status == Fine.Status.ODENMEDI
    res.refresh_from_db()
    assert res.status == Reservation.Status.HAZIR and res.copy_id == copy.id


def test_found_does_not_refund_already_paid_lost_fine(book, api_client):
    from datetime import timedelta
    from django.utils import timezone
    from ceza import services as ceza_servis
    from ceza.models import Fine
    from odunc.models import Loan
    from uyelik.models import Member

    copy = book.copies.get()
    m = Member.objects.create(name="Zeynep", email="zeynep@test.com")
    Copy.objects.filter(pk=copy.pk).update(status=Copy.Status.ODUNCTE)
    today = timezone.localdate()
    loan = Loan.objects.create(copy=copy, member=m, loan_date=today - timedelta(days=5), due_date=today + timedelta(days=9))

    lib = api_client("Kütüphaneci")
    assert lib.post(f"{URL}{copy.id}/kayip/").status_code == 200
    lost_fine = Fine.objects.get(loan=loan, type=Fine.Type.KAYIP)
    ceza_servis.tahsil_et(lost_fine)

    r = lib.post(f"{URL}{copy.id}/bulundu/")
    assert r.status_code == 200 and r.data["status"] == "MUSAIT"
    lost_fine.refresh_from_db()
    assert lost_fine.status == Fine.Status.ODENDI


def test_damaged_on_active_loan_returns_loan_charges_fine_and_repair_works(book, api_client):
    from datetime import timedelta
    from django.utils import timezone
    from ceza.models import Fine
    from odunc.models import Loan
    from uyelik.models import Member

    copy = book.copies.get()
    m = Member.objects.create(name="Can", email="can@test.com")
    Copy.objects.filter(pk=copy.pk).update(status=Copy.Status.ODUNCTE)
    today = timezone.localdate()
    loan = Loan.objects.create(copy=copy, member=m, loan_date=today - timedelta(days=5), due_date=today + timedelta(days=9))

    lib = api_client("Kütüphaneci")
    r = lib.post(f"{URL}{copy.id}/hasar/")
    assert r.status_code == 200 and r.data["status"] == "HASARLI"
    assert len(r.data["created_fines"]) == 1 and r.data["created_fines"][0]["type"] == "HASAR"
    loan.refresh_from_db()
    assert loan.status == Loan.Status.IADE_EDILDI and loan.return_date == today
    assert Fine.objects.filter(loan=loan, type=Fine.Type.HASAR).exists()

    # Onarilinca tekrar musait
    r2 = lib.post(f"{URL}{copy.id}/onarildi/")
    assert r2.status_code == 200 and r2.data["status"] == "MUSAIT"


def test_retire_copy_n4_rules_and_permissions(book, api_client):
    from rezervasyon import services as rez_servis
    from rezervasyon.models import Reservation
    from uyelik.models import Member
    from yonetim.models import AuditLog

    copy = book.copies.get()
    member_client = api_client()
    for ep in ("kayip", "bulundu", "hasar", "onarildi", "hizmet-disi"):
        assert member_client.post(f"{URL}{copy.id}/{ep}/").status_code == 403

    lib = api_client("Kütüphaneci")
    # Oduncteki nusha hizmet disi birakilamaz
    Copy.objects.filter(pk=copy.pk).update(status=Copy.Status.ODUNCTE)
    assert lib.post(f"{URL}{copy.id}/hizmet-disi/").status_code == 400

    # Ayrilmis nusha hizmet disi birakilirsa Hazir rezervasyon Bekliyor'a doner
    m = Member.objects.create(name="Ayse", email="ayse_n4@test.com")
    res = rez_servis.rezervasyon_yap(m, book)
    rez_servis.siradakine_ayir(copy)
    r = lib.post(f"{URL}{copy.id}/hizmet-disi/")
    assert r.status_code == 200 and r.data["status"] == "HIZMET_DISI"
    res.refresh_from_db()
    assert res.status == Reservation.Status.BEKLIYOR and res.copy is None
    assert AuditLog.objects.filter(action="NUSHA_HIZMET_DISI", entity="Copy", entity_id=str(copy.id)).exists()
    # Tekrar hizmet disi birakilamaz
    assert lib.post(f"{URL}{copy.id}/hizmet-disi/").status_code == 400
