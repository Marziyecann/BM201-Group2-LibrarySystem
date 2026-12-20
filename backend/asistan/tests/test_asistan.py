import json
from datetime import timedelta
from decimal import Decimal

import joblib
import pytest
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from asistan import services as asistan_services
from ceza.models import Fine
from katalog.models import Author, Book, Copy
from odunc.models import Loan
from oneri.models import ModelRun
from uyelik.models import Member
from yonetim.models import AuditLog, Setting

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_predictor_cache():
    asistan_services.reset_predictor_cache()
    yield
    asistan_services.reset_predictor_cache()


@pytest.fixture
def assistant_model_dir(tmp_path):
    """Testler icin hizli kucuk bir TF-IDF asistan modeli uretir (gercek model dosyasi gerekmez)."""
    rows = [
        ("kitap arıyorum", "kitap_arama"),
        ("katalogda kitap bul", "kitap_arama"),
        ("orwell kitaplarını listele", "kitap_arama"),
        ("uçurtma avcısı müsait mi", "musaitlik"),
        ("kitap rafta boşta mı var mı", "musaitlik"),
        ("harry potter ödünç alınabilir mi", "musaitlik"),
        ("bana kitap önerir misin", "oneri"),
        ("okumak için öneri istiyorum", "oneri"),
        ("ödünç aldığım kitaplar nerede", "odunc_durumu"),
        ("iade tarihim ne zaman", "odunc_durumu"),
        ("gecikme cezam ne kadar", "ceza_sorgulama"),
        ("borcum var mı", "ceza_sorgulama"),
        ("ödünç süresi kaç gün", "kurallar"),
        ("kütüphane kuralları neler", "kurallar"),
        ("yarın hava durumu nasıl", "kapsam_disi"),
        ("futbol maçı kaç kaç bitti", "kapsam_disi"),
    ]
    texts = [t for t, _ in rows] * 3
    labels = [y for _, y in rows] * 3
    pipe = Pipeline([("tfidf", TfidfVectorizer(ngram_range=(1, 2))), ("clf", LogisticRegression(C=5.0, max_iter=500))])
    pipe.fit(texts, labels)
    joblib.dump(pipe, tmp_path / "assistant_tfidf.joblib")
    (tmp_path / "assistant_meta.json").write_text(
        json.dumps({
            "version": 1,
            "trained_at": "2026-12-09T12:00:00Z",
            "active_model": "tfidf",
            "threshold": 0.22,
            "intents": [
                "kitap_arama", "musaitlik", "oneri", "odunc_durumu", "ceza_sorgulama", "kurallar", "kapsam_disi"
            ],
            "authors_included": ["enes", "marziye"],
        }),
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture
def catalog_sample():
    a1 = Author.objects.create(name="Khaled Hosseini")
    b1 = Book.objects.create(id=11, title="The Kite Runner", turkish_title="Uçurtma Avcısı")
    b1.authors.add(a1)
    Copy.objects.create(book=b1, barcode="KB000001", status=Copy.Status.MUSAIT)
    Copy.objects.create(book=b1, barcode="KB000002", status=Copy.Status.ODUNCTE)

    a2 = Author.objects.create(name="J.K. Rowling")
    b2 = Book.objects.create(id=24, title="Harry Potter and the Goblet of Fire", turkish_title="Harry Potter ve Ateş Kadehi")
    b2.authors.add(a2)
    b3 = Book.objects.create(id=25, title="Harry Potter and the Prisoner of Azkaban", turkish_title="Harry Potter ve Azkaban Tutsağı")
    b3.authors.add(a2)
    return b1, b2, b3


def test_anonymous_rejected_on_all_asistan_endpoints():
    anon = APIClient()
    assert anon.post("/api/asistan/sor/", {"message": "merhaba"}, format="json").status_code == 403
    assert anon.get("/api/asistan/kurallar/").status_code == 403
    assert anon.get("/api/asistan/model-durumu/").status_code == 403
    assert anon.post("/api/asistan/model-durumu/yeniden-egit/").status_code == 403


def test_fallback_options_when_model_artifacts_missing(api_client, tmp_path):
    c = api_client()
    with override_settings(ASSISTANT_ARTIFACTS_DIR=tmp_path):
        r = c.post("/api/asistan/sor/", {"message": "Uçurtma Avcısı müsait mi?"}, format="json")
    assert r.status_code == 200
    assert r.data["model_loaded"] is False
    assert r.data["understood"] is False
    assert len(r.data["options"]) >= 6
    assert any(opt["url"] == "/bildirimler" for opt in r.data["options"])


def test_assistant_intents_and_live_data(api_client, assistant_model_dir, catalog_sample):
    b1, _b2, _b3 = catalog_sample
    c = api_client()
    member = Member.objects.create(user=c.user, name="Test Üye")
    today = timezone.localdate()
    loan = Loan.objects.create(
        copy=b1.copies.get(barcode="KB000002"),
        member=member,
        loan_date=today - timedelta(days=20),
        due_date=today - timedelta(days=5),
    )
    Fine.objects.create(loan=loan, type=Fine.Type.GECIKME, amount=Decimal("10.00"))
    Setting.objects.update_or_create(key="loan_period_days", defaults={"value": "21"})

    with override_settings(ASSISTANT_ARTIFACTS_DIR=assistant_model_dir):
        # Bos mesaj 400
        assert c.post("/api/asistan/sor/", {"message": "   "}, format="json").status_code == 400

        # musaitlik (tek kitap eslesmesi -> canli musait nusha sayisi + /kitap/<id>)
        r_avail = c.post("/api/asistan/sor/", {"message": "Uçurtma Avcısı müsait mi"}, format="json")
        assert r_avail.status_code == 200
        assert r_avail.data["intent"] == "musaitlik"
        assert r_avail.data["redirect_url"] == f"/kitap/{b1.id}"
        assert "1 / 2" in r_avail.data["reply"]

        # belirsiz adaylar -> Bunu mu demek istediniz? (en fazla 3 secenek)
        r_ambig = c.post("/api/asistan/sor/", {"message": "harry potter müsait mi"}, format="json")
        assert r_ambig.status_code == 200
        assert r_ambig.data["needs_clarification"] is True
        assert 2 <= len(r_ambig.data["book_suggestions"]) <= 3

        # kitap_arama -> /katalog?q=
        r_search = c.post("/api/asistan/sor/", {"message": "orwell kitaplarını listele"}, format="json")
        assert r_search.status_code == 200
        assert r_search.data["intent"] == "kitap_arama"
        assert r_search.data["redirect_url"].startswith("/katalog?q=")

        # odunc_durumu -> uye icin /oduncler + aktif odunc sayisi
        r_loan = c.post("/api/asistan/sor/", {"message": "ödünç aldığım kitaplar nerede"}, format="json")
        assert r_loan.status_code == 200
        assert r_loan.data["redirect_url"] == "/oduncler"
        assert "1 aktif ödüncünüz" in r_loan.data["reply"]

        # ceza_sorgulama -> canli borc bilgisi
        r_fine = c.post("/api/asistan/sor/", {"message": "gecikme cezam ne kadar"}, format="json")
        assert r_fine.status_code == 200
        assert r_fine.data["redirect_url"] == "/cezalar"
        assert "20" in r_fine.data["reply"]  # 10 TL ceza + 5 gun * 2 TL = 20 TL

        # kurallar -> /kurallar ve guncel Setting degeri (21 gun)
        r_rules = c.post("/api/asistan/sor/", {"message": "ödünç süresi kaç gün"}, format="json")
        assert r_rules.status_code == 200
        assert r_rules.data["redirect_url"] == "/kurallar"
        assert "21 gün" in r_rules.data["reply"]

        # kapsam_disi -> secenek butonlari
        r_ood = c.post("/api/asistan/sor/", {"message": "yarın hava durumu nasıl"}, format="json")
        assert r_ood.status_code == 200
        assert r_ood.data["understood"] is False
        assert len(r_ood.data["options"]) >= 5


def test_kurallar_endpoint_accessible_to_all_roles(api_client):
    r = api_client().get("/api/asistan/kurallar/")
    assert r.status_code == 200
    keys = {item["key"] for item in r.data["rules"]}
    assert {"loan_period_days", "max_active_loans", "daily_late_fee"} <= keys


def test_model_durumu_and_retrain_admin_only(api_client, assistant_model_dir, tmp_path):
    member = api_client()
    librarian = api_client("Kütüphaneci", username="lib_u")
    admin = api_client("Admin", username="adm_u")

    for client in (member, librarian):
        assert client.get("/api/asistan/model-durumu/").status_code == 403
        assert client.post("/api/asistan/model-durumu/yeniden-egit/").status_code == 403

    with override_settings(ASSISTANT_ARTIFACTS_DIR=assistant_model_dir, ONERI_MODEL_KLASORU=tmp_path / "oneri_models"):
        # Odunc yokken retrain 400 donmeli
        assert admin.post("/api/asistan/model-durumu/yeniden-egit/").status_code == 400

        # Ornek odunc olustur ve yeniden egit
        today = timezone.localdate()
        books = [Book.objects.create(id=i, title=f"Book {i}") for i in range(1, 5)]
        copies = [Copy.objects.create(book=b, barcode=f"KB9000{b.id}") for b in books]
        members = [Member.objects.create(id=i, name=f"Uye {i}") for i in range(1, 4)]
        for idx, m in enumerate(members):
            for c_idx in range(2):
                c_obj = copies[(idx + c_idx) % len(copies)]
                day = today - timedelta(days=20 - c_idx)
                Loan.objects.create(
                    copy=c_obj,
                    member=m,
                    loan_date=day,
                    due_date=day + timedelta(days=14),
                    return_date=day + timedelta(days=3),
                    status=Loan.Status.IADE_EDILDI,
                )

        r_retrain = admin.post("/api/asistan/model-durumu/yeniden-egit/")
        assert r_retrain.status_code == 200, r_retrain.data
        assert r_retrain.data["als"]["version"] == 1
        assert r_retrain.data["item_knn"]["version"] == 1
        assert r_retrain.data["als"]["metrics"]["decision"]
        assert r_retrain.data["item_knn"]["metrics"]["decision"]
        assert ModelRun.objects.filter(is_active=True).count() == 2
        assert AuditLog.objects.filter(action="MODEL_YENIDEN_EGITILDI", entity="ModelRun").exists()

        r_status = admin.get("/api/asistan/model-durumu/")
        assert r_status.status_code == 200
        assert r_status.data["assistant"]["model_loaded"] is True
        assert r_status.data["assistant"]["active_model"] == "tfidf"
        assert len(r_status.data["recommender"]["history"]) == 2


def test_download_models_rejects_zip_slip(tmp_path):
    import zipfile
    from django.core.management.base import CommandError
    from asistan.management.commands.download_models import _safe_extract_zip

    dest = tmp_path / "artifacts"
    dest.mkdir()
    bad_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(bad_zip, "w") as zf:
        zf.writestr("../evil.txt", "boom")

    with pytest.raises(CommandError):
        _safe_extract_zip(bad_zip, dest)
    assert not (tmp_path / "evil.txt").exists()


def test_download_models_redirect_strips_auth_headers():
    import urllib.request
    from asistan.management.commands.download_models import _NoAuthRedirectHandler

    handler = _NoAuthRedirectHandler()
    req = urllib.request.Request(
        "https://api.github.com/repos/x/y/releases/assets/1",
        headers={
            "Authorization": "Bearer secret-tok",
            "Accept": "application/octet-stream",
            "User-Agent": "kutuphane-app",
        },
    )
    redirected = handler.redirect_request(
        req, None, 302, "Found", {}, "https://objects.githubusercontent.com/signed-url"
    )
    assert redirected is not None
    assert not redirected.has_header("Authorization")
    assert not redirected.has_header("Accept")
    assert redirected.get_header("User-agent") == "kutuphane-app"


def _make_fake_release_zip(path):
    import zipfile
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("assistant_berturk/model.onnx", b"onnx-bytes")
        zf.writestr("assistant_berturk/tokenizer.json", b"{}")


def test_download_models_private_token_flow(tmp_path, monkeypatch):
    import io
    import urllib.request
    from django.core.management import call_command

    zip_src = tmp_path / "src.zip"
    _make_fake_release_zip(zip_src)
    zip_bytes = zip_src.read_bytes()
    meta_bytes = b'{"active_model":"berturk_onnx"}'

    release_json = json.dumps({
        "tag_name": "v1.1",
        "assets": [
            {
                "name": "assistant_berturk.zip",
                "url": "https://api.github.com/repos/x/y/releases/assets/1",
                "browser_download_url": "https://github.com/x/y/releases/download/v1.1/assistant_berturk.zip",
            },
            {
                "name": "assistant_meta.json",
                "url": "https://api.github.com/repos/x/y/releases/assets/2",
                "browser_download_url": "https://github.com/x/y/releases/download/v1.1/assistant_meta.json",
            },
        ],
    }).encode("utf-8")

    seen = []

    class _FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.close()

    class _FakeOpener:
        def open(self, req, timeout=0):
            seen.append((req.full_url, dict(req.header_items())))
            if req.full_url.endswith("/releases/latest"):
                return _FakeResp(release_json)
            if req.full_url.endswith("/assets/1"):
                return _FakeResp(zip_bytes)
            if req.full_url.endswith("/assets/2"):
                return _FakeResp(meta_bytes)
            raise AssertionError(f"Beklenmeyen URL: {req.full_url}")

    monkeypatch.setattr(urllib.request, "build_opener", lambda *a, **kw: _FakeOpener())
    dest = tmp_path / "dest"
    call_command("download_models", token="tok-123", dest=str(dest))

    assert seen[0][1]["Authorization"] == "Bearer tok-123"
    assert seen[1][0].endswith("/assets/1")
    assert seen[1][1]["Authorization"] == "Bearer tok-123"
    assert seen[1][1]["Accept"] == "application/octet-stream"
    assert (dest / "assistant_berturk" / "model.onnx").read_bytes() == b"onnx-bytes"
    assert (dest / "assistant_berturk" / "tokenizer.json").read_bytes() == b"{}"
    assert (dest / "assistant_meta.json").read_bytes() == meta_bytes
    assert not (dest / "assistant_berturk.zip").exists()


def test_download_models_public_flow(tmp_path, monkeypatch):
    import io
    import urllib.request
    from django.core.management import call_command

    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    meta_bytes = b'{"active_model":"tfidf"}'
    release_json = json.dumps({
        "tag_name": "v1.1",
        "assets": [
            {
                "name": "assistant_meta.json",
                "url": "https://api.github.com/repos/x/y/releases/assets/2",
                "browser_download_url": "https://github.com/x/y/releases/download/v1.1/assistant_meta.json",
            },
        ],
    }).encode("utf-8")

    seen = []

    class _FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.close()

    class _FakeOpener:
        def open(self, req, timeout=0):
            seen.append((req.full_url, dict(req.header_items())))
            if req.full_url.endswith("/releases/latest"):
                return _FakeResp(release_json)
            return _FakeResp(meta_bytes)

    monkeypatch.setattr(urllib.request, "build_opener", lambda *a, **kw: _FakeOpener())
    dest = tmp_path / "dest_pub"
    call_command("download_models", dest=str(dest))

    assert all("Authorization" not in headers for _url, headers in seen)
    assert seen[1][0].endswith("/releases/download/v1.1/assistant_meta.json")
    assert (dest / "assistant_meta.json").read_bytes() == meta_bytes


def test_download_models_ssl_context_verifies_certs():
    import ssl
    from asistan.management.commands.download_models import _ssl_context

    ctx = _ssl_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.check_hostname is True
    assert ctx.cert_store_stats().get("x509_ca", 0) > 0
