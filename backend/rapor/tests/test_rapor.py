"""RP-1 dashboard, RP-2 populer kitap/kategori, RP-3 geciken/ceza raporu, RP-4 CSV, RP-5 PDF."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from ceza.models import Fine
from katalog.models import Author, Book, Category, Copy
from odunc.models import Loan
from rezervasyon.models import Reservation
from uyelik.models import Member

pytestmark = pytest.mark.django_db


@pytest.fixture
def sample_data():
    today = timezone.localdate()
    cat_bk = Category.objects.create(name="Bilim Kurgu")
    cat_kl = Category.objects.create(name="Klasik")
    auth = Author.objects.create(name="Frank Herbert")

    b1 = Book.objects.create(title="Dune", turkish_title="Dune")
    b1.authors.add(auth)
    b1.categories.add(cat_bk)
    b2 = Book.objects.create(title="Crime and Punishment", turkish_title="Suç ve Ceza")
    b2.categories.add(cat_kl)

    c1 = Copy.objects.create(book=b1, barcode="KB000001", status=Copy.Status.ODUNCTE)
    c2 = Copy.objects.create(book=b1, barcode="KB000002", status=Copy.Status.MUSAIT)
    c3 = Copy.objects.create(book=b2, barcode="KB000003", status=Copy.Status.KAYIP)

    m1 = Member.objects.create(name="Ayşe Yılmaz", email="ayse@test.com")
    m2 = Member.objects.create(name="Mehmet Demir", email="mehmet@test.com", status=Member.Status.ASKIDA, suspension_reason=Member.SuspensionReason.BORC)

    # 1 gecikmis aktif odunc, 2 kapanmis odunc (Dune toplam 2, Suc ve Ceza 1)
    l_over = Loan.objects.create(copy=c1, member=m1, loan_date=today - timedelta(days=20), due_date=today - timedelta(days=6))
    l_done = Loan.objects.create(
        copy=c2, member=m2, loan_date=today - timedelta(days=30), due_date=today - timedelta(days=16),
        return_date=today - timedelta(days=18), status=Loan.Status.IADE_EDILDI,
    )
    l_lost = Loan.objects.create(
        copy=c3, member=m2, loan_date=today - timedelta(days=40), due_date=today - timedelta(days=26), status=Loan.Status.KAYIP,
    )

    Fine.objects.create(loan=l_lost, type=Fine.Type.KAYIP, amount=Decimal("200.00"))
    Fine.objects.create(loan=l_done, type=Fine.Type.GECIKME, amount=Decimal("10.00"), status=Fine.Status.ODENDI, paid_date=today)
    Reservation.objects.create(book=b2, member=m1, status=Reservation.Status.BEKLIYOR)
    return {"b1": b1, "b2": b2, "l_over": l_over}


def test_reports_admin_only_permissions(api_client):
    endpoints = [
        "/api/rapor/dashboard/",
        "/api/rapor/populer/",
        "/api/rapor/geciken-ve-cezalar/",
        "/api/rapor/export/dashboard/csv/",
        "/api/rapor/export/dashboard/pdf/",
    ]
    anon = APIClient()
    member = api_client()
    lib = api_client("Kütüphaneci")
    for url in endpoints:
        assert anon.get(url).status_code == 403
        assert member.get(url).status_code == 403
        assert lib.get(url).status_code == 403


def test_rp1_dashboard_metrics_and_charts(sample_data, api_client):
    r = api_client("Admin").get("/api/rapor/dashboard/")
    assert r.status_code == 200
    d = r.data
    assert d["total_books"] == 2 and d["active_books"] == 2
    assert d["total_copies"] == 3 and d["available_copies"] == 1 and d["borrowed_copies"] == 1 and d["lost_copies"] == 1
    assert d["total_members"] == 2 and d["active_members"] == 1 and d["suspended_members"] == 1
    assert d["active_loans"] == 1 and d["overdue_loans"] == 1 and d["total_loans"] == 3
    assert d["active_reservations"] == 1 and d["waiting_reservations"] == 1
    assert d["unpaid_fines_count"] == 1 and Decimal(d["unpaid_fines_total"]) == Decimal("200.00")
    assert Decimal(d["paid_fines_total"]) == Decimal("10.00")
    assert len(d["monthly_loans"]) == 12
    assert sum(x["count"] for x in d["copy_status_distribution"]) == 3


def test_rp2_popular_books_and_categories(sample_data, api_client):
    admin = api_client("Admin")
    r = admin.get("/api/rapor/populer/", {"limit": 5})
    assert r.status_code == 200
    assert r.data["top_books"][0]["title"] == "Dune"
    assert r.data["top_books"][0]["loan_count"] == 2
    assert r.data["top_categories"][0]["name"] == "Bilim Kurgu"
    assert r.data["top_categories"][0]["loan_count"] == 2

    # Gecersiz parametre 400
    assert admin.get("/api/rapor/populer/", {"limit": "abc"}).status_code == 400
    assert admin.get("/api/rapor/populer/", {"date_from": "bad"}).status_code == 400


def test_rp3_overdue_and_fines_report(sample_data, api_client):
    r = api_client("Admin").get("/api/rapor/geciken-ve-cezalar/")
    assert r.status_code == 200
    d = r.data
    assert d["summary"]["overdue_count"] == 1
    assert Decimal(d["summary"]["accrued_late_fee_total"]) == Decimal("12")  # 6 gun x 2 TL
    assert d["summary"]["unpaid_fines_count"] == 1
    assert Decimal(d["summary"]["unpaid_fines_total"]) == Decimal("200.00")
    assert d["summary"]["paid_fines_count"] == 1
    assert len(d["overdue_loans"]) == 1 and d["overdue_loans"][0]["copy_barcode"] == "KB000001"
    assert len(d["recent_fines"]) == 2


@pytest.mark.parametrize("report_type", ["dashboard", "populer", "geciken", "cezalar"])
def test_rp4_csv_and_rp5_pdf_exports(sample_data, api_client, report_type):
    admin = api_client("Admin")

    csv_r = admin.get(f"/api/rapor/export/{report_type}/csv/")
    assert csv_r.status_code == 200
    assert "text/csv" in csv_r["Content-Type"]
    assert csv_r.content.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM
    assert "attachment;" in csv_r["Content-Disposition"]

    pdf_r = admin.get(f"/api/rapor/export/{report_type}/pdf/")
    assert pdf_r.status_code == 200
    assert pdf_r["Content-Type"] == "application/pdf"
    assert pdf_r.content.startswith(b"%PDF-")


def test_export_invalid_type_or_format_returns_400(api_client):
    admin = api_client("Admin")
    assert admin.get("/api/rapor/export/bilinmeyen/csv/").status_code == 400
    assert admin.get("/api/rapor/export/dashboard/xlsx/").status_code == 400


def test_rp3_accrued_total_counts_all_overdue_loans_not_only_listed(sample_data):
    # Ozet toplami listedeki satir sinirindan bagimsiz olmali
    from rapor import services

    today = timezone.localdate()
    extra = Copy.objects.create(book=sample_data["b2"], barcode="KB000004", status=Copy.Status.ODUNCTE)
    member = Member.objects.create(name="Zeynep", email="zeynep@test.com")
    Loan.objects.create(copy=extra, member=member, loan_date=today - timedelta(days=17), due_date=today - timedelta(days=3))
    d = services.geciken_ve_ceza_raporu(max_rows=1)
    assert d["summary"]["overdue_count"] == 2 and len(d["overdue_loans"]) == 1
    assert Decimal(d["summary"]["accrued_late_fee_total"]) == Decimal("18")  # 6x2 + 3x2
