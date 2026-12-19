"""Ek oneri deneyleri script'i icin elle hesaplanmis kucuk ornekler."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
from recommender import Interactions, ItemKNN, Popularity  # noqa: E402, I001
import train_recommender  # noqa: E402
from recommender_experiments import (  # noqa: E402
    ALS_GENIS,
    KNN_GENIS,
    SECILI,
    dusuk_puanli_egitim,
    markdown,
    olc,
)


def test_dusuk_puanli_egitim_sinir_ve_filtreler():
    val = pd.DataFrame({"member_id": [1, 1, 2], "book_id": [10, 11, 10]})
    ratings = pd.DataFrame(
        [
            {"user_id": 3, "book_id": 1, "rating": 1, "order": 0},  # val'da olmayan uye
            {"user_id": 1, "book_id": 1, "rating": 3, "order": 1},  # sinirdan once, dusuk -> alinir
            {"user_id": 1, "book_id": 3, "rating": 4, "order": 2},  # 4+ puan -> alinmaz
            {"user_id": 1, "book_id": 99, "rating": 1, "order": 3},  # kitaplar disinda -> alinmaz
            {"user_id": 2, "book_id": 2, "rating": 2, "order": 3},  # uye 2 sinirindan once -> alinir
            {"user_id": 1, "book_id": 2, "rating": 2, "order": 4},  # sinirdan once, dusuk -> alinir
            {"user_id": 2, "book_id": 10, "rating": 5, "order": 4},  # uye 2 val siniri (4)
            {"user_id": 1, "book_id": 10, "rating": 5, "order": 5},  # uye 1 ilk val siniri (5)
            {"user_id": 1, "book_id": 4, "rating": 1, "order": 6},  # sinirdan sonra -> alinmaz
            {"user_id": 2, "book_id": 3, "rating": 2, "order": 7},  # uye 2 sinirindan sonra -> alinmaz
            {"user_id": 1, "book_id": 11, "rating": 4, "order": 8},  # uye 1 ikinci val oduncu
        ]
    )
    kitaplar = {1, 2, 3, 4, 10, 11}
    sonuc = dusuk_puanli_egitim(val, ratings, kitaplar)
    assert list(sonuc.columns) == ["member_id", "book_id"]
    assert set(zip(sonuc.member_id, sonuc.book_id)) == {(1, 1), (1, 2), (2, 2)}


def test_olc_train_recommender_run_ile_ayni():
    fit_df = pd.DataFrame(
        {
            "member_id": [0, 0, 1, 1, 2, 3, 3, 4],
            "book_id": [0, 1, 0, 1, 0, 2, 3, 2],
        }
    )
    val = pd.DataFrame({"member_id": [2, 4], "book_id": [1, 3]})
    inter = Interactions([0, 1, 2, 3, 4], [0, 1, 2, 3])

    beklenen = train_recommender.run(ItemKNN(k_neighbors=3), inter, fit_df, val)
    gercek = olc(ItemKNN(k_neighbors=3), inter, fit_df, fit_df, val)

    for anahtar in ("precision@10", "recall@10", "ndcg@10", "coverage", "users"):
        assert gercek[anahtar] == pytest.approx(beklenen[anahtar])


def test_olc_fit_ve_seen_maskeleme_farki():
    # 12 kitap (0..11): top-10 disinda 2 kitap kalir; gorulen kitap top-10'a giremez.
    # Kitap 1 en populer (tum uyeler almis). Uye 5 icin kitap 1 fit'te var; seen'de olup olmamasina gore test edilir.
    fit_satir = [(u, 1) for u in range(6)] + [(u, 0) for u in range(5)]
    fit_df = pd.DataFrame(fit_satir, columns=["member_id", "book_id"])
    seen_eksik = pd.DataFrame([(u, 1) for u in range(5)] + [(u, 0) for u in range(6)],
                              columns=["member_id", "book_id"])
    val = pd.DataFrame({"member_id": [5], "book_id": [1]})
    inter = Interactions(range(6), range(12))

    # Kitap 1 yalnizca fit'te, seen'de yok -> en populer olarak 1. sirada onerilir (NDCG=1).
    m_acik = olc(Popularity(), inter, fit_df, seen_eksik, val)
    assert m_acik["recall@10"] == pytest.approx(1.0)
    assert m_acik["ndcg@10"] == pytest.approx(1.0)

    # Kitap 1 seen'de de var -> maskelenir, diger 10 gorulmemis kitap one gecer (NDCG=0).
    m_maskeli = olc(Popularity(), inter, fit_df, fit_df, val)
    assert m_maskeli["recall@10"] == pytest.approx(0.0)
    assert m_maskeli["ndcg@10"] == pytest.approx(0.0)


def test_markdown_secili_isaretler_ve_test_kumesi_yok():
    result = {
        "date": "2026-12-19",
        "data": {"members": 3000, "books": 1985, "train": 40000, "val": 6000, "low_ratings": 5000},
        "selected": SECILI,
        "genis_arama": {
            "Item-kNN": [
                {
                    "params": {"k_neighbors": 100},
                    "precision@10": 0.0500,
                    "recall@10": 0.1500,
                    "ndcg@10": 0.0800,
                    "coverage": 0.50,
                    "fit_seconds": 0.40,
                },
                {
                    "params": {"k_neighbors": 200},
                    "precision@10": 0.0600,
                    "recall@10": 0.1800,
                    "ndcg@10": 0.1000,
                    "coverage": 0.45,
                    "fit_seconds": 0.45,
                },
            ],
            "ALS": [
                {
                    "params": SECILI["ALS"],
                    "precision@10": 0.0550,
                    "recall@10": 0.1700,
                    "ndcg@10": 0.0900,
                    "coverage": 0.60,
                    "fit_seconds": 5.00,
                },
            ],
        },
        "tum_puanlar": {
            "Item-kNN": {
                "olumlu": {
                    "precision@10": 0.0600,
                    "recall@10": 0.1800,
                    "ndcg@10": 0.1000,
                    "coverage": 0.45,
                    "fit_seconds": 0.45,
                },
                "tum_puanlar": {
                    "precision@10": 0.0660,
                    "recall@10": 0.1980,
                    "ndcg@10": 0.1100,
                    "coverage": 0.48,
                    "fit_seconds": 0.50,
                },
                "tum_puanlar_ayni_maske": {
                    "precision@10": 0.0540,
                    "recall@10": 0.1620,
                    "ndcg@10": 0.0900,
                    "coverage": 0.44,
                    "fit_seconds": 0.50,
                },
            }
        },
    }
    md = markdown(result)
    assert "Yalnizca dogrulama kumesi; test kumesi kullanilmadi." in md
    assert "k_neighbors=200 (secili)" in md
    assert "k_neighbors=100 (secili)" not in md
    assert "factors=128, regularization=10.0, alpha=20.0, iterations=15 (secili)" in md
    # Tablo A NDCG@10 azalan sirada: 0.1000 -> 0.0900 -> 0.0800
    assert md.index("k_neighbors=200 (secili)") < md.index("factors=128") < md.index("k_neighbors=100")
    # Tablo B yuzde farki
    assert "+10.00%" in md
    assert "-10.00%" in md


def test_izgaralarda_secili_ayarlar_var():
    assert SECILI["Item-kNN"] in list(train_recommender.grid(KNN_GENIS))
    assert SECILI["ALS"] in list(train_recommender.grid(ALS_GENIS))
