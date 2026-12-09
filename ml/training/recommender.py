"""Oneri modelleri, veri ayirma ve siralama metrikleri (oneri raporu 7.3 ve 7.5).

Modeller ortuk geri bildirimle calisir: uye x kitap ikili matrisi (odunc aldi = 1).
- Popularity: egitimde en cok odunc alinan kitaplar
- ItemKNN:    birlikte odunc alinma (kosinus benzerligi), Sarwar vd. (2001)
- ALS:        ortuk veri icin ALS, Hu, Koren ve Volinsky (2008)

ALS, implicit kutuphanesi yerine numpy ile yazildi: implicit'in derlenmis DLL'i egitim
bilgisayarinda Windows Uygulama Denetimi (Smart App Control) tarafindan engellendi.
"""
from __future__ import annotations

import json
import os

# Kucuk matrislerde cok is parcacikli BLAS yavaslatiyor (egitim bilgisayarinda 27 ALS denemesi
# 15 dakikada bitmedi; tek is parcacigiyla bir deneme 2-8 sn). numpy'den once ayarlanmali.
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import sparse  # noqa: E402

K = 10


# --------------------------------------------------------------------------- ayirma
def temporal_split(loans: pd.DataFrame, val_share=0.1, test_share=0.2):
    """Her uyenin oduncleri kendi sirasina gore %70 egitim, %10 dogrulama, son %20 test.

    `loans` uye icinde zaman sirasinda olmalidir (member_id, loan_date; esitlikte dosya sirasi).
    Her uyede dogrulama ve testte en az 1 odunc kalir.
    """
    loans = loans.reset_index(drop=True)
    pos = loans.groupby("member_id").cumcount()
    n = loans.groupby("member_id")["member_id"].transform("size")
    n_test = np.maximum(1, np.round(n * test_share)).astype(int)
    n_val = np.maximum(1, np.round(n * val_share)).astype(int)
    n_train = n - n_val - n_test
    part = np.where(pos < n_train, "train", np.where(pos < n_train + n_val, "val", "test"))
    return loans[part == "train"], loans[part == "val"], loans[part == "test"]


# --------------------------------------------------------------------------- metrikler
def precision_at_k(recommended, relevant, k=K):
    return len(set(recommended[:k]) & set(relevant)) / k


def recall_at_k(recommended, relevant, k=K):
    if not relevant:
        return 0.0
    return len(set(recommended[:k]) & set(relevant)) / len(relevant)


def ndcg_at_k(recommended, relevant, k=K):
    relevant = set(relevant)
    if not relevant:
        return 0.0
    dcg = sum(1 / np.log2(i + 2) for i, b in enumerate(recommended[:k]) if b in relevant)
    idcg = sum(1 / np.log2(i + 2) for i in range(min(k, len(relevant))))
    return dcg / idcg


def catalog_coverage(all_recommended, n_items):
    """Herhangi bir uyeye onerilen farkli kitaplarin katalogdaki orani."""
    return len({b for recs in all_recommended for b in recs}) / n_items


def evaluate(recs: dict, truth: dict, n_items: int, k=K) -> dict:
    """recs: {uye: [kitap,...]}, truth: {uye: set(kitap)}. Hedefi bos uyeler atlanir."""
    users = [u for u in truth if truth[u]]
    return {
        "precision@10": float(np.mean([precision_at_k(recs[u], truth[u], k) for u in users])),
        "recall@10": float(np.mean([recall_at_k(recs[u], truth[u], k) for u in users])),
        "ndcg@10": float(np.mean([ndcg_at_k(recs[u], truth[u], k) for u in users])),
        "coverage": catalog_coverage([recs[u] for u in users], n_items),
        "users": len(users),
    }


# --------------------------------------------------------------------------- veri
class Interactions:
    """Uye ve kitap id'lerini matris indeksine cevirir."""

    def __init__(self, member_ids, book_ids):
        self.members = np.asarray(sorted(set(member_ids)))
        self.books = np.asarray(sorted(set(book_ids)))
        self.m_idx = {m: i for i, m in enumerate(self.members)}
        self.b_idx = {b: i for i, b in enumerate(self.books)}

    def matrix(self, loans: pd.DataFrame) -> sparse.csr_matrix:
        rows = loans.member_id.map(self.m_idx).to_numpy()
        cols = loans.book_id.map(self.b_idx).to_numpy()
        data = np.ones(len(loans), dtype=np.float32)
        x = sparse.csr_matrix((data, (rows, cols)), shape=(len(self.members), len(self.books)))
        x.data[:] = 1.0  # ayni kitap iki kez alinmissa da 1
        return x


def top_k_unseen(scores: np.ndarray, seen: sparse.csr_matrix, k=K) -> np.ndarray:
    """Her satir icin daha once odunc alinmamis en yuksek skorlu k kitabin indeksi."""
    scores = scores.astype(np.float64, copy=True)
    scores[seen.nonzero()] = -np.inf
    return _top_k(scores, k)


def _top_k(scores: np.ndarray, k: int) -> np.ndarray:
    """Satir basina en yuksek k skorun indeksi, buyukten kucuge (k >= sutun sayisi da olabilir)."""
    if k < scores.shape[1]:
        top = np.argpartition(-scores, k, axis=1)[:, :k]
    else:
        top = np.tile(np.arange(scores.shape[1]), (scores.shape[0], 1))
    order = np.argsort(-np.take_along_axis(scores, top, axis=1), axis=1, kind="stable")
    return np.take_along_axis(top, order, axis=1)


# --------------------------------------------------------------------------- modeller
class Popularity:
    name = "Populerlik"

    def fit(self, x: sparse.csr_matrix):
        self.counts = np.asarray(x.sum(axis=0)).ravel()
        return self

    def scores(self, x: sparse.csr_matrix) -> np.ndarray:
        return np.tile(self.counts, (x.shape[0], 1))


class ItemKNN:
    name = "Item-kNN"

    def __init__(self, k_neighbors=50):
        self.k_neighbors = k_neighbors

    def fit(self, x: sparse.csr_matrix):
        norms = np.sqrt(np.asarray(x.power(2).sum(axis=0)).ravel())
        norms[norms == 0] = 1
        xn = x @ sparse.diags(1 / norms)
        sim = (xn.T @ xn).toarray()
        np.fill_diagonal(sim, 0)
        if self.k_neighbors < sim.shape[0]:
            # her kitap icin yalnizca en benzer k komsu tutulur
            drop = np.argpartition(-sim, self.k_neighbors, axis=1)[:, self.k_neighbors:]
            np.put_along_axis(sim, drop, 0, axis=1)
        self.sim = sim
        return self

    def scores(self, x: sparse.csr_matrix) -> np.ndarray:
        # skor(u, j) = sum_{i in u} sim(i, j)  ->  X @ S^T
        return np.asarray(x @ self.sim.T)

    def similar(self, k=K) -> np.ndarray:
        """ML-2: her kitap icin en benzer k kitabin indeksi (SimilarBook tablosu)."""
        sim = self.sim.copy()
        np.fill_diagonal(sim, -np.inf)
        return _top_k(sim, min(k, sim.shape[1] - 1))


class ALS:
    """Ortuk geri bildirim icin ALS (Hu vd., 2008).

    Tercih p_ui = 1 (odunc alindi) / 0, guven c_ui = 1 + alpha * r_ui.
    Kullanici guncellemesi: x_u = (Y'Y + Y_u' (C_u - I) Y_u + lambda I)^-1  Y_u' C_u p_u
    Ikili veride (C_u - I) gozlenen kitaplarda alpha oldugundan:
        A = Y'Y + alpha * Y_u' Y_u + lambda I,   b = (1 + alpha) * sum_{i in u} y_i
    """

    name = "ALS"

    def __init__(self, factors=64, regularization=0.1, alpha=20.0, iterations=15, seed=42):
        self.factors = factors
        self.regularization = regularization
        self.alpha = alpha
        self.iterations = iterations
        self.seed = seed

    def _solve(self, x: sparse.csr_matrix, other: np.ndarray) -> np.ndarray:
        f = other.shape[1]
        base = other.T @ other + self.regularization * np.eye(f)
        out = np.zeros((x.shape[0], f))
        for u in range(x.shape[0]):
            items = x.indices[x.indptr[u]:x.indptr[u + 1]]
            if len(items) == 0:
                continue
            yu = other[items]
            a = base + self.alpha * (yu.T @ yu)
            b = (1 + self.alpha) * yu.sum(axis=0)
            out[u] = np.linalg.solve(a, b)
        return out

    def fit(self, x: sparse.csr_matrix):
        rng = np.random.default_rng(self.seed)
        n_users, n_items = x.shape
        self.user_factors = rng.normal(0, 0.01, (n_users, self.factors))
        self.item_factors = rng.normal(0, 0.01, (n_items, self.factors))
        xt = x.T.tocsr()
        for _ in range(self.iterations):
            self.user_factors = self._solve(x, self.item_factors)
            self.item_factors = self._solve(xt, self.user_factors)
        return self

    def scores(self, x: sparse.csr_matrix) -> np.ndarray:
        # Uyeler egitimdeki uyelerle ayni sirada oldugu icin faktorler dogrudan kullanilir.
        return self.user_factors @ self.item_factors.T

    def fold_in_scores(self, x: sparse.csr_matrix) -> np.ndarray:
        """Kitap faktorleri sabitken uye vektorlerini x'ten yeniden cozer (bir ALS yarim adimi).
        Egitimden sonra gelen odunclerle ya da yeni uyelerle, modeli yeniden egitmeden skor uretir."""
        return self._solve(x, self.item_factors) @ self.item_factors.T


def recommend(model, x_seen: sparse.csr_matrix, k=K) -> np.ndarray:
    return top_k_unseen(model.scores(x_seen), x_seen, k)


# --------------------------------------------------------------------------- kayit ve yeniden kullanma (7.5)
def scores_for(model, x: sparse.csr_matrix) -> np.ndarray:
    """x satirlari icin skor; ALS'de uye vektorleri x'ten yeniden hesaplanir (fold-in)."""
    return model.fold_in_scores(x) if isinstance(model, ALS) else model.scores(x)


def save_model(model, params: dict, book_ids, path) -> None:
    """Modeli .npz olarak yazar. Uye faktorleri saklanmaz; kullanilirken fold-in ile hesaplanir."""
    meta = {"params": params, "kind": type(model).__name__}
    if isinstance(model, ALS):
        arrays = {"item_factors": model.item_factors}
    elif isinstance(model, ItemKNN):
        sim = sparse.csr_matrix(model.sim)  # her satirda en fazla k_neighbors komsu
        arrays = {"data": sim.data, "indices": sim.indices, "indptr": sim.indptr, "shape": np.asarray(sim.shape)}
    else:
        raise TypeError(f"Kaydedilemeyen model: {type(model).__name__}")
    np.savez_compressed(path, meta=np.asarray(json.dumps(meta)), book_ids=np.asarray(book_ids), **arrays)


def load_model(path):
    """save_model ile yazilan modeli (model, kitap_idleri) olarak doner."""
    with np.load(path, allow_pickle=False) as f:
        meta = json.loads(str(f["meta"]))
        book_ids = f["book_ids"]
        if meta["kind"] == "ALS":
            model = ALS(**meta["params"])
            model.item_factors = f["item_factors"]
        elif meta["kind"] == "ItemKNN":
            model = ItemKNN(**meta["params"])
            model.sim = sparse.csr_matrix((f["data"], f["indices"], f["indptr"]), shape=tuple(f["shape"])).toarray()
        else:
            raise ValueError(f"Bilinmeyen model turu: {meta['kind']}")
    return model, book_ids


def reindex_items(model, model_books, books):
    """Modeli baska bir kitap listesinin indeksine tasir (egitimden sonra eklenen kitaplar).
    Modelin tanimadigi kitaplar bos kalir; (yeni_model, taninan_kitap_maskesi) doner."""
    pos = {b: i for i, b in enumerate(books)}
    src = np.asarray([i for i, b in enumerate(model_books) if b in pos], dtype=int)
    dst = np.asarray([pos[model_books[i]] for i in src], dtype=int)
    known = np.zeros(len(books), dtype=bool)
    known[dst] = True
    if isinstance(model, ALS):
        out = ALS(model.factors, model.regularization, model.alpha, model.iterations, model.seed)
        out.item_factors = np.zeros((len(books), model.item_factors.shape[1]))
        out.item_factors[dst] = model.item_factors[src]
    else:
        out = ItemKNN(model.k_neighbors)
        out.sim = np.zeros((len(books), len(books)))
        out.sim[np.ix_(dst, dst)] = model.sim[np.ix_(src, src)]
    return out, known


def recommend_known(model, known: np.ndarray, x_seen: sparse.csr_matrix, k=K) -> list[list[int]]:
    """Gorulmemis ve modelin tanidigi kitaplardan en yuksek skorlu k tanesi (uye basina liste)."""
    return top_known(scores_for(model, x_seen), known, x_seen, k)


def top_known(scores: np.ndarray, known: np.ndarray, x_seen: sparse.csr_matrix, k=K) -> list[list[int]]:
    """recommend_known'un skoru onceden hesaplanmis hali."""
    scores = scores.astype(np.float64, copy=True)
    scores[:, ~known] = -np.inf
    scores[x_seen.nonzero()] = -np.inf
    top = _top_k(scores, min(k, scores.shape[1]))
    return [[int(i) for i in row if np.isfinite(scores[u, i])] for u, row in enumerate(top)]


def evaluate_model(model, known, x_seen, truth: dict, k=K) -> dict:
    """truth: {uye_satiri: set(kitap_sutunu)}; Tablo 5 metrikleri."""
    recs = recommend_known(model, known, x_seen, k)
    return evaluate(dict(enumerate(recs)), truth, x_seen.shape[1], k)
