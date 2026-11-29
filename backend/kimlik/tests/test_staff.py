"""K-3 personel hesabi yonetimi (yalnizca Admin)."""
import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from rest_framework.test import APIClient

from kimlik.roles import ADMIN, KUTUPHANECI, UYE, roles_of

pytestmark = pytest.mark.django_db
URL = "/api/kimlik/staff/"


@pytest.fixture
def admin(api_client):
    return api_client(ADMIN, "admin")


def test_admin_creates_librarian_with_one_time_password(admin):
    cache.clear()
    r = admin.post(URL, {"username": "zeynep", "email": "z@kutuphane.test", "role": KUTUPHANECI}, format="json")
    assert r.status_code == 201, r.data
    parola = r.data["temporary_password"]
    assert r.data["role"] == KUTUPHANECI and len(parola) == 10
    user = User.objects.get(username="zeynep")
    assert roles_of(user) == [KUTUPHANECI] and user.check_password(parola)
    assert "temporary_password" not in admin.get(f"{URL}{user.id}/").data  # yalnizca bir kez gosterilir
    login = APIClient().post("/api/kimlik/login/", {"username": "zeynep", "password": parola}, format="json")
    assert login.status_code == 200


@pytest.mark.parametrize("role", [KUTUPHANECI, UYE])
def test_only_admin_manages_staff(api_client, role):
    c = api_client(role)
    assert c.get(URL).status_code == 403
    assert c.post(URL, {"username": "x", "role": KUTUPHANECI}, format="json").status_code == 403


def test_list_shows_only_staff(admin, api_client):
    api_client(KUTUPHANECI, "kutuphaneci")
    api_client(UYE, "uye")
    assert sorted(u["username"] for u in admin.get(URL).data["results"]) == ["admin", "kutuphaneci"]


def test_role_change_and_deactivation(admin, api_client):
    lib = api_client(KUTUPHANECI, "kutuphaneci").user
    r = admin.patch(f"{URL}{lib.id}/", {"role": ADMIN}, format="json")
    assert r.status_code == 200 and r.data["role"] == ADMIN and roles_of(lib) == [ADMIN]
    assert admin.patch(f"{URL}{lib.id}/", {"is_active": False}, format="json").data["is_active"] is False
    assert admin.delete(f"{URL}{lib.id}/").status_code == 405  # hesap silinmez


def test_admin_cannot_lock_themselves_out(admin):
    """Istegi yapan hep aktif bir Admin oldugu icin bu kural sistemde Admin'siz kalmayi da onler."""
    me = admin.user.id
    for body in ({"is_active": False}, {"role": KUTUPHANECI}):
        r = admin.patch(f"{URL}{me}/", body, format="json")
        assert r.status_code == 400 and "Kendi hesabınızı" in r.data["detail"]
    assert roles_of(admin.user) == [ADMIN] and User.objects.get(id=me).is_active
