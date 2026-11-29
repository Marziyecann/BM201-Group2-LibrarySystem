# Asistan Niyet (Intent) Tablosu

Kütüphane asistanı kullanıcı mesajlarını aşağıdaki 7 niyetten birine sınıflandırır.

| Intent id | Açıklama | Yönlendirilen sayfa | Slotlar |
|---|---|---|---|
| `kitap_arama` | Kullanıcı bir kitabı veya yazarı arıyor. | `/katalog?q=<kitap veya yazar>` | `{kitap}`, `{yazar}` |
| `musaitlik` | Belirli bir kitabın şu an ödünç alınabilir olup olmadığını soruyor. | `/kitap/<id>` | `{kitap}`, `{yazar}` (isteğe bağlı) |
| `oneri` | Kitap önerisi istiyor. | `/oneriler` | `{kitap}`, `{yazar}` (isteğe bağlı, "benzeri" için) |
| `odunc_durumu` | Kendi ödünç kayıtlarını, iade tarihlerini ya da süre uzatmayı soruyor. | `/profil/oduncler` | `{kitap}` (isteğe bağlı) |
| `ceza_sorgulama` | Kendi gecikme cezasını veya borcunu soruyor. | `/profil/cezalar` | `{kitap}` (isteğe bağlı) |
| `kurallar` | Kütüphane kurallarını soruyor: ödünç süresi 14 gün, en fazla 5 kitap, bir kez uzatma, günlük 2 TL ceza, rezervasyon kuralları, çalışma saatleri. | `/kurallar` | yok |
| `kapsam_disi` | Kütüphane sistemiyle ilgisiz mesaj (hava durumu, futbol, fıkra, matematik vb.). | Yönlendirme yok; seçenek butonları gösterilir. | yok |

Notlar:
- `{kitap}` ve `{yazar}` slotlarından sonra gelen ekler başlıktan bağımsız çalışsın diye şablonlarda "{kitap} adlı kitap", "{kitap} kitabı" gibi kalıplar kullanılır; slota kesme işaretiyle ek getirilmez.
- `templates.csv` eğitim verisi üretmek için kullanılır. `sentences_enes.csv` şablonlardan bağımsız yazılmış doğrulama/test cümleleridir.
