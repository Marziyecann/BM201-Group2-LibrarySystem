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
