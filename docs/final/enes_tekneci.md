# Final Raporu Bölümü – Enes Tekneci (23118080705)

Sorumluluklarım çekirdek modeller (`Book`, `Copy`, `Member`), veri hazırlığı ve seed (`prepare_data.py`, `seed_demo`), Katalog modülü (KT-1–KT-6), Kütüphane Asistanı (ML-5) ve Admin Model Durumu Paneli (ML-6) idi. Üstlenilen 8 özelliğin tamamı backend API, React arayüzü ve testleriyle birlikte tamamlandı.

Milestone raporunda (29 Kasım) yalnızca P1 backend iskeleti (KT-1–KT-3), veri hazırlığı, seed ve asistan veri şablonları bitmişti; React ekranları, Türkçe karakter duyarsız arama, kategori yönetimi, gelişmiş filtreleme, kapak yükleme, asistan modelleri ve model durumu paneli eksikti. Bu bölüm ağırlıklı olarak o tarihten sonra tamamlananları ve final ölçümleri anlatıyor.

## 1. Özelliklerin durumu

| Özellik | Öncelik | Durum | Milestone'dan sonra ne değişti |
|---|---|---|---|
| KT-1 Kitap ekleme, düzenleme, hizmet dışı bırakma | P1 | Tamam | Audit log'a bağlandı (`KITAP_HIZMET_DISI`, `KITAP_AKTIFLESTIRILDI`); hizmet dışı bırakınca aktif rezervasyonlar atomik iptal ediliyor; personel detay/düzenlemede hizmet dışı kitaplara erişebiliyor; React formu eklendi |
| KT-2 Yazar ve yayınevi yönetimi | P1 | Tamam | `_NamedCatalogViewSet` taban sınıfında birleştirildi; React'te ortak CRUD sekmesi (`NamedEntityTab`) eklendi |
| KT-3 Türkçe arama | P1 | Tamam | `turkce_sade` ile büyük/küçük harf ve aksan sadeleştirmeli arama eklendi (`UÇURTMA`, `İSTANBUL`, `ucurtma` çalışıyor) |
| KT-4 Kategori yönetimi | P2 | Tamam | Yeni yapıldı; üst kategori seçimi, döngüsel üst kategori engeli, kitap/alt kategori bağlıysa silme koruması ve React sekmesi |
| KT-5 Gelişmiş filtreleme | P2 | Tamam | Yeni yapıldı; kategori, yıl aralığı (`year_min`/`year_max`), müsaitlik ve hizmet dışı dahil filtreleme |
| KT-6 Kapak görseli | P3 | Tamam | Yeni yapıldı; JPG/PNG/WebP yükleme, 2 MB sınırı, kaldırma endpoint'i ve önizleme |
| ML-5 Kütüphane asistanı | P1 | Tamam | Yeni yapıldı; 2.002 eğitim + 560 serbest cümleyle TF-IDF ve BERTurk (ONNX) eğitildi, `rapidfuzz` kitap eşleştirme, canlı veri, yönlendirme, seçenek butonları, `/asistan` ve yüzen widget |
| ML-6 Model durumu paneli | P2 | Tamam | Yeni yapıldı; Admin'e özel `/modeller` ekranı, karşılaştırma tabloları, Recharts grafikleri, `ModelRun` geçmişi ve panelden yeniden eğitim |

## 2. Katalog modülü (KT-1–KT-6)

- **KT-1 Hizmet dışı bırakma ve aktif rezervasyon iptali:** `DELETE /api/katalog/books/<id>/` kitabı silmez, `is_active=False` yapar. `kitap_hizmet_disi_birak` atomiktir; önce `BEKLIYOR`, ardından `HAZIR` rezervasyonlar `rezervasyon.services.iptal_et` ile iptal edilir. Bu sıra sayesinde `HAZIR` iptali sırasında `siradakine_ayir` bekleyen başka üye bulmaz, `AYRILDI` nüshalar gereksiz `REZERVASYON_AYRILDI` logu veya `NUSHA_AYRILDI` bildirimi üretmeden `MUSAIT` durumuna döner. Sonradan iade edilen nüshalar da kimseye ayrılmaz.
- **KT-1 Yetki ve detay erişimi:** Üyeler hizmet dışı kitapları listede ve detayda görmez (`404`). Personel listede `?include_inactive=1` ile görür; detay, düzenleme (`PATCH`), kapak kaldırma ve `aktiflestir` aksiyonlarında `self.detail` koşulu sayesinde sorgu parametresi olmadan da erişebilir.
- **KT-2 Yazar ve yayınevi yönetimi:** `AuthorViewSet` ve `PublisherViewSet` ortak `_NamedCatalogViewSet` sınıfını kullanır; Türkçe karakter uyumlu arama destekler. Kitabı olan yazar veya yayınevi silinemez (`400`).
- **KT-3 Türkçe arama:** SQLite `LIKE` yalnızca ASCII harflerde büyük/küçük harf duyarsız çalıştığı için başlık, Türkçe başlık, yazar ve ISBN araması `katalog/services.py` içindeki `turkce_sade` (`İ→i`, `I→ı` + `çğıöşü→cgiosu`) ile Python tarafında filtrelenir.
- **KT-4 Kategori yönetimi:** `CategorySerializer.validate_parent`, kategorinin kendi üst kategorisi olmasını ve döngüsel zinciri engeller. Alt kategorisi veya bağlı kitabı olan kategori silinemez (`400`).
- **KT-5 Gelişmiş filtreleme:** `category`, `year_min`, `year_max`, `available` (`0`/`1`) ve personel için `include_inactive` desteklenir. Geçersiz değerler veya `year_min > year_max` `400` döner.
- **KT-6 Kapak görseli:** Yalnızca `.jpg`, `.jpeg`, `.png`, `.webp` uzantıları ve en fazla 2 MB boyut kabul edilir; `DELETE /api/katalog/books/<id>/cover/` kapağı dosyasıyla birlikte temizler.

## 3. Veri hazırlığı ve seed özeti

Milestone'da tamamlanan `ml/training/prepare_data.py` (sabit seed `42`) ve `python manage.py seed_demo` verisi tüm ekip modüllerinin temelini oluşturdu:

- **Alt küme:** 10 popülerlik diliminden 200'er kitap olmak üzere **2.000 kitap**, **1.815 yazar**, **13 kategori**, **4.784 nüsha** (`KB000001`…), **3.000 üye** (Faker `tr_TR`) ve **50.361 kapanmış ödünç**.
- **Kimlik ve tarih:** Seed edilen kitap/üye `id` değerleri goodbooks-10k ile aynıdır; `Book.created_at` otomatik değil seed tarafından atanır. Ödünç tarihleri her üyenin kendi sırası korunarak çakışmasız dağıtıldı; nüsha sayıları en yüksek eşzamanlı ödünç sayısına göre artırıldı (başlangıçtaki 821 kitapta yaşanan nüsha yetersizliği giderildi).
- **Kategori kuralı düzeltmesi:** Raf etiketleri (`to-read`, `favorites`, `owned` vb.) en çok kullanılan etiket olduğu için 886 kitap Genel Kurgu'ya düşüyordu. Eşik yalnızca tür etiketlerinin en çok kullanılanına göre hesaplanınca sadece Genel Kurgu'da kalan kitap sayısı 7'ye indi.
- **Türkçe başlıklar:** En çok ödünç alınan **50 kitabın** Türkçe baskı adı `ml/data/turkish_titles.csv` içinde yayınevi/kitapçı sitelerinden doğrulanarak yüklendi.

## 4. Kütüphane asistanı (ML-5)

### 4.1 Veri seti ve eğitim akışı

- **Niyetler (7 sınıf):** `kitap_arama`, `musaitlik`, `oneri`, `odunc_durumu`, `ceza_sorgulama`, `kurallar`, `kapsam_disi` (`ml/assistant/intents.md`).
- **Eğitim verisi:** `ml/assistant/templates.csv` içindeki 210 şablondan katalog kitap ve yazarlarıyla (`target_size=2000`, yuvarlamayla **2.002 cümle**) küçük harf ve Türkçe karaktersiz yazım çeşitliliği katılarak sentetik eğitim kümesi üretildi.
- **Doğrulama ve test verisi:** 4 ekip üyesi (`enes`, `guray`, `marziye`, `taha`) niyet başına 20'şer, kişi başına 140 olmak üzere toplam **560 serbest cümle** yazdı (niyet başına 80). `ml/assistant/check_data.py` niyet adlarını, sayıları, tekrarları ve şablonlarla birebir örtüşmeyi doğruladı (`OK`).
- **Veri ayırma:** Serbest cümleler `(intent, author)` bazında katmanlı olarak **252 doğrulama** ve **308 test** cümlesine ayrıldı (`ml/training/assistant.py`). Test kümesi her eğitimde model ve eşik seçildikten sonra yalnızca bir kez ölçüldü.

### 4.2 Model karşılaştırması ve seçim

Eğitim `ml/training/train_assistant.py` ile 20.12.2026 tarihinde çalıştırıldı (TF-IDF CPU'da `0.51` sn, BERTurk Apple `mps` üzerinde `168.91` sn). Seçim kuralına göre (7.4) doğrulama makro F1 farkı `≥ 0,01` ise BERTurk, değilse TF-IDF seçilir.

| Model | Seçilen Ayar | Doğrulama Makro F1 | Test Doğruluk (Ham) | Test Makro F1 (Ham) | Eşik | Test Doğruluk (Eşikli) | Test Makro F1 (Eşikli) |
|---|---|---:|---:|---:|---:|---:|---:|
| TF-IDF + LogisticRegression | `C=0.5, ngram=(1,2)` | `0.6331` | `0.5649` | `0.5542` | `0.20` | `0.5617` | `0.5508` |
| BERTurk (ONNX) | `lr=2e-05, epochs=3` | `0.8272` | `0.7922` | `0.7883` | `0.36` | `0.7890` | `0.7850` |

- **Seçilen model:** **`berturk_onnx`** (`dbmdz/bert-base-turkish-cased`, `max_length=64`, güven eşiği `0.36`). Doğrulama makro F1'de TF-IDF'in **+0,1941** önünde.
- **ONNX doğrulaması:** PyTorch ve ONNX Runtime logits çıktıları arasındaki maksimum mutlak fark **`1.2e-05`** (tek dosyalık `model.onnx` + `tokenizer.json`; çalışma anında PyTorch veya Transformers gerekmez).

**Niyet bazında test F1 (ham):**

| Niyet | TF-IDF | BERTurk (ONNX) |
|---|---:|---:|
| `kitap_arama` | `0.4952` | `0.7059` |
| `musaitlik` | `0.6102` | `0.6966` |
| `oneri` | `0.7033` | `0.8571` |
| `odunc_durumu` | `0.5116` | `0.8211` |
| `ceza_sorgulama` | `0.7317` | `0.9032` |
| `kurallar` | `0.4416` | `0.7711` |
| `kapsam_disi` | `0.3860` | `0.7629` |

En güçlü sınıflar `ceza_sorgulama` (`0.9032`) ve `oneri` (`0.8571`), en zor iki sınıf ise gündelik dilde ifadeleri sık sık örtüşen `musaitlik` (`0.6966`) ve `kitap_arama` (`0.7059`). Önceki 3 yazarlı ara eğitimde (420 cümle) BERTurk test makro F1 `0.8586` çıkmıştı; Taha'nın bağımsız 140 serbest cümlesi eklenince `0.7883` ile daha geniş ve gerçekçi bir değerlendirme elde edildi.

### 4.3 Çalışma zamanı, kitap eşleştirme ve model dağıtımı

- **Kitap eşleştirme (`rapidfuzz`):** Mesajdan niyet kalıpları ve bağlaçlar temizlendikten sonra katalogdaki aktif kitapların `title` ve `turkish_title` alanlarıyla eşleştirme yapılır (kullanılmayan yazar `prefetch_related` sorgusu kaldırılıp `values_list` ile hafifletildi). Skor eşiği `85`; 4 karakterden kısa başlıklarda yalnızca tam eşleşme kabul edilir; ilk iki aday arasındaki fark `≤ 5` ise en fazla 3 öneriyle *"Bunu mu demek istediniz?"* sorusu döndürülür.
- **Canlı veri ve yönlendirme (`backend/asistan/services.py`):** Yanıt şablonu `_yanit(...)` ve `_INTENT_HANDLERS` ile sadeleştirildi. Niyete göre `/katalog?q=`, `/kitap/<id>`, `/oneriler`, `/odunc` (personel) veya `/oduncler` (üye), `/cezalar` (canlı ödenmemiş ceza + biriken gecikme) ve `/kurallar` (canlı `Setting` değerleri) döndürülür. Güven eşiğinin altında kalan veya `kapsam_disi` sorular ile model dosyaları yüklü olmayan ortamda `/bildirimler` dahil 7 hızlı seçenek butonu gösterilir.
- **Model dağıtımı:** Model ağırlıkları Git deposuna konmaz; GitHub Releases **`v1.1`** sürümünde (`assistant_berturk.zip` ~392 MB, `assistant_tfidf.joblib` ~393 KB, `assistant_meta.json`) yayınlandı. `python manage.py download_models` komutu son sürümü zaman aşımlı (`timeout=120`) `urlopen` ile indirir, sistem CA deposu boşsa (ör. macOS Python 3.12) `_ssl_context()` ile standart CA paketini yükler ve Zip Slip yol doğrulaması (`_safe_extract_zip`) yaparak `ml/artifacts/` altına açar; özel depolarda `GITHUB_TOKEN` ortam değişkeni veya `--token` ile (açık depolarda tokensız) çalışır.

## 5. Model durumu paneli (ML-6) ve arayüz

- **Admin Model Durumu Paneli (`/modeller`):** Yalnızca Admin erişebilir (üye ve kütüphaneci `403`). Aktif `ALS` ve `Item-kNN` sürümlerini, öneri/benzerlik kayıt sayılarını, `ModelRun` eğitim geçmişini, asistan `berturk_onnx` model bilgisini (aktif model, eşik) ve her iki görev için karşılaştırma tabloları ile Recharts çubuk grafiklerini gösterir. **“Öneri Modellerini Yeniden Eğit”** düğmesi `oneri_servis.yeniden_egit()` çağrısını tetikler, doğrulama karşılaştırma kararını (`metrics.decision`) panelde ve `MODEL_YENIDEN_EGITILDI` audit log'unda saklar.
- **React ekranları:**
  - `/katalog` (`CatalogPage.tsx`, alt bileşenler: `BookFormCard.tsx`, `NamedEntityTab.tsx`, `CategoriesTab.tsx`): Türkçe arama, gelişmiş filtreler, kapak önizleme/yükleme, yazar/yayınevi/kategori sekmeleri. İlk 20 seçici dışında kalan yazarlar için kaldırılabilir chip'ler ve yayınevi yedek `<option>` desteği eklendi; hata mesajları sekmeye göre yalıtıldı; `FormData` ile kapak yüklerken boşaltılan `year`/`publisher` alanları `PATCH` ile doğru gönderiliyor.
  - `/kitap/:id` (`BookDetailPage.tsx`): bibliyografik bilgi, nüsha tablosu, üye için hızlı rezervasyon (sonrasında nüsha listesi de yenilenir) ve ML-2 *"Bu kitabı alanlar şunları da aldı"* listesi. Kitap `404` döndüğünde nüsha/benzer kitap sorguları tetiklenmez ve alt kartlar gizlenir.
  - `/asistan` (`AssistantPage.tsx`) ve sağ alttaki yüzen `AssistantWidget`: niyet rozeti, güven yüzdesi, kitap öneri chip'leri, hızlı seçenek butonları, otomatik kaydırma ve yönlendirme.
  - `/kurallar` (`RulesPage.tsx`): `Setting` tablosundaki 10 güncel iş kuralının kart görünümü.

## 6. Testler

| Alan | Dosya | Geçen test |
|---|---|---:|
| Katalog API (KT-1–KT-6, rezervasyon iptali, hizmet dışı detay) | `backend/katalog/tests/test_api.py` | 21 |
| Seed komutu | `backend/katalog/tests/test_seed.py` | 1 |
| Asistan API, kurallar, model durumu ve `download_models` (Zip Slip, token, TLS) | `backend/asistan/tests/test_asistan.py` | 10 |
| Asistan ML (veri üretimi, ayrım, eşik, rapidfuzz, predictor) | `ml/tests/test_assistant.py` | 5 |
| React ekranları (Vitest) | `frontend/src/pages/EnesPages.test.tsx` | 7 |

Benim modüllerime ait **32 backend**, **5 ML** ve **7 arayüz** testi (toplam 44) geçiyor. Projenin tamamında **263 backend**, **23 ML** ve **35 arayüz** testi hatasız geçiyor (20.12.2026).

Ek olarak `1280x800` çözünürlükte yapılan çok rollü canlı tarayıcı doğrulamasında (`http://127.0.0.1:5173`):
- **Admin:** `/modeller` (iki karşılaştırma tablosu da yatay taşmasız, 4 yazarlı `v1.1` metrikleri, panelden yeniden eğitim), `/katalog` (büyük harf Türkçe arama, filtreler, gerçek PNG kapak yükleme ve kaldırma, yazar/yayınevi/kategori ekle-düzenle-sil, kitabı olan yazarda `400` silme koruması ve sekme arası hata yalıtımı, hizmet dışı kitabı düzenlemede `200 OK`), `/kitap/11`, `/asistan` ve yüzen widget doğrulandı.
- **Üye (`uye1@kutuphane.test`):** personel sekmeleri ve düğmelerinin gizlenmesi, hizmet dışı kitabın `/katalog`'da görünmemesi ve `/kitap/11` adresinde `404` dönmesi, `/modeller` erişim engeli ve `/asistan`'da canlı kişiselleştirilmiş ödünç/ceza yanıtları (`%98` / `%97`) doğrulandı.

## 7. Plandan sapmalar, olumsuzluklar ve eksikler

1. **7.1 kategori eşik kuralı değiştirildi:** Bölüm 3'te anlatıldığı gibi raf etiketleri yüzünden eşik yalnızca tür etiketleri üzerinden hesaplanıyor.
2. **Sentetik eğitim – serbest test dağılım farkı:** Asistan şablonlardan üretilen 2.002 cümleyle eğitilip hiç görmediği 560 serbest cümleyle değerlendirildi. `musaitlik` ve `kitap_arama` arasındaki anlatım benzerliği bu iki niyette F1'i `~0.70` bandında tuttu; gerçek kullanıcı sorguları toplandıkça ince ayar için ek veri gerekecektir.
3. **Türkçe arama Python tarafında çalışıyor:** SQLite'ın ASCII dışı harflerde büyük/küçük harf duyarsızlığı desteklememesi nedeniyle arama `values_list` ile bellek içinde süzülüyor. 2.000 kitapta sorun çıkarmıyor; çok büyük kataloglarda PostgreSQL/FTS veya veritabanında ayrı normalize edilmiş arama sütunu daha uygun olur.
4. **Asistan modeli panelden yeniden eğitilmiyor:** Öneri raporunda (7.5) planlandığı gibi BERTurk eğitimi PyTorch/GPU gerektirdiğinden `/modeller` panelinden değil eğitim betiği ve GitHub Releases (`v1.1`) üzerinden güncelleniyor.
5. **Kapak görselleri yerel diskte tutuluyor:** `media/covers/` klasörü dağıtım ortamında kalıcı depolama gerektirir.
