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
| `GET /api/katalog/books/?search=` | Başlık, Türkçe başlık, yazar, ISBN ile arama; Türkçe büyük/küçük harf duyarsız (KT-3) |
| `GET /api/katalog/books/?category=&year_min=&year_max=&available=` | Gelişmiş katalog filtreleme (KT-5) |
| `POST/PUT/PATCH /api/katalog/books/` | Kitap ekleme/düzenleme ve kapak görseli yükleme (`cover_image`, JPG/PNG/WebP, ≤ 2 MB), yalnızca Admin/Kütüphaneci (KT-1, KT-6) |
| `DELETE /api/katalog/books/<id>/`, `POST .../aktiflestir/`, `DELETE .../cover/` | Hizmet dışı bırakma (audit log'a yazılır), yeniden aktifleştirme, kapak kaldırma (KT-1, KT-6) |
| `/api/katalog/authors/`, `/api/katalog/publishers/` | Yazar ve yayınevi yönetimi (KT-2) |
| `/api/katalog/categories/` | Kategori listeleme ve yönetimi (`parent` döngü ve bağlı kitap korumalı) (KT-4) |

## API (asistan ve model durumu)

| Uç nokta | Açıklama |
|---|---|
| `POST /api/asistan/sor/` | Doğal dil niyet sınıflandırma (TF-IDF / BERTurk ONNX), `rapidfuzz` kitap adı eşleştirme ve sayfa yönlendirme (ML-5) |
| `GET /api/asistan/kurallar/` | Güncel kütüphane kurallarını listeler |
| `GET /api/asistan/model-durumu/` | Aktif `ModelRun` sürümleri, öneri/asistan karşılaştırma metrikleri ve eğitim geçmişi, yalnızca Admin (ML-6) |
| `POST /api/asistan/model-durumu/yeniden-egit/` | Öneri modellerini (ALS, Item-kNN) yeniden eğitir ve audit log'a yazar, yalnızca Admin (ML-6) |

## API (ceza, öneri ve bildirim)

| Uç nokta | Açıklama |
|---|---|
| `GET /api/ceza/?status=&type=&member=` | Cezalar; üye yalnızca kendi cezalarını görür (C-1) |
| `GET /api/ceza/borc/` | Borç özeti: ödenmemiş ceza + biriken gecikme; personel `?member=<id>` (C-1) |
| `POST /api/ceza/<id>/tahsil/` | Ceza tahsilatı kaydı, Admin/Kütüphaneci (C-2) |
| `POST /api/ceza/<id>/iptal/` | Gerekçeli iptal (`{"reason": ...}`), yalnızca Admin (C-4) |
| `GET /api/oneri/` | "Sana önerilenler": ALS → tür tercihi → popülerlik stratejisi; personel `?member=<id>` (ML-1) |
| `GET /api/oneri/benzer/<kitap>/` | "Bu kitabı alanlar şunları da aldı" (item-kNN) (ML-2) |
| `GET /api/bildirim/?is_read=true\|false` | Kullanıcının kendi bildirimleri; başkasınınkine 404 (B-1) |
| `GET /api/bildirim/okunmamis/` | Okunmamış bildirim sayısı (`{"count": n}`) |
| `POST /api/bildirim/<id>/okundu/`, `POST /api/bildirim/hepsini_oku/` | Bildirimi ya da hepsini okundu yapar |

## API (nüsha ve rezervasyon)

| Uç nokta | Açıklama |
|---|---|
| `GET/POST /api/katalog/copies/?book=&status=&search=` | Barkodlu nüsha ekleme (barkod boşsa otomatik üretilir) ve durum takibi (N-1, N-2) |
| `POST /api/katalog/copies/<id>/kayip/` | Nüshayı kayıp bildirir; aktif ödünçteyse ödünç Kayıp olur, gecikme + kayıp cezası yazılır (N-3) |
| `POST /api/katalog/copies/<id>/bulundu/` | Kayıp nüsha bulununca ödenmemiş kayıp cezası iptal edilir; nüsha sıradakine ayrılır ya da Müsait olur (N-3) |
| `POST /api/katalog/copies/<id>/hasar/`, `.../onarildi/` | Hasar bildirimi (hasar cezasıyla) ve onarım sonrası dolaşıma alma (N-3) |
| `POST /api/katalog/copies/<id>/hizmet-disi/` | Nüshayı hizmet dışı bırakır; silme yoktur (N-4) |
| `GET/POST /api/rezervasyon/?status=&book=&member=` | Rezervasyon yapma ve sıra takibi; üye yalnızca kendi kayıtlarını görür (R-1, R-2) |
| `POST /api/rezervasyon/<id>/iptal/` | Rezervasyon iptali; Hazır durumdaki iptal edilirse nüsha sıradakine ayrılır (R-3) |

## API (raporlama ve yönetim – yalnızca Admin)

| Uç nokta | Açıklama |
|---|---|
| `GET /api/rapor/dashboard/` | Temel göstergeler, nüsha durum dağılımı ve son 12 aylık ödünç grafiği (RP-1) |
| `GET /api/rapor/populer/?days=&limit=` | En çok ödünç alınan kitaplar ve kategoriler (RP-2) |
| `GET /api/rapor/geciken-ve-cezalar/?date_from=&date_to=` | Geciken ödünçler (biriken gecikme cezasıyla) ve ceza raporu (RP-3) |
| `GET /api/rapor/export/<dashboard\|populer\|geciken\|cezalar>/<csv\|pdf>/` | CSV ve PDF dışa aktarma (RP-4, RP-5) |
| `GET/PATCH /api/yonetim/settings/` | Tablo 9 iş kuralı ayarlarını listeleme ve güncelleme (Y-1) |
| `GET /api/yonetim/audit-logs/?action=&entity=&user=&date_from=&date_to=&search=` | Audit log görüntüleme ve filtreleme (Y-2, Y-3) |
| `GET /api/yonetim/audit-logs/export/<csv\|pdf>/` | Filtrelenmiş audit log CSV/PDF dışa aktarma (Y-3) |

## Gece komutları ve öneri modeli

```bash
python manage.py refresh_recommendations   # gece: aktif modellerle öneri ve benzer kitap tablolarını yazar (~2 sn; model yoksa bir kez eğitir)
python manage.py retrain                    # haftalık: ALS + item-kNN'i yeniden eğitir, doğrulamada aktif modelden kötü değilse aktif yapar (~20 sn)
python manage.py update_suspensions        # borcu limite ulaşan üyeyi askıya alır, düşeni aktifleştirir
python manage.py expire_reservations       # alma süresi dolan Hazır rezervasyonları kapatır, nüshayı sıradakine ayırır (R-4)
python ml/training/train_recommender.py     # öneri modeli karşılaştırması -> ml/results/recommender_comparison.md
python ml/training/train_assistant.py       # asistan (TF-IDF + BERTurk -> ONNX) eğitimi -> ml/results/assistant_comparison.md
python manage.py download_models            # GitHub Releases'tan model dosyalarını ml/artifacts/ altına indirir
pytest -p no:django ml/tests                # sıralama metrikleri, modeller ve asistan birim testleri
```
