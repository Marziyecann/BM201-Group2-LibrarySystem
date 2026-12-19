# Oneri modeli ek deneyleri (2026-12-19)

Yalnizca dogrulama kumesi; test kumesi kullanilmadi.

Veri: 3000 uye, 1985 kitap, egitim 35253, dogrulama 5072, dusuk puan 13024.

## Deney A: Genisletilmis hiperparametre aramasi

| Model | Ayar | Precision@10 | Recall@10 | NDCG@10 | Katalog kapsamasi | Sure (sn) |
|---|---|---|---|---|---|---|
| Item-kNN | k_neighbors=500 | 0.0316 | 0.1891 | 0.1151 | 73.7% | 0.04 |
| Item-kNN | k_neighbors=1000 | 0.0313 | 0.1874 | 0.1143 | 72.4% | 0.04 |
| Item-kNN | k_neighbors=300 | 0.0310 | 0.1851 | 0.1141 | 75.9% | 0.06 |
| Item-kNN | k_neighbors=200 (secili) | 0.0310 | 0.1842 | 0.1138 | 77.9% | 0.06 |
| Item-kNN | k_neighbors=100 | 0.0304 | 0.1820 | 0.1127 | 82.7% | 0.06 |
| ALS | factors=256, regularization=30.0, alpha=20.0, iterations=15 | 0.0297 | 0.1780 | 0.1109 | 68.1% | 51.51 |
| ALS | factors=256, regularization=100.0, alpha=40.0, iterations=15 | 0.0308 | 0.1847 | 0.1074 | 35.3% | 51.69 |
| ALS | factors=128, regularization=100.0, alpha=40.0, iterations=15 | 0.0303 | 0.1824 | 0.1064 | 34.9% | 11.05 |
| ALS | factors=256, regularization=30.0, alpha=40.0, iterations=15 | 0.0284 | 0.1674 | 0.1052 | 80.9% | 50.66 |
| ALS | factors=128, regularization=30.0, alpha=20.0, iterations=15 | 0.0287 | 0.1719 | 0.1033 | 55.4% | 11.50 |
| ALS | factors=128, regularization=30.0, alpha=40.0, iterations=15 | 0.0279 | 0.1663 | 0.1017 | 65.5% | 11.37 |
| ALS | factors=256, regularization=100.0, alpha=20.0, iterations=15 | 0.0286 | 0.1726 | 0.0999 | 19.1% | 54.79 |
| ALS | factors=128, regularization=100.0, alpha=20.0, iterations=15 | 0.0286 | 0.1721 | 0.0998 | 18.9% | 10.68 |
| ALS | factors=128, regularization=10.0, alpha=20.0, iterations=15 (secili) | 0.0268 | 0.1596 | 0.0985 | 66.9% | 10.95 |
| ALS | factors=128, regularization=10.0, alpha=40.0, iterations=15 | 0.0260 | 0.1537 | 0.0957 | 76.1% | 10.64 |
| ALS | factors=256, regularization=10.0, alpha=20.0, iterations=15 | 0.0239 | 0.1399 | 0.0915 | 87.5% | 53.32 |
| ALS | factors=256, regularization=10.0, alpha=40.0, iterations=15 | 0.0222 | 0.1300 | 0.0860 | 92.9% | 51.73 |
| ALS | factors=128, regularization=300.0, alpha=40.0, iterations=15 | 0.0214 | 0.1279 | 0.0752 | 6.1% | 8.64 |
| ALS | factors=256, regularization=300.0, alpha=40.0, iterations=15 | 0.0214 | 0.1278 | 0.0751 | 6.1% | 53.61 |
| ALS | factors=256, regularization=300.0, alpha=20.0, iterations=15 | 0.0161 | 0.0973 | 0.0573 | 1.6% | 54.23 |
| ALS | factors=128, regularization=300.0, alpha=20.0, iterations=15 | 0.0161 | 0.0966 | 0.0569 | 1.6% | 8.79 |

## Deney B: Tum puanlar

| Model | Senaryo | Precision@10 | Recall@10 | NDCG@10 | NDCG farki | Katalog kapsamasi | Sure (sn) |
|---|---|---|---|---|---|---|---|
| Populerlik | olumlu | 0.0136 | 0.0809 | 0.0483 | - | 1.2% | 0.00 |
| Populerlik | tum_puanlar | 0.0138 | 0.0822 | 0.0494 | +2.35% | 1.3% | 0.00 |
| Populerlik | tum_puanlar_ayni_maske | 0.0129 | 0.0762 | 0.0464 | -3.96% | 1.2% | 0.00 |
| Item-kNN | olumlu | 0.0310 | 0.1842 | 0.1138 | - | 77.9% | 0.05 |
| Item-kNN | tum_puanlar | 0.0305 | 0.1841 | 0.1139 | +0.13% | 62.1% | 0.05 |
| Item-kNN | tum_puanlar_ayni_maske | 0.0270 | 0.1602 | 0.0973 | -14.50% | 80.2% | 0.06 |
| ALS | olumlu | 0.0268 | 0.1596 | 0.0985 | - | 66.9% | 8.41 |
| ALS | tum_puanlar | 0.0271 | 0.1630 | 0.1004 | +1.95% | 67.9% | 11.26 |
| ALS | tum_puanlar_ayni_maske | 0.0196 | 0.1146 | 0.0570 | -42.19% | 81.4% | 11.63 |
