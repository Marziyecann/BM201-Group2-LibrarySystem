# Milestone Raporu – Muhammed Taha Eren (23118080020)

Tarih: 29.11.2026 · Dal: `taha/oneri-modeli`

Öneri raporundaki iş bölümüne göre sorumluluklarım: Öneri sistemi (ML-1–ML-4), Ceza (C-1–C-4), Bildirim (B-1, B-2), öneri modelinin eğitimi ve değerlendirmesi, zamanlanmış komutlar. Toplam 10 özellik. Yol haritasına göre 2. hafta sonuna (29 Kasım) kadar bitmesi gerekenler P1 özelliklerim: **C-1, C-2, C-3, ML-1, ML-2** ve milestone çıktısı olarak **öneri modelinin karşılaştırma tablosu**. Aşağıda yapılanlar olumlu ve olumsuz sonuçlarıyla birlikte listelenmiştir.

## Özet

| Özellik | Öncelik | Planlanan hafta | Durum |
|---|---|---|---|
| C-1 Gecikme cezası ve birikmekte olan borç hesabı | P1 | 2 | Tamamlandı; ödünç modülüne (Güray) bağlanması bekleniyor |
| C-2 Ceza tahsilatı kaydı | P1 | 2 | Tamamlandı |
| C-3 Borç limitinde otomatik askıya alma ve ödünç engeli | P1 | 2 | Askıya alma tamamlandı; ödünç engeli Güray'ın `odunc_ver` kontrolüne bağlanacak |
| ML-1 "Sana önerilenler" (ALS) | P1 | 2 | Tamamlandı (backend) |
| ML-2 "Bu kitabı alanlar şunları da aldı" (item-kNN) | P1 | 2 | Tamamlandı (backend) |
| Öneri modeli karşılaştırma tablosu | Milestone | 2 | Tamamlandı (Bölüm 1.1) |
| C-4 Gerekçeli ceza iptali | P3 | 4 | Erken yapıldı (N-3 "bulundu" akışı da kullanacak) |
| ML-3, ML-4, B-1 | P2 | 3 | Planlandığı gibi başlanmadı (ML-3/ML-4'ün öneri tarafı hazır) |
| B-2 | P3 | 4 | Planlandığı gibi başlanmadı |

- İkinci haftanın 5 P1 özelliğinin beşi de backend tarafında yazıldı. 39 yeni test yazıldı (25 ceza, 6 öneri, 8 ML); projedeki 77 backend testinin ve 8 ML testinin hepsi geçiyor.
- **Ana sonuç:** Test kümesinde item-kNN en iyi model oldu (NDCG@10 0,102). ALS (0,087) popülerlik taban çizgisini (0,053) geçti, ancak item-kNN'i geçemedi.
- Eksikler: arayüz yok, ceza fonksiyonları henüz iade akışından çağrılmıyor, bildirim (Observer) yok. Ayrıntılar Bölüm 2'de.

## 1. Tamamlananlar

### 1.1 Öneri modeli karşılaştırması (milestone çıktısı)

Enes Tekneci'nin `prepare_data.py` ile hazırladığı alt küme kullanıldı: 3.000 üye, 50.361 ödünç. Bu ödünçlerde 1.985 farklı kitap geçiyor; 2.000 kitaplık alt kümenin 15 kitabı hiç ödünç alınmamış. Değerlendirme, öneri raporunun 7.5. bölümündeki gibi yapıldı:

1. **Ayırma:** Her üyenin ödünçleri kendi sırasına göre %70 eğitim, %10 doğrulama ve son %20 test olarak ayrıldı (35.253 / 5.072 / 10.036). Her üyenin doğrulama ve test kümesinde en az bir ödünç var.
2. **Hiperparametre araması:** Yalnızca doğrulama kümesinde yapıldı. ALS için 27 deneme yapıldı (gizli faktör 32/64/128, düzenlileştirme 0,1/1/10, α 5/20/40, 15 iterasyon), item-kNN için 5 deneme (komşu sayısı 10–200).
3. **Test:** Seçilen ayarlarla model eğitim+doğrulama verisinde yeniden eğitildi ve test kümesinde **bir kez** ölçüldü. Karar ölçütü NDCG@10'dur. Daha önce ödünç alınan kitaplar önerilmez.

**Test kümesi (tek ölçüm):**

| Model | Seçilen ayar | Precision@10 | Recall@10 | NDCG@10 | Katalog kapsaması |
|---|---|---|---|---|---|
| Popülerlik | – | 0,0220 | 0,0657 | 0,0534 | %1,2 |
| **Item-kNN** | k = 200 | **0,0448** | **0,1338** | **0,1019** | **%72,6** |
| ALS | f = 128, λ = 10, α = 20 | 0,0382 | 0,1154 | 0,0867 | %67,1 |

**Doğrulama kümesi (seçilen ayar):**

| Model | Precision@10 | Recall@10 | NDCG@10 | Katalog kapsaması |
|---|---|---|---|---|
| Popülerlik | 0,0136 | 0,0809 | 0,0483 | %1,2 |
| Item-kNN | 0,0310 | 0,1842 | 0,1138 | %77,9 |
| ALS | 0,0268 | 0,1596 | 0,0985 | %66,9 |

Yorum:
- İki model de popülerliği açıkça geçiyor: NDCG@10'da item-kNN %91, ALS %62 daha yüksek. Popülerlik herkese aynı 10 kitabı önerdiği için kataloğun yalnızca %1,2'sini kapsıyor; kişiselleştirilmiş modeller kataloğun üçte ikisinden fazlasını öneriyor.
- Doğrulama ve test sıralaması aynı (item-kNN > ALS > popülerlik). Ayar seçimi test kümesine bakılmadan yapıldı.
- Recall değerlerinin doğrulamada daha yüksek olması beklenen bir durum: doğrulama kümesinde üye başına ortalama 1,7 ödünç, testte 3,3 ödünç var.
- Tüm sonuçlar ve 32 denemenin her biri `ml/results/recommender_comparison.json` dosyasında; script `python ml/training/train_recommender.py` ile aynı sonuçları üretir (sabit seed).

### 1.2 Öneri modülü (P1: ML-1, ML-2)

Yeni `oneri` Django uygulaması: `ModelRun`, `Recommendation`, `SimilarBook` modelleri (ER diyagramındaki alanlar) ve migration'ı. Model kodu tek yerde, `ml/training/recommender.py` dosyasında; değerlendirme script'i ve uygulama aynı kodu kullanıyor.

| Özellik | Durum | Not |
|---|---|---|
| ML-1 "Sana önerilenler" | Tamam (backend) | `GET /api/oneri/`. Üye kendi listesini görür, personel `?member=` ile seçer. Yanıtta kullanılan strateji de döner. |
| ML-2 Benzer kitaplar | Tamam (backend) | `GET /api/oneri/benzer/<kitap>/`. Her kitap için birlikte ödünç alınma benzerliğine göre 10 kitap. |

- **Strategy + Factory (6.3):** `oneri_stratejisi_sec(uye)` üç stratejiden birini seçer. Üyenin gece hesaplanmış ALS önerisi varsa o kullanılır. Yoksa (ör. o gün kayıt olmuş üye) seçtiği türlerde son bir yılda en çok ödünç alınan kitaplar SQL ile anında hesaplanır. Tür tercihi de yoksa genel popülerlik kullanılır. Liste 10'dan kısa kalırsa popülerlikle tamamlanır.
- Her stratejide üyenin daha önce ödünç aldığı ve hizmet dışı bırakılmış kitaplar gösterilmez.
- **Gece komutu:** `python manage.py refresh_recommendations` ALS ve item-kNN'i Loan tablosundan eğitir. Ardından `Recommendation` ve `SimilarBook` tablolarını yeniden yazar, yeni `ModelRun` kayıtlarını (sürüm, ayarlar, veri boyutu) aktif yapar.
- **Gerçek veriyle denendi:** Seed verisi (3.000 üye, 50.361 ödünç) üzerinde komut 8,8 saniyede çalıştı, 30.000 öneri ve 19.847 benzer kitap kaydı yazdı. Örnek: The Kite Runner için ilk iki benzer kitap A Thousand Splendid Suns ve The Help.

### 1.3 Ceza modülü (P1: C-1, C-2, C-3; P3: C-4)

Yeni `ceza` Django uygulaması: `Fine` modeli (ER diyagramındaki alanlar) ve migration'ı. Türler Gecikme, Kayıp ve Hasar; durumlar Ödenmedi, Ödendi ve İptal.

| Özellik | Durum | Not |
|---|---|---|
| C-1 Gecikme cezası ve borç | Tamam | Günde 2 TL, ödünç başına en fazla 60 TL. Borç, ödenmemiş cezalar ile iade edilmemiş geciken ödünçlerde o güne kadar biriken cezanın toplamıdır (10.1). `GET /api/ceza/borc/` borcu bu iki kalemiyle ayrı ayrı gösterir. |
| C-2 Tahsilat | Tamam | `POST /api/ceza/<id>/tahsil/` (Admin, Kütüphaneci). Koşullu güncellemeyle yapıldığı için aynı ceza iki kez tahsil edilemez. |
| C-3 Otomatik askıya alma | Tamam | Borç 50 TL'ye ulaşınca üye "Borç" nedeniyle askıya alınır. Borç limitin altına inince yalnızca askı nedeni "Borç" ise otomatik aktifleşir; "Elle" askıya alınan üyeye dokunulmaz (10.4). |
| C-4 Gerekçeli iptal | Tamam | `POST /api/ceza/<id>/iptal/`. Yalnızca Admin yapabilir ve gerekçe zorunludur. Ödenmiş ceza iptal edilemez. |

- **Modüller arası arayüz (12.2):** Diğer modüller için şu fonksiyonlar hazır:
  - `ceza.services.gecikme_cezasi_olustur(odunc)`: iade transaction'ı içinde çağrılır. Gecikme yoksa ya da ceza zaten yazılmışsa bir şey yapmaz.
  - `ceza.services.uye_borcu(uye)`: ödünç vermenin 3. kontrolü için kullanılır.
  - `ceza.services.kayip_hasar_cezasi_olustur(odunc, tur)`: N-3 kayıp/hasar işlemleri (Marziye) için 200 TL'lik ayrı ceza kaydı yazar.
- **Gece komutu:** `python manage.py update_suspensions`. Kitabı iade etmeyen üyenin borcu her gün arttığı için limite ulaşan üyeleri bu komut askıya alır.
- **Veritabanı kısıtları:** Ödünç başına en fazla bir gecikme cezası olabilir (koşullu unique kısıt), tutar pozitif olmalıdır, ödendi durumundaki cezanın ödeme tarihi olmalıdır ve iptal edilen cezanın gerekçesi boş olamaz.
- **Kayıt seviyesinde yetki (11):** Üye yalnızca kendi cezalarını görür, başka bir üyenin cezasına erişirse 404 alır. Üye tahsilat ve iptal yapamaz (403). Fine tablosu Django admin panelinde salt okunurdur.

### 1.4 Testler

- **Ceza (25 test):** Gecikme tutarı sınır değerleri (−3, 0, 1, 10, 30 ve 45 gün; tavan 60 TL), cezanın yalnızca bir kez yazılması, borcun iki kalemi, ödenmiş ve iptal edilmiş cezanın borca girmemesi, limitte askıya alma ve ödeyince aktifleşme, elle askıya alınan üyenin aktifleşmemesi, gece komutu, kayıp bedeli, çift tahsilatın reddi, iptal kuralları, API yetkileri (üye/kütüphaneci/Admin, 404/403).
- **Öneri (6 test):** Gece komutunun tabloları yazması ve sürümü artırması, üç stratejinin seçimi, ödünç alınan ve hizmet dışı kitabın gösterilmemesi, API yetkileri.
- **ML (8 test):** Precision, recall, NDCG ve kapsama metrikleri sonucu elle hesaplanmış örneklerle test edildi (öneri raporu 14). Ayrıca %70/10/20 ayırma ve küçük bir veride ALS ile item-kNN'in birlikte alınan kitabı önermesi test edildi.

## 2. Olumsuz sonuçlar ve sorunlar

1. **ALS, item-kNN'i geçemedi.** Öneri raporunda ALS ana model olarak seçilmişti. Bu alt kümede (2.000 kitap, üye başına ortalama 16,8 ödünç) item-kNN hem doğrulamada hem testte daha iyi çıktı. Öneri raporu 7.6'da bu olasılığı öngörmüştü; sonucu olduğu gibi raporluyorum. "Sana önerilenler" listesinin item-kNN'e geçirilmesi 3. haftada ekip olarak karar verilecek bir konu.
2. **İki modelin en iyi ayarı arama aralığının sınırında çıktı.** ALS'de en yüksek düzenlileştirme (λ = 10), item-kNN'de en büyük komşu sayısı (k = 200) seçildi. Aralık genişletilirse doğrulama sonucu iyileşebilir. Bu arama yalnızca doğrulama kümesiyle yapılacak; test kümesi bir kez kullanıldığı için tekrar kullanılmayacak.
3. **`implicit` kütüphanesi kullanılamadı.** Eğitim bilgisayarında (Windows 11) `implicit`'in derlenmiş dosyası Windows Uygulama Denetimi (Smart App Control) tarafından engellendi ("Uygulama Denetimi ilkesi bu dosyayı engelledi"). ALS, Hu, Koren ve Volinsky (2008) makalesindeki güncelleme formülleriyle numpy kullanılarak yazıldı ve küçük bir örnekte doğru kitabı önerdiği test edildi. Bu yüzden `backend/requirements.txt` dosyasına `implicit` yerine numpy, scipy ve pandas eklendi; öneri raporundaki teknoloji tablosu final raporunda güncellenmeli.
4. **Çok iş parçacıklı hesaplama eğitimi yavaşlattı.** İlk denemede 32 denemelik arama 15 dakikada bitmedi. Küçük matris işlemlerinde numpy'nin çok iş parçacıklı BLAS'ı birbirini bekliyordu. Tek iş parçacığına sabitlenince bir ALS denemesi 2–8 saniyeye indi ve aramanın tamamı birkaç dakikada bitti.
5. **Ceza henüz iade akışından çağrılmıyor.** Güray Demirci'nin ödünç ve iade servisi (PR #7) henüz main'de değil. Onun kodunda ceza için iki yer işaretli (`uye_borcu` ve `gecikme_cezasi_olustur`); fonksiyon adları ve imzaları bilinçli olarak onunkiyle aynı tutuldu. İki PR birleştikten sonra bu iki yer `ceza.services`'e bağlanmalı ve iade → ceza → rezervasyon akışı için ortak bir entegrasyon testi yazılmalı (Risk tablosu, 15).
6. **Bildirim ve olay yayıncısı (Observer) yok.** B-1 3. haftanın işi. Bu yüzden ödünç alınan kitap öneri tablosundan henüz olay üzerinden silinmiyor; bunun yerine öneriler okunurken ödünç alınmış kitaplar filtreleniyor. Abone fonksiyonu (`odunc_alinan_kitabi_cikar`) hazır. Ayrılan nüsha ve askıya alma bildirimleri de yok.
7. **Gece komutu her gece yeniden eğitiyor.** Öneri raporu 7.5'te modeller haftada bir eğitilecek, gece yalnızca aktif modelle öneri hesaplanacaktı. Şu an model dosyası kaydedilmediği için `refresh_recommendations` her çalıştığında modeli yeniden eğitiyor (gerçek veride 9 saniye). Haftalık `retrain` komutu, model dosyasının `ml/artifacts`'a kaydedilmesi ve doğrulama kümesinde eski modelle karşılaştırma 3. haftada yapılacak.
8. **Kural değerleri sabit.** 2 TL, 60 TL, 50 TL ve 200 TL değerleri şimdilik kodda sabit. Setting tablosu (Y-1, Marziye) gelince oradan okunacak.
9. **Audit log'a yazılmıyor.** Ceza tahsilatı, iptali ve askıya alma audit log'a (Y-2, Marziye) yazılmalı; kodda yerleri işaretlendi.
10. **Seed verisinde ceza yok.** Seed ödünçlerinin tamamı zamanında iade edilmiş kapanmış kayıtlar olduğundan veritabanında hiç ceza oluşmuyor. Demo için gecikmiş ödünçler 4. haftada demo hesaplarına eklenmeli.
11. **"Tüm puanlar etkileşim sayılır" alternatifi eğitilmedi.** Öneri raporu 7.6'da 4 ve üzeri puanlar yerine tüm puanların ödünç sayıldığı alternatif de karşılaştırılacaktı; 3. haftaya kaldı.
12. **Python sürümü.** Proje Python 3.12'yi hedefliyor; eğitim bilgisayarında 3.13 kurulu. Testler 3.13'te geçti, ama CI kurulunca 3.12'de de denenmeli.
13. **Arayüz yapılmadı.** React iskeleti Güray'ın PR #7'sinde. Öneri listeleri ve üye ceza ekranları 3. haftada yapılacak.

## 3. Sonraki adımlar (3. hafta)

- Güray'ın PR #7'si birleşince ceza fonksiyonlarının ödünç ve iade servislerine bağlanması ve iade akışı entegrasyon testi
- ML-3 tür tercihi: ilk girişte en az üç kategori seçimi (öneri tarafındaki tür stratejisi hazır)
- ML-4 "Yeni gelenler": tercih edilen türlerde son 30 günde eklenen kitaplar
- B-1 uygulama içi bildirim ve servis katmanındaki olay yayıncısı (Observer): "ödünç verildi", "nüsha ayrıldı", "askıya alındı"
- Haftalık `retrain` komutu, model dosyasının kaydı ve aktif modelle karşılaştırma (7.5 adım 5); ML-6 paneli (Enes) bu kayıtları kullanacak
- ALS ve item-kNN için arama aralığının genişletilmesi (yalnızca doğrulama) ve "tüm puanlar" alternatifi
- Öneri ve ceza React ekranları
