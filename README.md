# BM201 Grup 2 – Kütüphane Yönetim Sistemi

Django REST Framework (backend), React (frontend) ve ekip tarafından eğitilen iki ML modeli (öneri, asistan).

```
backend/   Django projesi (katalog, uyelik, ...)
frontend/  React + TypeScript (Vite)
ml/        veri hazırlama, eğitim script'leri, asistan verisi
```

## Kurulum (Python 3.12)

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt -r ml/requirements-ml.txt
```

## Veri ve seed

goodbooks-10k dosyaları git'e eklenmez. `ml/data/goodbooks/` klasörüne indirin:

```bash
mkdir -p ml/data/goodbooks && cd ml/data/goodbooks
for f in books.csv book_tags.csv tags.csv ratings.csv; do
  curl -LO https://raw.githubusercontent.com/zygmuntz/goodbooks-10k/master/$f
done
cd ../../..
python ml/training/prepare_data.py        # ml/data/processed/ üretir (sabit seed: aynı çıktı)
cd backend
python manage.py migrate
python manage.py seed_demo                # 2000 kitap, 3400 nüsha, 3000 üye, 50.361 ödünç
python manage.py runserver
```

Seed ödünçleri (`loans.csv`) kitap bazındadır; `odunc/seed.py` her ödünce, aynı nüshada tarih aralıkları çakışmayacak şekilde bir nüsha atar. Bir kitabın bütün nüshaları doluysa en erken dönecek ödüncün iade tarihi öne çekilir (ödünç tarihleri ve sırası değişmez). Komut sonunda kaç iade tarihinin öne çekildiğini yazar.

## Test

```bash
cd backend && pytest
python ml/assistant/check_data.py         # asistan verisi kontrolü
```

## API (katalog)

| Uç nokta | Açıklama |
|---|---|
| `GET /api/katalog/books/?search=` | Başlık, Türkçe başlık, yazar, ISBN ile arama (KT-3) |
| `POST/PUT/PATCH /api/katalog/books/` | Kitap ekleme/düzenleme, yalnızca Admin/Kütüphaneci (KT-1) |
| `DELETE /api/katalog/books/<id>/` | Silmez, hizmet dışı bırakır (KT-1) |
| `/api/katalog/authors/`, `/api/katalog/publishers/` | Yazar ve yayınevi yönetimi (KT-2) |
| `GET /api/katalog/categories/` | Kategori listesi |
