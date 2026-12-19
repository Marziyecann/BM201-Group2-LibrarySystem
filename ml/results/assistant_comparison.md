# Asistan Model Karşılaştırması (ML-5)

- **Tarih:** 2026-12-19
- **Eğitim verisi (şablonlardan üretilen):** 2002 cümle
- **Serbest cümle yazarları:** enes, guray, marziye (toplam 420: doğrulama 189, test 231)
- **Seçilen model:** `berturk_onnx` (güven eşiği: `0.4`)
- **Seçim kuralı (7.4):** Doğrulama makro F1 farkı < 0,01 ise hız ve sadelik nedeniyle TF-IDF seçilir.

## Doğrulama ve Test Sonuçları

| Model | Seçilen Ayar | Doğrulama Makro F1 | Test Doğruluk (Ham) | Test Makro F1 (Ham) | Eşik | Test Doğruluk (Eşikli) | Test Makro F1 (Eşikli) |
|---|---|---:|---:|---:|---:|---:|---:|
| TF-IDF + LogisticRegression | C=10.0, ngram=(1,2) | 0.6144 | 0.6234 | 0.6160 | 0.20 | 0.6234 | 0.6160 |
| BERTurk (ONNX) | lr=2e-05, epochs=3 | 0.8142 | 0.8615 | 0.8586 | 0.40 | 0.8571 | 0.8543 |

## Niyet Bazında Test F1 (Ham)

| Niyet | TF-IDF | BERTurk (ONNX) |
|---|---:|---:|
| `kitap_arama` | 0.6377 | 0.7778 |
| `musaitlik` | 0.6353 | 0.7879 |
| `oneri` | 0.7463 | 0.8788 |
| `odunc_durumu` | 0.4516 | 0.9254 |
| `ceza_sorgulama` | 0.7164 | 0.9429 |
| `kurallar` | 0.6250 | 0.8485 |
| `kapsam_disi` | 0.5000 | 0.8493 |
