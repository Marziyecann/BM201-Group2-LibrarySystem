# Asistan Model Karşılaştırması (ML-5)

- **Tarih:** 2026-12-20
- **Eğitim verisi (şablonlardan üretilen):** 2002 cümle
- **Serbest cümle yazarları:** enes, guray, marziye, taha (toplam 560: doğrulama 252, test 308)
- **Seçilen model:** `berturk_onnx` (güven eşiği: `0.36`)
- **Seçim kuralı (7.4):** Doğrulama makro F1 farkı < 0,01 ise hız ve sadelik nedeniyle TF-IDF seçilir.

## Doğrulama ve Test Sonuçları

| Model | Seçilen Ayar | Doğrulama Makro F1 | Test Doğruluk (Ham) | Test Makro F1 (Ham) | Eşik | Test Doğruluk (Eşikli) | Test Makro F1 (Eşikli) |
|---|---|---:|---:|---:|---:|---:|---:|
| TF-IDF + LogisticRegression | C=0.5, ngram=(1,2) | 0.6331 | 0.5649 | 0.5542 | 0.20 | 0.5617 | 0.5508 |
| BERTurk (ONNX) | lr=2e-05, epochs=3 | 0.8272 | 0.7922 | 0.7883 | 0.36 | 0.7890 | 0.7850 |

## Niyet Bazında Test F1 (Ham)

| Niyet | TF-IDF | BERTurk (ONNX) |
|---|---:|---:|
| `kitap_arama` | 0.4952 | 0.7059 |
| `musaitlik` | 0.6102 | 0.6966 |
| `oneri` | 0.7033 | 0.8571 |
| `odunc_durumu` | 0.5116 | 0.8211 |
| `ceza_sorgulama` | 0.7317 | 0.9032 |
| `kurallar` | 0.4416 | 0.7711 |
| `kapsam_disi` | 0.3860 | 0.7629 |
