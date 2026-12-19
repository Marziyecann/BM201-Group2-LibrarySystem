"""Oneri modeli ek deneyleri: genis hiperparametre aramasi ve tum puanlar (oneri raporu 7.6).

Kullanim:  python ml/training/recommender_experiments.py [--workers N]
Girdi:     ml/data/processed/loans.csv, ml/data/goodbooks/ratings.csv
Cikti:     ml/results/recommender_experiments.{json,md}

Yalnizca dogrulama kumesi uzerinde olcum yapar; test kumesi kullanilmaz.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import date

# recommender, BLAS is parcacigi ayarini numpy/pandas'tan once yapar.
from recommender import (  # noqa: I001
    ALS,
    Interactions,
    ItemKNN,
    Popularity,
    evaluate,
    temporal_split,
    top_k_unseen,
)
from train_recommender import LOANS, ML, OUT, grid, run  # noqa: F401

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

RATINGS = ML / "data" / "goodbooks" / "ratings.csv"
KNN_GENIS = {"k_neighbors": [100, 200, 300, 500, 1000]}
ALS_GENIS = {
    "factors": [128, 256],
    "regularization": [10.0, 30.0, 100.0, 300.0],
    "alpha": [20.0, 40.0],
    "iterations": [15],
}
# 29.11 aramasinda secilen ve canlida kullanilan ayarlar
SECILI = {
    "Populerlik": {},
    "Item-kNN": {"k_neighbors": 200},
    "ALS": {"factors": 128, "regularization": 10.0, "alpha": 20.0, "iterations": 15},
}

_MAKERS = {"Populerlik": Popularity, "Item-kNN": ItemKNN, "ALS": ALS}
_STATE: dict = {}


def dusuk_puanli_egitim(val: pd.DataFrame, ratings: pd.DataFrame, kitaplar) -> pd.DataFrame:
    """Her uyenin ilk dogrulama oduncunden onceki dusuk (<4) puanlarini doner.

    `ratings` user_id, book_id, rating ve dosya sirasi `order` sutunlarini icermelidir.
    Sinirdan sonraki puanlar sizinti olmasin diye alinmaz; val'da olmayan uyeler alinmaz.
    """
    kitap_set = set(kitaplar)
    val_uyeler = set(val["member_id"])
    uye_puan = ratings[ratings["user_id"].isin(val_uyeler)]
    val_eslesen = val[["member_id", "book_id"]].merge(
        uye_puan[["user_id", "book_id", "order"]],
        left_on=["member_id", "book_id"],
        right_on=["user_id", "book_id"],
    )
    sinir = val_eslesen.groupby("member_id")["order"].min()
    dusuk = uye_puan[
        (uye_puan["rating"] < 4)
        & uye_puan["book_id"].isin(kitap_set)
        & uye_puan["user_id"].isin(sinir.index)
    ]
    dusuk = dusuk[dusuk["order"] < dusuk["user_id"].map(sinir)]
    return dusuk.rename(columns={"user_id": "member_id"})[["member_id", "book_id"]].reset_index(drop=True)


def olc(model, inter: Interactions, fit_df: pd.DataFrame, seen_df: pd.DataFrame, val: pd.DataFrame) -> dict:
    """fit_df ile egitir, seen_df kitaplarini maskeleyip val uzerinde olcer."""
    x_fit = inter.matrix(fit_df)
    x_seen = x_fit if seen_df is fit_df else inter.matrix(seen_df)
    t0 = time.perf_counter()
    model.fit(x_fit)
    fit_s = time.perf_counter() - t0
    top = top_k_unseen(model.scores(x_fit), x_seen)
    recs = {inter.members[u]: [inter.books[i] for i in row] for u, row in enumerate(top)}
    truth = val.groupby("member_id")["book_id"].agg(set).to_dict()
    metrics = evaluate(recs, truth, len(inter.books))
    metrics["fit_seconds"] = round(fit_s, 2)
    return metrics


def _isci_baslat(inter: Interactions, datasets: dict, val: pd.DataFrame) -> None:
    _STATE["inter"] = inter
    _STATE["datasets"] = datasets
    _STATE["val"] = val


def _is(gorev: tuple):
    """ProcessPoolExecutor iscisi; tek bir (deney, model, params, fit_key, seen_key) gorevini calistirir."""
    deney, model_adi, params, fit_key, seen_key = gorev
    model = _MAKERS[model_adi](**params)
    metrik = olc(
        model,
        _STATE["inter"],
        _STATE["datasets"][fit_key],
        _STATE["datasets"][seen_key],
        _STATE["val"],
    )
    return deney, model_adi, params, fit_key, seen_key, metrik


def _oncelik(gorev: tuple) -> tuple:
    """Uzun isleri (buyuk factors'lu ALS) once kuyruga almak icin siralama anahtari."""
    _, model_adi, params, fit_key, _ = gorev
    if model_adi == "ALS":
        return (0, -params["factors"], 0 if fit_key == "tum" else 1)
    if model_adi == "Item-kNN":
        return (1, -params["k_neighbors"], 0 if fit_key == "tum" else 1)
    return (2, 0, 0 if fit_key == "tum" else 1)


def _param_anahtari(params: dict) -> tuple:
    return tuple(sorted(params.items()))


def _param_metni(params: dict, secili: bool = False) -> str:
    metin = ", ".join(f"{k}={v}" for k, v in params.items()) or "-"
    return f"{metin} (secili)" if secili else metin


def markdown(result: dict) -> str:
    """Deney sonuclarini yalnizca sayilarla Markdown tablolari olarak bicimlendirir."""
    secili = result.get("selected", SECILI)
    lines = [
        f"# Oneri modeli ek deneyleri ({result['date']})",
        "",
        "Yalnizca dogrulama kumesi; test kumesi kullanilmadi.",
        "",
        "Veri: {members} uye, {books} kitap, egitim {train}, dogrulama {val}, "
        "dusuk puan {low_ratings}.".format(**result["data"]),
        "",
        "## Deney A: Genisletilmis hiperparametre aramasi",
        "",
        "| Model | Ayar | Precision@10 | Recall@10 | NDCG@10 | Katalog kapsamasi | Sure (sn) |",
        "|---|---|---|---|---|---|---|",
    ]
    satirlar_a = []
    for model_adi, rows in result["genis_arama"].items():
        for r in rows:
            satirlar_a.append((model_adi, r))
    satirlar_a.sort(key=lambda item: item[1]["ndcg@10"], reverse=True)
    for model_adi, r in satirlar_a:
        is_secili = r["params"] == secili.get(model_adi)
        ayar = _param_metni(r["params"], secili=is_secili)
        sure = r.get("fit_seconds", 0.0)
        lines.append(
            f"| {model_adi} | {ayar} | {r['precision@10']:.4f} | {r['recall@10']:.4f} | "
            f"{r['ndcg@10']:.4f} | {r['coverage']:.1%} | {sure:.2f} |"
        )

    lines += [
        "",
        "## Deney B: Tum puanlar",
        "",
        "| Model | Senaryo | Precision@10 | Recall@10 | NDCG@10 | NDCG farki | Katalog kapsamasi | Sure (sn) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for model_adi, senaryolar in result["tum_puanlar"].items():
        taban = senaryolar["olumlu"]["ndcg@10"]
        for senaryo in ("olumlu", "tum_puanlar", "tum_puanlar_ayni_maske"):
            if senaryo not in senaryolar:
                continue
            m = senaryolar[senaryo]
            if senaryo == "olumlu" or taban == 0:
                fark = "-"
            else:
                fark = f"{(m['ndcg@10'] - taban) / taban:+.2%}"
            sure = m.get("fit_seconds", 0.0)
            lines.append(
                f"| {model_adi} | {senaryo} | {m['precision@10']:.4f} | {m['recall@10']:.4f} | "
                f"{m['ndcg@10']:.4f} | {fark} | {m['coverage']:.1%} | {sure:.2f} |"
            )

    return "\n".join(lines) + "\n"


def main() -> None:
    varsayilan_isci = max(1, min(8, (os.cpu_count() or 1) // 2))
    parser = argparse.ArgumentParser(description="Oneri modeli ek deneyleri (yalnizca dogrulama kumesi)")
    parser.add_argument("--workers", type=int, default=varsayilan_isci)
    args = parser.parse_args()
    workers = max(1, args.workers)

    loans = pd.read_csv(LOANS, parse_dates=["loan_date"])
    loans = loans.sort_values(["member_id", "loan_date"], kind="stable")
    train, val, _ = temporal_split(loans)
    inter = Interactions(loans.member_id, loans.book_id)

    ratings = pd.read_csv(RATINGS)
    ratings["order"] = np.arange(len(ratings))
    dusuk = dusuk_puanli_egitim(val, ratings, inter.books)
    train_sade = train[["member_id", "book_id"]]
    val_sade = val[["member_id", "book_id"]]
    train_tum = pd.concat([train_sade, dusuk], ignore_index=True)

    print(
        f"{loans.member_id.nunique()} uye, {loans.book_id.nunique()} kitap, "
        f"egitim {len(train)}, dogrulama {len(val)}, dusuk puan {len(dusuk)}, workers={workers}",
        flush=True,
    )

    knn_params = list(grid(KNN_GENIS))
    als_params = list(grid(ALS_GENIS))

    gorevler = []
    for p in knn_params:
        gorevler.append(("genis_arama", "Item-kNN", p, "train", "train"))
    for p in als_params:
        gorevler.append(("genis_arama", "ALS", p, "train", "train"))
    for model_adi, params in SECILI.items():
        gorevler.append(("tum_puanlar", model_adi, params, "train", "train"))
        gorevler.append(("tum_puanlar", model_adi, params, "tum", "tum"))
        gorevler.append(("tum_puanlar", model_adi, params, "tum", "train"))
    gorevler.sort(key=_oncelik)

    datasets = {"train": train_sade, "tum": train_tum}
    ham: dict = {}
    toplam = len(gorevler)
    with ProcessPoolExecutor(
        max_workers=workers,
        initializer=_isci_baslat,
        initargs=(inter, datasets, val_sade),
    ) as pool:
        futures = [pool.submit(_is, g) for g in gorevler]
        for tamam, fut in enumerate(as_completed(futures), start=1):
            deney, model_adi, params, fit_key, seen_key, metrik = fut.result()
            anahtar = (deney, model_adi, _param_anahtari(params), fit_key, seen_key)
            ham[anahtar] = metrik
            print(
                f"[{tamam}/{toplam}] {deney} {model_adi} {params} ({fit_key}/{seen_key}) "
                f"ndcg@10={metrik['ndcg@10']:.4f} ({metrik['fit_seconds']}s)",
                flush=True,
            )

    genis_arama = {
        "Item-kNN": [
            {"params": p, **ham[("genis_arama", "Item-kNN", _param_anahtari(p), "train", "train")]}
            for p in knn_params
        ],
        "ALS": [
            {"params": p, **ham[("genis_arama", "ALS", _param_anahtari(p), "train", "train")]}
            for p in als_params
        ],
    }
    tum_puanlar = {}
    for model_adi, params in SECILI.items():
        pk = _param_anahtari(params)
        tum_puanlar[model_adi] = {
            "olumlu": ham[("tum_puanlar", model_adi, pk, "train", "train")],
            "tum_puanlar": ham[("tum_puanlar", model_adi, pk, "tum", "tum")],
            "tum_puanlar_ayni_maske": ham[("tum_puanlar", model_adi, pk, "tum", "train")],
        }

    OUT.mkdir(exist_ok=True)
    result = {
        "date": date.today().isoformat(),
        "data": {
            "members": int(loans.member_id.nunique()),
            "books": int(loans.book_id.nunique()),
            "train": len(train),
            "val": len(val),
            "low_ratings": len(dusuk),
        },
        "selected": SECILI,
        "genis_arama": genis_arama,
        "tum_puanlar": tum_puanlar,
    }
    (OUT / "recommender_experiments.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT / "recommender_experiments.md").write_text(markdown(result), encoding="utf-8")


if __name__ == "__main__":
    main()
