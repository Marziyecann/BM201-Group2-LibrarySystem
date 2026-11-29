"""goodbooks-10k -> uygulama alt kumesi (oneri raporu 7.1).

Kullanim:  python ml/training/prepare_data.py [--today 2026-11-29]
Girdi:     ml/data/goodbooks/{books,ratings,book_tags,tags}.csv
Cikti:     ml/data/processed/{books,members,loans}.csv  (git'e eklenmez)

Adimlar: 10 populerlik diliminden esit orneklemle 2000 kitap; bu kitaplarda
>=10 olumlu (4+) puani olan kullanicilardan 3000 uye; etiketlerden 13 kategori;
olumlu puanlar -> kapanmis odunc, tarihler son iki yila dosya sirasiyla yayilir.
"""
import argparse
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_BOOKS, N_MEMBERS, MIN_POSITIVE = 2000, 3000, 10
MAX_CATEGORIES, CATEGORY_SHARE, FALLBACK = 3, 0.10, "Genel Kurgu"
DATA = Path(__file__).resolve().parents[1] / "data"


def select_books(books, positive):
    counts = positive.groupby("book_id").size().reindex(books.book_id, fill_value=0)
    decile = pd.qcut(counts.rank(method="first"), 10, labels=False)
    per = N_BOOKS // 10
    return pd.concat(g.sample(per, random_state=SEED) for _, g in counts.groupby(decile)).index


def select_members(positive):
    per_user = positive.groupby("user_id").size()
    eligible = per_user[per_user >= MIN_POSITIVE].index.to_series()
    return eligible.sample(N_MEMBERS, random_state=SEED).index


def book_categories(book_ids, books, book_tags, tags, mapping):
    """Bir kategori, eslenen etiketlerinin toplam kullanimi kitabin en cok kullanilan tur etiketinin
    en az %10'u ise atanir; en fazla 3 kategori, hic eslesme yoksa Genel Kurgu.
    to-read/favorites gibi raf etiketleri esik hesabina girmez, yoksa neredeyse her kitap Genel Kurgu olur."""
    bt = book_tags.merge(tags, on="tag_id").merge(books[["book_id", "goodreads_book_id"]], on="goodreads_book_id")
    bt = bt[bt.book_id.isin(book_ids)]
    bt = bt.merge(mapping, on="tag_name")
    top = bt.groupby("book_id")["count"].max()
    per_cat = bt.groupby(["book_id", "category"])["count"].sum().reset_index()
    per_cat = per_cat[per_cat["count"] >= CATEGORY_SHARE * per_cat.book_id.map(top)]
    per_cat = per_cat.sort_values(["book_id", "count"], ascending=[True, False]).groupby("book_id").head(MAX_CATEGORIES)
    cats = per_cat.groupby("book_id")["category"].agg("|".join)
    return cats.reindex(book_ids, fill_value=FALLBACK)


def copies_by_popularity(loan_counts):
    """En cok odunc alinan %20'ye 3, sonraki %30'a 2, kalanlara 1 nusha."""
    pct = loan_counts.rank(method="first", ascending=False, pct=True)
    return np.select([pct <= 0.2, pct <= 0.5], [3, 2], 1)


def main(today):
    gb = DATA / "goodbooks"
    books = pd.read_csv(gb / "books.csv")
    ratings = pd.read_csv(gb / "ratings.csv")
    book_tags, tags = pd.read_csv(gb / "book_tags.csv"), pd.read_csv(gb / "tags.csv")
    mapping = pd.read_csv(DATA / "category_tags.csv")

    ratings["order"] = np.arange(len(ratings))  # dosya sirasi = zaman sirasi
    positive = ratings[ratings.rating >= 4]

    book_ids = select_books(books, positive)
    positive = positive[positive.book_id.isin(book_ids)]
    member_ids = select_members(positive)
    loans = positive[positive.user_id.isin(member_ids)].sort_values("order")

    # Tarihler: sira korunarak [bugun-730, bugun-1] araligina dogrusal yayilir.
    rng = np.random.default_rng(SEED)
    end = pd.Timestamp(today)
    start = end - pd.Timedelta(days=730)
    loans = pd.DataFrame({
        "member_id": loans.user_id.values,
        "book_id": loans.book_id.values,
        "loan_date": start + pd.to_timedelta(np.linspace(0, 729, len(loans)).astype(int), unit="D"),
    })
    # Kapanmis odunc: 14 gunluk surede iade (seed gecikme cezasi uretmez).
    returned = loans.loan_date + pd.to_timedelta(rng.integers(1, 15, len(loans)), unit="D")
    loans["return_date"] = returned.clip(upper=end)

    out_books = books.set_index("book_id").loc[book_ids, ["title", "original_title", "authors", "original_publication_year", "isbn"]]
    loan_counts = loans.groupby("book_id").size().reindex(book_ids, fill_value=0)
    first_loan = loans.groupby("book_id").loan_date.min().reindex(book_ids)
    out_books["year"] = out_books.original_publication_year.astype("Int64")
    out_books["isbn"] = out_books.isbn.fillna("").astype(str).str.zfill(10).where(out_books.isbn.notna(), "")
    out_books["categories"] = book_categories(book_ids, books, book_tags, tags, mapping)
    out_books["loan_count"] = loan_counts
    out_books["copies"] = copies_by_popularity(loan_counts)
    # Eklenme tarihi ilk odunc'ten 1-60 gun once; hic odunc yoksa baslangictan once (yeni gelenlerde gorunmez).
    out_books["created_at"] = (first_loan.fillna(start) - pd.to_timedelta(rng.integers(1, 61, len(book_ids)), unit="D")).dt.date
    out_books = out_books.drop(columns="original_publication_year").rename_axis("id").sort_values("loan_count", ascending=False)

    # Uye tercihleri: en cok okudugu uc kategori.
    cat_of = out_books.categories.str.split("|").explode()
    member_cats = loans.merge(cat_of.rename("category"), left_on="book_id", right_index=True)
    top3 = (member_cats.groupby(["member_id", "category"]).size().rename("n").reset_index()
            .sort_values(["member_id", "n"], ascending=[True, False]).groupby("member_id").head(3))
    members = top3.groupby("member_id").category.agg("|".join).rename("categories").reset_index().rename(columns={"member_id": "id"})
    members["first_loan"] = members.id.map(loans.groupby("member_id").loan_date.min()).dt.date

    proc = DATA / "processed"
    proc.mkdir(exist_ok=True)
    out_books.to_csv(proc / "books.csv")
    members.to_csv(proc / "members.csv", index=False)
    loans.assign(loan_date=loans.loan_date.dt.date, return_date=loans.return_date.dt.date).to_csv(proc / "loans.csv", index=False)

    assert len(out_books) == N_BOOKS and len(members) == N_MEMBERS
    assert (pd.to_datetime(out_books.created_at) < first_loan.reindex(out_books.index).fillna(start)).all()
    print(f"kitap={len(out_books)} uye={len(members)} odunc={len(loans)} nusha={out_books.copies.sum()}")
    print("kategori dagilimi:\n" + cat_of.value_counts().to_string())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--today", type=date.fromisoformat, default=date.today())
    main(p.parse_args().today)
