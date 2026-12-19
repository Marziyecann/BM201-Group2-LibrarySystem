# Final Raporu Bölümü – Muhammed Taha Eren (23118080020)

Sorumluluklarım ceza (C-1–C-4), bildirim (B-1, B-2), öneri sistemi (ML-1–ML-4), öneri modelinin eğitimi ve zamanlanmış komutlardı. On özelliğin hepsi tamamlandı.

Milestone raporunda (29 Kasım) eksik kalanlar arayüz, bildirim, haftalık eğitim, ayarlar/audit log bağlantısı ve iki ek model deneyiydi. Bu bölüm ağırlıklı olarak o tarihten sonrasını anlatıyor.

## 1. Özelliklerin durumu

| Özellik | Öncelik | Durum | Milestone'dan sonra ne değişti |
|---|---|---|---|
| C-1 Gecikme cezası ve borç | P1 | Tamam | İade akışına bağlandı, ücretler Ayarlar ekranından okunuyor |
| C-2 Tahsilat | P1 | Tamam | Ekranı yapıldı, audit log'a yazılıyor |
| C-3 Borç limitinde askı | P1 | Tamam | Üyeye bildirim gidiyor, askı audit log'a yazılıyor |
| C-4 Gerekçeli iptal | P3 | Tamam | Ekranı yapıldı, audit log'a yazılıyor |
| B-1 Uygulama içi bildirim | P2 | Tamam | Yeni yapıldı. "Rezervasyonunuz hazır" bildirimi rezervasyon tarafındaki çağrıyı bekliyor (Bölüm 5) |
| B-2 E-posta | P3 | Tamam | Yeni yapıldı |
| ML-1 "Sana önerilenler" | P1 | Tamam | Ekranı yapıldı, ödünç alınan kitap listeden hemen çıkıyor |
| ML-2 Benzer kitaplar | P1 | Tamam | Gece, kayıtlı modelden hesaplanıyor |
| ML-3 Tür tercihi | P2 | Tamam | Yeni yapıldı |
| ML-4 Yeni gelenler | P2 | Tamam | Yeni yapıldı |

## 2. Ceza ve bildirim

Gecikme cezası günde 2 TL, ödünç başına en fazla 60 TL. Üyenin borcu iki parçadan oluşuyor: ödenmemiş cezalar ve henüz iade etmediği kitaplarda o güne kadar biriken gecikme. Borç 50 TL'ye ulaşınca üye askıya alınıyor, borç ödenince kendiliğinden açılıyor. Kütüphanecinin elle askıya aldığı üyeye bu kural dokunmuyor. Bu tutarlar artık kodda sabit değil, Ayarlar ekranından değiştirilebiliyor.

Bildirimlerde 6.3'teki Observer desenini kullandım. Ödünç servisi bildirim göndermeyi bilmiyor, yalnızca "ödünç verildi" olayını yayınlıyor. Bu olaya iki abone var: biri üyeye bildirim yazıyor, diğeri kitabı öneri listesinden çıkarıyor. Aboneler veritabanı işlemi tamamlandıktan sonra çalışıyor. Böylece geri alınan bir ödünç için bildirim gitmiyor, bildirimdeki bir hata da ödüncü bozmuyor.

Her bildirim e-posta olarak da gönderiliyor. Öneri raporunda (8.3) belirtildiği gibi gerçek e-posta gitmiyor, ileti sunucu terminaline yazılıyor.

## 3. Öneri sistemi

### 3.1 Kullanıcı tarafı

Öneriler sayfasında üç bölüm var: tür tercihleri, "Sana önerilenler" ve "Yeni gelenler". Hangi listenin gösterileceği üyenin durumuna göre seçiliyor:

1. Ödünç geçmişi olan üye, gece hesaplanan ALS listesini görür.
2. Geçmişi olmayan ama tür seçmiş üye, o türlerde son bir yılda en çok ödünç alınan kitapları görür.
3. İkisi de yoksa genel popülerlik listesi gösterilir.

Sayfada listenin neye göre hazırlandığı da yazıyor.

### 3.2 Model karşılaştırması

Test kümesi 29 Kasım'da bir kez kullanıldı, sonrasında tekrar ölçüm yapılmadı.

| Model | Precision@10 | Recall@10 | NDCG@10 | Katalog kapsaması |
|---|---|---|---|---|
| Popülerlik | 0,0220 | 0,0657 | 0,0534 | %1,2 |
| Item-kNN (k = 200) | 0,0448 | 0,1338 | 0,1019 | %72,6 |
| ALS (f = 128, λ = 10, α = 20) | 0,0382 | 0,1154 | 0,0867 | %67,1 |

Ana model olarak seçtiğimiz ALS popülerliği geçti ama item-kNN'in gerisinde kaldı.

### 3.3 Ek deneyler

Milestone'da iki iş açık kalmıştı. İkisini de yalnızca doğrulama kümesinde yaptım (`ml/training/recommender_experiments.py`).

**Arama aralığının genişletilmesi.** İlk aramada her iki modelin en iyi ayarı aralığın sınırında çıkmıştı.

| Model | Ayar | Doğrulama NDCG@10 | Katalog kapsaması |
|---|---|---|---|
| Item-kNN | k = 200 (kullanılan) | 0,1138 | %77,9 |
| Item-kNN | k = 500 (en iyi) | 0,1151 | %73,7 |
| ALS | f = 128, λ = 10, α = 20 (kullanılan) | 0,0985 | %66,9 |
| ALS | f = 256, λ = 30, α = 20 (en iyi) | 0,1109 | %68,1 |

- Item-kNN'de fark çok küçük (%1,2).
- ALS'de iyileşme belirgin (%12,6), yani ilk arama ALS için dar kalmış. Buna rağmen en iyi ALS, item-kNN'i geçemedi.
- ALS'nin en iyi faktör sayısı (256) yine aralığın sınırında. Daha büyük değerler denenmedi.
- λ çok büyüyünce (300) model popülerliğe yaklaşıyor ve kapsama %1,6–6,1'e düşüyor.

Uygulamadaki ayarları değiştirmedim. Yukarıdaki test tablosu eski ayarlara ait ve plana göre (7.5) test kümesi yalnızca bir kez kullanılıyor. Yeni ALS ayarının testteki başarısı bu yüzden bilinmiyor.

**Tüm puanların ödünç sayılması (7.6).** Normalde yalnızca 4 ve üzeri puanlar ödünç kabul ediliyor. Bu deneyde eğitim verisine, her üyenin doğrulama döneminden önce verdiği 13.024 düşük puan da eklendi.

| Model | Yalnızca 4+ puan | Tüm puanlar | Fark |
|---|---|---|---|
| Popülerlik | 0,0483 | 0,0494 | +%2,4 |
| Item-kNN | 0,1138 | 0,1139 | +%0,1 |
| ALS | 0,0985 | 0,1004 | +%2,0 |

Kazanç küçük. Bir kısmı da modelin daha iyi öğrenmesinden değil, düşük puan verilmiş kitapların "zaten okundu" diye aday listesinden çıkmasından gelebilir. Bu kitaplar aday listesinde bırakılınca üç modelin sonucu da düşüyor. Bu nedenle 4 ve üzeri kuralını değiştirmedim.

### 3.4 Haftalık eğitim ve gece hesabı

- **Her hafta (`retrain`):** ALS ve item-kNN güncel ödünçlerle yeniden eğitiliyor. Yeni model, aktif modelle aynı doğrulama kümesinde karşılaştırılıyor ve en az onun kadar iyiyse aktif oluyor. 50.361 ödünçle yaklaşık 20 saniye sürüyor.
- **Her gece (`gece_isleri`):** Askı durumları güncelleniyor, süresi dolan rezervasyonlar kapatılıyor, öneriler aktif modelle yeniden hesaplanıyor. Biri hata verirse diğerleri yine çalışıyor.

Karşılaştırmanın adil olması için her sürümden iki dosya saklanıyor. Biri yalnızca eğitim kısmıyla eğitiliyor ve karşılaştırmada kullanılıyor. Diğeri tüm ödünçlerle eğitiliyor ve önerileri üretiyor. Tek dosya olsaydı aktif model doğrulama verisini önceden görmüş olurdu.

Komutları Windows Görev Zamanlayıcı'ya `scripts/zamanlayici_kur.ps1` ekliyor.

## 4. Testler

| Alan | Geçen test |
|---|---|
| Ceza, bildirim, öneri (backend) | 71 |
| Öneri modeli, deneyler ve asistan (ML, Enes ile ortak klasör) | 23 |
| Ceza, öneri ve bildirim ekranları (Vitest) | 10 |

Ceza, bildirim ve öneri uygulamalarının toplam satır kapsamı %99, servis dosyaları %99–100 (test dosyaları toplama dahil; hedef servislerde %70'ti). Projenin tamamında 247 backend ve 33 arayüz testi geçiyor.

## 5. Plandan sapmalar ve eksikler

- **`implicit` yerine numpy:** Kütüphanenin derlenmiş dosyası eğitim bilgisayarında Windows tarafından engellendi. ALS'yi makaledeki formüllerle numpy ile yazdım.
- **Ana model hâlâ ALS:** Item-kNN daha iyi sonuç verdiği halde "Sana önerilenler" listesi ALS ile üretiliyor. Ölçtüğümüz sonuca göre item-kNN'e geçmek daha doğru olur.
- **Tür tercihi ilk girişte sorulmuyor:** Plan 7.3'te ilk giriş adımıydı. Şu an Öneriler sayfasında, yeterli tür seçilmemişse açık gelen bir kart olarak duruyor.
- **Yeni gelenler ana sayfada değil:** Öneriler sayfasında gösteriliyor.
- **"Rezervasyonunuz hazır" bildirimi:** Bildirim tarafı hazır ve test edildi, ancak rezervasyon servisi "nüsha ayrıldı" olayını henüz yayınlamıyor.
- **Veri sınırları:** Ödünç tarihleri yapay, sonuçlar 2.000 kitap ve 3.000 üyelik alt kümeye ait. Deneyler tek bir veri ayırmasıyla yapıldı, küçük farklar rastlantı olabilir.
