# Final Raporu Bölümü – Marziye Can (23118080706)

Sorumluluklarım nüsha (N-1–N-4), rezervasyon (R-1–R-4), raporlama (RP-1–RP-5) ve yönetim (Y-1 ayarlar, Y-2 audit log, Y-3 audit log filtreleme ve dışa aktarma) idi. 16 özelliğin hepsi tamamlandı; her birinin hem API'si hem React ekranı var.

Milestone raporunda (29 Kasım) yalnızca P1 özellikleri (N-1, N-2, R-1, R-2) bitmişti, ekranlar, bildirim ve ayarlar eksikti. Bu bölüm ağırlıklı olarak o tarihten sonrasını anlatıyor.

## 1. Özelliklerin durumu

| Özellik | Öncelik | Durum | Milestone'dan sonra ne değişti |
|---|---|---|---|
| N-1 Barkodlu nüsha ekleme | P1 | Tamam | Nüshalar ekranı yapıldı, ekleme audit log'a yazılıyor |
| N-2 Nüsha durum takibi | P1 | Tamam | Ekranda kitap, durum ve barkoda göre filtreleme |
| N-3 Kayıp / hasar / bulundu | P2 | Tamam | Yeni yapıldı; ceza modülüne bağlı |
| N-4 Onarım ve hizmet dışı bırakma | P2 | Tamam | Yeni yapıldı |
| R-1 Rezervasyon yapma | P1 | Tamam | Kitap detayından ve Rezervasyonlarım ekranından yapılabiliyor; limit Ayarlar'dan okunuyor |
| R-2 Sıra ve iadede nüsha ayırma | P1 | Tamam | Nüsha ayrılınca üyeye "Rezervasyonunuz hazır" bildirimi ve e-postası gidiyor |
| R-3 Rezervasyon iptali | P2 | Tamam | Yeni yapıldı |
| R-4 Alınmayan rezervasyonun süresinin dolması | P2 | Tamam | Yeni yapıldı; gece komutu `expire_reservations` |
| RP-1 Dashboard | P2 | Tamam | Yeni yapıldı |
| RP-2 En çok ödünç alınan kitap ve kategori | P2 | Tamam | Yeni yapıldı |
| RP-3 Geciken ödünç ve ceza raporu | P2 | Tamam | Yeni yapıldı |
| RP-4 CSV dışa aktarma | P3 | Tamam | Yeni yapıldı |
| RP-5 PDF dışa aktarma | P3 | Tamam | Yeni yapıldı |
| Y-1 Sistem ayarları | P2 | Tamam | Yeni yapıldı; diğer modüllerin sabitleri buraya taşındı |
| Y-2 Audit log görüntüleme | P2 | Tamam | Yeni yapıldı |
| Y-3 Audit log filtreleme ve dışa aktarma | P3 | Tamam | Yeni yapıldı |

## 2. Nüsha (N-3, N-4)

Nüsha durumu yine yalnızca `katalog/services.py` içindeki servis fonksiyonlarıyla, koşullu güncellemeyle (10.6) değişiyor. Milestone'dan sonra beş işlem eklendi ve hepsi Nüshalar ekranında birer düğme olarak var:

- **Kayıp bildir:** Ödünçteki nüsha kayıp bildirilirse ödünç ve nüsha Kayıp olur. O güne kadar biriken gecikme cezası ve kayıp bedeli, ceza modülünün servisleriyle (`gecikme_cezasi_olustur`, `kayip_hasar_cezasi_olustur`) iki ayrı ceza olarak yazılır (10.3). Raftaki nüsha da kayıp bildirilebilir; o zaman ceza yazılmaz.
- **Bulundu:** Kayıp nüsha bulunursa Müsait olur ya da kitapta bekleyen varsa sıradaki üyeye ayrılır. Kayıp bedeli iptal edilir, gecikme cezası geçerli kalır.
- **Hasar bildir:** İadede hasar fark edilirse ödünç iade edilir, nüsha Hasarlı olur, gecikme cezası ve hasar bedeli yazılır.
- **Onarıldı:** Hasarlı nüsha rafa döner (ya da sıradakine ayrılır).
- **Hizmet dışı bırak:** Nüsha artık ödünç verilemez ve rezerve edilemez.

Ayrılmış bir nüsha kaybolur ya da hasar görürse, o nüshayı bekleyen "Hazır" rezervasyon sıradaki yerini koruyarak "Bekliyor"a döner. Böylece üyenin hakkı kaybolmuyor. Her işlem audit log'a yazılıyor.

## 3. Rezervasyon (R-3, R-4 ve bildirim)

- **R-3 İptal:** Üye kendi rezervasyonunu, personel herhangi birini iptal edebilir. Hazır durumdaki bir rezervasyon iptal edilirse ayrılan nüsha hemen sıradaki üyeye geçer.
- **R-4 Süre dolması:** Alma süresi geçen Hazır rezervasyonlar `python manage.py expire_reservations` komutuyla "Süresi doldu" olur ve nüsha sıradakine ayrılır. Komut gece işlerinin (`gece_isleri`) içinde çalışıyor.
- **Eşzamanlılık:** Aynı kitap için aynı anda gelen iki rezervasyonda ya da aynı nüshanın iki kez ayrılmaya çalışılmasında yalnızca biri başarılı oluyor (`test_concurrency.py`).
- **Bildirim:** Milestone'da açık kalan madde buydu. `siradakine_ayir` artık nüsha ayrıldığında `NUSHA_AYRILDI` olayını yayınlıyor (Observer, 6.3). Taha'nın bildirim modülü bu olaya abone ve üyeye "Rezervasyonunuz hazır" bildirimi ile e-posta gönderiyor. Rezervasyon servisi bildirimin nasıl gönderildiğini bilmiyor. Abone işlem tamamlandıktan sonra çalıştığı için geri alınan bir ayırma için bildirim gitmiyor.
- Azami aktif rezervasyon (3) ve alma süresi (3 gün) artık kodda sabit değil, Ayarlar ekranından okunuyor.

## 4. Raporlama (RP-1–RP-5)

`rapor` uygulaması yalnızca okuma yapıyor; veriyi diğer modüllerin tablolarından topluyor.

- **RP-1 Dashboard:** toplam kitap, nüsha, üye ve aktif ödünç sayıları, geciken ödünçler, ödenmemiş ve tahsil edilmiş ceza toplamları, nüsha durumlarının dağılımı ve son 12 ayın aylık ödünç grafiği.
- **RP-2 Popüler kitaplar ve kategoriler:** tarih aralığı ve satır sayısı seçilebiliyor.
- **RP-3 Geciken ödünçler ve cezalar:** kaç gün geciktiği ve biriken ceza ile birlikte.
- **RP-4 / RP-5 Dışa aktarma:** her rapor CSV ve PDF olarak indirilebiliyor. CSV Excel'de Türkçe karakterleri doğru göstermesi için UTF-8 BOM ile yazılıyor. PDF, Türkçe karakterleri destekleyen bir yazı tipiyle üretiliyor. İki biçim de aynı `TabloExporter` arayüzünü kullanıyor (Strategy deseni), yeni bir biçim eklemek tek sınıf yazmak demek.

Raporlara yalnızca yönetici erişebiliyor; üye ve kütüphaneci 403 alıyor. Geçersiz tarih ya da sayı parametresi 400 döndürüyor.

## 5. Yönetim (Y-1–Y-3)

- **Y-1 Ayarlar:** `Setting` tablosu, Tablo 9'daki 10 kuralı tutuyor: ödünç süresi, azami ödünç, uzatma sayısı ve süresi, günlük gecikme ücreti, azami gecikme cezası, borç limiti, kayıp/hasar bedeli, azami rezervasyon ve alma süresi. Tabloda kayıt yoksa Tablo 9 varsayılanı kullanılıyor. Değerler kaydedilmeden önce tür ve aralık bakımından doğrulanıyor; her değişiklik eski ve yeni değeriyle audit log'a yazılıyor. Ayarları yalnızca yönetici değiştirebiliyor. Milestone'da belirttiğim gibi Güray'ın ödünç ve Taha'nın ceza sabitleri bu tabloyu bekliyordu. Artık hepsi `ayar_int` / `ayar_decimal` ile buradan okunuyor.
- **Y-2 Audit log:** `audit_yaz(action, entity, id, user, detail)` fonksiyonu diğer modüllerin de kullandığı ortak giriş noktası. Ödünç, iade, süre uzatma, ceza tahsilatı ve iptali, üye kaydı ve askıya alma, nüsha işlemleri ve ayar değişiklikleri kaydediliyor. Kayıtları yalnızca yönetici görebiliyor; API'den ve admin panelinden yalnızca okunabiliyor, değiştirilemiyor.
- **Y-3 Filtreleme ve dışa aktarma:** işlem türü, kayıt türü, kullanıcı, tarih aralığı ve metin araması ile filtreleme; filtrelenmiş liste CSV ya da PDF olarak indirilebiliyor (en fazla 5.000 satır).

## 6. Arayüz

React tarafında beş ekran yazdım: Nüshalar, Rezervasyonlarım, Raporlar, Ayarlar ve Audit Log. Menüde yalnızca rolüne uygun ekranlar görünüyor; Nüshalar kütüphaneci ve yöneticiye, Raporlar, Ayarlar ve Audit Log yalnızca yöneticiye açık. Hata mesajları backend'den geldiği gibi Türkçe gösteriliyor.

## 7. Testler

| Modül | Test sayısı |
|---|---|
| Nüsha (`katalog/tests/test_copies.py`) | 13 |
| Rezervasyon (eşzamanlılık ve bildirim dahil) | 22 |
| Raporlama | 9 |
| Yönetim | 7 |
| React ekranları (Vitest) | 5 |

Backend'de 51, arayüzde 5 test benim modüllerime ait. Projenin tamamında 250 backend ve 33 arayüz testi var ve hepsi geçiyor (20.12.2026). Her endpoint için rol (üye / kütüphaneci / yönetici) ve kayıt seviyesinde (başkasının kaydında 404) yetki testi var.

## 8. Plandan sapmalar ve eksikler

1. **Teslim tarihi.** Rezervasyon bildiriminin bağlanması 13 Aralık'tan sonra yapıldı; diğer 15 özellik PR #10 ile 9 Aralık'ta main'e alınmıştı.
2. **E-posta gerçekten gönderilmiyor.** Öneri raporunda (8.3) planlandığı gibi e-postalar sunucu terminaline yazılıyor.
3. **Dışa aktarmada satır sınırı.** Raporlar ve audit log dışa aktarması bellek ve süre için sınırlı (audit log 5.000 satır). Ders projesinin veri boyutunda bu sınıra ulaşılmıyor.
4. **R-4 için zamanlayıcı.** Süresi dolan rezervasyonlar anında değil, gece komutu çalıştığında kapanıyor. Gün içinde alma süresi geçmiş bir rezervasyon ertesi sabaha kadar "Hazır" görünebilir.
