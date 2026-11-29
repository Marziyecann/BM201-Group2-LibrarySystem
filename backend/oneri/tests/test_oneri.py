"""ML-1 "Sana onerilenler" (Strategy + Factory), ML-2 benzer kitaplar ve gece komutu."""
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from katalog.models import Book, Category, Copy
from odunc.models import Loan
from oneri import services
from oneri.models import ModelRun, Recommendation, SimilarBook
from uyelik.models import Member

pytestmark = pytest.mark.django_db
URL = "/api/oneri/"


@pytest.fixture
def kutuphane():
    """12 kitap; uye 1-3 kitap 1-6'yi, uye 4-6 kitap 7-12'yi birlikte odunc almis.
    Uye 3 kitap 6'yi, uye 6 kitap 12'yi henuz almamis."""
    today = timezone.localdate()
    fantastik = Category.objects.create(name="Fantastik")
    books = {}
    for i in range(1, 13):
        books[i] = Book.objects.create(id=i, title=f"Kitap {i}")
        Copy.objects.create(book=books[i], barcode=f"KB{i:06d}")
        if i <= 6:
            books[i].categories.add(fantastik)
    members = {m: Member.objects.create(id=m, name=f"Uye {m}") for m in range(1, 7)}
    for m in members:
        group = range(1, 7) if m <= 3 else range(7, 13)
        for n, b in enumerate(group):
            if (m, b) in {(3, 6), (6, 12)}:
                continue
            day = today - timedelta(days=200 - 10 * n)
            Loan.objects.create(copy=books[b].copies.first(), member=members[m], loan_date=day,
                                due_date=day + timedelta(days=14), return_date=day + timedelta(days=5),
                                status=Loan.Status.IADE_EDILDI)
    return books, members, fantastik


def test_gece_komutu_tablolari_yazar_ve_modeli_aktif_yapar(kutuphane):
    call_command("refresh_recommendations")
    assert ModelRun.objects.filter(is_active=True).count() == 2
    # uye 3'un almadigi tek grup kitabi 6; ALS onu ilk sirada onermeli
    assert Recommendation.objects.filter(member_id=3).order_by("rank").first().book_id == 6
    # daha once odunc alinan kitap onerilmez
    assert not Recommendation.objects.filter(member_id=1, book_id__in=range(1, 7)).exists()
    # kitap 1'e en benzer kitaplar ayni gruptan
    assert set(SimilarBook.objects.filter(book_id=1).values_list("similar_book_id", flat=True)) <= set(range(2, 7))
    call_command("refresh_recommendations")  # ikinci calistirma: yeni surum, eski pasif
    assert ModelRun.objects.get(model_name="ALS", is_active=True).version == 2


def test_strateji_secimi_als_tur_populerlik(kutuphane):
    _, members, fantastik = kutuphane
    services.onerileri_yenile()
    assert isinstance(services.oneri_stratejisi_sec(members[3]), services.ALSStratejisi)
    yeni = Member.objects.create(name="Yeni üye")
    assert isinstance(services.oneri_stratejisi_sec(yeni), services.PopulerlikStratejisi)
    yeni.categories.add(fantastik)
    assert isinstance(services.oneri_stratejisi_sec(yeni), services.TurStratejisi)
    name, books = services.uyeye_oner(yeni)
    # once tercih edilen turun 6 kitabi, liste populerlikle 10'a tamamlanir
    assert name == "TUR" and len(books) == 10 and {b.id for b in books[:6]} == set(range(1, 7))


def test_odunc_alinan_ve_hizmet_disi_kitap_gosterilmez(kutuphane):
    books, members, _ = kutuphane
    services.onerileri_yenile()
    day = timezone.localdate()
    loan = Loan.objects.create(copy=books[6].copies.first(), member=members[3], loan_date=day,
                               due_date=day + timedelta(days=14))
    _, recs = services.uyeye_oner(members[3])
    assert 6 not in [b.id for b in recs]
    services.odunc_alinan_kitabi_cikar(loan)
    assert not Recommendation.objects.filter(member=members[3], book_id=6).exists()
    books[12].is_active = False
    books[12].save()
    assert 12 not in [b.id for b in services.uyeye_oner(members[6])[1]]


def test_uye_kendi_onerilerini_gorur(api_client, kutuphane):
    _, members, _ = kutuphane
    services.onerileri_yenile()
    client = api_client()
    members[3].user = client.user
    members[3].save()
    r = client.get(URL)
    assert r.status_code == 200 and r.data["strategy"] == "ALS" and r.data["results"][0]["id"] == 6
    # uye baska uyenin listesini ?member= ile goremez: parametre yok sayilir
    assert client.get(URL, {"member": 1}).data["member"] == 3


def test_personel_uye_secmeli(api_client, kutuphane):
    staff = api_client("Kütüphaneci")
    assert staff.get(URL).status_code == 400
    assert staff.get(URL, {"member": 1}).status_code == 200


def test_benzer_kitaplar_endpoint(api_client, kutuphane):
    services.onerileri_yenile()
    r = api_client().get(f"{URL}benzer/1/")
    assert r.status_code == 200 and r.data["results"]
    assert {b["id"] for b in r.data["results"]} <= set(range(2, 7))
    assert api_client("x").get(f"{URL}benzer/999/").status_code == 404
