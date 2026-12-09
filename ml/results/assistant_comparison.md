# Asistan Model Karşılaştırması (ML-5)

- **Tarih:** 2026-12-09
- **Eğitim verisi (şablonlardan üretilen):** 2002 cümle
- **Serbest cümle yazarları:** enes, marziye (toplam 280: doğrulama 126, test 154)
- **Seçilen model:** `berturk_onnx` (güven eşiği: `0.54`)
- **Seçim kuralı (7.4):** Doğrulama makro F1 farkı < 0,01 ise hız ve sadelik nedeniyle TF-IDF seçilir.

## Doğrulama ve Test Sonuçları

| Model | Seçilen Ayar | Doğrulama Makro F1 | Test Doğruluk (Ham) | Test Makro F1 (Ham) | Eşik | Test Doğruluk (Eşikli) | Test Makro F1 (Eşikli) |
|---|---|---:|---:|---:|---:|---:|---:|
| TF-IDF + LogisticRegression | C=10.0, ngram=(1,2) | 0.5685 | 0.6429 | 0.6450 | 0.28 | 0.6494 | 0.6527 |
| BERTurk (ONNX) | lr=2e-05, epochs=3 | 0.8000 | 0.8766 | 0.8763 | 0.54 | 0.8506 | 0.8518 |

## Niyet Bazında Test F1 (Ham)

| Niyet | TF-IDF | BERTurk (ONNX) |
|---|---:|---:|
| `kitap_arama` | 0.6667 | 0.8500 |
| `musaitlik` | 0.6230 | 0.8261 |
| `oneri` | 0.6500 | 0.9091 |
| `odunc_durumu` | 0.5000 | 0.8696 |
| `ceza_sorgulama` | 0.7692 | 0.9778 |
| `kurallar` | 0.7000 | 0.8571 |
| `kapsam_disi` | 0.6061 | 0.8444 |
