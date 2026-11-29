"""Oneri modellerinin egitimi ve karsilastirilmasi (oneri raporu 7.3, 7.5).

Kullanim:  python ml/training/train_recommender.py
Girdi:     ml/data/processed/loans.csv   (prepare_data.py ciktisi)
Cikti:     ml/results/recommender_comparison.{json,md}   (git'e eklenir)

1. Her uyenin oduncleri sirasina gore %70 egitim / %10 dogrulama / %20 test.
2. Hiperparametre aramasi yalnizca dogrulama kumesinde (egitim -> dogrulama).
3. Secilen ayarlarla egitim + dogrulama uzerinde yeniden egitilir, test kumesinde BIR KEZ olculur.
Karar olcutu NDCG@10.
"""
import itertools
import json
import time
from datetime import date
from pathlib import Path

from recommender import ALS, ItemKNN, Interactions, Popularity, evaluate, recommend, temporal_split  # noqa: I001

import pandas as pd  # noqa: E402

ML = Path(__file__).resolve().parents[1]
LOANS = ML / "data" / "processed" / "loans.csv"
OUT = ML / "results"

KNN_GRID = {"k_neighbors": [10, 25, 50, 100, 200]}
ALS_GRID = {
    "factors": [32, 64, 128],
    "regularization": [0.1, 1.0, 10.0],
    "alpha": [5.0, 20.0, 40.0],
    "iterations": [15],
}


def grid(params):
    keys = list(params)
    for values in itertools.product(*params.values()):
        yield dict(zip(keys, values))


def run(model, inter, fit_loans, target_loans):
    """fit_loans ile egitir, target_loans uzerinde olcer. Gorulmus kitaplar onerilmez."""
    x = inter.matrix(fit_loans)
    t0 = time.perf_counter()
    model.fit(x)
    fit_s = time.perf_counter() - t0
    top = recommend(model, x)
    recs = {inter.members[u]: [inter.books[i] for i in row] for u, row in enumerate(top)}
    truth = target_loans.groupby("member_id")["book_id"].agg(set).to_dict()
    metrics = evaluate(recs, truth, len(inter.books))
    metrics["fit_seconds"] = round(fit_s, 2)
    return metrics


def main():
    loans = pd.read_csv(LOANS, parse_dates=["loan_date"])
    # uye icinde zaman sirasi; ayni gundeki oduncler dosya sirasini korur (stable)
    loans = loans.sort_values(["member_id", "loan_date"], kind="stable")
    train, val, test = temporal_split(loans)
    inter = Interactions(loans.member_id, loans.book_id)
    print(f"{loans.member_id.nunique()} uye, {loans.book_id.nunique()} kitap, {len(loans)} odunc")
    print(f"egitim {len(train)}, dogrulama {len(val)}, test {len(test)}")

    # ---- dogrulama: hiperparametre aramasi
    search = {"Populerlik": [], "Item-kNN": [], "ALS": []}
    search["Populerlik"].append({"params": {}, **run(Popularity(), inter, train, val)})
    for p in grid(KNN_GRID):
        search["Item-kNN"].append({"params": p, **run(ItemKNN(**p), inter, train, val)})
        print("kNN", p, round(search["Item-kNN"][-1]["ndcg@10"], 4))
    for p in grid(ALS_GRID):
        search["ALS"].append({"params": p, **run(ALS(**p), inter, train, val)})
        print("ALS", p, round(search["ALS"][-1]["ndcg@10"], 4))

    best = {name: max(rows, key=lambda r: r["ndcg@10"]) for name, rows in search.items()}

    # ---- test: secilen ayarlarla egitim+dogrulama uzerinde egit, testte bir kez olc
    train_val = pd.concat([train, val])
    makers = {"Populerlik": Popularity, "Item-kNN": ItemKNN, "ALS": ALS}
    final = {name: {"params": best[name]["params"],
                    "validation": {k: v for k, v in best[name].items() if k != "params"},
                    "test": run(makers[name](**best[name]["params"]), inter, train_val, test)}
             for name in makers}

    OUT.mkdir(exist_ok=True)
    result = {
        "date": date.today().isoformat(),
        "data": {"members": int(loans.member_id.nunique()), "books": int(loans.book_id.nunique()),
                 "loans": len(loans), "train": len(train), "val": len(val), "test": len(test)},
        "final": final,
        "search": search,
    }
    (OUT / "recommender_comparison.json").write_text(json.dumps(result, indent=2, ensure_ascii=False),
                                                     encoding="utf-8")
    (OUT / "recommender_comparison.md").write_text(markdown(result), encoding="utf-8")
    print(markdown(result))


def markdown(result):
    lines = [
        f"# Oneri modeli karsilastirmasi ({result['date']})",
        "",
        "Veri: {members} uye, {books} kitap, {loans} odunc. Ayirma: egitim {train}, "
        "dogrulama {val}, test {test}.".format(**result["data"]),
        "",
        "## Test kumesi (tek olcum)",
        "",
        "| Model | Secilen ayar | Precision@10 | Recall@10 | NDCG@10 | Katalog kapsamasi |",
        "|---|---|---|---|---|---|",
    ]
    for name, r in result["final"].items():
        t = r["test"]
        params = ", ".join(f"{k}={v}" for k, v in r["params"].items()) or "-"
        lines.append(f"| {name} | {params} | {t['precision@10']:.4f} | {t['recall@10']:.4f} | "
                     f"{t['ndcg@10']:.4f} | {t['coverage']:.1%} |")
    lines += ["", "## Dogrulama kumesi (secilen ayar)", "",
              "| Model | Precision@10 | Recall@10 | NDCG@10 | Katalog kapsamasi |", "|---|---|---|---|---|"]
    for name, r in result["final"].items():
        v = r["validation"]
        lines.append(f"| {name} | {v['precision@10']:.4f} | {v['recall@10']:.4f} | "
                     f"{v['ndcg@10']:.4f} | {v['coverage']:.1%} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
