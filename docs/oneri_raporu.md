# Proje Önerisi ve Yol Haritası: Kütüphane Yönetim Sistemi

Gazi Üniversitesi · Mühendislik Fakültesi · Bilgisayar Mühendisliği Bölümü
BM 201 İleri Programlama · 15.11.2026

| Adı Soyadı | Öğrenci Numarası |
|---|---|
| Enes Tekneci | 23118080705 |
| Marziye Can | 23118080706 |
| Muhammed Taha Eren | 23118080020 |
| Güray Demirci | 24118080050 |

> Bu dosya, teslim edilen öneri raporunun (PDF, 22 sayfa) metin kopyasıdır. İçerik değiştirilmemiştir.
> Uygulamada plandan ayrılan noktalar kök dizindeki [CLAUDE.md](../CLAUDE.md) dosyasının "Plandan sapmalar" bölümünde tutulur.

## 1. Proje Özeti

Kütüphane Yönetim Sistemi, bir kütüphanenin kitap, nüsha, üye, ödünç/iade, rezervasyon ve ceza süreçlerini tek bir web uygulamasında yöneten ve bu süreçlerden toplanan veriyle eğitilen makine öğrenmesi modelleriyle üyelere kişiselleştirilmiş hizmet sunan bir sistemdir. Dört kişilik ekip, Python ve Django REST Framework ile bir REST API, React ile bir web arayüzü geliştirecek; üç kullanıcı rolüne (Admin, Kütüphaneci, Üye) hizmet eden, 43'ü web uygulamasına ve 6'sı makine öğrenmesi bileşenine ait toplam 49 özellikli bir uygulama teslim edecektir.

Makine öğrenmesi bileşeni iki model içerir: üyenin ödünç geçmişinden kitap öneren bir öneri modeli ve kullanıcı mesajlarının niyetini anlayan bir asistan modeli. Modellerin tamamı ekip tarafından eğitilecek, hazır bir yapay zekâ servisi (API) kullanılmayacaktır. Kapsam, dört haftalık süreye sığacak şekilde bilinçli olarak dar tutulmuştur.

## 2. Problem Tanımı ve Amaçlar

Elle veya dağınık dosyalarla yürütülen kütüphane işlemleri hataya ve gecikmeye açıktır; ayrıca kütüphanede biriken ödünç verisi, üyelere daha iyi hizmet vermek için kullanılmaz. Bu proje, süreçleri kurallara bağlayan, her işlemi kaydeden ve kayıtlı veriden öğrenen bir sistemle bu sorunları gidermeyi hedefler.

- Ödünç, iade, rezervasyon ve ceza kurallarını yazılımla otomatik uygulamak
- Rol bazlı ve kayıt seviyesinde yetkiyle her kullanıcıya yalnızca kendi işlemlerini göstermek
- Audit log ve raporlarla işlemleri izlenebilir hale getirmek
- Üyelere ödünç geçmişlerine göre kişiselleştirilmiş kitap önerileri sunmak
- Doğal dilde soru soran kullanıcıyı (ör. "1984 müsait mi?") ilgili sayfaya yönlendirmek
- Ders hedefi olarak katmanlı mimari, tasarım desenleri (Strategy, Factory, Observer), REST API tasarımı, birim testi ile makine öğrenmesi modellerinin eğitimi, değerlendirilmesi ve uygulamaya entegrasyonunu uygulamak

## 3. Geri Bildirim ve Yapılan Değişiklikler

08.11.2026 tarihli öneriye verilen geri bildirimde projenin kapsamlı bulunduğu, ancak bir makine öğrenmesi veya yapay zekâ entegrasyonunun eksik olduğu belirtilmiştir. Bu doğrultuda projeye ekip tarafından eğitilecek iki model eklenmiştir. Programlama dilinin serbest olması nedeniyle, model eğitimi ile uygulamanın aynı dilde geliştirilebilmesi için teknoloji yığını Python'a taşınmıştır. Plan daha sonra iki ekip içi gözden geçirmeden geçmiş; dört haftaya sığmayan modeller kapsamdan çıkarılmış, veri modeli, iş kuralları, değerlendirme yöntemi ve güvenlik eksikleri giderilmiştir. Değişiklikler Tablo 1'de özetlenmiştir.

**Tablo 1. İlk öneriye göre yapılan değişiklikler**

| Konu | İlk öneri | Güncel plan |
|---|---|---|
| Programlama dili | C#, .NET 8 | Python 3.12 (backend ve ML), TypeScript (arayüz) |
| Backend | ASP.NET Core MVC | Django 5.2 LTS, Django REST Framework |
| Arayüz | Razor view, Bootstrap 5 | React, Vite, Tailwind CSS, shadcn/ui |
| Makine öğrenmesi | Yok | 2 model: öneri (ALS, item-kNN) ve asistan (niyet sınıflandırma) |
| Demo verisi | Rastgele üretilmiş veri | Gerçek veri seti (goodbooks-10k); kişisel alanlar Faker ile |
| Veri modeli | 13 tablo | 20 tablo (bildirim, çoklu kategori, üye tercihleri, ML tabloları) |
| İş kuralları | Ödünç, iade ve ceza temel kuralları | Kayıp/hasar, ceza iptali, askı nedeni, rezervasyon durumları ve eşzamanlılık eklendi |
| Özellik sayısı | 43 (19 P1, 16 P2, 8 P3) | 49 (21 P1, 20 P2, 8 P3); tam liste Ek A'da |
| İş bölümü | Enes 10, Taha 13, Güray 13, Marziye 7 | Taha 10, Enes 8, Güray 15, Marziye 16 |

## 4. Kapsam ve Özellikler

Kapsam 12 modül ve 49 özelliktir: 21'i çekirdek (P1), 20'si önemli (P2), 8'i zaman kalırsa yapılacak (P3). Web uygulamasının 43 özelliği ilk önerideki modül ve öncelik dağılımıyla aynıdır; makine öğrenmesi bileşeni iki modül ve 6 özellik ekler. Tüm özellikler sorumlu ve hafta bilgisiyle Ek A'da listelenmiştir. Çekirdek özellikler olmadan demo yapılmaz, P3 özellikler plan sarkarsa ilk kesilecek olanlardır.

**Tablo 2. Modüllere göre özellik dağılımı**

| Modül | Özellik | P1 | P2 | P3 | Sorumlu |
|---|---|---|---|---|---|
| Kimlik ve yetki | 5 | 3 | 1 | 1 | Güray |
| Katalog | 6 | 3 | 1 | 2 | Enes |
| Nüsha | 4 | 2 | 2 | 0 | Marziye |
| Üyelik | 5 | 3 | 2 | 0 | Güray |
| Ödünç ve iade | 5 | 3 | 2 | 0 | Güray |
| Rezervasyon | 4 | 2 | 2 | 0 | Marziye |
| Ceza | 4 | 3 | 0 | 1 | Taha |
| Bildirim | 2 | 0 | 1 | 1 | Taha |
| Raporlama | 5 | 0 | 3 | 2 | Marziye |
| Yönetim ve izlenebilirlik | 3 | 0 | 2 | 1 | Marziye |
| Öneri sistemi (ML) | 4 | 2 | 2 | 0 | Taha |
| Asistan (ML) | 2 | 0 | 2 | 0 | Enes |
| **Toplam** | **49** | **21** | **20** | **8** | |

Model eğitimi bir kullanıcı özelliği olarak sayılmamıştır; eğitim, değerlendirme ve veri hazırlığı Bölüm 7'de ayrıca planlanmıştır. Ceza ödemesi yalnızca kayıt olarak tutulur; çevrimiçi ödeme entegrasyonu kapsam dışıdır. İlk sürümdeki BPR öneri modeli, tür sınıflandırma modeli ve gecikme riski modeli; süreye sığmadıkları, Türkçe katalogda pratik değerleri düşük olduğu ve gecikme riski için gerçek veri bulunmadığı için kapsamdan çıkarılmıştır.

## 5. Kullanıcı Rolleri

Sistemi üç rol kullanır ve her rol yalnızca yetkisi dahilindeki ekran ve işlemlere erişebilir.

**Tablo 3. Kullanıcı rolleri ve yetkileri**

| Rol | Yetkileri |
|---|---|
| Admin | Personel hesaplarını yönetir; ayarları değiştirir; raporları, audit log'u ve model durumu panelini görür; öneri modellerini panelden yeniden eğitir; cezayı gerekçeyle iptal eder |
| Kütüphaneci | Kitap, nüsha ve üye kayıtlarını yönetir; üye hesabı açar; ödünç verir, iade alır; kayıp/hasar bildirir; ceza tahsil eder |
| Üye | Katalogda arama yapar; yalnızca kendi ödünç, rezervasyon ve cezalarını görür; süre uzatır; rezervasyon yapar; tür tercihlerini seçer; önerilerini görür; asistanı kullanır |

## 6. Teknoloji ve Mimari

### 6.1 Teknoloji Yığını

Backend ve makine öğrenmesi kodu Python ile, arayüz TypeScript ile React'te yazılır. Web uygulaması Windows ve macOS'ta geliştirilebilir; GPU ile model eğitimi yalnızca NVIDIA ekran kartlı Windows bilgisayarda veya Google Colab'da yapılır. Ekip VS Code kullanır.

**Tablo 4. Kullanılan teknolojiler**

| Katman | Teknoloji | Görevi |
|---|---|---|
| Dil | Python 3.12, TypeScript | Backend ve ML; arayüz |
| Backend | Django 5.2 LTS, Django REST Framework | REST API, iş kuralları |
| Arayüz | React, Vite, React Router, TanStack Query | Tek sayfalı uygulama, sayfa yönlendirme, API çağrıları |
| Görsel tasarım | Tailwind CSS, shadcn/ui, Recharts | Arayüz bileşenleri, dashboard grafikleri |
| Veritabanı | SQLite, Django ORM | Tek dosyalı yerel veritabanı, migration |
| Kimlik ve güvenlik | Django auth, oturum + CSRF, rol grupları, DRF throttling | Giriş, yetki, parola hash, giriş denemesi sınırı |
| Doğrulama ve loglama | DRF serializer'ları, Python logging | Girdi doğrulama, hata kayıtları |
| Bildirim ve dışa aktarma | Django e-posta (console backend), csv, ReportLab | E-posta bildirimi; CSV ve PDF raporlar |
| ML eğitimi | pandas, implicit, scikit-learn, PyTorch, Hugging Face Transformers | Veri hazırlama ve model eğitimi |
| ML çalıştırma | scikit-learn, ONNX Runtime, tokenizers, rapidfuzz | Asistanın uygulama içinde çalışması, kitap adı eşleştirme |
| API sözleşmesi | drf-spectacular (OpenAPI) | Backend ile arayüz arasındaki ortak sözleşme |
| Test | pytest, pytest-django, Faker, Vitest, Playwright | Birim, API ve uçtan uca testler |
| Sürüm kontrol ve CI | Git, GitHub, GitHub Actions | Kod paylaşımı, otomatik test |

### 6.2 Katmanlı Mimari

Öneriler gece hesaplanıp tabloya yazılır; istek anında yalnızca asistan modeli çalışır.

```mermaid
flowchart TB
    SPA["Tarayıcı: React SPA (TypeScript)<br/>Admin, Kütüphaneci, Üye ekranları"]
    API["API katmanı: Django REST Framework<br/>Serializer'lar (doğrulama)<br/>Oturum + CSRF, rol ve kayıt yetkisi"]
    SVC["Servis katmanı: iş kuralları<br/>Ödünç, iade, rezervasyon, ceza kuralları<br/>Öneri: Factory + Strategy<br/>Olay yayıncısı (Observer): bildirim"]
    ORM["Veri katmanı: Django ORM<br/>Modeller, migration'lar, seed komutu<br/>Recommendation, SimilarBook tabloları"]
    DB[("SQLite (db.sqlite3)")]
    AST["Asistan modülü<br/>Niyet modeli (ONNX / joblib)<br/>Kitap adı eşleştirme<br/>İstek anında çalışır"]
    CMD["Zamanlanmış komutlar<br/>Gece: öneri, benzer kitap<br/>Hafta: yeniden eğitim"]
    GB["goodbooks-10k<br/>Kitap, puan, etiket"]
    TR["Eğitim (RTX 4070)<br/>pandas, implicit<br/>scikit-learn, PyTorch"]
    ART["Model dosyaları<br/>ALS, item-kNN, asistan<br/>GitHub Releases<br/>Metrikler: ModelRun"]

    SPA -->|"HTTP / JSON (REST API)"| API
    API -->|çağırır| SVC
    SVC -->|çağırır| ORM
    ORM --> DB
    AST -->|kullanılır| SVC
    CMD -->|yazar| ORM
    GB --> TR
    TR -->|model kaydı| ART
    ART --> AST
    ART --> CMD
    DB -->|"Loan verisi (eğitim için)"| TR
```

*Şekil 1. Uygulamanın katmanlı mimarisi ve makine öğrenmesi bileşeni*

React arayüzü backend'e yalnızca REST API üzerinden erişir. API katmanı isteği doğrular, rolü ve kayıt sahipliğini kontrol eder; iş kuralları servis katmanındadır ve veritabanına yalnızca veri katmanı (Django ORM) erişir. Öneri modeli istek anında çalışmaz: zamanlanmış komutlar her gece aktif modelle önerileri ve benzer kitap listelerini hesaplayıp Recommendation ve SimilarBook tablolarına yazar. İstek anında çalışan tek model asistandır; ML modülü asistan modelini uygulama açılışında belleğe yükler. Eğitim web uygulamasından ayrı çalışır: eğitim script'leri goodbooks-10k verisini ve uygulamanın Loan tablosunu okur, modeli eğitir, model dosyasını kaydeder, sürüm ve metrikleri ModelRun tablosuna yazar.

### 6.3 Öneri Akışı ve Tasarım Desenleri

- **Strategy ve Factory:** Öneri servisi istek anında bir Factory ile üç stratejiden birini seçer. Üyenin önceden hesaplanmış önerisi varsa tablodan okunur (ALS stratejisi); yoksa (ör. o gün kayıt olmuş üye) üyenin seçtiği türlerin son bir yıldaki en çok ödünç alınan kitapları SQL ile anında hesaplanır; tür tercihi de yoksa genel popülerlik kullanılır. Böylece yeni üye gece işini beklemeden öneri görür.
- **Servis katmanı:** Bir iade işleminde ceza oluşturma ve rezervasyona nüsha ayırma, iade servisi tarafından aynı transaction içinde doğrudan çağrılır; bu kurallar gizli yan etki olarak çalışmaz.
- **Observer:** Transaction başarıyla tamamlandıktan sonra servis bir olay yayınlar (ör. "ödünç verildi", "nüsha ayrıldı"). Bu olayı dinleyen aboneler yalnızca yan işleri yapar: bildirim oluşturma, audit log yazma ve ödünç alınan kitabı üyenin öneri listesinden çıkarma. Olaylar model kaydına bağlı Django signals ile değil, servis katmanındaki küçük bir olay yayıncısıyla yönetilir; böylece admin panelinden veya script'ten yapılan kayıtlar bu işleri yanlışlıkla tetiklemez.

### 6.4 Proje Yapısı ve Bağımlılıklar

Proje tek bir GitHub deposunda üç ana klasörden oluşur. Her modül ayrı bir Django uygulamasıdır ve kendi modellerini ve migration'larını içerir:

```
kutuphane/
├── backend/            Django projesi
│   ├── katalog/ uyelik/ odunc/ rezervasyon/ ceza/
│   ├── bildirim/ rapor/ yonetim/ oneri/ asistan/
│   └── requirements.txt
├── frontend/           React + TypeScript (Vite)
└── ml/
    ├── training/       eğitim ve değerlendirme script'leri
    ├── notebooks/      veri keşfi
    ├── data/           veri setleri (git'e eklenmez)
    ├── artifacts/      model dosyaları (git'e eklenmez)
    └── requirements-ml.txt
```

- **Bağımlılıklar:** `requirements.txt` yalnızca web uygulamasının ihtiyaçlarını içerir (Django, DRF, scikit-learn, ONNX Runtime, tokenizers, rapidfuzz, implicit). PyTorch ve Transformers yalnızca eğitim için `requirements-ml.txt` dosyasındadır. BERTurk modeli ONNX formatına aktarılarak web uygulamasında PyTorch olmadan çalıştırılır. Model dosyaları joblib ile taşındığından scikit-learn iki dosyada da aynı sürüme sabitlenir.
- **Model dağıtımı:** Model dosyaları sürüm numarasıyla GitHub Releases'e yüklenir; ekip üyeleri `python manage.py download_models` komutuyla indirir. CI'da gerçek modeller indirilmez, testler küçük test modelleriyle çalışır; asistan modeli bulunamazsa asistan seçenek butonlarıyla çalışmaya devam eder.
- **React ile Django bağlantısı:** Geliştirmede Vite proxy'si `/api` isteklerini Django'ya aynı origin üzerinden iletir; teslimde React'in derlenmiş dosyaları Django tarafından sunulur. Bu nedenle CORS gerekmez; CSRF token çerezden okunup her yazma isteğinde `X-CSRFToken` başlığıyla gönderilir.

## 7. Makine Öğrenmesi Bileşeni

### 7.1 Veri Seti, Alt Küme ve Seed

Öneri modeli ve demo verisi goodbooks-10k veri setine dayanır (Zając, 2017). Veri seti, Goodreads'ten derlenmiş 10.000 popüler kitap için 53.424 kullanıcıdan yaklaşık 6 milyon puan, kitap bilgileri (yazar, yıl) ve kullanıcıların kitaplara verdiği raf etiketlerini içerir. Puanlar dosyada zaman sırasıyla yer alır ancak tarih bilgisi yoktur. Veri şu adımlarla uygulamaya aktarılır:

1. **Alt küme:** 10.000 kitap, ödünç sayısına göre on popülerlik dilimine ayrılır ve her dilimden eşit oranda rastgele örnekleme (sabit rastgelelik tohumu) ile 2.000 kitap seçilir. Böylece alt küme tam setin popülerlik dağılımını korur ve popülerlik taban çizgisi yapay olarak güçlenmez.
2. **Üyeler:** Bu kitaplarda en az 10 olumlu puanı (4 ve üzeri) olan kullanıcılardan rastgele 3.000 kişi üye olarak alınır. Üyelerin ad, e-posta ve telefon bilgileri Faker ile üretilir.
3. **Kategoriler:** Kitapların raf etiketleri elle hazırlanan bir eşleme tablosuyla 13 kategoriye dönüştürülür: bilim kurgu, fantastik, klasik, polisiye ve gerilim, romantik, tarihi kurgu, korku, genç yetişkin, çocuk, şiir, çizgi roman, kurgu dışı ve genel kurgu. Bir kitap, eşlenen etiketlerin kullanım sayısı kitabın en çok kullanılan etiketinin en az %10'u ise o kategoriye atanır (en fazla 3 kategori); hiçbir eşleşme yoksa genel kurgu kategorisine girer.
4. **Ödünçler ve tarihler:** Olumlu puanlar kapanmış ödünç kaydına dönüştürülür. Ödünç tarihleri son iki yıla, puanların dosyadaki sırası korunarak yapay olarak yayılır. Seed kitaplarının eklenme tarihi (CreatedAt) ilk ödünçlerinden önceye ayarlanır; böylece seed kitapları "yeni gelenler" listesinde görünmez.
5. **Yazarlar ve yayınevleri:** Veri setindeki yazar alanı (virgülle ayrılmış) Author ve BookAuthor tablolarına aktarılır. goodbooks-10k yayınevi bilgisi içermediğinden seed kitaplarında yayınevi boş bırakılır; kütüphaneciler yeni eklenen kitaplarda yayınevini girer.
6. **Nüshalar:** Her kitap için ödünç sayısına göre nüsha oluşturulur: en çok ödünç alınan %20'lik dilime 3, sonraki %30'a 2, kalan kitaplara 1 nüsha. Barkodlar sıralı üretilir, nüshanın edinme tarihi kitabın eklenme tarihine eşitlenir. Seed ödünçleri bu nüshalara, tarih aralıkları çakışan iki ödünç aynı nüshaya düşmeyecek şekilde dağıtılır; seed ödünçlerinin tamamı kapanmış (İade edildi) durumdadır.
7. **Üye tercihleri:** Seed üyelerinin tür tercihleri (MemberCategory) en çok okudukları üç kategoriden doldurulur.
8. **Giriş hesapları:** Seed edilen 3.000 üyeye giriş hesabı (User) açılmaz, UserId alanları boş kalır. Yalnızca Bölüm 8.3'teki 5 demo hesabı oluşturulur ve demo üye hesapları ödünç geçmişi olan seed üyelerine bağlanır.

### 7.2 Dil Kararı

Arayüz ve asistan Türkçedir; seed edilen katalog içeriği (kitap adları) veri setinden geldiği için İngilizcedir, kategori adları Türkçedir. Book tablosunda opsiyonel bir Türkçe başlık alanı (TurkishTitle) bulunur; demo için en bilinen 50 kitabın Türkçe başlıkları seed sırasında Enes Tekneci tarafından doldurulur. Asistan kitap adını hem orijinal hem Türkçe başlıkta arar. Kütüphaneciler sonradan ekledikleri kitapları Türkçe adlarıyla girebilir.

### 7.3 Öneri Modeli

Kütüphanede puan yoktur, yalnızca hangi üyenin hangi kitabı ödünç aldığı bilgisi vardır (örtük geri bildirim). Bu nedenle örtük veri için tasarlanmış ALS (Alternating Least Squares) ana model olarak seçilmiştir (Hu vd., 2008) ve implicit kütüphanesiyle eğitilir (Frederickson, 2017). Karşılaştırma için iki taban çizgisi eğitilir: popülerlik ve item-kNN (Sarwar vd., 2001).

- **"Sana önerilenler" (ML-1):** ALS her üye için, daha önce ödünç alınmamış en yüksek skorlu 10 kitabı üretir.
- **"Bu kitabı alanlar şunları da aldı" (ML-2):** Item-kNN, birlikte ödünç alınma sıklığına göre her kitap için en benzer 10 kitabı üretir ve SimilarBook tablosuna yazar. Bu liste doğrudan "birlikte alınma" davranışını ifade ettiği için ALS yerine item-kNN tercih edilmiştir.
- **Tür tercihi (ML-3):** Yeni üye ilk girişte en az üç kategori seçer; seçimler MemberCategory tablosuna yazılır ve üyenin ilk önerileri bu kategorilerden gelir.
- **"Yeni gelenler" (ML-4):** Hiç ödünç alınmamış bir kitap ALS'de yer alamaz. Bu yüzden ana sayfada ayrı bir liste olarak, üyenin tercih ettiği kategorilerde son 30 günde eklenen kitaplar eklenme tarihine göre gösterilir. Kitap ödünç alınmaya başladıkça sonraki eğitimde ALS'ye dahil olur. Bu liste ALS listesinden ayrı olduğu için ölçülen liste ile gösterilen liste aynıdır.

### 7.4 Asistan

Asistan yedi niyeti tanır: kitap arama, müsaitlik sorma, öneri isteme, ödünç durumu, ceza sorgulama, kütüphane kuralları ve kapsam dışı. Kapsam dışı niyeti, sistemle ilgisi olmayan mesajları ayırmak için eklenmiştir. İki model eğitilir: TF-IDF + Lojistik Regresyon ve BERTurk ince ayarı (Schweter, 2020).

- **Eğitim kümesi:** Her niyet için yaklaşık 30 şablon yazılır (ör. "{kitap} müsait mi?"). Şablonlardaki kitap ve yazar yuvaları katalogdan doldurularak yaklaşık 2.000 eğitim cümlesi üretilir.
- **Doğrulama ve test kümeleri:** Dört ekip üyesinin her biri, şablonlara bakmadan her niyet için 20 serbest cümle yazar (toplam 560). Bunlardan 240'ı doğrulama, 320'si (niyet başına yaklaşık 46) test kümesidir. Böylece test, ezberlenmiş kalıplarla değil gerçek kullanıcı ifadelerine yakın cümlelerle yapılır.
- **Model seçimi:** TF-IDF modelinde yalnızca düzenlileştirme katsayısı doğrulama kümesinde seçilir; BERTurk standart ayarlarla (öğrenme oranı 2e-5, 3 epoch) eğitilir ve ayrıca ayar yapılmaz. Doğrulama kümesinde makro F1'i yüksek olan model canlıya alınır; fark 1 puandan azsa daha hızlı ve basit olduğu için TF-IDF modeli seçilir. İki modelin test sonuçları da raporlanır.
- **Güven eşiği:** En yüksek olasılık eşiğin altındaysa veya niyet kapsam dışı ise asistan soruyu anlamadığını belirtir ve seçenek butonları gösterir. Eşik, doğrulama kümesinde makro F1'i en yüksek yapan değer olarak seçilir.
- **Kitap adı eşleştirme:** Mesajdaki niyet kalıpları ve bağlaçlar çıkarıldıktan sonra kalan ifade, başlıklarla rapidfuzz ile karşılaştırılır. Yalnızca skoru 85 ve üzeri olan eşleşmeler kabul edilir; dört karakterden kısa başlıklar için tam eşleşme aranır. İlk iki aday birbirine yakınsa asistan "Bunu mu demek istediniz?" diye en fazla üç seçenek sunar.

### 7.5 Eğitim, Değerlendirme ve Yayına Alma

**Tablo 5. Modeller ve değerlendirme ölçütleri**

| Model | Yöntem | Değerlendirme | Karar ölçütü |
|---|---|---|---|
| Kitap öneri | Popülerlik, item-kNN, ALS | Precision@10, Recall@10, NDCG@10, katalog kapsaması | NDCG@10 |
| Asistan | TF-IDF + Lojistik Regresyon, BERTurk | Doğruluk, makro F1, niyet bazında F1 | Makro F1 |

1. **Ayırma:** Öneri modelinde her üyenin ödünçleri sıraya göre %70 eğitim, %10 doğrulama ve son %20 test olarak ayrılır. Asistanın ayırması Bölüm 7.4'teki gibidir.
2. **Hiperparametre araması:** Yalnızca doğrulama kümesiyle yapılır; ALS için gizli faktör sayısı, düzenlileştirme ve iterasyon sayısı denenir.
3. **Raporlanan sonuç:** Seed verisi üzerindeki sabit test kümesi yalnızca bir kez, son ölçümde kullanılır. Milestone ve final raporundaki karşılaştırma tablosu bu ölçüme dayanır.
4. **Kayıt:** Model dosyası, sürümü, hiperparametreleri ve metrikleri ModelRun tablosuna kaydedilir.
5. **Haftalık yeniden eğitim:** Öneri modelleri (ALS ve item-kNN) haftada bir, belirlenmiş hiperparametrelerle güncel ödünç verisinden yeniden eğitilir. Yeni model ile aktif model aynı güncel doğrulama kümesinde NDCG@10 ile karşılaştırılır; yeni model en az aktif model kadar iyiyse aktif yapılır. Raporlanan test kümesi bu karşılaştırmada kullanılmaz.

**Güncellik:** Öneriler ve benzer kitap listeleri her gece aktif modelle yeniden hesaplanır. Üye bir kitabı ödünç aldığında o kitap listesinden hemen çıkarılır; yeni üye ise Bölüm 6.3'teki tür stratejisiyle anında öneri görür.

**Yeniden eğitimin nerede yapıldığı:** Öneri modelleri CPU üzerinde dakikalar içinde eğitildiği ve implicit web uygulamasının bağımlılıkları arasında bulunduğu için, haftalık `retrain` komutu ve model durumu panelindeki "Yeniden eğit" butonu bu modelleri uygulamanın çalıştığı bilgisayarda (demoda eğitim bilgisayarı) yeniden eğitir. Yeni model yerel `ml/artifacts` klasörüne, sürümü ve metrikleri ModelRun tablosuna yazılır. Asistan modeli PyTorch gerektirdiği için panelden eğitilmez; yalnızca eğitim bilgisayarında `requirements-ml.txt` ortamıyla yeniden eğitilir. GitHub Releases'e yalnızca ekibin elle yayınladığı model sürümleri yüklenir; panelden yapılan eğitimler otomatik yüklenmez.

### 7.6 Varsayımlar ve Sınırlılıklar

- **Puan ödünç değildir:** goodbooks-10k'daki 4 ve üzeri puanlar "ödünç alındı" kabul edilir. Bu, okunup beğenilmeyen kitapları dışarıda bırakır. Tüm puanların etkileşim sayıldığı alternatif de eğitilip karşılaştırılacaktır.
- **Tarihler yapaydır:** Puanların sırası gerçektir ama tarihleri yoktur. Zaman sırasına dayalı ayırma gerçek okuma sırasını yansıtır, gerçek zaman aralıklarını yansıtmaz; "son bir yıl" gibi zamana bağlı popülerlik hesapları da yapay tarihlere dayanır.
- **Alt küme etkisi:** Sonuçlar 2.000 kitap ve 3.000 üyelik alt kümeye aittir; tam veri setinde metrikler farklı olabilir. ALS'nin popülerlik taban çizgisini geçememesi de olası bir sonuçtur ve öyle raporlanır.
- **Asistan verisi:** Doğrulama ve test cümleleri ekip üyelerince yazılmıştır; gerçek kullanıcıların ifadeleri daha çeşitli olabilir.

## 8. Araçlar ve Çalışma Ortamı

Bu bölüm, projede planlanan işlerin hangi araçla ve hangi ortamda yapılacağını açıklar.

### 8.1 Eğitim Donanımı

Model eğitimleri, Muhammed Taha Eren'e ait ve özellikleri Tablo 6'da verilen dizüstü bilgisayarda yapılacaktır. Öneri modelleri ve TF-IDF modeli CPU üzerinde dakikalar içinde eğitilir. BERTurk ince ayarı CUDA destekli PyTorch ile GPU üzerinde, karma hassasiyetle (fp16) yapılır; 8 GB ekran kartı belleği bu boyuttaki bir model için yeterlidir. Asistan sorumlusu Enes Tekneci denemelerini Google Colab'da yapar; son eğitim bu bilgisayarda aynı script'lerle tekrarlanır. Bilgisayara erişilemezse tüm eğitimler Colab'da çalıştırılabilir.

**Tablo 6. Eğitim bilgisayarının özellikleri**

| Bileşen | Özellik |
|---|---|
| Model | MSI Sword 16 HX B14VGKG |
| İşlemci | Intel Core i7-14700HX (20 çekirdek, 28 iş parçacığı, 5,5 GHz'e kadar) |
| Bellek | 32 GB DDR5 |
| Ekran kartı | NVIDIA GeForce RTX 4070 Laptop GPU, 8 GB GDDR6 |
| Depolama | 1 TB SSD |
| İşletim sistemi | Windows 11 |

### 8.2 İşlere Göre Araç ve Ortam

**Tablo 7. Planlanan işlerin araç ve ortamları**

| İş | Araç | Ortam |
|---|---|---|
| Veri hazırlama ve seed | Python, pandas, Jupyter Notebook, Django seed komutu | Eğitim bilgisayarı |
| Öneri modellerinin eğitimi | implicit, scikit-learn | Eğitim bilgisayarı (CPU) |
| Asistan modellerinin eğitimi | scikit-learn; PyTorch (CUDA), Hugging Face Transformers | Eğitim bilgisayarı (RTX 4070); denemeler: Google Colab |
| Model değerlendirme | scikit-learn, ekip tarafından yazılan sıralama metrikleri | Eğitim bilgisayarı |
| Modelin uygulamaya aktarılması | ONNX, joblib, GitHub Releases | Eğitim bilgisayarı → GitHub |
| Backend geliştirme | Django, Django REST Framework, VS Code | Ekip üyelerinin bilgisayarları (Windows, macOS) |
| Arayüz geliştirme | React, Vite, Node.js LTS, VS Code | Ekip üyelerinin bilgisayarları |
| Test ve CI | pytest, Vitest, Playwright, GitHub Actions | Yerel bilgisayarlar ve GitHub (Ubuntu) |
| Sürüm kontrol ve görev takibi | Git, GitHub, GitHub Projects | GitHub |
| Ortak geliştirme ortamı | venv, requirements dosyaları, .python-version, .nvmrc | Tüm üyelerde aynı sürümler |

### 8.3 Demo ve Teslim Ortamı

- **Demo:** Uygulama, eğitim bilgisayarında (Windows 11) çalıştırılır ve tanıtım videosu bu ortamda çekilir. Demo için 5 hesap hazırlanır: 1 Admin, 1 Kütüphaneci ve ödünç geçmişi olan 3 üye.
- **Zamanlanmış komutlar:** Gece çalışan komutlar (`refresh_recommendations`, `expire_reservations`, `update_suspensions`) ve haftalık `retrain` aynı bilgisayarda Windows Görev Zamanlayıcı ile çalıştırılır; demoda elle de tetiklenebilir.
- **E-posta:** Gerçek e-posta gönderilmez; Django'nun console e-posta backend'i iletileri terminale yazar.
- **Kurulum:** README'de adım adım kurulum yer alır: sanal ortam ve bağımlılıklar, `migrate`, `download_models`, `seed_demo`, arayüz derlemesi ve `runserver`. Uygulama başka bir bilgisayarda da bu adımlarla çalıştırılabilir.

## 9. Veri Modeli

Veri modeli, Django'nun User ve Group tabloları dahil 20 tablodan oluşur (Şekil 2). Bir kitabın birden çok fiziksel nüshası vardır ve ödünç işlemi kitaba değil nüshaya bağlanır. Üyenin kişisel bilgileri yalnızca Member tablosunda tutulur; User tablosu yalnızca giriş için kullanılır. Kütüphaneci üye kaydederken üyeye bir giriş hesabı ve rastgele bir geçici parola oluşturulur. Geçici parola kütüphanecinin ekranında yalnızca bir kez gösterilir ve üyeye kütüphanede elden verilir; sistemde açık metin olarak saklanmaz. Üye ilk girişte parolasını değiştirmek zorundadır. Seed edilen 3.000 üyenin giriş hesabı yoktur (UserId boş); yalnızca demo hesapları giriş yapabilir. Kitap ve nüshalar silinmez, hizmet dışı bırakılır; böylece ödünç geçmişi ve eğitim verisi bozulmaz.

*Şekil 2 (varlık-ilişki diyagramı) PDF'tedir; tabloların alanları ve ilişkileri Tablo 8'de aynen yer alır.*

**Tablo 8. Veri modelindeki tablolar**

| Tablo | Önemli alanlar | İlişki ve not |
|---|---|---|
| Book | Id, Title, TurkishTitle, ISBN, Year, Description, PublisherId, IsActive, CreatedAt | Publisher ile N-1 (boş olabilir); Author ve Category ile N-N |
| Author | Id, Name | Book ile N-N |
| BookAuthor | BookId, AuthorId | Book-Author ara tablosu |
| Category | Id, Name, ParentId | 13 ana kategori |
| BookCategory | BookId, CategoryId | Book-Category ara tablosu |
| Publisher | Id, Name | Book ile 1-N |
| Copy | Id, BookId, Barcode, Status, AcquiredDate | Durum: Müsait, Ödünçte, Ayrıldı, Kayıp, Hasarlı, Hizmet dışı |
| User (Django) | Id, Username, Password, Email, IsActive | Yalnızca giriş bilgisi |
| Group (Django) | Id, Name | Roller: Admin, Kütüphaneci, Üye; User ile N-N |
| Member | Id, UserId, Name, Email, Phone, Status, SuspensionReason, JoinDate | User ile 1-1 (UserId boş olabilir); askı nedeni: Borç, Elle |
| MemberCategory | MemberId, CategoryId | Üyenin tür tercihleri |
| Loan | Id, CopyId, MemberId, LoanDate, DueDate, ReturnDate, RenewCount, Status | Durum: Aktif, İade edildi, Kayıp; nüsha başına en fazla bir aktif ödünç |
| Reservation | Id, BookId, MemberId, CopyId, CreatedAt, Status, PickupDeadline | Durum: Bekliyor, Hazır, Tamamlandı, İptal, Süresi doldu |
| Fine | Id, LoanId, Type, Amount, Status, PaidDate, CancelReason | Tür: Gecikme, Kayıp, Hasar; durum: Ödenmedi, Ödendi, İptal |
| Notification | Id, UserId, Type, Message, IsRead, CreatedAt | User ile N-1 |
| AuditLog | Id, UserId, Action, Entity, EntityId, Timestamp | Bölüm 11'de listelenen işlemler |
| Setting | Key, Value | Bölüm 10.1'deki ayarlanabilir değerler |
| Recommendation | Id, MemberId, BookId, Score, Rank, ModelRunId | ALS önerileri; gece yeniden yazılır |
| SimilarBook | BookId, SimilarBookId, Score, ModelRunId | Item-kNN benzer kitaplar |
| ModelRun | Id, ModelName, Version, TrainedAt, Params, Metrics, IsActive | Her model eğitiminin kaydı |

## 10. İş Kuralları

### 10.1 Ayarlanabilir Değerler

Süre, limit ve ücret değerleri ayarlar ekranından değiştirilebilir; başlangıç değerleri Tablo 9'dadır.

**Tablo 9. İş kurallarının başlangıç değerleri**

| Kural | Başlangıç değeri |
|---|---|
| Ödünç süresi | 14 gün |
| Üye başına azami aktif ödünç | 5 kitap |
| Süre uzatma | 1 kez, 14 gün |
| Günlük gecikme cezası | 2 TL |
| Ödünç başına gecikme cezası tavanı | 60 TL (30 gün) |
| Borç limiti | 50 TL |
| Kayıp veya hasarlı nüsha bedeli | 200 TL |
| Üye başına azami aktif rezervasyon | 3 |
| Rezervasyon alma süresi | Nüsha ayrıldıktan sonra 3 gün |
| Rezervasyon sırası | İlk gelen önce |

Üyenin **borcu**, ödenmemiş cezaların ve iade edilmemiş geciken ödünçlerde o güne kadar biriken gecikme cezasının toplamıdır. Böylece kitabı hiç iade etmeyen üyenin borcu da sistemde görünür.

### 10.2 Ödünç Verme ve Süre Uzatma

Ödünç verme işleminde beş kontrol sırayla yapılır ve biri bile başarısızsa işlem reddedilir:

1. Üye durumu Aktif olmalı
2. Üyenin geciken (iade edilmemiş) ödüncü olmamalı
3. Üyenin borcu limitin altında olmalı
4. Aktif ödünç sayısı azami sayının altında olmalı
5. Nüsha Müsait olmalı ya da rezervasyon nedeniyle bu üyeye ayrılmış (Ayrıldı) olmalı

Süre uzatma yalnızca gecikmemiş bir ödünç için, bir kez ve kitapta bekleyen rezervasyon yoksa yapılabilir. Yeni son teslim tarihi, mevcut son teslim tarihine 14 gün eklenerek bulunur.

### 10.3 İade, Kayıp ve Hasar

- **İade:** Ödünç İade edildi durumuna geçer. Gecikme varsa tavanı aşmayacak şekilde gecikme cezası oluşturulur. Kitapta bekleyen rezervasyon varsa nüsha sıradaki ilk üyeye ayrılır, yoksa Müsait olur.
- **Kayıp:** Kütüphaneci aktif ödünçteki bir nüshayı kayıp olarak işaretlerse ödünç Kayıp, nüsha Kayıp durumuna geçer. O güne kadar biriken gecikme cezası (tavanlı) ve kayıp bedeli ayrı ceza kayıtları olarak oluşturulur.
- **Bulunma:** Kayıp nüsha bulunursa nüsha Müsait olur (veya sıradaki rezervasyona ayrılır). Kayıp bedeli henüz ödenmemişse "bulundu" gerekçesiyle iptal edilir; ödenmişse iade edilmez. Gecikme cezası geçerli kalır.
- **Hasar:** İade sırasında hasar tespit edilirse nüsha Hasarlı olur ve üyeye hasar bedeli kadar ceza yazılır; onarılamayan nüsha hizmet dışı bırakılır.

### 10.4 Ceza ve Askıya Alma

- Cezalar Ödenmedi, Ödendi veya İptal durumundadır. İptal yalnızca Admin tarafından ve gerekçe yazılarak yapılır; işlem audit log'a kaydedilir.
- Borç limiti aşılınca üye otomatik olarak Askıda durumuna geçer ve askı nedeni "Borç" olarak kaydedilir. Borç limitin altına inince yalnızca askı nedeni "Borç" ise üye otomatik olarak Aktif olur.
- Kütüphanecinin başka bir nedenle elle askıya aldığı üye (askı nedeni "Elle") yalnızca elle aktifleştirilebilir.
- Askıdaki üye ödünç alamaz, süre uzatamaz ve rezervasyon yapamaz.

### 10.5 Rezervasyon

- Rezervasyon yalnızca kitabın müsait nüshası yoksa yapılabilir; müsait nüsha varsa doğrudan ödünç alınır.
- Bir üyenin aynı kitap için en fazla bir aktif (Bekliyor veya Hazır) rezervasyonu olabilir; bu kural veritabanında koşullu unique kısıtla da korunur.
- Nüsha iade edildiğinde sıradaki ilk üyeye ayrılır: nüsha Ayrıldı, rezervasyon Hazır durumuna geçer, alma son tarihi belirlenir ve üyeye bildirim gönderilir. Üye kitabı alınca rezervasyon Tamamlandı olur.
- Alma süresi dolarsa rezervasyon "Süresi doldu" olur. Hazır durumdaki bir rezervasyon iptal edilirse ya da süresi dolarsa nüsha sıradaki üyeye ayrılır; sıra yoksa Müsait olur. Bekleyen rezervasyonun iptali yalnızca sırayı günceller.

### 10.6 Eşzamanlılık

İki kütüphanecinin aynı nüshayı aynı anda ödünç vermesini önlemek için ödünç verme işlemi tek bir veritabanı transaction'ı içinde yapılır. Nüsha durumu koşullu güncellemeyle değiştirilir: güncelleme yalnızca nüsha hâlâ Müsait (veya bu üyeye Ayrıldı) ise uygulanır, etkilenen satır sayısı sıfırsa işlem reddedilir. Ayrıca Loan tablosundaki koşullu unique kısıtı, bir nüsha için ikinci bir aktif ödünç kaydını veritabanı seviyesinde engeller. SQLite satır kilidini (`SELECT ... FOR UPDATE`) desteklemediğinden bu yöntem tercih edilmiş, yazma transaction'larının baştan kilit alması için SQLite `transaction_mode` ayarı IMMEDIATE yapılmıştır.

## 11. Güvenlik ve Kişisel Veriler

- **Kayıt seviyesinde yetki:** Rol kontrolü tek başına yeterli değildir. Üye rolündeki isteklerde sorgular oturumdaki kullanıcıya göre filtrelenir; bir üye başka bir üyenin ödünç, rezervasyon veya ceza kaydına erişmeye çalışırsa 404 yanıtı alır. Bu kural her endpoint için ayrı test edilir.
- **Giriş güvenliği:** Giriş endpoint'inde DRF throttling ile deneme sınırı (dakikada 5) uygulanır. Parolalar Django'nun parola doğrulayıcılarından geçer (en az 8 karakter, yaygın ve tamamen sayısal parolalar reddedilir) ve hash'lenerek saklanır.
- **Oturum:** Oturum 30 dakika hareketsizlikte sona erer; oturum çerezleri HttpOnly ve SameSite olarak ayarlanır.
- **Django admin paneli:** Yalnızca geliştirme sırasında kullanılır. Kural içeren tablolar (Loan, Fine, Reservation, Copy) admin panelinde salt okunurdur; bu kayıtlar yalnızca servis katmanı üzerinden değiştirilebilir.
- **Kişisel veriler (KVKK):** Veri setindeki kullanıcılar yalnızca anonim numaralardır. Seed edilen üyelerin ad, e-posta ve telefon bilgileri Faker ile üretilir; gerçek kişi verisi kullanılmaz.
- **Audit log:** Başarılı ve başarısız girişler, ödünç, iade ve süre uzatma, ceza tahsilatı ve iptali, kayıp/hasar/bulundu işlemleri, üye durum değişikliği, kitap ve nüshanın hizmet dışı bırakılması, ayar değişikliği, personel hesabı işlemleri ve model yeniden eğitimi kaydedilir.

## 12. Ekip ve İş Bölümü

### 12.1 Sorumluluk Dağılımı

Her üye kendi modülünün hem backend (API ve servis) hem arayüz (React) kısmından sorumludur. Makine öğrenmesi işleri, eğitim bilgisayarı kendisinde olduğu için Muhammed Taha Eren ile Enes Tekneci arasında paylaştırılmıştır. Veri hazırlama, model eğitimi ve değerlendirme işlerinin yükü özellik sayısına yansımadığından bu iki üyenin özellik sayısı düşük tutulmuştur. Kritik yoldaki işler ayrı kişilere dağıtılmıştır: React iskeleti giriş ve rol sistemiyle birlikte Güray Demirci'de, eğitim altyapısı Muhammed Taha Eren'dedir.

**Tablo 10. Sorumluluk alanları**

| Sorumlu | Alan | Özellik |
|---|---|---|
| Muhammed Taha Eren (23118080020) | Öneri sistemi (ML-1–4), Ceza, Bildirim; öneri modelinin eğitimi ve değerlendirmesi; zamanlanmış komutlar | 10 |
| Enes Tekneci (23118080705) | Asistan ve model durumu paneli (ML-5, 6), Katalog; veri seti hazırlığı, kategori eşlemesi ve seed; çekirdek modeller (Book, Copy, Member) | 8 |
| Güray Demirci (24118080050) | Kimlik ve yetki, Üyelik, Ödünç ve iade; React iskeleti (yönlendirme, sayfa düzeni, giriş, API istemcisi) | 15 |
| Marziye Can (23118080706) | Nüsha, Rezervasyon, Raporlama, Yönetim (ayarlar, audit log) | 16 |
| **Toplam** | | **49** |

### 12.2 Modüller Arası Akışlar

Bazı akışlar birden fazla modülü kapsar. Örneğin iade işlemi ödünç (Güray Demirci), ceza (Muhammed Taha Eren), rezervasyon (Marziye Can) ve bildirim (Muhammed Taha Eren) modüllerine dokunur. Bu nedenle ilk hafta, OpenAPI sözleşmesinin yanında servis fonksiyonlarının arayüzleri de birlikte yazılır (ör. `ceza.gecikme_cezasi_olustur(odunc)`, `rezervasyon.siradakine_ayir(nusha)`). Her modül diğerlerini yalnızca bu fonksiyonlar üzerinden çağırır; fonksiyonların ilk sürümleri boş gövdeyle yazıldığı için ekip birbirini beklemeden çalışabilir.

### 12.3 Çalışma Kuralları

- Her özellik ayrı branch'te geliştirilir, pull request ile main'e alınır; her pull request en az bir ekip üyesi tarafından onaylanır
- Her modül kendi Django uygulamasında olduğundan migration'larını sorumlusu ekler; ortak çekirdek modellerdeki (Book, Copy, Member) değişiklikler Enes Tekneci'nin onayıyla yapılır
- Veri setleri ve model dosyaları git'e eklenmez; eğitim script'leri ve metrik sonuçları eklenir
- Herkes kendi modülünün birim ve yetki testlerini yazar

## 13. Yol Haritası

Proje 16 Kasım – 13 Aralık 2026 arasında dört haftada tamamlanacaktır. Ara teslim (milestone) 29 Kasım'da, final raporu ve tanıtım videosu 13 Aralık'ta teslim edilecektir. İlk hafta yalnızca kurulum ve altyapıya ayrılmıştır; çekirdek (P1) özelliklerin tamamı rezervasyon dahil 2. haftada bitirilir. Haftalık plan Tablo 11'dedir.

**Tablo 11. Haftalık yol haritası**

| Hafta | Web uygulaması | Makine öğrenmesi | Çıktı |
|---|---|---|---|
| 1 (16–22 Kas) | Django ve React resmi eğitimleri (ilk 2–3 gün); depo ve ortak ortam; Django + DRF ve React iskeleti; giriş ve roller (K-1, K-2); çekirdek modeller ve migration'lar; OpenAPI ve servis arayüzleri | Alt küme seçimi, kategori eşlemesi ve seed komutu; popülerlik taban çizgisi; asistan niyet listesi ve şablonları | Çalışan iskelet, gerçek veriyle dolu veritabanı |
| 2 (23–29 Kas) | Tüm P1 özellikler: katalog, nüsha, üyelik, ödünç ve iade, ceza, rezervasyon (R-1, R-2), personel hesabı | Item-kNN ve ALS eğitimi, doğrulama kümesiyle hiperparametre araması, test sonucu; ML-1 ve ML-2; asistan cümlelerinin yazılması | **Milestone (29 Kasım):** P1 çalışır halde, öneri modelinin karşılaştırma tablosu |
| 3 (30 Kas–6 Ara) | P2 özellikler: rezervasyon iptali ve süre dolumu, kayıp/hasar, geciken listesi, profil ekranları, bildirim, raporlar, ayarlar, audit log; zamanlanmış komutlar | Asistan: TF-IDF ve BERTurk eğitimi, eşik ve model seçimi, ONNX'e aktarma (ML-5); tür tercihi ve yeni gelenler (ML-3, 4); model durumu paneli (ML-6) | P2'si tamamlanmış uygulama |
| 4 (7–13 Ara) | P3 özellikler (zaman kalırsa), uçtan uca demo testi, hata düzeltme, README ve demo hesapları | Haftalık yeniden eğitimin denenmesi, final metrikleri | **Final (13 Aralık):** rapor ve tanıtım videosu |

Plan sarkarsa önce 8 P3 özellik kesilir. Milestone raporunda o ana kadar yapılan işler olumlu ve olumsuz sonuçlarıyla birlikte raporlanacaktır.

## 14. Test ve Kalite Güvencesi

Kalite, servis katmanındaki birim testleri, model değerlendirme script'leri, zorunlu kod incelemesi ve her push'ta çalışan otomatik testlerle korunur. Servis katmanı için hedef en az %70 test kapsamıdır.

- **Birim testi:** pytest ve pytest-django; ödünç, iade, süre uzatma, rezervasyon, ceza ve askıya alma kuralları birim testlerle doğrulanır
- **API ve yetki testi:** DRF test istemcisiyle her endpoint'in rol ve kayıt seviyesindeki yetkisi (bir üyenin başka üyenin kaydına erişememesi) test edilir
- **Eşzamanlılık testi:** Bellek içi veritabanı gerçek eşzamanlılığı sınayamadığından bu test dosya tabanlı SQLite üzerinde, TransactionTestCase ve aynı nüshayı aynı anda ödünç vermeye çalışan iki iş parçacığıyla yapılır
- **Arayüz testi:** Vitest ile kritik bileşenler (giriş formu, ödünç ekranı) test edilir
- **Uçtan uca test:** Playwright ile demo senaryosu (giriş → arama → ödünç → iade → ceza → öneriler) otomatik çalıştırılır
- **Model kodu testi:** Sıralama metrikleri ve veri ayırma fonksiyonları, sonucu elle hesaplanmış küçük örneklerle test edilir. Model başarısı bir test kuralı değildir; sonuçlar raporlanır
- **CI:** GitHub Actions ile Ubuntu üzerinde backend ve arayüz testleri, küçük test modelleriyle çalıştırılır
- **Ortak standart:** Python için ruff, TypeScript için ESLint ve Prettier kullanılır

## 15. Riskler ve Önlemler

**Tablo 12. Riskler ve önlemler**

| Risk | Önlem |
|---|---|
| Ekibin Django ve React deneyiminin az olması | İlk hafta resmi eğitimler tamamlanır ve yalnızca altyapıya ayrılır; iskelet hazır olduktan sonra tüm modüller aynı kalıpla geliştirilir |
| İskeletin veya seed'in gecikmesi (kritik yol) | İskelet ve seed ayrı kişilerdedir; seed gecikirse modüller Faker ile üretilen geçici veriyle geliştirilir |
| Modüller arası akışlarda (ör. iade) entegrasyon sorunları | Servis arayüzleri ilk hafta yazılır; iade akışı için ortak bir entegrasyon testi bulunur |
| Öneri modelinin taban çizgisini geçememesi | Hiperparametre araması yapılır; sonuç ne olursa olsun karşılaştırma tablosu raporlanır, popülerlik stratejisi her durumda çalışır |
| Asistanın gerçek kullanıcı cümlelerinde başarısız olması | Test kümesi şablonları görmemiş üyelerce yazılır; kapsam dışı niyeti, doğrulamada seçilen eşik ve seçenek butonları kullanılır |
| Türkçe arayüz ile İngilizce seed kataloğu arasındaki dil farkı | Türkçe başlık alanı ve en bilinen 50 kitabın Türkçe başlıkları; yeni kitaplar Türkçe girilebilir |
| Aynı nüshanın eşzamanlı iki kez verilmesi | Koşullu güncelleme, koşullu unique kısıt ve IMMEDIATE transaction |
| Eğitim bilgisayarına erişilememesi | Eğitimler aynı script'lerle Google Colab'da çalıştırılır; modeller GitHub Releases'te saklanır |
| Zaman yetersizliği | Önce P3 özellikler kesilir; P1 özellikler ve milestone önceliklidir |

## Kaynaklar

- Frederickson, B. (2017). *Implicit: Fast Python collaborative filtering for implicit datasets* [Computer software]. GitHub. https://github.com/benfred/implicit
- Hu, Y., Koren, Y., & Volinsky, C. (2008). Collaborative filtering for implicit feedback datasets. In *2008 Eighth IEEE International Conference on Data Mining* (pp. 263–272). IEEE.
- Sarwar, B., Karypis, G., Konstan, J., & Riedl, J. (2001). Item-based collaborative filtering recommendation algorithms. In *Proceedings of the 10th International Conference on World Wide Web* (pp. 285–295). ACM.
- Schweter, S. (2020). *BERTurk – BERT models for Turkish* (Version 1.0.0) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.3770924
- Zając, Z. (2017). Goodbooks-10k: A new dataset for book recommendations. FastML. http://fastml.com/goodbooks-10k

## Ek A. Özellik Listesi

Aşağıdaki liste, ilk önerideki modül ve öncelik dağılımına bağlı kalınarak hazırlanmış 43 web özelliğini ve 6 makine öğrenmesi özelliğini içerir. Hafta sütunu, özelliğin tamamlanması planlanan haftayı gösterir.

**Tablo 13. Özellik listesi**

| Özellik | Öncelik | Sorumlu | Hafta |
|---|---|---|---|
| **Kimlik ve yetki** | | | |
| K-1 Giriş ve çıkış | P1 | Güray | 1 |
| K-2 Rol bazlı yetki (Admin, Kütüphaneci, Üye) ve kayıt seviyesinde erişim | P1 | Güray | 1 |
| K-3 Personel hesabı yönetimi | P1 | Güray | 2 |
| K-4 Parola değiştirme (ilk girişte zorunlu) | P2 | Güray | 3 |
| K-5 E-posta ile parola sıfırlama | P3 | Güray | 4 |
| **Katalog** | | | |
| KT-1 Kitap ekleme, düzenleme ve hizmet dışı bırakma | P1 | Enes | 2 |
| KT-2 Yazar ve yayınevi yönetimi | P1 | Enes | 2 |
| KT-3 Katalog arama (başlık, yazar, ISBN) | P1 | Enes | 2 |
| KT-4 Kategori yönetimi | P2 | Enes | 3 |
| KT-5 Gelişmiş filtreleme (kategori, yıl, müsaitlik) | P3 | Enes | 4 |
| KT-6 Kapak görseli yükleme | P3 | Enes | 4 |
| **Nüsha** | | | |
| N-1 Barkodlu nüsha ekleme | P1 | Marziye | 2 |
| N-2 Nüsha durum takibi | P1 | Marziye | 2 |
| N-3 Kayıp, hasar ve bulundu işlemleri | P2 | Marziye | 3 |
| N-4 Nüshayı hizmet dışı bırakma | P2 | Marziye | 3 |
| **Üyelik** | | | |
| U-1 Üye kaydı ve giriş hesabı oluşturma | P1 | Güray | 2 |
| U-2 Üye arama ve düzenleme | P1 | Güray | 2 |
| U-3 Elle askıya alma ve aktifleştirme (nedenli) | P1 | Güray | 2 |
| U-4 Üyenin ödünç ve ceza geçmişi | P2 | Güray | 3 |
| U-5 Üyenin kendi profil ve ödünç ekranı | P2 | Güray | 3 |
| **Ödünç ve iade** | | | |
| O-1 Ödünç verme (kural kontrolleriyle) | P1 | Güray | 2 |
| O-2 İade alma | P1 | Güray | 2 |
| O-3 Süre uzatma | P1 | Güray | 2 |
| O-4 Geciken ödünçler listesi | P2 | Güray | 3 |
| O-5 Barkodla hızlı ödünç ve iade ekranı | P2 | Güray | 3 |
| **Rezervasyon** | | | |
| R-1 Rezervasyon yapma | P1 | Marziye | 2 |
| R-2 Sıra takibi ve iadede nüsha ayırma | P1 | Marziye | 2 |
| R-3 Rezervasyon iptali | P2 | Marziye | 3 |
| R-4 Alma süresinin dolması ve sıradakine geçiş | P2 | Marziye | 3 |
| **Ceza** | | | |
| C-1 Gecikme cezası ve birikmekte olan borç hesabı | P1 | Taha | 2 |
| C-2 Ceza tahsilatı kaydı | P1 | Taha | 2 |
| C-3 Borç limitinde otomatik askıya alma ve ödünç engeli | P1 | Taha | 2 |
| C-4 Gerekçeli ceza iptali | P3 | Taha | 4 |
| **Bildirim** | | | |
| B-1 Uygulama içi bildirim | P2 | Taha | 3 |
| B-2 E-posta bildirimi | P3 | Taha | 4 |
| **Raporlama** | | | |
| RP-1 Dashboard (temel göstergeler) | P2 | Marziye | 3 |
| RP-2 En çok ödünç alınan kitaplar ve kategoriler | P2 | Marziye | 3 |
| RP-3 Geciken ödünç ve ceza raporu | P2 | Marziye | 3 |
| RP-4 CSV dışa aktarma | P3 | Marziye | 4 |
| RP-5 PDF dışa aktarma | P3 | Marziye | 4 |
| **Yönetim ve izlenebilirlik** | | | |
| Y-1 Ayarlar ekranı | P2 | Marziye | 3 |
| Y-2 Audit log görüntüleme | P2 | Marziye | 3 |
| Y-3 Audit log filtreleme ve dışa aktarma | P3 | Marziye | 4 |
| **Öneri sistemi (ML)** | | | |
| ML-1 "Sana önerilenler" listesi (ALS) | P1 | Taha | 2 |
| ML-2 "Bu kitabı alanlar şunları da aldı" listesi (item-kNN) | P1 | Taha | 2 |
| ML-3 Yeni üyenin tür tercihlerini seçmesi | P2 | Taha | 3 |
| ML-4 "Yeni gelenler" listesi (tercih edilen türlerde) | P2 | Taha | 3 |
| **Asistan (ML)** | | | |
| ML-5 Asistan: niyet tanıma, kitap adı eşleştirme ve sayfaya yönlendirme | P2 | Enes | 3 |
| ML-6 Model durumu paneli (metrikler, öneri modellerinin yeniden eğitimi) | P2 | Enes | 3 |
