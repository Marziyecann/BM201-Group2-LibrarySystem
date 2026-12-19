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
from yonetim.models import AuditLog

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
    call_command("refresh_recommendations")  # ikinci gece: egitim yok, ayni aktif model
    assert ModelRun.objects.count() == 2 and ModelRun.objects.get(model_name="ALS", is_active=True).version == 1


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


# --------------------------------------------------------------------------- haftalik yeniden egitim (7.5)
def test_ilk_egitim_iki_model_dosyasi_yazar(kutuphane, oneri_model_klasoru):
    als_run, knn_run = services.yeniden_egit()
    assert als_run.is_active and knn_run.is_active and als_run.metrics["active_val_ndcg@10"] is None
    assert set(p.name for p in oneri_model_klasoru.iterdir()) == {
        "als_v1.npz", "als_v1_eval.npz", "item_knn_v1.npz", "item_knn_v1_eval.npz"}
    assert als_run.artifact == "als_v1.npz" and "ndcg@10" in als_run.metrics["val"]


def test_retrain_aktif_modelle_karsilastirir_ve_esitse_aktif_yapar(kutuphane):
    services.yeniden_egit()
    call_command("retrain")
    als = ModelRun.objects.get(model_name="ALS", is_active=True)
    assert als.version == 2 and als.metrics["compared_with"] == 1
    assert als.metrics["val"]["ndcg@10"] >= als.metrics["active_val_ndcg@10"]
    assert ModelRun.objects.filter(is_active=True).count() == 2
    log = AuditLog.objects.get(action="MODEL_YENIDEN_EGITILDI")
    assert log.user is None and "ALS v2" in log.detail


def test_yeni_model_daha_kotuyse_aktif_model_korunur(kutuphane, monkeypatch):
    services.yeniden_egit()
    gercek = services.recommender.evaluate_model
    cagri = {"n": 0}

    def aday_kotu(*args, **kwargs):  # her modelde once aday, sonra aktif model degerlendirilir
        cagri["n"] += 1
        sonuc = gercek(*args, **kwargs)
        return {**sonuc, "ndcg@10": -1.0} if cagri["n"] % 2 == 1 else sonuc

    monkeypatch.setattr(services.recommender, "evaluate_model", aday_kotu)
    als_run, knn_run = services.yeniden_egit()
    assert not als_run.is_active and not knn_run.is_active and "korundu" in als_run.metrics["decision"]
    assert ModelRun.objects.get(model_name="ALS", is_active=True).version == 1
    assert Recommendation.objects.filter(model_run__version=1).exists()


def test_zorla_karsilastirmaya_bakmaz(kutuphane, monkeypatch):
    services.yeniden_egit()
    gercek = services.recommender.evaluate_model
    monkeypatch.setattr(services.recommender, "evaluate_model", lambda *a, **k: {**gercek(*a, **k), "ndcg@10": -1.0})
    als_run, _ = services.yeniden_egit(zorla=True)
    assert als_run.is_active and als_run.metrics["decision"] == "Zorla aktif yapıldı."


def test_dogrulamada_test_kumesi_kullanilmaz(kutuphane, monkeypatch):
    """7.5: her uyenin son %20'si (test) ne egitimde ne dogrulamada kullanilir."""
    gercek = services.recommender.evaluate_model
    gorulen = []

    def kaydet(model, known, x_seen, truth, k=10):
        gorulen.append((x_seen.copy(), truth))
        return gercek(model, known, x_seen, truth, k)

    monkeypatch.setattr(services.recommender, "evaluate_model", kaydet)
    services.yeniden_egit()
    loans = services._odunc_verisi()
    _, val, test = services.recommender.temporal_split(loans)
    inter = services.recommender.Interactions(loans.member_id, loans.book_id)
    test_hucreleri = {(inter.m_idx[m], inter.b_idx[b]) for m, b in zip(test.member_id, test.book_id)}
    for x_seen, truth in gorulen:
        assert not test_hucreleri & set(zip(*x_seen.nonzero()))
        assert not test_hucreleri & {(u, b) for u, books in truth.items() for b in books}
        assert sum(map(len, truth.values())) == len(val)


def test_gece_yeni_uyeye_egitimsiz_kisisel_oneri(kutuphane):
    books, _, _ = kutuphane
    services.yeniden_egit()
    yeni = Member.objects.create(id=7, name="Yeni")
    day = timezone.localdate()
    for b in (1, 2, 3):
        Loan.objects.create(copy=books[b].copies.first(), member=yeni, loan_date=day, due_date=day + timedelta(days=14))
    call_command("refresh_recommendations")
    assert ModelRun.objects.count() == 2  # yeniden egitilmedi
    top3 = list(Recommendation.objects.filter(member=yeni).order_by("rank").values_list("book_id", flat=True)[:3])
    assert set(top3) == {4, 5, 6}  # fold-in: ayni gruptaki kitaplar


def test_model_dosyasi_yoksa_gece_bir_kez_egitir(kutuphane, oneri_model_klasoru):
    services.yeniden_egit()
    for p in oneri_model_klasoru.iterdir():
        p.unlink()
    als_run, _ = services.onerileri_yenile()
    assert als_run.version == 2 and als_run.metrics["decision"] == "Zorla aktif yapıldı."


def test_bozuk_model_dosyasinda_gece_yeniden_egitir(kutuphane, oneri_model_klasoru):
    services.yeniden_egit()
    (oneri_model_klasoru / "als_v1.npz").write_bytes(b"PK\x03\x04bozuk")
    als_run, _ = services.onerileri_yenile()
    assert als_run.version == 2 and Recommendation.objects.filter(model_run=als_run).exists()


def test_dogrulama_kumesi_bossa_karsilastirmadan_aktif_yapar():
    """Her uyenin tek oduncu var: temporal_split hepsini teste ayirir, dogrulama bos kalir."""
    day = timezone.localdate() - timedelta(days=30)
    for i in range(1, 4):
        book = Book.objects.create(title=f"K{i}")
        copy = Copy.objects.create(book=book, barcode=f"KB{i:06d}")
        Loan.objects.create(copy=copy, member=Member.objects.create(name=f"U{i}"), loan_date=day,
                            due_date=day + timedelta(days=14), return_date=day + timedelta(days=3),
                            status=Loan.Status.IADE_EDILDI)
    services.yeniden_egit()
    als_run, _ = services.yeniden_egit()
    assert als_run.is_active and als_run.metrics["val"] is None and "boş" in als_run.metrics["decision"]


# --------------------------------------------------------------------------- ML-3 tur tercihi ve ML-4 yeni gelenler
def test_tur_tercihleri_get_ve_put(api_client, kutuphane):
    _, _, fantastik = kutuphane
    tarih = Category.objects.create(name="Tarih")
    bilim = Category.objects.create(name="Bilim")
    client = api_client()
    member = Member.objects.create(name="Tercih Uyesi", user=client.user)

    r = client.get(f"{URL}tercihler/")
    assert r.status_code == 200 and r.data == {"categories": [], "min": 3}

    r = client.put(f"{URL}tercihler/", {"categories": [tarih.id, fantastik.id, bilim.id]}, format="json")
    assert r.status_code == 200
    assert r.data["min"] == 3
    assert [c["name"] for c in r.data["categories"]] == ["Bilim", "Fantastik", "Tarih"]
    assert set(member.categories.values_list("id", flat=True)) == {bilim.id, fantastik.id, tarih.id}
    assert AuditLog.objects.filter(action="UYE_GUNCELLENDI", entity_id=str(member.pk)).exists()


def test_tur_tercihleri_gecersiz_girdiler_400(api_client, kutuphane):
    _, _, fantastik = kutuphane
    tarih = Category.objects.create(name="Tarih")
    bilim = Category.objects.create(name="Bilim")
    client = api_client()
    Member.objects.create(name="Uye", user=client.user)

    assert client.put(f"{URL}tercihler/", {"categories": [fantastik.id, tarih.id]}, format="json").status_code == 400
    assert client.put(f"{URL}tercihler/", {"categories": [fantastik.id, tarih.id, 99999]}, format="json").status_code == 400
    assert client.put(f"{URL}tercihler/", {"categories": "x"}, format="json").status_code == 400
    assert client.put(f"{URL}tercihler/", {"categories": [fantastik.id, fantastik.id, bilim.id]}, format="json").status_code == 400


def test_tur_tercihleri_yetki(api_client, client):
    staff = api_client("Kütüphaneci")
    assert staff.get(f"{URL}tercihler/").status_code == 404
    assert staff.put(f"{URL}tercihler/", {"categories": [1, 2, 3]}, format="json").status_code == 404
    assert client.get(f"{URL}tercihler/").status_code in (401, 403)
    assert client.put(f"{URL}tercihler/", {"categories": [1, 2, 3]}, format="json").status_code in (401, 403)


def test_tur_tercihi_sonrasi_tur_stratejisi_secilir(kutuphane):
    _, _, fantastik = kutuphane
    tarih = Category.objects.create(name="Tarih")
    bilim = Category.objects.create(name="Bilim")
    yeni = Member.objects.create(name="Yeni Uye")
    services.tur_tercihlerini_kaydet(yeni, [fantastik.id, tarih.id, bilim.id])
    assert isinstance(services.oneri_stratejisi_sec(yeni), services.TurStratejisi)


def test_yeni_gelenler_filtre_ve_siralama(api_client):
    now = timezone.now()
    tercih_turu = Category.objects.create(name="Roman")
    diger_tur = Category.objects.create(name="Siir")

    yeni_1 = Book.objects.create(title="Yeni 1")
    yeni_2 = Book.objects.create(title="Yeni 2")
    eski = Book.objects.create(title="Eski")
    diger = Book.objects.create(title="Diger Tur")
    odunc_alinan = Book.objects.create(title="Odunc Alinan")
    pasif = Book.objects.create(title="Pasif", is_active=False)

    for b in (yeni_1, yeni_2, eski, odunc_alinan, pasif):
        b.categories.add(tercih_turu)
    diger.categories.add(diger_tur)

    Book.objects.filter(pk=yeni_1.pk).update(created_at=now - timedelta(days=5))
    Book.objects.filter(pk=yeni_2.pk).update(created_at=now - timedelta(days=2))
    Book.objects.filter(pk=eski.pk).update(created_at=now - timedelta(days=40))
    Book.objects.filter(pk=diger.pk).update(created_at=now - timedelta(days=1))
    Book.objects.filter(pk=odunc_alinan.pk).update(created_at=now - timedelta(days=3))
    Book.objects.filter(pk=pasif.pk).update(created_at=now - timedelta(days=1))

    client_tercihli = api_client()
    uye_tercihli = Member.objects.create(name="Tercihli", user=client_tercihli.user)
    uye_tercihli.categories.add(tercih_turu)
    copy = Copy.objects.create(book=odunc_alinan, barcode="KB990001")
    Loan.objects.create(copy=copy, member=uye_tercihli, loan_date=timezone.localdate(),
                        due_date=timezone.localdate() + timedelta(days=14))

    r = client_tercihli.get(f"{URL}yeni-gelenler/")
    assert r.status_code == 200
    assert r.data["days"] == 30 and r.data["preferred"] is True
    assert [b["id"] for b in r.data["results"]] == [yeni_2.id, yeni_1.id]

    client_tercihsiz = api_client(username="u_tercihsiz")
    Member.objects.create(name="Tercihsiz", user=client_tercihsiz.user)
    r2 = client_tercihsiz.get(f"{URL}yeni-gelenler/")
    assert r2.status_code == 200 and r2.data["preferred"] is False
    assert [b["id"] for b in r2.data["results"]] == [diger.id, yeni_2.id, odunc_alinan.id, yeni_1.id]


def test_yeni_gelenler_yetki(api_client, kutuphane):
    _, members, _ = kutuphane
    staff = api_client("Kütüphaneci")
    assert staff.get(f"{URL}yeni-gelenler/").status_code == 400
    r_staff = staff.get(f"{URL}yeni-gelenler/", {"member": members[1].id})
    assert r_staff.status_code == 200 and r_staff.data["member"] == members[1].id

    client = api_client()
    members[3].user = client.user
    members[3].save()
    r_uye = client.get(f"{URL}yeni-gelenler/", {"member": members[1].id})
    assert r_uye.status_code == 200 and r_uye.data["member"] == members[3].id
