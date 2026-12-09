"""Siralama metrikleri, veri ayirma ve modeller icin elle hesaplanmis kucuk ornekler (oneri raporu 14)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
from recommender import (ALS, Interactions, ItemKNN, Popularity, catalog_coverage, evaluate_model,  # noqa: E402
                         load_model, ndcg_at_k, precision_at_k, recall_at_k, recommend, recommend_known,
                         reindex_items, save_model, scores_for, temporal_split, top_k_unseen)


def test_precision_ve_recall():
    rec = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert precision_at_k(rec, {2, 5, 99}) == pytest.approx(2 / 10)
    assert recall_at_k(rec, {2, 5, 99}) == pytest.approx(2 / 3)
    assert recall_at_k(rec, set()) == 0.0


def test_ndcg_elle_hesaplanan():
    # isabetler 1. ve 3. sirada, 2 ilgili kitap: DCG = 1/log2(2) + 1/log2(4) = 1.5, IDCG = 1 + 1/log2(3)
    expected = 1.5 / (1 + 1 / np.log2(3))
    assert ndcg_at_k([7, 0, 8, 0], {7, 8}, k=4) == pytest.approx(expected)
    assert ndcg_at_k([7, 8], {7, 8}, k=2) == pytest.approx(1.0)
    assert ndcg_at_k([0, 0], {7}, k=2) == 0.0


def test_katalog_kapsamasi():
    assert catalog_coverage([[1, 2], [2, 3]], n_items=6) == pytest.approx(0.5)


def test_zaman_sirali_ayirma_uye_basina_70_10_20():
    loans = pd.DataFrame({"member_id": [1] * 10 + [2] * 20, "book_id": list(range(10)) + list(range(20))})
    train, val, test = temporal_split(loans)
    m1 = lambda df: df[df.member_id == 1].book_id.tolist()  # noqa: E731
    assert m1(train) == list(range(7)) and m1(val) == [7] and m1(test) == [8, 9]
    assert (train.member_id == 2).sum() == 14 and (val.member_id == 2).sum() == 2 and (test.member_id == 2).sum() == 4
    # ayirmalar ortusmez ve hicbir odunc kaybolmaz
    assert len(train) + len(val) + len(test) == len(loans)


def test_gorulmus_kitap_onerilmez():
    scores = np.array([[5.0, 4.0, 3.0, 2.0]])
    seen = sparse.csr_matrix([[1, 0, 1, 0]])
    assert top_k_unseen(scores, seen, k=2).tolist() == [[1, 3]]


@pytest.fixture
def kucuk_veri():
    # uye 0-2: kitap 0 ve 1'i birlikte alir; uye 3-4: kitap 2 ve 3'u birlikte alir
    loans = pd.DataFrame({"member_id": [0, 0, 1, 1, 2, 3, 3, 4], "book_id": [0, 1, 0, 1, 0, 2, 3, 2]})
    inter = Interactions(loans.member_id, loans.book_id)
    return inter, inter.matrix(loans)


def test_populerlik(kucuk_veri):
    _, x = kucuk_veri
    top = recommend(Popularity().fit(x), x, k=1)
    assert top[4].tolist() == [0]  # uye 4 en populer kitabi (0) alir


def test_item_knn_birlikte_alinan_kitabi_onerir(kucuk_veri):
    _, x = kucuk_veri
    model = ItemKNN(k_neighbors=3).fit(x)
    assert recommend(model, x, k=1)[2].tolist() == [1]  # 0'i alan uyeye 1
    assert recommend(model, x, k=1)[4].tolist() == [3]  # 2'yi alan uyeye 3
    assert model.similar(k=1)[0].tolist() == [1]


def test_als_birlikte_alinan_kitabi_onerir(kucuk_veri):
    _, x = kucuk_veri
    model = ALS(factors=4, regularization=0.1, alpha=10, iterations=10).fit(x)
    assert recommend(model, x, k=1)[2].tolist() == [1]
    assert recommend(model, x, k=1)[4].tolist() == [3]


# --------------------------------------------------------------------------- kayit, yeniden indeksleme, fold-in (7.5)
@pytest.mark.parametrize("make", [lambda: ALS(factors=4, regularization=0.1, alpha=10, iterations=10),
                                  lambda: ItemKNN(k_neighbors=3)])
def test_kaydedilen_model_ayni_skoru_verir(kucuk_veri, tmp_path, make):
    inter, x = kucuk_veri
    model = make().fit(x)
    params = {k: v for k, v in vars(model).items() if k in ("factors", "regularization", "alpha", "iterations", "seed", "k_neighbors")}
    save_model(model, params, inter.books, tmp_path / "m.npz")
    loaded, books = load_model(tmp_path / "m.npz")
    assert books.tolist() == inter.books.tolist()
    assert np.allclose(scores_for(loaded, x), scores_for(model, x))


def test_yeni_kitap_taninmaz_ve_onerilmez(kucuk_veri):
    inter, x = kucuk_veri
    model = ItemKNN(k_neighbors=3).fit(x)
    books = np.append(inter.books, 99)  # egitimden sonra eklenen kitap
    moved, known = reindex_items(model, inter.books, books)
    assert known.tolist() == [True, True, True, True, False]
    x_new = sparse.hstack([x, sparse.csr_matrix((x.shape[0], 1))]).tocsr()
    recs = recommend_known(moved, known, x_new, k=5)
    assert all(4 not in row for row in recs)
    assert recs[2][0] == 1


def test_fold_in_yeni_uyeye_oneri_uretir(kucuk_veri):
    _, x = kucuk_veri
    model = ALS(factors=4, regularization=0.1, alpha=10, iterations=10).fit(x)
    yeni = sparse.csr_matrix([[0, 0, 1, 0]], dtype=np.float32)  # egitimde olmayan uye kitap 2'yi aldi
    assert recommend_known(model, np.ones(4, dtype=bool), yeni, k=1) == [[3]]


def test_evaluate_model_dogrulama_metrikleri(kucuk_veri):
    _, x = kucuk_veri
    model = ItemKNN(k_neighbors=3).fit(x)
    m = evaluate_model(model, np.ones(4, dtype=bool), x, {2: {1}, 4: {3}}, k=1)
    assert m["ndcg@10"] == pytest.approx(1.0) and m["users"] == 2
