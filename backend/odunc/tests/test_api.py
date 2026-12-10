"""Odunc API: rol bazli yetki ve kayit seviyesinde erisim (K-2, 11)."""
import pytest

from katalog.models import Book, Copy
from kimlik.roles import KUTUPHANECI, UYE
from odunc.models import Loan
from uyelik.models import Member

pytestmark = pytest.mark.django_db
URL = "/api/odunc/loans/"


@pytest.fixture
def staff(api_client):
    return api_client(KUTUPHANECI)


@pytest.fixture
def member_client(api_client):
    def make(name):
        c = api_client(UYE, name)
        c.member = Member.objects.create(user=c.user, name=name)
        return c
    return make


def copy(barcode):
    return Copy.objects.create(book=Book.objects.get_or_create(title="Dune")[0], barcode=barcode)


def test_staff_lends_by_barcode_and_takes_return(staff, member_client):
    ayse = member_client("ayse")
    copy("KB000001")
    r = staff.post(URL, {"member": ayse.member.id, "barcode": " kb000001 "}, format="json")
    assert r.status_code == 201, r.data
    assert (r.data["copy_barcode"], r.data["status"], r.data["is_overdue"]) == ("KB000001", "AKTIF", False)
    r = staff.post(f"{URL}{r.data['id']}/return/")
    assert r.status_code == 200 and r.data["status"] == "IADE_EDILDI"


def test_business_rule_errors_are_400_with_message(staff, member_client):
    ayse = member_client("ayse")
    Member.objects.filter(pk=ayse.member.pk).update(status="ASKIDA", suspension_reason="ELLE")
    copy("KB000001")
    r = staff.post(URL, {"member": ayse.member.id, "barcode": "KB000001"}, format="json")
    assert r.status_code == 400 and "Askıdaki" in str(r.data["detail"])
    assert staff.post(URL, {"member": ayse.member.id, "barcode": "YOK"}, format="json").status_code == 400


def test_member_cannot_lend_or_take_returns(staff, member_client):
    ayse = member_client("ayse")
    copy("KB000001")
    assert ayse.post(URL, {"member": ayse.member.id, "barcode": "KB000001"}, format="json").status_code == 403
    loan_id = staff.post(URL, {"member": ayse.member.id, "barcode": "KB000001"}, format="json").data["id"]
    assert ayse.post(f"{URL}{loan_id}/return/").status_code == 403


def test_member_sees_and_renews_only_own_loans(staff, member_client):
    ayse, mehmet = member_client("ayse"), member_client("mehmet")
    copy("A")
    copy("B")
    mine = staff.post(URL, {"member": ayse.member.id, "barcode": "A"}, format="json").data["id"]
    theirs = staff.post(URL, {"member": mehmet.member.id, "barcode": "B"}, format="json").data["id"]

    assert [x["id"] for x in ayse.get(URL).data["results"]] == [mine]
    assert ayse.get(f"{URL}{theirs}/").status_code == 404  # baskasinin kaydi: 404, 403 degil
    assert ayse.post(f"{URL}{theirs}/renew/").status_code == 404
    r = ayse.post(f"{URL}{mine}/renew/")
    assert r.status_code == 200 and r.data["renew_count"] == 1


def test_staff_filters(staff, member_client):
    ayse, mehmet = member_client("ayse"), member_client("mehmet")
    copy("A")
    copy("B")
    staff.post(URL, {"member": ayse.member.id, "barcode": "A"}, format="json")
    returned = staff.post(URL, {"member": mehmet.member.id, "barcode": "B"}, format="json").data["id"]
    staff.post(f"{URL}{returned}/return/")
    assert staff.get(URL).data["count"] == 2
    assert [x["member"] for x in staff.get(URL, {"status": "aktif"}).data["results"]] == [ayse.member.id]
    assert [x["id"] for x in staff.get(URL, {"member": mehmet.member.id}).data["results"]] == [returned]
    assert staff.get(URL, {"status": "YANLIS"}).status_code == 400


def test_anonymous_rejected():
    from rest_framework.test import APIClient
    assert APIClient().get(URL).status_code == 403
    assert not Loan.objects.exists()


# --- O-4 geciken oduncler, O-5 barkodla iade ---------------------------------

def lend_on(member, barcode, day):
    from odunc.services import odunc_ver
    return odunc_ver(member, Copy.objects.get(barcode=barcode), today=day)


def test_overdue_list_staff_only_with_days_and_fee(staff, member_client):
    from datetime import timedelta

    from django.utils import timezone
    ayse, mehmet = member_client("ayse"), member_client("mehmet")
    today = timezone.localdate()
    copy("A")
    copy("B")
    copy("C")
    lend_on(ayse.member, "A", today - timedelta(20))    # 6 gun gecikmis
    lend_on(mehmet.member, "C", today)                  # gecikmemis (once verilir: geciken varken verilemez)
    lend_on(mehmet.member, "B", today - timedelta(15))  # 1 gun gecikmis
    r = staff.get(f"{URL}overdue/")
    assert r.status_code == 200
    rows = [(x["copy_barcode"], x["days_overdue"], x["accrued_fee"]) for x in r.data["results"]]
    assert rows == [("A", 6, "12.00"), ("B", 1, "2.00")]  # en cok geciken once
    assert r.data["results"][0]["member_name"] == "ayse"
    assert [x["copy_barcode"] for x in staff.get(f"{URL}overdue/", {"member": mehmet.member.id}).data["results"]] == ["B"]
    assert ayse.get(f"{URL}overdue/").status_code == 403


def test_return_by_barcode_reports_fee_and_reservation(staff, member_client):
    from datetime import timedelta

    from django.utils import timezone

    from rezervasyon.models import Reservation
    ayse, mehmet = member_client("ayse"), member_client("mehmet")
    copy("KB000009")
    lend_on(ayse.member, "KB000009", timezone.localdate() - timedelta(17))  # 3 gun gecikmis
    Reservation.objects.create(book=Book.objects.get(title="Dune"), member=mehmet.member)

    r = staff.post(f"{URL}return-by-barcode/", {"barcode": " kb000009 "}, format="json")
    assert r.status_code == 200, r.data
    assert (r.data["status"], r.data["late_fee"]) == ("IADE_EDILDI", "6.00")
    assert r.data["reserved_for"]["member"] == mehmet.member.id
    again = staff.post(f"{URL}return-by-barcode/", {"barcode": "KB000009"}, format="json")
    assert again.status_code == 400 and "ödünçte değil" in again.data["detail"]
    assert ayse.post(f"{URL}return-by-barcode/", {"barcode": "KB000009"}, format="json").status_code == 403


def test_return_by_id_also_reports_fee(staff, member_client):
    ayse = member_client("ayse")
    copy("A")
    loan_id = staff.post(URL, {"member": ayse.member.id, "barcode": "A"}, format="json").data["id"]
    r = staff.post(f"{URL}{loan_id}/return/")
    assert (r.data["late_fee"], r.data["reserved_for"]) == (None, None)


def test_member_can_filter_own_loans_by_status(staff, member_client):
    """U-5: profil ekrani uyenin yalnizca elindeki kitaplarini ister; ?member= ile baskasina bakamaz."""
    ayse, mehmet = member_client("ayse"), member_client("mehmet")
    copy("A")
    copy("B")
    copy("C")
    returned = staff.post(URL, {"member": ayse.member.id, "barcode": "A"}, format="json").data["id"]
    staff.post(f"{URL}{returned}/return/")
    active = staff.post(URL, {"member": ayse.member.id, "barcode": "B"}, format="json").data["id"]
    staff.post(URL, {"member": mehmet.member.id, "barcode": "C"}, format="json")
    assert [x["id"] for x in ayse.get(URL, {"status": "AKTIF"}).data["results"]] == [active]
    assert {x["member"] for x in ayse.get(URL, {"member": mehmet.member.id}).data["results"]} == {ayse.member.id}
