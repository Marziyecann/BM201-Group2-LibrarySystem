"""goodbooks-10k -> uygulama alt kumesi (oneri raporu 7.1).

Kullanim:  python ml/training/prepare_data.py [--today 2026-11-29]
Girdi:     ml/data/goodbooks/{books,ratings,book_tags,tags}.csv
Cikti:     ml/data/processed/{books,members,loans}.csv  (git'e eklenmez)
           loans.csv'deki copy_no, kitabin kacinci nushasi oldugunu verir (1'den baslar).

Adimlar: 10 populerlik diliminden esit orneklemle 2000 kitap; bu kitaplarda
>=10 olumlu (4+) puani olan kullanicilardan 3000 uye; etiketlerden 13 kategori;
olumlu puanlar -> kapanmis odunc, tarihler her uyenin kendi sirasi korunarak son iki yila yayilir;
her odunc, ayni nushada tarih cakismasi olmayacak sekilde bir nushaya atanir.
"""
import argparse
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_BOOKS, N_MEMBERS, MIN_POSITIVE = 2000, 3000, 10
MAX_CATEGORIES, CATEGORY_SHARE, FALLBACK = 3, 0.10, "Genel Kurgu"
DAYS, MIN_GAP, MAX_ACTIVE, LOAN_DAYS = 730, 20, 5, 14  # MAX_ACTIVE = uye basina azami aktif odunc (rapor 10.1)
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


def spread_offsets(member_ids, rng):
    """Her uyenin k odunc'u icin [s, DAYS-1] araliginda sirali gun ofsetleri. s uyeye ozgu rastgele
    baslangictir (uyelik tarihleri dagilsin); araliklar en az ~MIN_GAP/2 gun oldugundan 14 gunluk
    odunc'ler en fazla ikisi ust uste biner."""
    g = member_ids.groupby(member_ids)
    i, k = g.cumcount().to_numpy(), g.transform("size").to_numpy()
    s_max = np.maximum(0, (DAYS - 1) - MIN_GAP * k)
    member_start = pd.Series(rng.integers(0, s_max + 1), index=member_ids.index).groupby(member_ids).transform("first").to_numpy()
    span = (DAYS - 1) - member_start
    return (member_start + np.floor((i + rng.uniform(0, 0.5, len(i))) * span / k)).astype(int)


def max_active(loans):
    """Bir uyede ayni anda acik en fazla odunc sayisi (odunc gunu dahil, iade gunu haric)."""
    def peak(g):
        starts, ends = np.sort(g.loan_date.to_numpy()), np.sort(g.return_date.to_numpy())
        return int((np.arange(1, len(starts) + 1) - np.searchsorted(ends, starts, side="right")).max())
    return loans.groupby("member_id").apply(peak, include_groups=False).max()


def assign_copies(loans):
    """Her kitabin odunc'lerini tarih sirasiyla, o gun bos olan en kucuk numarali nushaya verir (1'den baslar).
    Aralik grafiginde bu acgozlu atama en iyidir: kullanilan nusha sayisi = kitapta ayni anda acik en fazla odunc.
    Iade gunu nusha bos sayilir (max_active ile ayni kural)."""
    copy_no = np.zeros(len(loans), dtype=int)
    for _, g in loans.sort_values(["loan_date", "return_date"]).groupby("book_id"):
        busy_until = []  # busy_until[c] = c. nushanin son odunc'unun iade tarihi
        for pos, start, end in zip(g.index, g.loan_date, g.return_date):
            c = next((c for c, t in enumerate(busy_until) if t <= start), len(busy_until))
            busy_until[c:c + 1] = [end]
            copy_no[pos] = c + 1
    return copy_no


def copies_by_popularity(loan_counts):
    """En cok odunc alinan %20'ye 3, sonraki %30'a 2, kalanlara 1 nusha."""
    pct = loan_counts.rank(method="first", ascending=False, pct=True)
    return np.select([pct <= 0.2, pct <= 0.5], [3, 2], 1)


def validate(out_books, members, loans, first_loan, start):
    """Dosyalar yazilmadan once cagrilir; kural ihlalinde hicbir cikti uretilmez."""
    by_date = loans.sort_values("loan_date")
    next_on_copy = by_date.groupby(["book_id", "copy_no"]).loan_date.shift(-1)  # ayni nushanin sonraki odunc'u
    checks = {
        "kitap/uye sayisi beklenenden farkli": len(out_books) == N_BOOKS and len(members) == N_MEMBERS,
        "seed gecmisi azami aktif odunc kuralini ihlal ediyor": max_active(loans) <= MAX_ACTIVE,
        "uyenin odunc sirasi bozuldu": loans.groupby("member_id").loan_date.is_monotonic_increasing.all(),
        "ayni nushada tarihleri cakisan odunc var": (next_on_copy.isna() | (next_on_copy >= by_date.return_date)).all(),
        "nusha numarasi kitabin nusha sayisini asiyor": (loans.copy_no <= loans.book_id.map(out_books.copies)).all(),
        "kitap ilk odunc'ten sonra eklenmis": (pd.to_datetime(out_books.created_at)
                                               < first_loan.reindex(out_books.index).fillna(start)).all(),
    }
    failed = [msg for msg, ok in checks.items() if not ok]
    if failed:
        raise SystemExit("prepare_data: " + "; ".join(failed))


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

    # Tarihler: her uyenin odunc'leri kendi sirasi korunarak, uyeye ozgu bir baslangictan bugune yayilir.
    # Dosya sirasina gore genel yayma, bir uyenin art arda duran puanlarini ayni gune yigiyordu (tek gunde 40 kitap).
    rng = np.random.default_rng(SEED)
    end = pd.Timestamp(today)
    start = end - pd.Timedelta(days=DAYS)
    loans = loans.rename(columns={"user_id": "member_id"})[["member_id", "book_id"]].reset_index(drop=True)
    loans["loan_date"] = start + pd.to_timedelta(spread_offsets(loans.member_id, rng), unit="D")
    # Kapanmis odunc: 14 gunluk surede iade (seed gecikme cezasi uretmez).
    returned = loans.loan_date + pd.to_timedelta(rng.integers(1, LOAN_DAYS + 1, len(loans)), unit="D")
    loans["return_date"] = returned.clip(upper=end)
    loans["copy_no"] = assign_copies(loans)

    out_books = books.set_index("book_id").loc[book_ids, ["title", "original_title", "authors", "original_publication_year", "isbn"]]
    loan_counts = loans.groupby("book_id").size().reindex(book_ids, fill_value=0)
    first_loan = loans.groupby("book_id").loan_date.min().reindex(book_ids)
    out_books["year"] = out_books.original_publication_year.astype("Int64")
    out_books["isbn"] = out_books.isbn.fillna("").astype(str).str.zfill(10).where(out_books.isbn.notna(), "")
    out_books["categories"] = book_categories(book_ids, books, book_tags, tags, mapping)
    out_books["loan_count"] = loan_counts
    # Populerlik kurali yetmezse nusha sayisi, ayni anda acik odunc'leri karsilayacak kadar artirilir.
    copies_needed = loans.groupby("book_id").copy_no.max().reindex(book_ids, fill_value=0)
    out_books["copies"] = np.maximum(copies_by_popularity(loan_counts), copies_needed)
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

    validate(out_books, members, loans, first_loan, start)
    proc = DATA / "processed"
    proc.mkdir(exist_ok=True)
    out_books.to_csv(proc / "books.csv")
    members.to_csv(proc / "members.csv", index=False)
    loans.assign(loan_date=loans.loan_date.dt.date, return_date=loans.return_date.dt.date).to_csv(proc / "loans.csv", index=False)

    print(f"kitap={len(out_books)} uye={len(members)} odunc={len(loans)} nusha={out_books.copies.sum()}")
    print("kategori dagilimi:\n" + cat_of.value_counts().to_string())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--today", type=date.fromisoformat, default=date.today())
    main(p.parse_args().today)
