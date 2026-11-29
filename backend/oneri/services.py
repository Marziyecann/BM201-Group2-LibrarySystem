"""Oneri servis katmani (ML-1, ML-2; oneri raporu 6.3, 7.3).

Strategy + Factory: istek aninda model calismaz. oneri_stratejisi_sec(uye) uc stratejiden birini secer:
1. ALSStratejisi:        uyenin gece hesaplanmis onerisi varsa Recommendation tablosundan okunur
2. TurStratejisi:        yoksa (or. o gun kayit olmus uye) secilen turlerde son bir yilin en cok odunc alinanlari
3. PopulerlikStratejisi: tur tercihi de yoksa son bir yilin genel en cok odunc alinanlari
Her stratejide uyenin daha once odunc aldigi ve hizmet disi kitaplar gosterilmez.

Gece isi (refresh_recommendations) ALS ve item-kNN'i odunc tablosundan egitip tablolari yeniden yazar.
"""
import sys
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone

from katalog.models import Book
from odunc.models import Loan

from .models import ModelRun, Recommendation, SimilarBook

K = 10
POPULERLIK_GUN = 365

# Egitim kodu tek yerde: ml/training/recommender.py (notebook, degerlendirme ve uygulama ayni kodu kullanir).
_ML = str(settings.BASE_DIR.parent / "ml" / "training")
if _ML not in sys.path:
    sys.path.insert(0, _ML)
import recommender  # noqa: E402  (numpy'den once BLAS is parcacigi ayari)
import pandas as pd  # noqa: E402

# Dogrulama kumesinde secilen ayarlar (ml/results/recommender_comparison.json).
ALS_PARAMS = {"factors": 128, "regularization": 10.0, "alpha": 20.0, "iterations": 15}
KNN_PARAMS = {"k_neighbors": 200}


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
    """Observer abonesi icin (6.3): odunc alinan kitap uyenin oneri listesinden hemen cikar.
    shortcut: Olay yayincisi (B-1) gelince "odunc verildi" olayina abone edilecek; o zamana kadar
    stratejiler okuma aninda odunc alinmis kitaplari zaten disarida birakiyor."""
    Recommendation.objects.filter(member_id=loan.member_id, book_id=loan.copy.book_id).delete()


# --------------------------------------------------------------------------- gece isi
def _odunc_verisi():
    rows = Loan.objects.order_by("member_id", "loan_date", "id").values_list("member_id", "copy__book_id", "loan_date")
    return pd.DataFrame(list(rows), columns=["member_id", "book_id", "loan_date"])


def _yeni_surum(name):
    return (ModelRun.objects.filter(model_name=name).aggregate(v=Max("version"))["v"] or 0) + 1


@transaction.atomic
def onerileri_yenile(als_params=None, knn_params=None):
    """ALS ve item-kNN'i guncel odunc verisiyle egitir; Recommendation ve SimilarBook tablolarini
    yeniden yazar, ModelRun kaydini aktif yapar. (Recommendation, ModelRun) cifti dondurur."""
    loans = _odunc_verisi()
    if loans.empty:
        return None
    inter = recommender.Interactions(loans.member_id, loans.book_id)
    x = inter.matrix(loans)

    als_params = als_params or ALS_PARAMS
    als = recommender.ALS(**als_params).fit(x)
    scores = als.scores(x)
    top = recommender.top_k_unseen(scores, x, K)

    knn_params = knn_params or KNN_PARAMS
    knn = recommender.ItemKNN(**knn_params).fit(x)
    similar = knn.similar(K)

    meta = {"members": int(x.shape[0]), "books": int(x.shape[1]), "loans": int(x.nnz)}
    ModelRun.objects.filter(is_active=True).update(is_active=False)
    als_run = ModelRun.objects.create(model_name=ModelRun.Name.ALS, version=_yeni_surum("ALS"),
                                      params=als_params, metrics=meta, is_active=True)
    knn_run = ModelRun.objects.create(model_name=ModelRun.Name.ITEM_KNN, version=_yeni_surum("ITEM_KNN"),
                                      params=knn_params, metrics=meta, is_active=True)

    Recommendation.objects.all().delete()
    Recommendation.objects.bulk_create(
        Recommendation(member_id=int(inter.members[u]), book_id=int(inter.books[i]),
                       score=float(scores[u, i]), rank=r + 1, model_run=als_run)
        for u, row in enumerate(top)
        for r, i in enumerate(i for i in row if i not in set(x.indices[x.indptr[u]:x.indptr[u + 1]]))
    )
    SimilarBook.objects.all().delete()
    SimilarBook.objects.bulk_create(
        SimilarBook(book_id=int(inter.books[b]), similar_book_id=int(inter.books[j]),
                    score=float(knn.sim[b, j]), rank=r + 1, model_run=knn_run)
        for b, row in enumerate(similar) for r, j in enumerate(row) if knn.sim[b, j] > 0
    )
    return als_run, knn_run
