# BM201 Grup 2 – Kütüphane Yönetim Sistemi

Gazi Üniversitesi BM 201 dönem projesi. Django REST Framework backend, React arayüz, ekip tarafından eğitilen iki ML modeli (kitap önerisi, asistan). 16 Kasım – 13 Aralık 2026; final teslimi 13 Aralık.

**Kaynak belge:** [docs/oneri_raporu.md](docs/oneri_raporu.md). Hocaya teslim edilen öneri raporunun tam metnidir. İş kuralları (Bölüm 10), veri modeli (9), güvenlik (11), ML değerlendirmesi (7.5) ve özellik listesi (Ek A) oradadır. Kodda "(10.4)" gibi bölüm numaraları bu belgeye referanstır. Kural sorusunda önce oraya bak; plandan ayrılınan yerler aşağıdaki "Plandan sapmalar" tablosundadır.

## Yapı ve komutlar

```
backend/   Django projesi; her modül ayrı uygulama: katalog uyelik odunc rezervasyon ceza oneri bildirim yonetim rapor asistan (kimlik: PR #7)
frontend/  React + TypeScript (Vite) (PR #7)
ml/        training/ (prepare_data, recommender, train_recommender), assistant/, results/ (git'e girer),
           data/ ve artifacts/ (git'e girmez)
docs/      oneri_raporu.md, milestone/<kisi>.md
```

```bash
python ml/training/prepare_data.py            # goodbooks-10k -> ml/data/processed (README'de indirme adımı)
cd backend && python manage.py migrate && python manage.py seed_demo
cd backend && pytest                          # backend testleri
pytest -p no:django ml/tests                  # ML testleri (repo kökünden)
python ml/training/train_recommender.py       # öneri modeli karşılaştırması -> ml/results/
python manage.py refresh_recommendations | update_suspensions   # gece komutları
python manage.py gece_isleri                                      # tüm gece işleri (Görev Zamanlayıcı: scripts/zamanlayici_kur.ps1)
python manage.py retrain [--zorla]                                # haftalık öneri modeli eğitimi (7.5)
```

## Sahiplik (Tablo 10) ve çalışma kuralları (12.3)

| Kişi | Modüller |
|---|---|
| Güray Demirci | kimlik/yetki (K), uyelik (U), odunc (O), React iskeleti |
| Enes Tekneci | katalog (KT), çekirdek modeller Book/Copy/Member, veri hazırlığı ve seed, asistan (ML-5), model paneli (ML-6) |
| Marziye Can | nüsha (N), rezervasyon (R), raporlama (RP), yönetim: ayarlar ve audit log (Y) |
| Muhammed Taha Eren | ceza (C), bildirim (B), öneri (ML-1–4), öneri modelinin eğitimi, zamanlanmış komutlar |

- Not bireysel verilir: herkes kendi modülünü yazar. Başka birinin modülünde değişiklik gerekiyorsa onu kendi PR'ında yapma; `shortcut:` notu bırak ya da sahibine haber ver.
- Her özellik ayrı branch'te geliştirilir, PR ile main'e alınır ve en az bir ekip üyesi onaylar.
- Book, Copy ve Member modellerindeki değişiklikler Enes'in onayıyla yapılır. Migration'ları modülün sahibi ekler.
- Veri setleri, model dosyaları ve `db.sqlite3` git'e eklenmez; eğitim script'leri ve metrik sonuçları eklenir.

## Koddaki kurallar

- **Katmanlar:** View'lar incedir. İş kuralları `<modul>/services.py` içindedir ve view'lar yalnızca servisleri çağırır. Modüller birbirini yalnızca servis fonksiyonları üzerinden çağırır (12.2): `katalog.services.durum_degistir`, `rezervasyon.services.siradakine_ayir/tamamla`, `ceza.services.gecikme_cezasi_olustur/uye_borcu/kayip_hasar_cezasi_olustur`, `odunc.services.odunc_ver/iade_al/sure_uzat`.
- **Olaylar (Observer, 6.3):** Yan işler (bildirim, onerilerden çıkarma) için servis, işlem sonunda `bildirim.olaylar.yayinla(OLAY, ...)` çağırır; aboneler transaction bitince çalışır. Olaylar: `ODUNC_VERILDI(loan)`, `NUSHA_AYRILDI(reservation)`, `UYE_ASKIYA_ALINDI(member, borc, limit)`, `UYE_AKTIFLESTI(member)`. Abone `AppConfig.ready()` içinde `abone_ol` ile kaydolur; Django signals kullanılmaz.
- **Hatalar:** Kural ihlalleri `config.api.IsKuraliHatasi`'ndan türeyen modül hatasıyla bildirilir (ör. `CezaHatasi`); API otomatik olarak 400 döner, view'da try/except yazılmaz.
- **Durum değişikliği ve eşzamanlılık:** Durumlar koşullu `filter(...).update(...)` ile değiştirilir; etkilenen satır 0 ise işlem reddedilir (10.6). Tek aktif kayıt kuralları ayrıca koşullu `UniqueConstraint` ile korunur.
- **Yetki:** Üye yalnızca kendi kayıtlarını görür. Bu, `get_queryset` filtresiyle sağlanır; başkasının kaydına erişen üye 404 alır (11). Personel kontrolü şimdilik `katalog.permissions.is_staff_user` ile yapılıyor, K-2 (PR #7) gelince değişecek. Liste filtreleri `config.api.filter_params` ile doğrulanır; geçersiz değer 400 döner.
- **Admin paneli:** Kural içeren tablolar (Loan, Fine, Reservation, Copy) Django admin'de salt okunurdur.
- **Adlandırma:** Servis fonksiyonları ve hata sınıfları Türkçe (`odunc_ver`, `CezaHatasi`). Model ve alan adları İngilizce. Kod yorumları ASCII Türkçe; kullanıcıya dönen mesajlar Türkçe karakterli.
- **Henüz olmayan bağımlılıklar:** `# shortcut: <ne> (<özellik>, <sahip>) gelince ...` notuyla işaretlenir. Tablo 9 değerleri, Setting tablosu (Y-1) gelene kadar modül sabiti olarak tutulur.
- **Testler:** `<modul>/tests/test_*.py` içinde pytest kullanılır. `conftest.py` içindeki `api_client(group)` fixture'ı oturum açmış istemci verir. Her endpoint için rol ve kayıt seviyesinde yetki testi yazılır.
- **ML:** Öneri modeli kodu tek yerde, `ml/training/recommender.py` içindedir; `oneri/services.py` onu import eder. Test kümesi yalnızca bir kez, son ölçümde kullanılır. Hiperparametreler sadece doğrulama kümesinde seçilir (7.5).

## Plandan sapmalar (final raporunda güncellenecek)

| Konu | Planda | Uygulamada | Kaynak |
|---|---|---|---|
| Kategori kuralı (7.1) | En çok kullanılan etiketin %10'u | En çok kullanılan **tür** etiketinin %10'u; to-read gibi raf etiketleri sayılmaz | Enes, milestone |
| Nüsha sayısı (7.1 adım 6) | Popülerliğe göre 3/2/1 | En az, aynı anda açık ödünç sayısı kadar | Enes, PR #6 |
| ALS kütüphanesi (6.1) | `implicit` | numpy ile yazıldı; `implicit` Windows Uygulama Denetimi tarafından engellendi | Taha, milestone |
| Ana öneri modeli (7.3) | ALS | Test kümesinde item-kNN daha iyi (NDCG@10 0,102 / 0,087); hangi modelin kullanılacağına ekip karar verecek | `ml/results/` |
| Yeniden eğitim (7.5) | Haftalık retrain, gece aktif modelle hesap | Plandaki gibi. Ek olarak her sürüm iki dosya: yalnızca eğitim kısmıyla eğitilen değerlendirme modeli (karşılaştırmada sızıntı olmasın diye) ve tüm ödünçlerle eğitilen yayın modeli; gece üye vektörleri fold-in ile güncel ödünçlerden hesaplanır | Taha |
| Python | 3.12 | Eğitim bilgisayarında 3.13 ile test edildi | – |
| Rapor örneği | "1984 müsait mi?" | 1984 alt kümede yok | Enes |
| Yeni gelenler yeri (7.3) | Ana sayfada | Öneriler sayfasında; NewArrivals bileşeni ana sayfaya eklenebilir (HomePage Güray'ın) | Taha |
| Tür tercihi yeri (7.3) | Üyenin ilk girişinde | Öneriler sayfasında kart; 3'ten az tür seçiliyse açık gelir | Taha |
