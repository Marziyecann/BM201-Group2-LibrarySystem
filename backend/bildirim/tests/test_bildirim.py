"""B-1 uygulama ici bildirim ve olay yayincisi (Observer, 6.3)."""
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from django.db import transaction
from django.utils import timezone

from bildirim import olaylar
from bildirim.models import Notification
from ceza import services as ceza
from katalog.models import Book, Copy
from odunc.models import Loan
from oneri.models import ModelRun, Recommendation
from rezervasyon.models import Reservation
from uyelik.models import Member

pytestmark = pytest.mark.django_db
URL = "/api/bildirim/"
TODAY = date(2026, 11, 29)


def make_loan(member, due, returned=None):
    book = Book.objects.create(title=f"Kitap {Book.objects.count() + 1}")
    copy = Copy.objects.create(book=book, barcode=f"KB{Copy.objects.count() + 1:06d}",
                               status=Copy.Status.MUSAIT if returned else Copy.Status.ODUNCTE)
    return Loan.objects.create(copy=copy, member=member, loan_date=due - timedelta(days=14), due_date=due,
                               return_date=returned,
                               status=Loan.Status.IADE_EDILDI if returned else Loan.Status.AKTIF)


@pytest.fixture
def uye(django_user_model):
    user = django_user_model.objects.create_user("ayse", password="x")
    return Member.objects.create(name="Ayşe", user=user)


@pytest.fixture
def abone():
    """Testte gecici abone; test bitince kaldirilir."""
    eklenenler = []

    def ekle(olay, fn):
        olaylar.abone_ol(olay, fn)
        eklenenler.append((olay, fn))

    yield ekle
    for olay, fn in eklenenler:
        olaylar._aboneler[olay].remove(fn)


# --------------------------------------------------------------------------- olay yayincisi
def test_abone_transaction_bitince_calisir(abone, django_capture_on_commit_callbacks):
    gelen = []
    abone(olaylar.UYE_AKTIFLESTI, lambda member: gelen.append(member))
    with django_capture_on_commit_callbacks(execute=True):
        olaylar.yayinla(olaylar.UYE_AKTIFLESTI, member="m")
        assert gelen == []  # commit'ten once calismaz
    assert gelen == ["m"]


def test_geri_alinan_transactionda_abone_calismaz(abone, django_capture_on_commit_callbacks):
    gelen = []
    abone(olaylar.UYE_AKTIFLESTI, lambda member: gelen.append(member))
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                olaylar.yayinla(olaylar.UYE_AKTIFLESTI, member="m")
                raise RuntimeError
    assert callbacks == [] and gelen == []


def test_hatali_abone_digerlerini_engellemez(abone, django_capture_on_commit_callbacks):
    gelen = []

    def bozuk(member):
        raise ValueError("bozuk")

    abone(olaylar.UYE_AKTIFLESTI, bozuk)
    abone(olaylar.UYE_AKTIFLESTI, lambda member: gelen.append(member))
    with django_capture_on_commit_callbacks(execute=True):
        olaylar.yayinla(olaylar.UYE_AKTIFLESTI, member="m")
    assert gelen == ["m"]


def test_bilinmeyen_olay_reddedilir():
    with pytest.raises(ValueError):
        olaylar.yayinla("olmayan_olay")
    with pytest.raises(ValueError):
        olaylar.abone_ol("olmayan_olay", print)


# --------------------------------------------------------------------------- aboneler
def test_odunc_verildi_bildirim_yazar_ve_oneriden_cikarir(uye, django_capture_on_commit_callbacks):
    loan = make_loan(uye, due=date(2026, 12, 13))
    run = ModelRun.objects.create(model_name=ModelRun.Name.values[0], version=1)
    Recommendation.objects.create(member=uye, book=loan.copy.book, score=1.0, rank=1, model_run=run)
    with django_capture_on_commit_callbacks(execute=True):
        olaylar.yayinla(olaylar.ODUNC_VERILDI, loan=loan)
    n = Notification.objects.get()
    assert n.user == uye.user and n.type == Notification.Type.ODUNC_VERILDI
    assert loan.copy.book.title in n.message and "13.12.2026" in n.message
    assert not Recommendation.objects.exists()


def test_nusha_ayrildi_bildirimi(uye, django_capture_on_commit_callbacks):
    book = Book.objects.create(title="Saatleri Ayarlama Enstitüsü")
    copy = Copy.objects.create(book=book, barcode="KB900001", status=Copy.Status.AYRILDI)
    deadline = timezone.make_aware(datetime(2026, 12, 12, 10, 0))
    res = Reservation.objects.create(book=book, member=uye, copy=copy, status=Reservation.Status.HAZIR,
                                     pickup_deadline=deadline)
    with django_capture_on_commit_callbacks(execute=True):
        olaylar.yayinla(olaylar.NUSHA_AYRILDI, reservation=res)
    n = Notification.objects.get()
    assert n.type == Notification.Type.NUSHA_AYRILDI and "Saatleri" in n.message and "12.12.2026" in n.message


def test_borc_askisi_ve_aktiflesme_bildirimi(uye, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        fine = ceza.gecikme_cezasi_olustur(make_loan(uye, due=date(2026, 10, 1), returned=date(2026, 11, 1)), TODAY)
    n = Notification.objects.get()
    assert n.type == Notification.Type.UYE_ASKIYA_ALINDI and "(60,00 TL) 50,00 TL limitine" in n.message
    with django_capture_on_commit_callbacks(execute=True):
        ceza.tahsil_et(fine, TODAY)
    assert list(Notification.objects.order_by("id").values_list("type", flat=True)) == [
        Notification.Type.UYE_ASKIYA_ALINDI, Notification.Type.UYE_AKTIFLESTI]


def test_hesabi_olmayan_uyeye_bildirim_yazilmaz(django_capture_on_commit_callbacks):
    member = Member.objects.create(name="Hesapsız")
    with django_capture_on_commit_callbacks(execute=True):
        ceza.gecikme_cezasi_olustur(make_loan(member, due=date(2026, 10, 1), returned=date(2026, 11, 1)), TODAY)
    member.refresh_from_db()
    assert member.status == Member.Status.ASKIDA and not Notification.objects.exists()


# --------------------------------------------------------------------------- API ve yetki
@pytest.fixture
def bildirimler(api_client, django_user_model):
    client = api_client()
    other = django_user_model.objects.create_user("baska", password="x")
    mine = [Notification.objects.create(user=client.user, type=Notification.Type.ODUNC_VERILDI, message=f"m{i}")
            for i in range(2)]
    theirs = Notification.objects.create(user=other, type=Notification.Type.ODUNC_VERILDI, message="t")
    return client, mine, theirs


def test_herkes_yalnizca_kendi_bildirimlerini_gorur(bildirimler, api_client):
    client, mine, theirs = bildirimler
    r = client.get(URL)
    assert r.status_code == 200 and {n["id"] for n in r.data["results"]} == {n.id for n in mine}
    assert client.get(f"{URL}{theirs.id}/").status_code == 404
    assert client.post(f"{URL}{theirs.id}/okundu/").status_code == 404
    staff = api_client("Kütüphaneci")
    assert staff.get(URL).data["count"] == 0  # personel de baskasinin bildirimini gormez


def test_okundu_isaretleme_ve_sayac(bildirimler):
    client, mine, theirs = bildirimler
    assert client.get(f"{URL}okunmamis/").data == {"count": 2}
    r = client.post(f"{URL}{mine[0].id}/okundu/")
    assert r.status_code == 200 and r.data["is_read"] is True
    assert [n["id"] for n in client.get(URL, {"is_read": "false"}).data["results"]] == [mine[1].id]
    assert client.post(f"{URL}hepsini_oku/").data == {"updated": 1}
    assert client.get(f"{URL}okunmamis/").data == {"count": 0}
    theirs.refresh_from_db()
    assert theirs.is_read is False


def test_gecersiz_filtre_400(bildirimler):
    client, _, _ = bildirimler
    assert client.get(URL, {"is_read": "belki"}).status_code == 400


def test_anonim_erisim_reddedilir(client):
    assert client.get(URL).status_code in (401, 403)


# --------------------------------------------------------------------------- B-2 e-posta bildirimi
def test_odunc_verildi_eposta_gonderir(django_user_model, mailoutbox, django_capture_on_commit_callbacks):
    user = django_user_model.objects.create_user("ayse_mail", password="x")
    member = Member.objects.create(name="Ayşe", email="ayse@example.com", user=user)
    loan = make_loan(member, due=date(2026, 12, 13))
    with django_capture_on_commit_callbacks(execute=True):
        olaylar.yayinla(olaylar.ODUNC_VERILDI, loan=loan)
    assert len(mailoutbox) == 1
    assert mailoutbox[0].subject == f"Ödünç verildi: «{loan.copy.book.title}»"
    assert mailoutbox[0].to == ["ayse@example.com"]


def test_eposta_bos_ve_hesapsiz_uye_davranisi(uye, mailoutbox, django_capture_on_commit_callbacks):
    # uye fixture'inda e-posta bos: ileti gitmez
    with django_capture_on_commit_callbacks(execute=True):
        olaylar.yayinla(olaylar.ODUNC_VERILDI, loan=make_loan(uye, due=date(2026, 12, 13)))
    assert len(mailoutbox) == 0

    # hesabi (user) olmayan ama e-postasi olan uye: e-posta gider, Notification yazilmaz
    Notification.objects.all().delete()
    hesapsiz = Member.objects.create(name="Hesapsız", email="hesapsiz@example.com")
    with django_capture_on_commit_callbacks(execute=True):
        olaylar.yayinla(olaylar.ODUNC_VERILDI, loan=make_loan(hesapsiz, due=date(2026, 12, 13)))
    assert len(mailoutbox) == 1 and mailoutbox[0].to == ["hesapsiz@example.com"]
    assert not Notification.objects.exists()


def test_borc_askiya_alininca_eposta_gider(django_user_model, mailoutbox, django_capture_on_commit_callbacks):
    user = django_user_model.objects.create_user("borclu_mail", password="x")
    member = Member.objects.create(name="Ayşe", email="ayse@example.com", user=user)
    with django_capture_on_commit_callbacks(execute=True):
        ceza.gecikme_cezasi_olustur(make_loan(member, due=date(2026, 10, 1), returned=date(2026, 11, 1)), TODAY)
    assert len(mailoutbox) == 1
    assert mailoutbox[0].subject == "Üyeliğiniz askıya alındı"
    assert mailoutbox[0].to == ["ayse@example.com"]


def test_eposta_hatasi_bildirimi_geri_almaz(
    django_user_model, monkeypatch, django_capture_on_commit_callbacks
):
    def bozuk_mail(*args, **kwargs):
        raise RuntimeError("smtp hatasi")

    monkeypatch.setattr("bildirim.services.send_mail", bozuk_mail)
    user = django_user_model.objects.create_user("hatali_mail", password="x")
    member = Member.objects.create(name="Ayşe", email="ayse@example.com", user=user)
    loan = make_loan(member, due=date(2026, 12, 13))
    with django_capture_on_commit_callbacks(execute=True):
        olaylar.yayinla(olaylar.ODUNC_VERILDI, loan=loan)
    assert Notification.objects.filter(user=user, type=Notification.Type.ODUNC_VERILDI).count() == 1
