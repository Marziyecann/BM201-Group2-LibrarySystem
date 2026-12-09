"""K-4 parola degistirme (ilk giriste zorunlu) ve K-5 e-postayla parola sifirlama."""
import re

import pytest
from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from rest_framework.test import APIClient

from kimlik import services
from kimlik.models import PasswordState
from kimlik.roles import KUTUPHANECI, UYE

pytestmark = pytest.mark.django_db
NEW = "Yeni-Parola-2026"


@pytest.fixture(autouse=True)
def clear_throttle():
    cache.clear()


def login(username, password):
    c = APIClient()
    r = c.post("/api/kimlik/login/", {"username": username, "password": password}, format="json")
    assert r.status_code == 200, r.data
    return c, r.data


@pytest.fixture
def temp_account():
    """Personelin actigi gibi gecici parolali hesap (K-3 / U-1 ayni servisi kullanir)."""
    return services.hesap_olustur(username="ayse@ornek.test", role=UYE, email="ayse@ornek.test")


# --- K-4 ---------------------------------------------------------------------

def test_new_account_must_change_password_before_using_api(temp_account):
    user, parola = temp_account
    c, me = login(user.username, parola)
    assert me["must_change_password"] is True
    r = c.get("/api/odunc/loans/")
    assert r.status_code == 403 and r.json()["code"] == "password_change_required"
    assert c.get("/api/kimlik/me/").status_code == 200  # me, cikis ve parola degistirme serbest

    r = c.post("/api/kimlik/password/", {"old_password": parola, "new_password": NEW}, format="json")
    assert r.status_code == 200 and r.data["must_change_password"] is False
    assert c.get("/api/odunc/loans/").status_code == 200  # oturum kapanmadi, API acildi
    assert PasswordState.objects.get(user=user).changed_at is not None
    login(user.username, NEW)


def test_change_password_rules(temp_account):
    user, parola = temp_account
    c, _ = login(user.username, parola)
    cases = [
        ("yanlis", NEW, "Mevcut parola hatalı."),
        (parola, parola, "farklı olmalı"),
        (parola, "12345678", "sayısal"),        # Django dogrulayicilari (oneri raporu 11)
        (parola, "kisa1", "8 karakter"),
    ]
    for old, new, message in cases:
        r = c.post("/api/kimlik/password/", {"old_password": old, "new_password": new}, format="json")
        assert r.status_code == 400 and message in r.data["detail"], (new, r.data)
    assert services.parola_degismeli(user)


def test_existing_accounts_without_state_are_not_forced():
    """createsuperuser ve demo hesaplarinin PasswordState kaydi yok: zorunlu degil."""
    User.objects.create_user("eski", password="Kutuphane-2026")
    c, me = login("eski", "Kutuphane-2026")
    assert me["must_change_password"] is False
    assert c.get("/api/odunc/loans/").status_code == 200


def test_password_change_requires_login():
    r = APIClient().post("/api/kimlik/password/", {"old_password": "a", "new_password": NEW}, format="json")
    assert r.status_code == 403


def test_staff_created_by_admin_also_must_change(api_client):
    from kimlik.roles import ADMIN
    admin = api_client(ADMIN)
    r = admin.post("/api/kimlik/staff/", {"username": "zeynep", "role": KUTUPHANECI}, format="json")
    _, me = login("zeynep", r.data["temporary_password"])
    assert me["must_change_password"] is True


# --- K-5 ---------------------------------------------------------------------

def reset_link():
    assert len(mail.outbox) == 1
    uid, token = re.search(r"/parola-sifirla/([^/]+)/(\S+)", mail.outbox[0].body).groups()
    return uid, token


def test_reset_by_email_sets_new_password_and_clears_must_change(temp_account):
    user, _ = temp_account
    r = APIClient().post("/api/kimlik/password-reset/", {"email": "AYSE@ornek.test"}, format="json")
    assert r.status_code == 200
    assert mail.outbox[0].to == ["ayse@ornek.test"]
    uid, token = reset_link()

    r = APIClient().post("/api/kimlik/password-reset/confirm/", {"uid": uid, "token": token, "new_password": NEW}, format="json")
    assert r.status_code == 200, r.data
    _, me = login(user.username, NEW)
    assert me["must_change_password"] is False

    # Token tek kullanimlik: parola degisince gecersizdir.
    r = APIClient().post("/api/kimlik/password-reset/confirm/", {"uid": uid, "token": token, "new_password": "Baska-Parola-99"}, format="json")
    assert r.status_code == 400 and "geçersiz" in r.data["detail"]


def test_reset_response_does_not_reveal_whether_email_exists(temp_account):
    known = APIClient().post("/api/kimlik/password-reset/", {"email": "ayse@ornek.test"}, format="json")
    unknown = APIClient().post("/api/kimlik/password-reset/", {"email": "yok@ornek.test"}, format="json")
    assert (known.status_code, known.data) == (unknown.status_code, unknown.data)
    assert len(mail.outbox) == 1  # yalnizca kayitli adrese gitti


def test_reset_rejects_bad_token_and_weak_password(temp_account):
    user, _ = temp_account
    APIClient().post("/api/kimlik/password-reset/", {"email": "ayse@ornek.test"}, format="json")
    uid, token = reset_link()
    bad = APIClient().post("/api/kimlik/password-reset/confirm/", {"uid": uid, "token": "yanlis-token", "new_password": NEW}, format="json")
    assert bad.status_code == 400
    garbage = APIClient().post("/api/kimlik/password-reset/confirm/", {"uid": "!!", "token": token, "new_password": NEW}, format="json")
    assert garbage.status_code == 400
    weak = APIClient().post("/api/kimlik/password-reset/confirm/", {"uid": uid, "token": token, "new_password": "12345678"}, format="json")
    assert weak.status_code == 400 and "sayısal" in weak.data["detail"]


def test_inactive_account_gets_no_reset_mail(temp_account):
    user, _ = temp_account
    User.objects.filter(pk=user.pk).update(is_active=False)
    APIClient().post("/api/kimlik/password-reset/", {"email": "ayse@ornek.test"}, format="json")
    assert mail.outbox == []
