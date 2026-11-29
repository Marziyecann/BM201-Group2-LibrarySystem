# Oneri modeli karsilastirmasi (2026-11-29)

Veri: 3000 uye, 1985 kitap, 50361 odunc. Ayirma: egitim 35253, dogrulama 5072, test 10036.

## Test kumesi (tek olcum)

| Model | Secilen ayar | Precision@10 | Recall@10 | NDCG@10 | Katalog kapsamasi |
|---|---|---|---|---|---|
| Populerlik | - | 0.0220 | 0.0657 | 0.0534 | 1.2% |
| Item-kNN | k_neighbors=200 | 0.0448 | 0.1338 | 0.1019 | 72.6% |
| ALS | factors=128, regularization=10.0, alpha=20.0, iterations=15 | 0.0382 | 0.1154 | 0.0867 | 67.1% |

## Dogrulama kumesi (secilen ayar)

| Model | Precision@10 | Recall@10 | NDCG@10 | Katalog kapsamasi |
|---|---|---|---|---|
| Populerlik | 0.0136 | 0.0809 | 0.0483 | 1.2% |
| Item-kNN | 0.0310 | 0.1842 | 0.1138 | 77.9% |
| ALS | 0.0268 | 0.1596 | 0.0985 | 66.9% |
