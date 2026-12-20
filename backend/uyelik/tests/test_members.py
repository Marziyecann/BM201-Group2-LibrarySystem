"""U-1 uye kaydi ve giris hesabi, U-2 arama/duzenleme, U-3 elle askiya alma/aktiflestirme."""
from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from rest_framework.test import APIClient

from ceza.models import Fine
from katalog.models import Book, Category, Copy
from kimlik.roles import KUTUPHANECI, UYE, roles_of
from odunc.models import Loan
from uyelik.models import Member
from yonetim.models import AuditLog

pytestmark = pytest.mark.django_db
URL = "/api/uyelik/members/"


@pytest.fixture
def staff(api_client):
    return api_client(KUTUPHANECI)


def register(staff, **kw):
    body = {"name": "Ayşe Yılmaz", "email": "Ayse@ornek.test", "phone": "05551112233", **kw}
    return staff.post(URL, body, format="json")


def test_register_creates_member_and_login_account(staff):
    cache.clear()
    fantastik = Category.objects.create(name="Fantastik")
    r = register(staff, categories=[fantastik.id])
    assert r.status_code == 201, r.data
    member = Member.objects.get(id=r.data["id"])
    assert member.user.username == "ayse@ornek.test" == r.data["username"]
    assert roles_of(member.user) == [UYE] and list(member.categories.all()) == [fantastik]
    parola = r.data["temporary_password"]
    assert not member.user.password.endswith(parola)  # yalnizca hash saklanir
    login = APIClient().post("/api/kimlik/login/", {"username": "ayse@ornek.test", "password": parola}, format="json")
    assert login.status_code == 200 and login.data["member"]["id"] == member.id
    assert "temporary_password" not in staff.get(f"{URL}{member.id}/").data


def test_register_rejects_missing_or_duplicate_email(staff):
    assert register(staff, email="").status_code == 400
    assert register(staff).status_code == 201
    r = register(staff, email="AYSE@ornek.test", name="Başka")
    assert r.status_code == 400 and "e-posta" in r.data["detail"]
    assert Member.objects.count() == 1


@pytest.mark.parametrize("method", ["get", "post"])
def test_members_cannot_use_member_api(api_client, method):
    assert getattr(api_client(UYE), method)(URL, {}, format="json").status_code == 403


def test_search_by_name_email_phone_and_number(staff):
    a = Member.objects.create(name="Ayşe Yılmaz", email="ayse@x.test", phone="05550000001")
    Member.objects.create(name="Mehmet Kaya", email="mehmet@x.test", phone="05550000002")
    for q in ["yılmaz", "ayse@", "0000001", str(a.id)]:
        assert [m["id"] for m in staff.get(URL, {"search": q}).data["results"]] == [a.id], q


def test_edit_member_and_email_change_updates_login(staff):
    member = Member.objects.get(id=register(staff).data["id"])
    r = staff.patch(f"{URL}{member.id}/", {"email": "yeni@ornek.test", "phone": "05559998877"}, format="json")
    assert r.status_code == 200, r.data
    member.refresh_from_db()
    assert (member.email, member.phone, member.user.username) == ("yeni@ornek.test", "05559998877", "yeni@ornek.test")
    # durum alanlari duzenlemeyle degismez (yalnizca askiya alma/aktiflestirme)
    staff.patch(f"{URL}{member.id}/", {"status": "ASKIDA"}, format="json")
    member.refresh_from_db()
    assert member.status == Member.Status.AKTIF


def test_manual_suspend_and_activate(staff):
    member = Member.objects.create(name="Ayşe")
    r = staff.post(f"{URL}{member.id}/suspend/")
    assert r.status_code == 200 and (r.data["status"], r.data["suspension_reason"]) == ("ASKIDA", "ELLE")
    assert staff.post(f"{URL}{member.id}/suspend/").status_code == 400  # zaten askida
    r = staff.post(f"{URL}{member.id}/activate/")
    assert r.status_code == 200 and (r.data["status"], r.data["suspension_reason"]) == ("AKTIF", "")
    assert staff.post(f"{URL}{member.id}/activate/").status_code == 400  # zaten aktif


def test_debt_suspension_cannot_be_lifted_by_hand_but_manual_overrides_it(staff):
    member = Member.objects.create(name="Ayşe", status="ASKIDA", suspension_reason="BORC")
    r = staff.post(f"{URL}{member.id}/activate/")
    assert r.status_code == 400 and "otomatik" in r.data["detail"]
    # Elle askiya alinirsa neden Elle olur: borc odense de kendiliginden acilmaz (10.4).
    assert staff.post(f"{URL}{member.id}/suspend/").data["suspension_reason"] == "ELLE"


@pytest.mark.parametrize("borc, beklenen", [("20", ("AKTIF", "")), ("60", ("ASKIDA", "BORC"))])
def test_manual_activation_applies_debt_rule_at_once(staff, borc, beklenen):
    # Borcu limitte (50 TL) olan uye elle aktiflestirilince gece isini beklemeden Borc nedeniyle askiya gecer.
    member = Member.objects.create(name="Ayşe", status="ASKIDA", suspension_reason="ELLE")
    copy = Copy.objects.create(book=Book.objects.create(title="Kitap"), barcode="KB000001")
    loan = Loan.objects.create(copy=copy, member=member, loan_date=date(2026, 11, 1), due_date=date(2026, 11, 15),
                               return_date=date(2026, 11, 20), status=Loan.Status.IADE_EDILDI)
    Fine.objects.create(loan=loan, type=Fine.Type.GECIKME, amount=Decimal(borc))
    r = staff.post(f"{URL}{member.id}/activate/")
    assert r.status_code == 200 and (r.data["status"], r.data["suspension_reason"]) == beklenen
    member.refresh_from_db()
    assert (member.status, member.suspension_reason) == beklenen
    logs = AuditLog.objects.filter(entity="Member", entity_id=str(member.pk)).order_by("id")
    expected_logs = [("UYE_AKTIFLESTI", staff.user)] + ([("UYE_ASKIYA_ALINDI", None)] if borc == "60" else [])
    assert [(a.action, a.user) for a in logs] == expected_logs


def test_create_account_for_seed_member(staff):
    cache.clear()
    seed = Member.objects.create(id=5, name="Seed Üye", email="seed@ornek.test")
    r = staff.post(f"{URL}{seed.id}/create-account/")
    assert r.status_code == 201 and r.data["username"] == "seed@ornek.test"
    assert staff.post(f"{URL}{seed.id}/create-account/").status_code == 400  # ikinci hesap yok
    no_email = Member.objects.create(name="E-postasız")
    assert staff.post(f"{URL}{no_email.id}/create-account/").status_code == 400
    assert User.objects.filter(username="seed@ornek.test").count() == 1


def test_member_cannot_be_deleted(staff):
    member = Member.objects.create(name="Ayşe")
    assert staff.delete(f"{URL}{member.id}/").status_code == 405
