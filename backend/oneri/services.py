"""Oneri servis katmani (ML-1, ML-2, ML-3, ML-4; oneri raporu 6.3, 7.3).

Strategy + Factory: istek aninda model calismaz. oneri_stratejisi_sec(uye) uc stratejiden birini secer:
1. ALSStratejisi:        uyenin gece hesaplanmis onerisi varsa Recommendation tablosundan okunur
2. TurStratejisi:        yoksa (or. o gun kayit olmus uye) secilen turlerde son bir yilin en cok odunc alinanlari
3. PopulerlikStratejisi: tur tercihi de yoksa son bir yilin genel en cok odunc alinanlari
Her stratejide uyenin daha once odunc aldigi ve hizmet disi kitaplar gosterilmez.

- ML-3 (tur_tercihleri, tur_tercihlerini_kaydet): uyenin en az 3 tur tercihi secimi (Member.categories).
- ML-4 (yeni_gelenler): uyenin tercih ettigi turlerde son 30 gunde eklenen kitaplar.

Model yasam dongusu (7.5):
- yeniden_egit (haftalik `retrain`): ALS ve item-kNN guncel odunc verisiyle egitilir; yeni model aktif modelle
  ayni guncel dogrulama kumesinde NDCG@10 ile karsilastirilir, en az onun kadar iyiyse aktif olur.
- onerileri_yenile (gece `refresh_recommendations`): egitim yapmaz; aktif modellerle Recommendation ve
  SimilarBook tablolarini yeniden yazar. Uye vektorleri guncel odunclerden hesaplandigi (fold-in) icin
  son bir haftada odunc alan ya da yeni gelen uye de kisisel oneri alir.
"""
import logging
import sys
import zipfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone

from config.api import IsKuraliHatasi
from katalog.models import Book, Category
from odunc.models import Loan

from .models import ModelRun, Recommendation, SimilarBook

logger = logging.getLogger(__name__)

K = 10
POPULERLIK_GUN = 365

# Egitim kodu tek yerde: ml/training/recommender.py (notebook, degerlendirme ve uygulama ayni kodu kullanir).
_ML = str(settings.BASE_DIR.parent / "ml" / "training")
if _ML not in sys.path:
    sys.path.insert(0, _ML)
import recommender  # noqa: E402  (numpy'den once BLAS is parcacigi ayari)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# Dogrulama kumesinde secilen ayarlar (ml/results/recommender_comparison.json).
ALS_PARAMS = {"factors": 128, "regularization": 10.0, "alpha": 20.0, "iterations": 15}
KNN_PARAMS = {"k_neighbors": 200}
MODEL_SINIFLARI = {ModelRun.Name.ALS: (recommender.ALS, ALS_PARAMS), ModelRun.Name.ITEM_KNN: (recommender.ItemKNN, KNN_PARAMS)}
VARSAYILAN_MODEL_KLASORU = settings.BASE_DIR.parent / "ml" / "artifacts" / "oneri"


# --------------------------------------------------------------------------- stratejiler
def _gosterilebilir(member):
    return Book.objects.filter(is_active=True).exclude(id__in=Loan.objects.filter(member=member).values("copy__book_id"))


def _son_bir_yilda_populer(qs, today=None):
    since = (today or timezone.localdate()) - timedelta(days=POPULERLIK_GUN)
    return (qs.annotate(n=Count("copies__loans", filter=Q(copies__loans__loan_date__gte=since)))
            .filter(n__gt=0).order_by("-n", "id"))


class ALSStratejisi:
    name = "ALS"

    def oner(self, member, k=K):
        ids = list(Recommendation.objects.filter(member=member, book__in=_gosterilebilir(member))
                   .order_by("rank").values_list("book_id", flat=True)[:k])
        books = Book.objects.in_bulk(ids)
        return [books[i] for i in ids]


class TurStratejisi:
    name = "TUR"

    def oner(self, member, k=K):
        qs = _gosterilebilir(member).filter(categories__in=member.categories.all()).distinct()
        return list(_son_bir_yilda_populer(qs)[:k])


class PopulerlikStratejisi:
    name = "POPULERLIK"

    def oner(self, member, k=K):
        return list(_son_bir_yilda_populer(_gosterilebilir(member))[:k])


def oneri_stratejisi_sec(member):
    """Factory: uyenin durumuna gore strateji secer."""
    if Recommendation.objects.filter(member=member).exists():
        return ALSStratejisi()
    if member.categories.exists():
        return TurStratejisi()
    return PopulerlikStratejisi()


def uyeye_oner(member, k=K):
    strateji = oneri_stratejisi_sec(member)
    books = strateji.oner(member, k)
    if len(books) < k and not isinstance(strateji, PopulerlikStratejisi):
        # ALS listesindeki kitaplar sonradan odunc alindiysa liste kisalir; populerlikle tamamlanir.
        seen = {b.id for b in books}
        books += [b for b in PopulerlikStratejisi().oner(member, k + len(seen)) if b.id not in seen][: k - len(books)]
    return strateji.name, books


def benzer_kitaplar(book, k=K):
    ids = list(SimilarBook.objects.filter(book=book, similar_book__is_active=True)
               .order_by("rank").values_list("similar_book_id", flat=True)[:k])
    books = Book.objects.in_bulk(ids)
    return [books[i] for i in ids]


def odunc_alinan_kitabi_cikar(loan):
    """Observer abonesi (6.3, apps.OneriConfig.ready): "odunc verildi" olayinda odunc alinan kitap
    uyenin oneri listesinden hemen cikar. Stratejiler okuma aninda da odunc alinmis kitaplari disarida birakir."""
    Recommendation.objects.filter(member_id=loan.member_id, book_id=loan.copy.book_id).delete()


# --------------------------------------------------------------------------- ML-3, ML-4
class OneriHatasi(IsKuraliHatasi):
    pass


MIN_TUR_TERCIHI = 3
YENI_GELEN_GUN = 30


def tur_tercihleri(member):
    return list(member.categories.order_by("name"))


def tur_tercihlerini_kaydet(member, category_ids, user=None):
    """ML-3: uye en az MIN_TUR_TERCIHI tur secer; yazma isi uyelik servisinden gecer (12.2)."""
    ids = list(dict.fromkeys(category_ids))
    if len(ids) < MIN_TUR_TERCIHI:
        raise OneriHatasi(f"En az {MIN_TUR_TERCIHI} tür seçmelisiniz.")
    mevcut = set(Category.objects.filter(id__in=ids).values_list("id", flat=True))
    eksik = [i for i in ids if i not in mevcut]
    if eksik:
        raise OneriHatasi(f"Bilinmeyen tür: {', '.join(map(str, eksik))}")
    from uyelik.services import uye_guncelle  # dongusel import riskine karsi fonksiyon icinde

    uye_guncelle(member, yapan=user, categories=ids)
    return tur_tercihleri(member)


def yeni_gelenler(member, k=K, now=None):
    """ML-4: uyenin tercih ettigi turlerde son YENI_GELEN_GUN gunde eklenen kitaplar.
    Tercih yoksa tum turlerdeki yeni kitaplar doner."""
    since = (now or timezone.now()) - timedelta(days=YENI_GELEN_GUN)
    qs = _gosterilebilir(member).filter(created_at__gte=since)
    tercihe_gore = member.categories.exists()
    if tercihe_gore:
        qs = qs.filter(categories__in=member.categories.all()).distinct()
    return list(qs.order_by("-created_at", "-id")[:k]), tercihe_gore


# --------------------------------------------------------------------------- model dosyalari
def _model_klasoru():
    path = Path(getattr(settings, "ONERI_MODEL_KLASORU", VARSAYILAN_MODEL_KLASORU))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _dosya_adi(name, version, degerlendirme=False):
    return f"{name.lower()}_v{version}{'_eval' if degerlendirme else ''}.npz"


def _aktif_model_yukle(run, books, degerlendirme=False):
    """Aktif ModelRun'in dosyasini yukleyip guncel kitap indeksine tasir. Dosya yoksa None."""
    if run is None or not run.artifact:
        return None
    path = _model_klasoru() / (run.artifact.replace(".npz", "_eval.npz") if degerlendirme else run.artifact)
    try:
        model, model_books = recommender.load_model(path)
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        logger.warning("Model dosyasi okunamadi: %s", path)
        return None
    return recommender.reindex_items(model, model_books, books)


# --------------------------------------------------------------------------- haftalik yeniden egitim
def _odunc_verisi():
    rows = Loan.objects.order_by("member_id", "loan_date", "id").values_list("member_id", "copy__book_id", "loan_date")
    return pd.DataFrame(list(rows), columns=["member_id", "book_id", "loan_date"])


def _yeni_surum(name):
    return (ModelRun.objects.filter(model_name=name).aggregate(v=Max("version"))["v"] or 0) + 1


def yeniden_egit(zorla=False):
    """7.5 adim 5: ALS ve item-kNN'i belirlenmis hiperparametrelerle guncel odunc verisinden egitir.

    Her uyenin oduncleri zaman sirasina gore %70/%10/%20 ayrilir; test kismi hic kullanilmaz.
    - Degerlendirme modeli yalnizca egitim kismiyla egitilir; yeni ve aktif modelin degerlendirme
      modelleri ayni guncel dogrulama kumesinde NDCG@10 ile karsilastirilir. Aktif model de kendi
      zamaninda yalnizca egitim kismini gordugu icin dogrulama kumesine sizinti olmaz.
    - Yeni model en az aktif model kadar iyiyse (ya da aktif model yoksa / zorla=True) tum odunclerle
      egitilen yayin modeli aktif olur ve oneri listeleri yeniden hesaplanir.
    Yeni (ALS, item-kNN) ModelRun ciftini doner; is_active alani karari gosterir. Odunc yoksa None."""
    loans = _odunc_verisi()
    if loans.empty:
        return None
    train, val, _test = recommender.temporal_split(loans)  # _test: raporlanan test kumesi, kullanilmaz
    inter = recommender.Interactions(loans.member_id, loans.book_id)
    x_all, x_train = inter.matrix(loans), inter.matrix(train)
    truth = {}
    for m, b in zip(val.member_id, val.book_id):
        truth.setdefault(inter.m_idx[m], set()).add(inter.b_idx[b])
    hepsi = np.ones(len(inter.books), dtype=bool)
    meta = {"members": int(x_all.shape[0]), "books": int(x_all.shape[1]), "loans": int(x_all.nnz)}

    runs, degisti = {}, False
    for name, (cls, params) in MODEL_SINIFLARI.items():
        aday = cls(**params).fit(x_train)
        aktif = ModelRun.objects.filter(model_name=name, is_active=True).first()
        val_metrics, aktif_ndcg = None, None
        if truth:  # her uyenin tek-iki oduncu varsa dogrulama kumesi bos kalir; metrik NaN olur
            val_metrics = recommender.evaluate_model(aday, hepsi, x_train, truth)
            if (yuklenen := _aktif_model_yukle(aktif, inter.books, degerlendirme=True)) is not None:
                aktif_ndcg = recommender.evaluate_model(*yuklenen, x_train, truth)["ndcg@10"]

        if zorla:
            karar = "Zorla aktif yapıldı."
        elif val_metrics is None:
            karar = "Doğrulama kümesi boş (üyelerin ödünç sayısı az); karşılaştırma yapılmadı, aktif yapıldı."
        elif aktif_ndcg is None:
            karar = "Karşılaştırılacak aktif model yok; aktif yapıldı."
        elif val_metrics["ndcg@10"] >= aktif_ndcg:
            karar = f"Doğrulama NDCG@10 {val_metrics['ndcg@10']:.4f} >= aktif v{aktif.version} {aktif_ndcg:.4f}; aktif yapıldı."
        else:
            karar = f"Doğrulama NDCG@10 {val_metrics['ndcg@10']:.4f} < aktif v{aktif.version} {aktif_ndcg:.4f}; aktif model korundu."
        aktif_yap = zorla or aktif_ndcg is None or val_metrics["ndcg@10"] >= aktif_ndcg

        version = _yeni_surum(name)
        klasor = _model_klasoru()
        recommender.save_model(aday, params, inter.books, klasor / _dosya_adi(name, version, degerlendirme=True))
        recommender.save_model(cls(**params).fit(x_all), params, inter.books, klasor / _dosya_adi(name, version))

        with transaction.atomic():
            if aktif_yap:
                ModelRun.objects.filter(model_name=name, is_active=True).update(is_active=False)
            runs[name] = ModelRun.objects.create(
                model_name=name, version=version, params=params, artifact=_dosya_adi(name, version), is_active=aktif_yap,
                metrics={**meta, "val": val_metrics, "active_val_ndcg@10": aktif_ndcg,
                         "compared_with": aktif.version if aktif else None, "decision": karar},
            )
        degisti |= aktif_yap
        logger.info("Yeniden egitim %s v%s: %s", name, version, karar)

    if degisti:
        onerileri_yenile(egitime_izin=False)
    return runs[ModelRun.Name.ALS], runs[ModelRun.Name.ITEM_KNN]


# --------------------------------------------------------------------------- gece isi
@transaction.atomic
def onerileri_yenile(egitime_izin=True):
    """Gece: aktif modellerle Recommendation ve SimilarBook tablolarini yeniden yazar (egitim yok).
    Aktif model ya da dosyasi yoksa (ilk kurulum) once yeniden_egit(zorla=True) calisir.
    Aktif (ALS, item-kNN) ModelRun ciftini doner; odunc yoksa None."""
    loans = _odunc_verisi()
    if loans.empty:
        return None
    inter = recommender.Interactions(loans.member_id, loans.book_id)
    x = inter.matrix(loans)
    als_run = ModelRun.objects.filter(model_name=ModelRun.Name.ALS, is_active=True).first()
    knn_run = ModelRun.objects.filter(model_name=ModelRun.Name.ITEM_KNN, is_active=True).first()
    als = _aktif_model_yukle(als_run, inter.books)
    knn = _aktif_model_yukle(knn_run, inter.books)
    if als is None or knn is None:
        if not egitime_izin:  # yeni yazilan dosya okunamadi: sonsuz donguye girme
            raise RuntimeError("Aktif öneri modelinin dosyası okunamadı.")
        return yeniden_egit(zorla=True)

    als_model, als_known = als
    scores = recommender.scores_for(als_model, x)
    Recommendation.objects.all().delete()
    Recommendation.objects.bulk_create(
        Recommendation(member_id=int(inter.members[u]), book_id=int(inter.books[i]),
                       score=float(scores[u, i]), rank=r + 1, model_run=als_run)
        for u, row in enumerate(recommender.top_known(scores, als_known, x, K))
        for r, i in enumerate(row)
    )
    knn_model, _ = knn
    SimilarBook.objects.all().delete()
    SimilarBook.objects.bulk_create(
        SimilarBook(book_id=int(inter.books[b]), similar_book_id=int(inter.books[j]),
                    score=float(knn_model.sim[b, j]), rank=r + 1, model_run=knn_run)
        for b, row in enumerate(knn_model.similar(K)) for r, j in enumerate(row) if knn_model.sim[b, j] > 0
    )
    return als_run, knn_run
