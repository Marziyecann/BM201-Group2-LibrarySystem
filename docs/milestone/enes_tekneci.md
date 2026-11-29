# Milestone Raporu – Enes Tekneci (23118080705)

Tarih: 29.11.2026 · Dal: `feature/enes-katalog-seed`

Öneri raporundaki iş bölümüne göre sorumluluklarım: çekirdek modeller (Book, Copy, Member), Katalog modülü (KT-1–KT-6), veri seti hazırlığı, kategori eşlemesi ve seed, asistan (ML-5) ve model durumu paneli (ML-6). Yol haritasına göre 2. hafta sonuna kadar bitmesi gerekenler aşağıda, sonuçlarıyla birlikte listelenmiştir.

## 1. Tamamlananlar

### 1.1 Backend iskeleti ve çekirdek modeller
- Depoda bu tarihe kadar yalnızca README vardı. Katalog ve seed işlerimin çalışabilmesi için `backend/` altında Django 5.2 + DRF projesini kurdum. Ayarlar öneri raporuna göre yapıldı: SQLite `transaction_mode = IMMEDIATE` (10.6), oturum tabanlı kimlik doğrulama, sayfalama, Türkçe dil ve İstanbul saat dilimi.
- `katalog` uygulaması: `Book`, `Author`, `Publisher`, `Category`, `Copy` ve ara tablolar (BookAuthor, BookCategory). `uyelik` uygulaması: `Member` ve MemberCategory. Alanlar ER diyagramıyla aynıdır. Migration'lar eklendi.
- Kararlar:
  - Seed edilen kitap ve üyelerin `id` değeri goodbooks-10k'daki `book_id` / `user_id` ile aynıdır. Öneri modeli çıktıları (Recommendation, SimilarBook) ek bir eşleme tablosu gerekmeden uygulamaya yazılabilir.
  - `Book.created_at` otomatik değil, seed tarafından verilir. Böylece seed kitapları "yeni gelenler" listesinde görünmez (7.1).
  - Nüsha durumu Django admin panelinde değiştirilemez (11).

### 1.2 Katalog modülü (P1: KT-1, KT-2, KT-3)
| Özellik | Durum | Not |
|---|---|---|
| KT-1 Kitap ekleme, düzenleme, hizmet dışı bırakma | Tamam | `DELETE` kitabı silmez, `is_active=False` yapar. Üyeler hizmet dışı kitapları görmez; personel `?include_inactive=1` ile görür. ISBN 10/13 hane doğrulaması var, tireli giriş kabul edilir. |
| KT-2 Yazar ve yayınevi yönetimi | Tamam | Kitabı olan yazar veya yayınevi silinemez (400 döner). |
| KT-3 Katalog arama | Tamam | Başlık, Türkçe başlık, yazar adı ve ISBN ile arama (`?search=`). Her kitapta müsait nüsha sayısı da döner. |

Yetki: okuma giriş yapmış herkese, yazma Admin ve Kütüphaneci gruplarına açık.

Testler (`pytest`, 10 test, hepsi geçiyor): anonim erişimin reddi, üyenin yazamaması, kütüphanecinin kitap eklemesi ve doğrulama hataları, dört alanda arama, hizmet dışı bırakma, kitabı olan yazarın silinememesi, seed komutu.

### 1.3 Veri hazırlığı (`ml/training/prepare_data.py`)
Öneri raporundaki 7.1 adımları uygulandı. Sabit seed (42) kullanıldığı için her çalıştırmada aynı çıktı oluşur.

| Adım | Sonuç |
|---|---|
| Alt küme | 10 popülerlik diliminden 200'er kitap, toplam **2.000 kitap** |
| Üyeler | Bu kitaplarda en az 10 olumlu puanı olan kullanıcılardan **3.000 üye** |
| Ödünçler | Olumlu puanlardan **50.361 kapanmış ödünç** (üye başına ortalama 16,8, en az 10, en fazla 44). Tarihler her üyenin kendi sırası korunarak son iki yıla eşit aralıklarla yayıldı; bir üyenin ödünçleri hiç üst üste binmiyor (aynı anda en fazla 1 açık ödünç). |
| Nüshalar | Popülerliğe göre 3 / 2 / 1 nüsha; aynı anda açık ödünç sayısı bunu aşan kitaplarda nüsha sayısı ödünçleri karşılayacak kadar artırıldı. Toplam **4.784 nüsha** |
| Kategoriler | 155 etiket elle 13 kategoriye eşlendi (`ml/data/category_tags.csv`) |
| Üye tercihleri | Her üyeye en çok okuduğu 3 kategori atandı |

Kategori dağılımı (bir kitap en fazla 3 kategoride olabilir):

| Kategori | Kitap | Kategori | Kitap |
|---|---|---|---|
| Genel Kurgu | 659 | Klasik | 332 |
| Fantastik | 560 | Tarihi Kurgu | 330 |
| Romantik | 517 | Bilim Kurgu | 255 |
| Genç Yetişkin | 490 | Korku | 235 |
| Kurgu Dışı | 442 | Çocuk | 232 |
| Polisiye ve Gerilim | 431 | Çizgi Roman | 77 |
| | | Şiir | 28 |

### 1.4 Seed komutu (`python manage.py seed_demo`)
- İşlenmiş veriden 2.000 kitap, 1.815 yazar, 13 kategori, 4.784 nüsha (KB000001… barkodlu) ve 3.000 üye yüklenir. Admin, Kütüphaneci ve Üye grupları oluşturulur.
- Üyelerin ad, e-posta ve telefon bilgileri Faker (tr_TR) ile üretilir. Seed üyelerinin giriş hesabı yoktur (7.1, 8).
- Veritabanında kitap varsa komut durur; `--reset` ile yeniden yüklenir. Yükleme tek transaction içinde yapılır ve yaklaşık 1 saniye sürer.

### 1.5 Türkçe başlıklar (7.2)
Alt kümede en çok ödünç alınan kitapların Türkçe başlıkları `ml/data/turkish_titles.csv` dosyasına girildi ve seed sırasında `turkish_title` alanına yazılıyor. Örneğin "uçurtma" araması The Kite Runner'ı buluyor.

Emin olunmayan 13 başlık yayınevi ve kitapçı sitelerinden (Kitapyurdu, İş Kültür, YKY, 1000Kitap) tek tek kontrol edildi:
- 9 başlık düzeltildi. Örnekler: The Curious Incident of the Dog in the Night-Time → *Süper İyi Günler*, Holes → *Çukurlar*, Into Thin Air → *Everest Günlüğü*.
- A Light in the Attic ve A Walk in the Woods kitaplarının Türkçe baskısı bulunamadı. Bu iki kitap listeden çıkarıldı. Yerlerine sıradaki iki kitap eklendi: *Marley ve Ben* ve *Vakıf*.
- Sonuçta 50 kitabın Türkçe başlığı doğrulanmış olarak girildi.

### 1.6 Asistan verisi (ML-5 hazırlığı)
- 7 niyet tanımlandı: kitap arama, müsaitlik, öneri, ödünç durumu, ceza sorgulama, kurallar, kapsam dışı. Her niyetin yönlendireceği sayfa ve kullandığı slotlar `ml/assistant/intents.md` dosyasında.
- `templates.csv`: niyet başına 30, toplam 210 şablon (`{kitap}`, `{yazar}` yuvalarıyla). Türkçe eklerin her başlıkla çalışması için yuvaya kesme işaretiyle ek getirilmedi ("{kitap} kitabı" gibi kalıplar kullanıldı).
- `sentences_enes.csv`: doğrulama/test kümesindeki payım olan niyet başına 20, toplam 140 serbest cümle. Bunlara Türkçe karakter kullanılmamış ve yazım hatalı cümleler ile iki niyet arasında kalan zor örnekler de dahil.
- `check_data.py`: niyet adlarını, sayıları, tekrarları ve test cümlelerinin şablonlarla birebir örtüşmemesini kontrol ediyor. İlk çalıştırmada bir cümle bir şablonla örtüştü ve değiştirildi.

## 2. Olumsuz sonuçlar ve sorunlar

1. **Öneri raporundaki kategori kuralı çalışmadı ve değiştirildi.** Raporun 7.1. bölümündeki kurala göre bir kitap, bir kategorinin etiketleri kitabın *en çok kullanılan etiketinin* en az %10'u kadar kullanılmışsa o kategoriye atanıyordu. Ancak goodbooks-10k'daki etiketler kullanıcıların raf adlarıdır ve neredeyse her kitapta en çok kullanılan etiket `to-read` (okunacak) çıkıyor. Bu sayı çok büyük olduğu için tür etiketleri eşiği geçemiyor ve kitap Genel Kurgu'ya düşüyor.
   - Örnek: *Band of Brothers* bir savaş tarihi kitabıdır. `to-read` etiketi 42.984 kez, `history` 1.870 kez, `non-fiction` 1.020 kez kullanılmış. Eşik 4.298 olunca Kurgu Dışı (3.395) ve Tarihi Kurgu (1.203) eşiği geçemedi, kitap Genel Kurgu oldu.
   - Sonuç: 2.000 kitabın 886'sında (%44) Genel Kurgu kategorisi oluştu. Bu, tür tercihine göre öneriyi (ML-3) ve "yeni gelenler" listesini (ML-4) bozacaktı.
   - Çözüm: `to-read`, `favorites`, `owned` gibi raf etiketleri eşik hesabına katılmadı. Eşik yalnızca tür etiketlerinin en çok kullanılanına göre hesaplanıyor. Kuralın geri kalanı aynı kaldı: %10 eşiği, en fazla 3 kategori ve hiç eşleşme yoksa Genel Kurgu.
   - Yeni kuralla *Band of Brothers* Kurgu Dışı ve Tarihi Kurgu kategorilerine atandı. Yalnızca Genel Kurgu'da kalan kitap sayısı 7'ye düştü.
   - Final raporunda 7.1. bölümdeki tanım "en çok kullanılan tür etiketi" olarak güncellenmelidir.
2. **Şiir (28) ve Çizgi Roman (77) kategorileri küçük kaldı.** Bu kategorilerde öneri yapmak ve tür tercihine göre öneri (ML-3) vermek zor olabilir.
3. **Ödünç kayıtları veritabanına henüz yüklenmedi.** Loan modeli Ödünç ve iade modülünün (Güray Demirci) parçası ve henüz depoda yok. Veri tarafı hazır: `loans.csv` dosyasında 50.361 kapanmış ödünç var ve her ödünç bir nüshaya atanmış durumda (`copy_no`). Aynı nüshada tarih çakışması yok; `prepare_data.py` bunu dosyaları yazmadan önce kontrol ediyor. Seed komutu bu adımda Güray'ın modelini beklediğini hem kodda hem çıktısında belirtiyor. Model gelince ödünçler doğrudan yüklenecek.
4. **Türkçe büyük/küçük harf araması eksik.** SQLite büyük/küçük harf duyarsız aramayı yalnızca ASCII karakterlerde yapıyor. "Uçurtma" ve "uçurtma" bulunuyor ama "UÇURTMA" bulunmuyor. Demo için yeterli, ileride normalize edilmiş bir arama alanı eklenebilir.
5. **Yetki sınıfı geçici.** Rol bazlı yetki (K-2, Güray) henüz yok. Katalogda grup adına bakan basit bir yetki sınıfı kullanıldı. K-2 gelince onunla değiştirilecek.
6. **Katalog arayüzü (React) yapılmadı.** React iskeleti henüz depoda olmadığı için katalog ekranları 3. haftaya kaldı. Backend API hazır.
7. **Hizmet dışı bırakma audit log'a yazılmıyor.** Audit log modülü (Y, Marziye) gelince bağlanacak.
8. **Seed ödünç tarihleri tek güne yığılıyordu (ekip içi geri bildirimle bulundu, düzeltildi).** İlk sürümde tarihler dosya sırasına göre tüm ödünçlere birlikte dağıtılıyordu (günde yaklaşık 69 ödünç). `ratings.csv`'de bir kullanıcının puanları art arda durduğu için 3.000 üyenin 2.132'si tek günde 5'ten fazla kitap almış görünüyordu; en kötü örnekte bir üye tek günde 40 kitap almıştı ve bir üyede aynı anda 44 açık ödünç vardı. Kural en fazla 5 aktif ödünç olduğu için bu, üyenin ödünç geçmişi ekranında tutarsız görünecekti. Çözüm: tarihler artık her üyenin kendi ödünç sırası korunarak, üyeye özgü rastgele bir başlangıçtan bugüne yayılıyor. Ödünçler eşit aralıklarla yayıldığı için iki ödünç arası en az 16 gün ve bir üyenin ödünçleri hiç üst üste binmiyor (aynı anda en fazla 1 açık ödünç). `prepare_data.py` bir üyenin ödünçleri çakışırsa ya da sırası bozulursa hata veriyor. Öneri modeli için önemli olan üye içi sıra değişmedi.
9. **Popüler kitaplarda nüsha sayısı ödünçlere yetmiyordu (kod incelemesinde bulundu, düzeltildi).** Nüsha sayısı yalnızca popülerlik dilimine göre (3 / 2 / 1) veriliyordu ve ödünç tarihlerine bakılmıyordu. 2.000 kitabın 821'inde aynı anda açık ödünç sayısı nüsha sayısını aşıyordu; en kötü örnekte 3 nüshalı bir kitapta aynı anda 23 açık ödünç vardı. 17 kitapta ise iki yıldaki toplam ödünç günü, tüm nüshaların karşılayabileceğinin üstündeydi (Harry Potter ve Ateş Kadehi'nde yaklaşık 3 katı). Yani ödünçleri nüshalara çakışmasız dağıtmak imkânsızdı. Çözüm: `prepare_data.py` her ödünçü tarih sırasıyla o gün boş olan ilk nüshaya atıyor ve kitabın nüsha sayısını en az aynı anda açık ödünç sayısı kadar yapıyor. Toplam nüsha 3.400'den 4.784'e çıktı.
10. **Planlanan sıra tutmadı.** İlk hafta için planlanan ortak iskelet depoda yoktu. Katalog ve seed işleri bu yüzden gecikti ve iskeleti ben kurmak zorunda kaldım.

## 3. Sonraki adımlar (3. hafta)
- Asistan: şablonlardan yaklaşık 2.000 eğitim cümlesi üretmek, diğer üç üyenin test cümlelerini toplamak, TF-IDF + Lojistik Regresyon ve BERTurk modellerini eğitmek, güven eşiğini seçmek, ONNX'e aktarmak (ML-5).
- Model durumu paneli (ML-6) ve KT-4 kategori yönetimi.
- Loan modeli gelince ödünçlerin seed'e eklenmesi.
- Katalog React ekranları.
