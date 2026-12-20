"""Y-1 ayarlar ekrani, Y-2 audit log goruntuleme, Y-3 filtreleme ve CSV/PDF disa aktarma."""
from datetime import datetime, timezone as dt_tz
from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from yonetim import services
from yonetim.models import AuditLog, Setting

pytestmark = pytest.mark.django_db
SETTINGS_URL = "/api/yonetim/settings/"
AUDIT_URL = "/api/yonetim/audit-logs/"


def test_default_settings_seeded_and_readable_by_admin(api_client):
    r = api_client("Admin").get(SETTINGS_URL)
    assert r.status_code == 200
    by_key = {item["key"]: item["value"] for item in r.data}
    assert by_key["loan_period_days"] == "14"
    assert by_key["max_active_loans"] == "5"
    assert by_key["daily_late_fee"] == "2"
    assert by_key["max_late_fee"] == "60"
    assert by_key["debt_limit"] == "50"
    assert by_key["lost_or_damaged_fee"] == "200"
    assert by_key["max_active_reservations"] == "3"
    assert by_key["reservation_pickup_days"] == "3"
    assert services.ayar_int("loan_period_days") == 14
    assert services.ayar_decimal("debt_limit") == Decimal("50")


def test_settings_admin_only_permissions(api_client):
    assert APIClient().get(SETTINGS_URL).status_code == 403
    assert api_client().get(SETTINGS_URL).status_code == 403
    lib = api_client("Kütüphaneci")
    assert lib.get(SETTINGS_URL).status_code == 403
    assert lib.patch(SETTINGS_URL, {"loan_period_days": "21"}, format="json").status_code == 403


def test_admin_updates_settings_and_writes_audit_log(api_client):
    admin = api_client("Admin")
    r = admin.patch(SETTINGS_URL, {"loan_period_days": "21", "daily_late_fee": "2.5"}, format="json")
    assert r.status_code == 200
    assert services.ayar_int("loan_period_days") == 21
    assert services.ayar_decimal("daily_late_fee") == Decimal("2.5")

    logs = list(AuditLog.objects.filter(action="AYAR_DEGISTIRILDI").order_by("entity_id"))
    assert len(logs) == 2
    assert {l.entity_id for l in logs} == {"loan_period_days", "daily_late_fee"}
    assert all(l.user_id == admin.user.id for l in logs)

    # Ayni degerle tekrar guncellemede yeni audit log yazilmaz
    r2 = admin.patch(f"{SETTINGS_URL}loan_period_days/", {"value": "21"}, format="json")
    assert r2.status_code == 200
    assert AuditLog.objects.filter(action="AYAR_DEGISTIRILDI").count() == 2


def test_settings_validation_rejects_invalid_values(api_client):
    admin = api_client("Admin")
    assert admin.patch(SETTINGS_URL, {"bilinmeyen": "10"}, format="json").status_code == 400
    assert admin.patch(SETTINGS_URL, {"loan_period_days": "0"}, format="json").status_code == 400
    assert admin.patch(SETTINGS_URL, {"loan_period_days": "abc"}, format="json").status_code == 400
    assert admin.patch(SETTINGS_URL, {"daily_late_fee": "-1"}, format="json").status_code == 400
    # Kayip/hasar bedeli 0 olamaz; ceza servisi 0 TL ceza yazamaz
    assert admin.patch(SETTINGS_URL, {"lost_or_damaged_fee": "0"}, format="json").status_code == 400
    assert admin.patch(SETTINGS_URL, {"lost_or_damaged_fee": "1"}, format="json").status_code == 200
    # Tavan gunluk cezadan kucuk olamaz
    r = admin.patch(SETTINGS_URL, {"daily_late_fee": "10", "max_late_fee": "5"}, format="json")
    assert r.status_code == 400 and "tavan" in r.data["detail"].lower()
    assert admin.get(f"{SETTINGS_URL}olmayan/").status_code == 404


def test_setting_fallback_when_row_missing():
    Setting.objects.filter(pk="reservation_pickup_days").delete()
    assert services.ayar_int("reservation_pickup_days") == 3


def test_audit_log_permissions_and_filtering(api_client):
    admin = api_client("Admin")
    other = User.objects.create_user("personel1", password="x")

    l1 = services.audit_yaz("NUSHA_KAYIP", "Copy", 10, user=other, detail="KB000010 kayıp")
    l2 = services.audit_yaz("AYAR_DEGISTIRILDI", "Setting", "debt_limit", user=admin.user, detail="50 -> 75")
    AuditLog.objects.filter(pk=l1.pk).update(timestamp=datetime(2026, 11, 1, 10, 0, tzinfo=dt_tz.utc))
    AuditLog.objects.filter(pk=l2.pk).update(timestamp=datetime(2026, 12, 1, 10, 0, tzinfo=dt_tz.utc))

    assert APIClient().get(AUDIT_URL).status_code == 403
    assert api_client().get(AUDIT_URL).status_code == 403
    assert api_client("Kütüphaneci").get(AUDIT_URL).status_code == 403

    assert admin.get(AUDIT_URL).data["count"] == 2
    assert admin.get(AUDIT_URL, {"action": "NUSHA_KAYIP"}).data["count"] == 1
    assert admin.get(AUDIT_URL, {"entity": "Setting"}).data["count"] == 1
    assert admin.get(AUDIT_URL, {"user": other.id}).data["count"] == 1
    assert admin.get(AUDIT_URL, {"date_from": "2026-11-15"}).data["count"] == 1
    assert admin.get(AUDIT_URL, {"date_to": "2026-11-15"}).data["count"] == 1
    assert admin.get(AUDIT_URL, {"search": "KB000010"}).data["count"] == 1

    # Gecersiz filtre 400
    assert admin.get(AUDIT_URL, {"user": "abc"}).status_code == 400
    assert admin.get(AUDIT_URL, {"date_from": "not-a-date"}).status_code == 400

    # Filtre secenekleri uc noktasi
    opts = admin.get(f"{AUDIT_URL}filters/")
    assert opts.status_code == 200
    assert "NUSHA_KAYIP" in opts.data["actions"]
    assert "Copy" in opts.data["entities"]


def test_audit_log_csv_and_pdf_export(api_client):
    admin = api_client("Admin")
    services.audit_yaz("NUSHA_HIZMET_DISI", "Copy", 7, user=admin.user, detail="KB000007 hizmet dışı bırakıldı")

    csv_resp = admin.get(f"{AUDIT_URL}export/csv/", {"action": "NUSHA_HIZMET_DISI"})
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp["Content-Type"]
    text = csv_resp.content.decode("utf-8-sig")
    assert "NUSHA_HIZMET_DISI" in text and "hizmet dışı bırakıldı" in text

    pdf_resp = admin.get(f"{AUDIT_URL}export/pdf/")
    assert pdf_resp.status_code == 200
    assert pdf_resp["Content-Type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")

    assert api_client("Kütüphaneci").get(f"{AUDIT_URL}export/csv/").status_code == 403
