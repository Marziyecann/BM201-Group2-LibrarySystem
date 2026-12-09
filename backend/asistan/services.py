"""Asistan (ML-5) ve Model Durumu Paneli (ML-6) servis katmani.

- mesaj_yanitla: kullanici mesajini niyet siniflandirici (TF-IDF veya BERTurk ONNX) ile
  siniflandirir, rapidfuzz ile kitap adini eslestirir, ilgili sayfaya yonlendirir.
  Model dosyalari yoksa secenek butonlariyla calismaya devam eder (oneri raporu 6.4).
- kutuphane_kurallari: Setting tablosundan guncel kurallari doner.
- model_durumu / oneri_modellerini_yeniden_egit: ML-6 Admin paneli verisi ve egitimi.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import quote_plus

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

from ceza import services as ceza_servis
from config.api import IsKuraliHatasi
from katalog.models import Book, Copy
from kimlik.roles import is_staff_user
from odunc.models import Loan
from oneri import services as oneri_servis
from oneri.models import ModelRun, Recommendation, SimilarBook
from yonetim import services as yonetim_servis

_ML_TRAINING = str(settings.BASE_DIR.parent / "ml" / "training")
if _ML_TRAINING not in sys.path:
    sys.path.insert(0, _ML_TRAINING)
import assistant as ml_assistant  # noqa: E402


class AsistanHatasi(IsKuraliHatasi):
    pass


_PREDICTOR_CACHE: dict[str, ml_assistant.AssistantPredictor | None] = {}


def get_artifacts_dir() -> Path:
    custom = getattr(settings, "ASSISTANT_ARTIFACTS_DIR", None)
    return Path(custom) if custom else (settings.BASE_DIR.parent / "ml" / "artifacts")


def reset_predictor_cache() -> None:
    _PREDICTOR_CACHE.clear()


def get_predictor() -> ml_assistant.AssistantPredictor | None:
    adir = get_artifacts_dir()
    key = str(adir.resolve())
    if key not in _PREDICTOR_CACHE:
        _PREDICTOR_CACHE[key] = ml_assistant.AssistantPredictor.load_from_artifacts(adir)
    return _PREDICTOR_CACHE[key]


def secenek_butonlari(user) -> list[dict]:
    staff = is_staff_user(user)
    buttons = [
        {"label": "Kitap ara", "url": "/katalog", "sample_query": "Kürk Mantolu Madonna kitabını arıyorum"},
        {"label": "Müsaitlik sor", "url": "/katalog", "sample_query": "Uçurtma Avcısı müsait mi?"},
        {"label": "Ödünçlerim", "url": "/odunc" if staff else "/oduncler", "sample_query": "Ödünç aldığım kitapların iade tarihi ne zaman?"},
        {"label": "Kitap önerileri", "url": "/oneriler", "sample_query": "Bana kitap önerir misin?"},
        {"label": "Ceza ve borç", "url": "/cezalar", "sample_query": "Gecikme cezam var mı?"},
        {"label": "Bildirimlerim", "url": "/bildirimler", "sample_query": "Bildirimlerimi göster"},
        {"label": "Kütüphane kuralları", "url": "/kurallar", "sample_query": "Ödünç süresi kaç gün?"},
    ]
    return buttons


def _katalog_kitaplari() -> list[tuple[int, str, str, str]]:
    rows = []
    qs = Book.objects.filter(is_active=True).prefetch_related("authors").only("id", "title", "turkish_title")
    for b in qs:
        authors_str = ", ".join(a.name for a in b.authors.all())
        rows.append((b.id, b.title, b.turkish_title, authors_str))
    return rows


def _kitap_ozetleri(matches: list[dict]) -> list[dict]:
    if not matches:
        return []
    ids = [m["book_id"] for m in matches]
    books = Book.objects.filter(id__in=ids, is_active=True).annotate(
        available_copies=Count("copies", filter=Q(copies__status=Copy.Status.MUSAIT)),
        total_copies=Count("copies", filter=~Q(copies__status=Copy.Status.HIZMET_DISI)),
    )
    by_id = {b.id: b for b in books}
    out = []
    for m in matches:
        b = by_id.get(m["book_id"])
        if b is None:
            continue
        out.append({
            "id": b.id,
            "title": b.title,
            "turkish_title": b.turkish_title,
            "score": m["score"],
            "available_copies": b.available_copies,
            "total_copies": b.total_copies,
            "url": f"/kitap/{b.id}",
        })
    return out


def _display_title(book_dict: dict) -> str:
    if book_dict["turkish_title"]:
        return f"{book_dict['turkish_title']} ({book_dict['title']})"
    return book_dict["title"]


def mesaj_yanitla(message: str, user) -> dict:
    """ML-5: Mesaji siniflandirir, kitap eslestirir, canli veri ve yonlendirme doner."""
    text = (message or "").strip()
    if not text:
        raise AsistanHatasi("Mesaj boş olamaz.")

    predictor = get_predictor()
    if predictor is None:
        return {
            "model_loaded": False,
            "understood": False,
            "intent": "kapsam_disi",
            "confidence": 0.0,
            "reply": "Asistan modeli şu an yüklü değil. Aşağıdaki hızlı seçeneklerden devam edebilirsiniz.",
            "redirect_url": None,
            "needs_clarification": False,
            "book_suggestions": [],
            "options": secenek_butonlari(user),
        }

    pred = predictor.predict(text)
    intent = pred["intent"]
    confidence = pred["confidence"]
    understood = pred["understood"]

    if not understood or intent == "kapsam_disi":
        return {
            "model_loaded": True,
            "understood": False,
            "intent": "kapsam_disi",
            "confidence": confidence,
            "reply": "Sorunuzu tam anlayamadım. Aşağıdaki konulardan birini seçebilirsiniz:",
            "redirect_url": None,
            "needs_clarification": False,
            "book_suggestions": [],
            "options": secenek_butonlari(user),
        }

    if intent == "kitap_arama":
        match_res = ml_assistant.match_books(text, _katalog_kitaplari())
        suggestions = _kitap_ozetleri(match_res["matches"])
        q = match_res["query"] or text
        redirect_url = f"/katalog?q={quote_plus(q)}"
        if match_res["status"] == "ambiguous" and len(suggestions) >= 2:
            return {
                "model_loaded": True,
                "understood": True,
                "intent": intent,
                "confidence": confidence,
                "reply": "Birden fazla benzer kitap bulundu. Bunu mu demek istediniz?",
                "redirect_url": redirect_url,
                "needs_clarification": True,
                "book_suggestions": suggestions,
                "options": [],
            }
        if match_res["status"] == "exact" and suggestions:
            b = suggestions[0]
            return {
                "model_loaded": True,
                "understood": True,
                "intent": intent,
                "confidence": confidence,
                "reply": f"{_display_title(b)} bulundu ({b['available_copies']} müsait nüsha). Katalogda görüntüleyebilirsiniz.",
                "redirect_url": redirect_url,
                "needs_clarification": False,
                "book_suggestions": suggestions,
                "options": [],
            }
        return {
            "model_loaded": True,
            "understood": True,
            "intent": intent,
            "confidence": confidence,
            "reply": f"'{q}' için katalog aramasına yönlendiriliyorsunuz.",
            "redirect_url": redirect_url,
            "needs_clarification": False,
            "book_suggestions": [],
            "options": [],
        }

    if intent == "musaitlik":
        match_res = ml_assistant.match_books(text, _katalog_kitaplari())
        suggestions = _kitap_ozetleri(match_res["matches"])
        if match_res["status"] == "ambiguous" and len(suggestions) >= 2:
            return {
                "model_loaded": True,
                "understood": True,
                "intent": intent,
                "confidence": confidence,
                "reply": "Hangi kitabın müsaitliğini sordunuz? Bunu mu demek istediniz?",
                "redirect_url": None,
                "needs_clarification": True,
                "book_suggestions": suggestions,
                "options": [],
            }
        if match_res["status"] == "exact" and suggestions:
            b = suggestions[0]
            if b["available_copies"] > 0:
                reply = f"{_display_title(b)} şu an müsait ({b['available_copies']} / {b['total_copies']} nüsha)."
            else:
                reply = f"{_display_title(b)} için şu an müsait nüsha yok ({b['total_copies']} nüsha); rezervasyon yapabilirsiniz."
            return {
                "model_loaded": True,
                "understood": True,
                "intent": intent,
                "confidence": confidence,
                "reply": reply,
                "redirect_url": b["url"],
                "needs_clarification": False,
                "book_suggestions": suggestions,
                "options": [],
            }
        q = match_res["query"]
        return {
            "model_loaded": True,
            "understood": True,
            "intent": intent,
            "confidence": confidence,
            "reply": "Sorduğunuz kitabı katalogda tam eşleştiremedim; katalogdan arayıp müsaitliğine bakabilirsiniz.",
            "redirect_url": f"/katalog?q={quote_plus(q)}" if q else "/katalog",
            "needs_clarification": False,
            "book_suggestions": [],
            "options": [],
        }

    if intent == "oneri":
        match_res = ml_assistant.match_books(text, _katalog_kitaplari())
        suggestions = _kitap_ozetleri(match_res["matches"])
        if match_res["status"] == "exact" and suggestions:
            b = suggestions[0]
            return {
                "model_loaded": True,
                "understood": True,
                "intent": intent,
                "confidence": confidence,
                "reply": f"{_display_title(b)} kitabına benzer önerileri kitap detay sayfasında görebilirsiniz.",
                "redirect_url": b["url"],
                "needs_clarification": False,
                "book_suggestions": suggestions,
                "options": [],
            }
        # shortcut: Taha /oneriler sayfasini ekleyince dogrudan oraya acilir.
        return {
            "model_loaded": True,
            "understood": True,
            "intent": intent,
            "confidence": confidence,
            "reply": "Size özel kitap önerilerinizi öneriler sayfasında görebilirsiniz.",
            "redirect_url": "/oneriler",
            "needs_clarification": False,
            "book_suggestions": [],
            "options": [],
        }

    if intent == "odunc_durumu":
        staff = is_staff_user(user)
        url = "/odunc" if staff else "/oduncler"
        member = getattr(user, "member", None)
        if member is not None:
            today = timezone.localdate()
            active_qs = Loan.objects.active().filter(member=member)
            active_count = active_qs.count()
            overdue_count = active_qs.filter(due_date__lt=today).count()
            ek = f" ({overdue_count} tanesi gecikmiş)" if overdue_count else ""
            reply = f"Şu an {active_count} aktif ödüncünüz bulunuyor{ek}. Ödünç kayıtlarınızdan iade tarihlerini görebilir ve süre uzatabilirsiniz."
        else:
            reply = "Ödünç kayıtlarınızı ve iade tarihlerini ödünç sayfasından inceleyebilirsiniz."
        return {
            "model_loaded": True,
            "understood": True,
            "intent": intent,
            "confidence": confidence,
            "reply": reply,
            "redirect_url": url,
            "needs_clarification": False,
            "book_suggestions": [],
            "options": [],
        }

    if intent == "ceza_sorgulama":
        member = getattr(user, "member", None)
        if member is not None:
            unpaid = ceza_servis.odenmemis_ceza(member)
            accrued = ceza_servis.biriken_gecikme(member)
            total = unpaid + accrued
            if total == 0:
                reply = "Güncel gecikme cezanız veya borcunuz bulunmuyor (0 TL)."
            else:
                reply = f"Toplam borcunuz: {total} TL (ödenmemiş ceza: {unpaid} TL, biriken gecikme: {accrued} TL)."
        else:
            reply = "Ceza ve borç bilgilerinizi cezalar sayfasından inceleyebilirsiniz."
        # shortcut: Taha /cezalar sayfasini ekleyince dogrudan oraya acilir.
        return {
            "model_loaded": True,
            "understood": True,
            "intent": intent,
            "confidence": confidence,
            "reply": reply,
            "redirect_url": "/cezalar",
            "needs_clarification": False,
            "book_suggestions": [],
            "options": [],
        }

    # kurallar
    rules = {r["key"]: f"{r['value']} {r['unit']}".strip() for r in yonetim_servis.tum_ayarlar()}
    reply = (
        f"Temel kütüphane kuralları: ödünç süresi {rules.get('loan_period_days', '14 gün')}, "
        f"azami {rules.get('max_active_loans', '5 kitap')}, "
        f"{rules.get('max_renewals', '1 kez')} uzatma ({rules.get('renew_days', '14 gün')}), "
        f"günlük gecikme cezası {rules.get('daily_late_fee', '2 TL')} "
        f"(tavan {rules.get('max_late_fee', '60 TL')}), borç limiti {rules.get('debt_limit', '50 TL')}, "
        f"en fazla {rules.get('max_active_reservations', '3 adet')} aktif rezervasyon."
    )
    return {
        "model_loaded": True,
        "understood": True,
        "intent": "kurallar",
        "confidence": confidence,
        "reply": reply,
        "redirect_url": "/kurallar",
        "needs_clarification": False,
        "book_suggestions": [],
        "options": [],
    }


def kutuphane_kurallari() -> list[dict]:
    """Setting tablosundaki tum guncel kural degerlerini doner."""
    return yonetim_servis.tum_ayarlar()


def _read_result_json(filename: str) -> dict | None:
    path = settings.BASE_DIR.parent / "ml" / "results" / filename
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _serialize_model_run(run: ModelRun) -> dict:
    return {
        "id": run.id,
        "model_name": run.model_name,
        "model_display": run.get_model_name_display(),
        "version": run.version,
        "trained_at": run.trained_at.isoformat(),
        "params": run.params,
        "metrics": run.metrics,
        "is_active": run.is_active,
    }


def model_durumu() -> dict:
    """ML-6: Oneri ve asistan modellerinin durumunu, metriklerini ve gecmisini doner."""
    runs = list(ModelRun.objects.all()[:50])
    active_runs = {
        r.model_name: _serialize_model_run(r)
        for r in runs
        if r.is_active
    }
    predictor = get_predictor()
    assistant_info = {
        "model_loaded": predictor is not None,
        "active_model": predictor.model_type if predictor else None,
        "threshold": predictor.threshold if predictor else None,
        "version": predictor.meta.get("version") if predictor else None,
        "trained_at": predictor.meta.get("trained_at") if predictor else None,
        "authors_included": predictor.meta.get("authors_included", []) if predictor else [],
    }
    return {
        "recommender": {
            "active_runs": active_runs,
            "history": [_serialize_model_run(r) for r in runs],
            "recommendation_count": Recommendation.objects.count(),
            "similar_book_count": SimilarBook.objects.count(),
            "comparison": _read_result_json("recommender_comparison.json"),
        },
        "assistant": {
            **assistant_info,
            "comparison": _read_result_json("assistant_comparison.json"),
        },
    }


def oneri_modellerini_yeniden_egit(user=None) -> dict:
    """ML-6: Oneri modellerini (ALS ve Item-kNN) dogrulama karsilastirmasiyla yeniden egitir."""
    result = oneri_servis.yeniden_egit()
    if result is None:
        raise AsistanHatasi("Yeniden eğitim için en az bir ödünç kaydı gerekli.")
    als_run, knn_run = result
    als_durum = "aktif" if als_run.is_active else "pasif"
    knn_durum = "aktif" if knn_run.is_active else "pasif"
    als_karar = (als_run.metrics or {}).get("decision", "")
    knn_karar = (knn_run.metrics or {}).get("decision", "")
    yonetim_servis.audit_yaz(
        action="MODEL_YENIDEN_EGITILDI",
        entity="ModelRun",
        entity_id=f"{als_run.pk},{knn_run.pk}",
        user=user,
        detail=f"ALS v{als_run.version} ({als_durum}: {als_karar}), Item-kNN v{knn_run.version} ({knn_durum}: {knn_karar})",
    )
    return {
        "als": _serialize_model_run(als_run),
        "item_knn": _serialize_model_run(knn_run),
        "recommendation_count": Recommendation.objects.count(),
        "similar_book_count": SimilarBook.objects.count(),
    }
