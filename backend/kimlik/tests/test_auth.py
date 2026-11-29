"""K-1 giris/cikis, K-2 roller."""
import pytest
from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.cache import cache
from rest_framework.test import APIClient

from kimlik.roles import ADMIN, KUTUPHANECI, UYE, roles_of
from uyelik.models import Member

pytestmark = pytest.mark.django_db
PASSWORD = "Kutuphane-2026"


@pytest.fixture(autouse=True)
def clear_throttle():
    cache.clear()  # giris deneme sayaci testler arasinda tasinmasin


def make_user(username="ayse", role=None, **kw):
    user = User.objects.create_user(username, password=PASSWORD, **kw)
    if role:
        user.groups.add(Group.objects.get(name=role))
    return user


def test_role_groups_exist_after_migrate():
    assert set(Group.objects.values_list("name", flat=True)) >= {ADMIN, KUTUPHANECI, UYE}


def test_login_sets_session_and_returns_roles_and_member():
    user = make_user(role=UYE)
    Member.objects.create(user=user, name="Ayşe Yılmaz")
    c = APIClient()
    r = c.post("/api/kimlik/login/", {"username": "ayse", "password": PASSWORD}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["roles"] == [UYE] and r.data["member"]["name"] == "Ayşe Yılmaz"
    assert c.get("/api/kimlik/me/").data["username"] == "ayse"  # oturum cerezi calisiyor


def test_wrong_password_and_inactive_user_get_same_error():
    make_user()
    make_user("pasif", is_active=False)
    c = APIClient()
    for username, password in [("ayse", "yanlis"), ("pasif", PASSWORD), ("yok", PASSWORD)]:
        r = c.post("/api/kimlik/login/", {"username": username, "password": password}, format="json")
        assert r.status_code == 400 and r.data["detail"] == "Kullanıcı adı veya parola hatalı."


def test_login_is_throttled_after_five_attempts_per_minute():
    make_user()
    c = APIClient()
    codes = [c.post("/api/kimlik/login/", {"username": "ayse", "password": "x"}, format="json").status_code for _ in range(6)]
    assert codes == [400] * 5 + [429]


def test_login_requires_csrf_token():
    make_user()
    c = APIClient(enforce_csrf_checks=True)
    body = {"username": "ayse", "password": PASSWORD}
    assert c.post("/api/kimlik/login/", body, format="json").status_code == 403
    c.get("/api/kimlik/csrf/")
    token = c.cookies["csrftoken"].value
    assert c.post("/api/kimlik/login/", body, format="json", HTTP_X_CSRFTOKEN=token).status_code == 200


def test_logout_ends_session():
    make_user()
    c = APIClient()
    c.post("/api/kimlik/login/", {"username": "ayse", "password": PASSWORD}, format="json")
    assert c.post("/api/kimlik/logout/").status_code == 204
    assert c.get("/api/kimlik/me/").status_code == 403


def test_me_requires_login():
    assert APIClient().get("/api/kimlik/me/").status_code == 403


def test_superuser_counts_as_admin_and_roles_are_ordered():
    su = User.objects.create_superuser("root", password=PASSWORD)
    assert roles_of(su) == [ADMIN]
    both = make_user("iki", role=KUTUPHANECI)
    both.groups.add(Group.objects.get(name=ADMIN))
    assert roles_of(both) == [ADMIN, KUTUPHANECI]


def test_session_expires_after_30_minutes_of_inactivity():
    assert settings.SESSION_COOKIE_AGE == 30 * 60 and settings.SESSION_SAVE_EVERY_REQUEST
    assert settings.SESSION_COOKIE_HTTPONLY and not settings.CSRF_COOKIE_HTTPONLY
