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

İlk Admin hesabı (diğer personel ve üye hesapları arayüzden açılır):

```bash
python manage.py createsuperuser          # superuser Admin rolünde sayılır
```

## Arayüz (Node.js LTS)

```bash
cd frontend
npm install
npm run dev                               # http://localhost:5173 (backend runserver açık olmalı)
```

Vite, `/api` isteklerini aynı origin üzerinden Django'ya (127.0.0.1:8000) iletir; CORS gerekmez. CSRF token çerezden okunup `X-CSRFToken` başlığıyla gönderilir.
Yeni modül sayfası eklemek için: `src/pages/` altına sayfayı yazın, `src/router.tsx`'e rotasını, `src/components/Layout.tsx`'teki `NAV` listesine menü maddesini ekleyin. API çağrıları `src/lib/api.ts` içindeki `api()` ile yapılır.

## Test

```bash
cd backend && pytest                      # odunc/tests/test_concurrency.py gerçek eşzamanlılığı dosya tabanlı SQLite'ta sınar
cd frontend && npm test                   # Vitest
python ml/assistant/check_data.py         # asistan verisi kontrolü
```

## API (kimlik, üyelik, ödünç)

| Uç nokta | Açıklama |
|---|---|
| `GET /api/kimlik/csrf/` | CSRF çerezini yazar (arayüz girişten önce çağırır) |
| `POST /api/kimlik/login/`, `POST /api/kimlik/logout/` | Oturum açma/kapama; dakikada 5 deneme (K-1) |
| `GET /api/kimlik/me/` | Oturumdaki kullanıcı, rolleri ve üye kaydı |
| `/api/kimlik/staff/` | Personel hesapları; yalnızca Admin. Oluşturmada geçici parola bir kez döner (K-3) |
| `/api/uyelik/members/?search=&status=` | Üye kaydı + giriş hesabı, arama, düzenleme; yalnızca personel (U-1, U-2) |
| `POST /api/uyelik/members/<id>/suspend/`, `.../activate/` | Elle askıya alma / aktifleştirme (U-3) |
| `POST /api/uyelik/members/<id>/create-account/` | Hesabı olmayan üyeye (ör. seed üyesi) giriş hesabı |
| `GET /api/odunc/loans/?status=&member=&copy=` | Ödünçler; üye yalnızca kendisininkini görür, başkasınınkine 404 (K-2) |
| `POST /api/odunc/loans/` | Ödünç verme `{"member": 5, "barcode": "KB000012"}`; yalnızca personel (O-1) |
| `POST /api/odunc/loans/<id>/return/` | İade alma; yalnızca personel (O-2) |
| `POST /api/odunc/loans/<id>/renew/` | Süre uzatma; üye kendi ödüncünü, personel hepsini (O-3) |

Rol ve yetki için ortak sınıflar `kimlik/permissions.py` (`IsAdmin`, `IsStaff`, `IsStaffOrReadOnly`) ve `kimlik/roles.py` (`is_staff_user`, `own_records`) içindedir.

## API (katalog)

| Uç nokta | Açıklama |
|---|---|
| `GET /api/katalog/books/?search=` | Başlık, Türkçe başlık, yazar, ISBN ile arama (KT-3) |
| `POST/PUT/PATCH /api/katalog/books/` | Kitap ekleme/düzenleme, yalnızca Admin/Kütüphaneci (KT-1) |
| `DELETE /api/katalog/books/<id>/` | Silmez, hizmet dışı bırakır (KT-1) |
| `/api/katalog/authors/`, `/api/katalog/publishers/` | Yazar ve yayınevi yönetimi (KT-2) |
| `GET /api/katalog/categories/` | Kategori listesi |

## API (ceza ve öneri)

| Uç nokta | Açıklama |
|---|---|
| `GET /api/ceza/?status=&type=&member=` | Cezalar; üye yalnızca kendi cezalarını görür (C-1) |
| `GET /api/ceza/borc/` | Borç özeti: ödenmemiş ceza + biriken gecikme; personel `?member=<id>` (C-1) |
| `POST /api/ceza/<id>/tahsil/` | Ceza tahsilatı kaydı, Admin/Kütüphaneci (C-2) |
| `POST /api/ceza/<id>/iptal/` | Gerekçeli iptal (`{"reason": ...}`), yalnızca Admin (C-4) |
| `GET /api/oneri/` | "Sana önerilenler": ALS → tür tercihi → popülerlik stratejisi; personel `?member=<id>` (ML-1) |
| `GET /api/oneri/benzer/<kitap>/` | "Bu kitabı alanlar şunları da aldı" (item-kNN) (ML-2) |

## Gece komutları ve öneri modeli

```bash
python manage.py refresh_recommendations   # ALS + item-kNN'i ödünç verisiyle eğitir, öneri tablolarını yazar (~10 sn)
python manage.py update_suspensions        # borcu limite ulaşan üyeyi askıya alır, düşeni aktifleştirir
python ml/training/train_recommender.py     # model karşılaştırması -> ml/results/recommender_comparison.md
pytest -p no:django ml/tests                # sıralama metrikleri ve modellerin birim testleri
```
