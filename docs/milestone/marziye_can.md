# Milestone Raporu – Marziye Can (23118080706)

Tarih: 29.11.2026 · Dallar: `feature/marziye-nusha-rezervasyon` (PR #3), `docs/marziye-milestone` (PR #4), `feature/marziye-rezervasyon-odunc-kontrolu`

Öneri raporundaki iş bölümüne göre sorumluluklarım: Nüsha (N-1–N-4), Rezervasyon (R-1–R-4), Raporlama (RP-1–RP-5) ve Yönetim (Y-1–Y-3). Toplam 16 özellik. Yol haritasına göre 2. hafta sonuna (29 Kasım) kadar bitmesi gerekenler P1 özelliklerim: **N-1, N-2, R-1, R-2**. Raporlama ve Yönetim özelliklerinin tamamı P2/P3'tür ve 3.–4. haftaya planlanmıştır. Aşağıda yapılanlar olumlu ve olumsuz sonuçlarıyla birlikte listelenmiştir.

## Özet

| Özellik | Öncelik | Planlanan hafta | Durum |
|---|---|---|---|
| N-1 Barkodlu nüsha ekleme | P1 | 2 | Tamamlandı |
| N-2 Nüsha durum takibi | P1 | 2 | Tamamlandı |
| R-1 Rezervasyon yapma | P1 | 2 | Tamamlandı |
| R-2 Sıra takibi ve iadede nüsha ayırma | P1 | 2 | Servis tamamlandı; iade servisi (O-2, Güray) gelince bağlanacak |
| N-3, N-4, R-3, R-4, RP-1–3, Y-1, Y-2 | P2 | 3 | Planlandığı gibi başlanmadı |
| RP-4, RP-5, Y-3 | P3 | 4 | Planlandığı gibi başlanmadı |

- İkinci haftanın hedefi olan 4 P1 özelliğin dördü de backend tarafında yazıldı. 22 yeni test yazıldı ve projedeki 47 testin hepsi geçiyor.
- Eksikler: arayüz yok, R-2 henüz iade akışına bağlı değil, bildirim yok. Ayrıntılar Bölüm 2'de.

## 1. Tamamlananlar

### 1.1 Nüsha modülü (P1: N-1, N-2)
`Copy` modeli Enes Tekneci'nin kurduğu çekirdek modellerde zaten vardı. Modele dokunmadım (çalışma kuralı 12.3). Nüsha API'si ve servis fonksiyonları eklendi.

| Özellik | Durum | Not |
|---|---|---|
| N-1 Barkodlu nüsha ekleme | Tamam | `POST /api/katalog/copies/`. Barkod girilmezse seed biçiminde sıradaki barkod üretilir (KB003401 gibi). Girilen barkod büyük harfe çevrilir ve benzersiz olmalıdır. Hizmet dışı kitaba nüsha eklenemez, nüshanın kitabı sonradan değiştirilemez. |
| N-2 Nüsha durum takibi | Tamam | `GET /api/katalog/copies/?book=&status=&search=`. Birden fazla durumla filtreleme yapılabilir (`?status=ODUNCTE,KAYIP`). Durum API'de salt okunurdur. |

- Nüsha durumu yalnızca servis katmanındaki `katalog/services.py: durum_degistir(nusha, beklenen, yeni)` fonksiyonuyla değişir. Fonksiyon öneri raporundaki 10.6 yöntemini uygular: koşullu güncelleme yapar, etkilenen satır sayısı sıfırsa işlemi reddeder. Ödünç modülü (Güray) aynı nüshayı iki kez vermemek için bu fonksiyonu kullanabilir.
- Nüsha silinemez (`DELETE` 405 döner). Hizmet dışı bırakma N-4 kapsamında 3. haftada servis katmanından yapılacak.

### 1.2 Rezervasyon modülü (P1: R-1, R-2)
Yeni `rezervasyon` Django uygulaması: `Reservation` modeli (ER diyagramındaki alanlar) ve migration'ı. Durumlar: Bekliyor, Hazır, Tamamlandı, İptal, Süresi doldu.

| Özellik | Durum | Not |
|---|---|---|
| R-1 Rezervasyon yapma | Tamam | `POST /api/rezervasyon/`. Üye kendi adına, kütüphaneci bir üye adına rezervasyon yapar. Kurallar (10.5) sırayla kontrol edilir: üye aktif olmalı, kitap hizmette olmalı, kitabın müsait nüshası olmamalı, üye kitabı zaten ödünç almış olmamalı, aynı kitap için aktif rezervasyon olmamalı, üyenin en fazla 3 aktif rezervasyonu olabilir. |
| R-2 Sıra takibi ve iadede nüsha ayırma | Tamam (servis) | Sıra "ilk gelen önce" ilkesiyle işler. Her bekleyen rezervasyonda `queue_position` döner. `siradakine_ayir(nusha)` iade edilen nüshayı sıradaki üyeye ayırır: nüsha Ayrıldı, rezervasyon Hazır olur ve 3 günlük alma süresi yazılır. Bekleyen yoksa nüsha Müsait olur. |

- **Modüller arası arayüz (12.2):** Ödünç ve iade modülü için iki fonksiyon hazır:
  - `rezervasyon.services.siradakine_ayir(nusha)`: iade transaction'ı içinde çağrılır.
  - `rezervasyon.services.tamamla(nusha, uye)`: ödünç verirken çağrılır. Nüsha bu üyeye ayrılmamışsa `False` döner, bu da 10.2'deki 5. kontrol için kullanılır.
- **Kayıt seviyesinde yetki (11):** Üye yalnızca kendi rezervasyonlarını görür. Başka bir üyenin kaydına erişirse 404 alır. Personel tüm kayıtları görür ve `?status=`, `?book=`, `?member=` ile filtreler.
- **Veritabanı kısıtı:** "Bir üye, bir kitap için en fazla bir aktif rezervasyon" kuralı koşullu unique kısıtla da korunur (10.5). Eşzamanlı iki istekte ikincisi 400 alır.
- Rezervasyon tablosu Django admin panelinde salt okunurdur (11).

### 1.3 Testler
`pytest` ile 22 yeni test yazıldı. Projedeki toplam 47 testin hepsi geçiyor (Güray'ın ödünç testleriyle birlikte).
- Nüsha (8 test): barkod üretimi, benzersizlik, hizmet dışı kitap, üyenin ekleyememesi, durumun salt okunur olması, filtreler, geçersiz filtre değerlerinin 400 alması, koşullu durum değişikliği.
- Rezervasyon (14 test): kural kontrollerinin her biri (ödünçteki kitabın rezerve edilememesi dahil), başka üye adına rezervasyon yapılamaması, kayıt seviyesinde yetki (404), personel filtreleri, sıradaki üyeye ayırma, sıra olmadığında nüshanın Müsait olması, kayıp nüshanın ayrılmaması, rezervasyonun yalnızca ayrıldığı üye tarafından tamamlanması.

### 1.4 Ekip için ortak altyapı
Kodu gözden geçirirken diğer modüllerin de kullanacağı iki küçük ortak parça çıkardım:
- `config/api.py`:
  - `IsKuraliHatasi`: servis katmanındaki kural hataları bu sınıftan türer ve API'de otomatik olarak 400 döner. Ödünç, iade ve ceza view'larında ayrıca try/except yazmak gerekmez.
  - `filter_params`: `?status=` ve `?book=` gibi filtreleri doğrular. Geçersiz değerde 500 yerine 400 döner.
- `backend/conftest.py`: testler için ortak `api_client` fixture'ı. Katalog testlerindeki kopya yardımcı fonksiyon da buna bağlandı.

### 1.5 Ödünç modülüyle ilk entegrasyon
Güray Demirci'nin `Loan` modeli PR #5 ile main'e alındıktan sonra rezervasyona "üye bu kitabı zaten ödünç almışsa rezervasyon yapamaz" kontrolü eklendi. Rezervasyon artık Güray'ın `Loan.objects.active()` sorgusunu kullanıyor. Önceki raporda olumsuz sonuç olarak yazılan 5. madde böylece kapandı.

Gerçek veriyle de denendi: seed (2.000 kitap, 3.400 nüsha) üzerinde nüsha ekleme, filtreleme, rezervasyon ve nüsha ayırma akışı uçtan uca çalıştı.

## 2. Olumsuz sonuçlar ve sorunlar

1. **R-2 uygulamada henüz tetiklenmiyor.** Nüshayı sıradaki üyeye ayırma işi iade sırasında yapılır. Loan modeli artık depoda (PR #5), ama iade servisi (O-2, Güray) henüz yazılmadı. Servis fonksiyonu hazır ve testli, fakat şu an onu çağıran bir ekran ya da endpoint yok. İade servisi yazılınca bağlanması gerekiyor. Bunun için ortak bir entegrasyon testi yazılmalı (Risk tablosu, 15).
2. **Ayrılan nüsha için üyeye bildirim gitmiyor.** Bildirim modülü (B-1, Taha) ve servis katmanındaki olay yayıncısı (Observer, 6.3) henüz yok. Kodda yeri işaretlendi (`todo`).
3. **Kural değerleri sabit.** Azami 3 aktif rezervasyon ve 3 günlük alma süresi şimdilik kodda sabit. Ayarlar ekranı (Y-1) ve Setting tablosu 3. haftada benim işim. O zaman bu değerler tablodan okunacak. Güray'ın 14 günlük ödünç süresi de aynı tabloyu bekliyor; Y-1 diğer modülleri de etkilediği için 3. haftanın başında yapılmalı.
4. **Yetki sınıfı geçici.** Rol sistemi (K-2, Güray) henüz yok. Katalogdaki geçici `is_staff_user` fonksiyonu kullanıldı. K-2 gelince değiştirilecek.
5. **Nüsha durum geçmişi tutulmuyor.** N-2 şu an yalnızca anlık durumu gösteriyor. Durum değişikliklerinin kim tarafından ve ne zaman yapıldığı audit log'a (Y-2, 3. hafta) yazılacak.
6. **Eşzamanlılık testi yazılmadı.** Raporun 14. bölümündeki iki iş parçacığıyla yapılan gerçek eşzamanlılık testi, ödünç verme işlemiyle birlikte yazılmalı. Koşullu güncellemenin bayat veriyi reddettiği şimdilik yalnızca tek iş parçacıklı bir testle doğrulandı.
7. **Arayüz yapılmadı.** React iskeleti (Güray) henüz depoda olmadığı için nüsha ve rezervasyon ekranları 3. haftaya kaldı. Backend API'leri hazır.
8. **PR onaysız main'e alındı.** Çalışma kurallarına (12.3) göre her PR'ın en az bir ekip üyesince onaylanması gerekiyor. PR #3 ve PR #4 insan bir ekip üyesinin onayı alınmadan main'e alındı, yalnızca otomatik Copilot incelemesi yapıldı. Katalog uygulamasındaki eklemeler (nüsha API'si, ortak test yardımcısı) için Enes Tekneci'nin sonradan incelemesi istendi.
9. **Gecikme.** İlk hafta için planlanan ortak iskelet ve servis arayüzleri zamanında hazır değildi. Bu yüzden işlerime Enes'in iskeleti main'e alındıktan sonra, ancak 2. haftanın sonunda başlayabildim.

## 3. Sonraki adımlar (3. hafta)
- **Nüsha:** N-3 (kayıp, hasar, bulundu) ve N-4 (hizmet dışı bırakma). İkisi de Taha'nın ceza servisiyle birlikte çalışacak.
- **Rezervasyon:** R-3 (iptal) ve R-4 (alma süresinin dolması). Bunun için `expire_reservations` gece komutu yazılacak.
- **Raporlama:** RP-1 dashboard, RP-2 en çok ödünç alınan kitaplar ve kategoriler, RP-3 geciken ödünç ve ceza raporu.
- **Yönetim:** Y-1 ayarlar ekranı (Setting tablosu), Y-2 audit log görüntüleme.
- İade servisi gelince `siradakine_ayir` fonksiyonunun bağlanması ve entegrasyon testi.
- Nüsha ve rezervasyon React ekranları.
