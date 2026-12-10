"""Kimlik ve uyelik islemlerinin audit log (Y-2) kayitlari; rapor 11: giris, hesap, parola ve uye durumu."""
import re

import pytest
from django.core import mail
from django.core.cache import cache
from rest_framework.test import APIClient

from kimlik import services
from kimlik.roles import ADMIN, KUTUPHANECI, UYE
from uyelik.models import Member
from yonetim.models import AuditLog

pytestmark = pytest.mark.django_db
NEW = "Yeni-Parola-2026"


@pytest.fixture(autouse=True)
def clear_throttle():
    cache.clear()


def actions(**filters):
    return list(AuditLog.objects.filter(**filters).order_by("id").values_list("action", flat=True))


def test_login_success_and_failure_are_audited():
    user, parola = services.hesap_olustur(username="zeynep", role=KUTUPHANECI)
    c = APIClient()
    assert c.post("/api/kimlik/login/", {"username": "zeynep", "password": "yanlis"}, format="json").status_code == 400
    assert c.post("/api/kimlik/login/", {"username": "zeynep", "password": parola}, format="json").status_code == 200
    failed, ok = AuditLog.objects.filter(action__startswith="GIRIS").order_by("id")
    assert (failed.action, failed.user, failed.detail) == ("GIRIS_BASARISIZ", None, "zeynep")
    assert (ok.action, ok.user) == ("GIRIS", user)


def test_password_change_and_reset_are_audited():
    user, parola = services.hesap_olustur(username="ayse@ornek.test", role=UYE, email="ayse@ornek.test")
    services.parola_degistir(user, parola, NEW)
    APIClient().post("/api/kimlik/password-reset/", {"email": "ayse@ornek.test"}, format="json")
    uid, token = re.search(r"/parola-sifirla/([^/\s]+)/([^/\s]+)", mail.outbox[0].body).groups()
    APIClient().post("/api/kimlik/password-reset/confirm/", {"uid": uid, "token": token, "new_password": NEW + "x"}, format="json")
    assert actions(entity="User", entity_id=str(user.pk)) == [
        "HESAP_ACILDI", "PAROLA_DEGISTIRILDI", "PAROLA_SIFIRLAMA_ISTENDI", "PAROLA_SIFIRLANDI"]
    assert AuditLog.objects.get(action="PAROLA_SIFIRLANDI").user == user


def test_staff_account_changes_record_the_admin(api_client):
    admin = api_client(ADMIN)
    staff_id = admin.post("/api/kimlik/staff/", {"username": "zeynep", "role": KUTUPHANECI}, format="json").data["id"]
    admin.patch(f"/api/kimlik/staff/{staff_id}/", {"role": ADMIN}, format="json")
    admin.patch(f"/api/kimlik/staff/{staff_id}/", {"is_active": False}, format="json")
    logs = AuditLog.objects.filter(entity="User", entity_id=str(staff_id)).order_by("id")
    assert [(a.action, a.user) for a in logs] == [
        ("HESAP_ACILDI", admin.user), ("ROL_DEGISTIRILDI", admin.user), ("HESAP_PASIFLESTIRILDI", admin.user)]


def test_member_registration_and_manual_suspension_are_audited(api_client):
    staff = api_client(KUTUPHANECI)
    r = staff.post("/api/uyelik/members/", {"name": "Ayşe Yılmaz", "email": "ayse@ornek.test"}, format="json")
    member = Member.objects.get(pk=r.data["id"])
    staff.post(f"/api/uyelik/members/{member.pk}/suspend/")
    staff.post(f"/api/uyelik/members/{member.pk}/activate/")
    logs = AuditLog.objects.filter(entity="Member", entity_id=str(member.pk)).order_by("id")
    assert [(a.action, a.user) for a in logs] == [
        ("UYE_KAYDEDILDI", staff.user), ("UYE_ASKIYA_ALINDI", staff.user), ("UYE_AKTIFLESTI", staff.user)]
    assert "Elle" in logs[1].detail
    assert AuditLog.objects.get(action="HESAP_ACILDI").user == staff.user
