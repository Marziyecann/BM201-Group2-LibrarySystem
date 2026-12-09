"""U-4 uyenin odunc ve ceza gecmisi (personel ozeti), U-5 uyenin kendi profil ekrani."""
from datetime import timedelta

import pytest
from django.utils import timezone

from ceza import services as ceza
from katalog.models import Book, Category, Copy
from kimlik.roles import KUTUPHANECI, UYE
from odunc.services import iade_al, odunc_ver
from uyelik.models import Member

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


@pytest.fixture
def staff(api_client):
    return api_client(KUTUPHANECI)


@pytest.fixture
def ayse(api_client):
    c = api_client(UYE, "ayse")
    c.member = Member.objects.create(user=c.user, name="Ayşe", email="ayse@ornek.test", phone="05551112233")
    c.member.categories.add(Category.objects.create(name="Bilim kurgu"))
    return c


def copy(barcode):
    return Copy.objects.create(book=Book.objects.create(title=f"Kitap {barcode}"), barcode=barcode)


def history(member):
    """Bir iade edilmis gec odunc (ceza 10 TL) ve 4 gundur geciken iki aktif odunc (16 TL birikmis)."""
    late = odunc_ver(member, copy("A"), today=TODAY - timedelta(40))
    iade_al(late, today=TODAY - timedelta(21))              # 5 gun gecikme
    odunc_ver(member, copy("B"), today=TODAY - timedelta(18))  # simdi 4 gun gecikmis
    odunc_ver(member, copy("C"), today=TODAY - timedelta(18))


# --- U-4 ---------------------------------------------------------------------

def test_staff_member_summary(staff, ayse):
    history(ayse.member)
    r = staff.get(f"/api/uyelik/members/{ayse.member.id}/summary/")
    assert r.status_code == 200
    assert r.data["loans"] == {"total": 3, "active": 2, "overdue": 2, "returned": 1, "lost": 0, "max_active": 5}
    assert r.data["debt"] == {"unpaid_fines": "10.00", "accrued_late_fees": "16.00", "total": "26.00", "limit": "50.00"}
    assert r.data["can_borrow"] is False and "geciken" in r.data["blockers"][0]


def test_summary_is_staff_only(ayse):
    assert ayse.get(f"/api/uyelik/members/{ayse.member.id}/summary/").status_code == 403


def test_clean_member_can_borrow(staff, ayse):
    r = staff.get(f"/api/uyelik/members/{ayse.member.id}/summary/")
    assert (r.data["can_borrow"], r.data["blockers"], r.data["debt"]["total"]) == (True, [], "0.00")


# --- U-5 ---------------------------------------------------------------------

def test_member_sees_own_profile_and_summary(ayse):
    history(ayse.member)
    r = ayse.get("/api/uyelik/me/")
    assert r.status_code == 200
    assert (r.data["name"], r.data["category_names"], r.data["username"]) == ("Ayşe", ["Bilim kurgu"], "ayse")
    assert r.data["summary"]["debt"]["total"] == "26.00"


def test_member_updates_only_phone(ayse):
    r = ayse.patch("/api/uyelik/me/", {"phone": "0555 999 88 77", "name": "Başka", "status": "AKTIF"}, format="json")
    assert r.status_code == 200 and r.data["phone"] == "0555 999 88 77"
    ayse.member.refresh_from_db()
    assert (ayse.member.name, ayse.member.phone) == ("Ayşe", "0555 999 88 77")
    bad = ayse.patch("/api/uyelik/me/", {"phone": "ara beni"}, format="json")
    assert bad.status_code == 400


def test_own_history_endpoints_are_filtered(ayse, api_client):
    """Uyenin gecmis listeleri kayit seviyesinde filtrelenir (oneri raporu 11)."""
    history(ayse.member)
    mehmet = Member.objects.create(name="Mehmet")
    other = odunc_ver(mehmet, copy("D"), today=TODAY - timedelta(30))
    iade_al(other, today=TODAY)
    assert {x["member"] for x in ayse.get("/api/odunc/loans/").data["results"]} == {ayse.member.id}
    assert {x["member"] for x in ayse.get("/api/ceza/").data["results"]} == {ayse.member.id}
    assert ceza.odenmemis_ceza(mehmet) > 0


def test_staff_without_member_record_gets_404(staff):
    assert staff.get("/api/uyelik/me/").status_code == 404
