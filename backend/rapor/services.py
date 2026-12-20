"""Raporlama servis katmani: RP-1 dashboard, RP-2 en cok odunc alinan kitap/kategori,
RP-3 geciken odunc ve ceza raporu, RP-4/RP-5 CSV ve PDF disa aktarma verisi.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from rest_framework import exceptions

from ceza import services as ceza_servis
from ceza.models import Fine
from config.api import IsKuraliHatasi
from katalog.models import Book, Category, Copy
from odunc.models import Loan
from rezervasyon.models import Reservation
from uyelik.models import Member


class RaporHatasi(IsKuraliHatasi):
    pass


def _parse_date(raw, field_name):
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise exceptions.ValidationError({field_name: "Geçerli tarih olmalı (YYYY-AA-GG)."})


def _parse_int(raw, field_name, default, min_val=1, max_val=3650):
    if raw in (None, ""):
        return default
    if not str(raw).isdigit():
        raise exceptions.ValidationError({field_name: "Pozitif tam sayı olmalı."})
    val = int(raw)
    if val < min_val or val > max_val:
        raise exceptions.ValidationError({field_name: f"{min_val} ile {max_val} arasında olmalı."})
    return val


def dashboard_ozeti(today=None):
    """RP-1: Temel kütüphane gostergeleri, nusha durum dagilimi ve son 12 aylik odunc grafigi."""
    today = today or timezone.localdate()

    copy_counts = dict(Copy.objects.values_list("status").annotate(c=Count("id")).values_list("status", "c"))
    copy_dist = [
        {"status": code, "label": label, "count": copy_counts.get(code, 0)}
        for code, label in Copy.Status.choices
    ]

    fine_totals = Fine.objects.aggregate(
        unpaid_count=Count("id", filter=Q(status=Fine.Status.ODENMEDI)),
        unpaid_total=Sum("amount", filter=Q(status=Fine.Status.ODENMEDI)),
        paid_total=Sum("amount", filter=Q(status=Fine.Status.ODENDI)),
    )

    # Son 12 takvim ayi (bugunun ayindan geriye 11 ay + bu ay)
    first_of_this_month = today.replace(day=1)
    months = []
    y, m = first_of_this_month.year, first_of_this_month.month
    for _ in range(12):
        months.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    months.reverse()
    start_date = date.fromisoformat(f"{months[0]}-01")

    raw_monthly = (
        Loan.objects.filter(loan_date__gte=start_date)
        .annotate(month=TruncMonth("loan_date"))
        .values("month")
        .annotate(count=Count("id"))
    )
    month_map = {row["month"].strftime("%Y-%m"): row["count"] for row in raw_monthly if row["month"]}
    monthly_loans = [{"month": key, "count": month_map.get(key, 0)} for key in months]

    waiting = Reservation.objects.filter(status=Reservation.Status.BEKLIYOR).count()
    ready = Reservation.objects.filter(status=Reservation.Status.HAZIR).count()

    return {
        "total_books": Book.objects.count(),
        "active_books": Book.objects.filter(is_active=True).count(),
        "total_copies": sum(copy_counts.values()),
        "available_copies": copy_counts.get(Copy.Status.MUSAIT, 0),
        "borrowed_copies": copy_counts.get(Copy.Status.ODUNCTE, 0),
        "reserved_copies": copy_counts.get(Copy.Status.AYRILDI, 0),
        "lost_copies": copy_counts.get(Copy.Status.KAYIP, 0),
        "damaged_copies": copy_counts.get(Copy.Status.HASARLI, 0),
        "inactive_copies": copy_counts.get(Copy.Status.HIZMET_DISI, 0),
        "total_members": Member.objects.count(),
        "active_members": Member.objects.filter(status=Member.Status.AKTIF).count(),
        "suspended_members": Member.objects.filter(status=Member.Status.ASKIDA).count(),
        "total_loans": Loan.objects.count(),
        "active_loans": Loan.objects.active().count(),
        "overdue_loans": Loan.objects.overdue(today).count(),
        "active_reservations": waiting + ready,
        "waiting_reservations": waiting,
        "ready_reservations": ready,
        "unpaid_fines_count": fine_totals["unpaid_count"] or 0,
        "unpaid_fines_total": str(fine_totals["unpaid_total"] or Decimal("0.00")),
        "paid_fines_total": str(fine_totals["paid_total"] or Decimal("0.00")),
        "copy_status_distribution": copy_dist,
        "monthly_loans": monthly_loans,
    }


def populer_raporu(params=None, today=None):
    """RP-2: En cok odunc alinan kitaplar ve kategoriler (?days=, ?date_from=, ?date_to=, ?limit=)."""
    params = params or {}
    today = today or timezone.localdate()
    limit = _parse_int(params.get("limit"), "limit", default=10, min_val=1, max_val=100)
    date_from = _parse_date(params.get("date_from"), "date_from")
    date_to = _parse_date(params.get("date_to"), "date_to")
    if days := _parse_int(params.get("days"), "days", default=None, min_val=1, max_val=3650):
        date_from = today - timedelta(days=days)

    loan_filter = Q()
    if date_from:
        loan_filter &= Q(copies__loans__loan_date__gte=date_from)
    if date_to:
        loan_filter &= Q(copies__loans__loan_date__lte=date_to)

    books_qs = (
        Book.objects.prefetch_related("authors")
        .annotate(
            loan_count=Count("copies__loans", filter=loan_filter, distinct=True),
            available_copies=Count("copies", filter=Q(copies__status=Copy.Status.MUSAIT), distinct=True),
        )
        .filter(loan_count__gt=0)
        .order_by("-loan_count", "title")[:limit]
    )
    top_books = [
        {
            "book_id": b.id,
            "title": b.title,
            "turkish_title": b.turkish_title,
            "authors": ", ".join(a.name for a in b.authors.all()),
            "loan_count": b.loan_count,
            "available_copies": b.available_copies,
        }
        for b in books_qs
    ]

    cat_filter = Q()
    if date_from:
        cat_filter &= Q(books__copies__loans__loan_date__gte=date_from)
    if date_to:
        cat_filter &= Q(books__copies__loans__loan_date__lte=date_to)

    cats_qs = (
        Category.objects.annotate(loan_count=Count("books__copies__loans", filter=cat_filter, distinct=True))
        .filter(loan_count__gt=0)
        .order_by("-loan_count", "name")[:limit]
    )
    top_categories = [
        {"category_id": c.id, "name": c.name, "loan_count": c.loan_count}
        for c in cats_qs
    ]

    return {
        "filters": {
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
            "limit": limit,
        },
        "top_books": top_books,
        "top_categories": top_categories,
    }


def geciken_ve_ceza_raporu(params=None, today=None, max_rows=200):
    """RP-3: Geciken aktif oduncler (biriken gecikme cezasiyla) ve ceza ozeti/listesi."""
    params = params or {}
    today = today or timezone.localdate()
    date_from = _parse_date(params.get("date_from"), "date_from")
    date_to = _parse_date(params.get("date_to"), "date_to")

    overdue_qs = (
        Loan.objects.overdue(today)
        .select_related("copy__book", "member")
        .order_by("due_date", "id")
    )
    overdue_loans = []
    oranlar = (ceza_servis.gunluk_gecikme_cezasi(), ceza_servis.gecikme_cezasi_tavani())
    # Ozet toplami tum geciken oduncleri kapsar; listede yalnizca ilk max_rows satir gosterilir.
    accrued_total = sum(
        (ceza_servis.gecikme_tutari(loan, today, oranlar) for loan in Loan.objects.overdue(today).only("due_date", "return_date")),
        Decimal("0"),
    )
    for loan in overdue_qs[:max_rows]:
        fee = ceza_servis.gecikme_tutari(loan, today, oranlar)
        overdue_loans.append(
            {
                "loan_id": loan.id,
                "member_id": loan.member_id,
                "member_name": loan.member.name,
                "member_email": loan.member.email,
                "book_title": loan.copy.book.title,
                "copy_barcode": loan.copy.barcode,
                "loan_date": loan.loan_date.isoformat(),
                "due_date": loan.due_date.isoformat(),
                "overdue_days": (today - loan.due_date).days,
                "accrued_fee": str(fee),
            }
        )

    fines_qs = Fine.objects.select_related("loan__member", "loan__copy__book")
    if date_from:
        fines_qs = fines_qs.filter(created_at__gte=timezone.make_aware(datetime.combine(date_from, time.min)))
    if date_to:
        fines_qs = fines_qs.filter(created_at__lte=timezone.make_aware(datetime.combine(date_to, time.max)))

    by_type_raw = {
        row["type"]: row
        for row in fines_qs.values("type").annotate(count=Count("id"), total=Sum("amount"))
    }
    fines_by_type = [
        {
            "type": code,
            "label": label,
            "count": by_type_raw.get(code, {}).get("count", 0),
            "total": str(by_type_raw.get(code, {}).get("total") or Decimal("0.00")),
        }
        for code, label in Fine.Type.choices
    ]

    by_status_raw = {
        row["status"]: row
        for row in fines_qs.values("status").annotate(count=Count("id"), total=Sum("amount"))
    }
    fines_by_status = [
        {
            "status": code,
            "label": label,
            "count": by_status_raw.get(code, {}).get("count", 0),
            "total": str(by_status_raw.get(code, {}).get("total") or Decimal("0.00")),
        }
        for code, label in Fine.Status.choices
    ]

    def _st(code):
        row = by_status_raw.get(code, {})
        return row.get("count", 0), str(row.get("total") or Decimal("0.00"))

    unpaid_c, unpaid_t = _st(Fine.Status.ODENMEDI)
    paid_c, paid_t = _st(Fine.Status.ODENDI)
    cancel_c, cancel_t = _st(Fine.Status.IPTAL)

    recent_fines = [
        {
            "fine_id": f.id,
            "loan_id": f.loan_id,
            "member_id": f.loan.member_id,
            "member_name": f.loan.member.name,
            "book_title": f.loan.copy.book.title,
            "type": f.type,
            "type_display": f.get_type_display(),
            "amount": str(f.amount),
            "status": f.status,
            "status_display": f.get_status_display(),
            "created_at": f.created_at.isoformat(),
            "paid_date": f.paid_date.isoformat() if f.paid_date else None,
            "cancel_reason": f.cancel_reason,
        }
        for f in fines_qs[:max_rows]
    ]

    return {
        "summary": {
            "overdue_count": overdue_qs.count(),
            "accrued_late_fee_total": str(accrued_total),
            "unpaid_fines_count": unpaid_c,
            "unpaid_fines_total": unpaid_t,
            "paid_fines_count": paid_c,
            "paid_fines_total": paid_t,
            "cancelled_fines_count": cancel_c,
            "cancelled_fines_total": cancel_t,
        },
        "fines_by_type": fines_by_type,
        "fines_by_status": fines_by_status,
        "overdue_loans": overdue_loans,
        "recent_fines": recent_fines,
    }


def rapor_tablolari(report_type: str, params=None):
    """RP-4/RP-5: Secilen rapor turu icin disa aktarilacak tablo bolumlerini hazirlar."""
    now_str = timezone.localtime().strftime("%d.%m.%Y %H:%M")

    if report_type == "dashboard":
        d = dashboard_ozeti()
        return (
            "dashboard_ozeti",
            "Kütüphane Dashboard Özeti",
            f"Oluşturulma: {now_str}",
            [
                {
                    "title": "Genel Göstergeler",
                    "headers": ["Gösterge", "Değer"],
                    "rows": [
                        ["Toplam Kitap / Aktif Kitap", f"{d['total_books']} / {d['active_books']}"],
                        ["Toplam Nüsha", d["total_copies"]],
                        ["Müsait / Ödünçte / Ayrıldı", f"{d['available_copies']} / {d['borrowed_copies']} / {d['reserved_copies']}"],
                        ["Kayıp / Hasarlı / Hizmet Dışı", f"{d['lost_copies']} / {d['damaged_copies']} / {d['inactive_copies']}"],
                        ["Toplam Üye (Aktif / Askıda)", f"{d['total_members']} ({d['active_members']} / {d['suspended_members']})"],
                        ["Aktif Ödünç / Geciken Ödünç", f"{d['active_loans']} / {d['overdue_loans']}"],
                        ["Aktif Rezervasyon (Bekliyor / Hazır)", f"{d['active_reservations']} ({d['waiting_reservations']} / {d['ready_reservations']})"],
                        ["Ödenmemiş Ceza", f"{d['unpaid_fines_count']} adet · {d['unpaid_fines_total']} TL"],
                        ["Tahsil Edilen Ceza", f"{d['paid_fines_total']} TL"],
                    ],
                },
                {
                    "title": "Aylık Ödünç Sayıları",
                    "headers": ["Ay", "Ödünç Sayısı"],
                    "rows": [[m["month"], m["count"]] for m in d["monthly_loans"]],
                },
            ],
        )

    if report_type == "populer":
        p = populer_raporu(params)
        return (
            "populer_kitap_ve_kategoriler",
            "En Çok Ödünç Alınan Kitaplar ve Kategoriler",
            f"Oluşturulma: {now_str}",
            [
                {
                    "title": "En Çok Ödünç Alınan Kitaplar",
                    "headers": ["Kitap", "Türkçe Başlık", "Yazar", "Ödünç Sayısı", "Müsait Nüsha"],
                    "rows": [
                        [b["title"], b["turkish_title"] or "—", b["authors"] or "—", b["loan_count"], b["available_copies"]]
                        for b in p["top_books"]
                    ],
                },
                {
                    "title": "En Çok Ödünç Alınan Kategoriler",
                    "headers": ["Kategori", "Ödünç Sayısı"],
                    "rows": [[c["name"], c["loan_count"]] for c in p["top_categories"]],
                },
            ],
        )

    if report_type == "geciken":
        g = geciken_ve_ceza_raporu(params, max_rows=5000)
        return (
            "geciken_oduncler",
            "Geciken Ödünçler Raporu",
            f"Oluşturulma: {now_str} · Toplam {g['summary']['overdue_count']} geciken ödünç",
            [
                {
                    "title": "Geciken Ödünçler",
                    "headers": ["Barkod", "Kitap", "Üye", "E-posta", "Son Teslim", "Gecikme (Gün)", "Biriken Ceza (TL)"],
                    "rows": [
                        [
                            o["copy_barcode"], o["book_title"], o["member_name"],
                            o["member_email"] or "—", o["due_date"], o["overdue_days"], o["accrued_fee"],
                        ]
                        for o in g["overdue_loans"]
                    ],
                }
            ],
        )

    if report_type == "cezalar":
        g = geciken_ve_ceza_raporu(params, max_rows=5000)
        return (
            "ceza_raporu",
            "Ceza Raporu",
            f"Oluşturulma: {now_str} · Ödenmemiş: {g['summary']['unpaid_fines_total']} TL · Ödenmiş: {g['summary']['paid_fines_total']} TL",
            [
                {
                    "title": "Tür Bazında Dağılım",
                    "headers": ["Tür", "Adet", "Toplam (TL)"],
                    "rows": [[r["label"], r["count"], r["total"]] for r in g["fines_by_type"]],
                },
                {
                    "title": "Ceza Kayıtları",
                    "headers": ["Üye", "Kitap", "Tür", "Tutar (TL)", "Durum", "Ödeme Tarihi", "İptal Gerekçesi"],
                    "rows": [
                        [
                            f["member_name"], f["book_title"], f["type_display"], f["amount"],
                            f["status_display"], f["paid_date"] or "—", f["cancel_reason"] or "—",
                        ]
                        for f in g["recent_fines"]
                    ],
                },
            ],
        )

    raise RaporHatasi(f"Geçersiz rapor türü: {report_type}")
