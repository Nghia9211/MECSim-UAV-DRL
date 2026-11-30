VAL, 150 pairs; baseline SHORTEST_FINISH+EDF; dJ = group - baseline (J/offered, negative is better); CI = [pairs bootstrap | layout-cluster bootstrap]

| group | runs | DVR % (mean ± sd over seeds) | J/offered (mean ± sd) | runs DVR>cap | dJ vs base [CI pairs] [CI layouts] | dDVR pp |
|---|---|---|---|---|---|---|
| SHORTEST_FINISH | 1 | 4.73 ± 0.00 | 18.150 ± 0.000 | 0 | - | - |
| DEADLINE_ENERGY | 1 | 6.72 ± 0.00 | 19.327 ± 0.000 | 1 | +1.187 [1.112, 1.263] [1.034, 1.374] | +1.99 |
| cmaes | 10 | 4.98 ± 0.17 | 15.888 ± 0.053 | 5 | -2.202 [-2.328, -2.073] [-2.736, -1.422] | +0.25 |
| de | 10 | 5.00 ± 0.29 | 16.261 ± 0.176 | 5 | -1.848 [-1.943, -1.751] [-2.231, -1.289] | +0.27 |
| ga | 10 | 4.90 ± 0.22 | 16.351 ± 0.173 | 2 | -1.775 [-1.84, -1.708] [-2.014, -1.457] | +0.17 |

Chỉ số phụ (trung bình trên các seed; P95 là trung bình của P95 từng episode, không phải P95 gộp):

| group | latency TB (s) | latency P95 (s) | J toàn hệ thống / tác vụ đúng hạn | J biên / tác vụ đúng hạn | tỷ lệ gửi UAV | DVR DETECT / SEGMENT / MAP (%) | episode UAV chết |
|---|---|---|---|---|---|---|---|
| SHORTEST_FINISH | 5.88 | 23.13 | 530.46 | 19.01 | 0.226 | 4.88 / 6.10 / 0.24 | 0.0 |
| DEADLINE_ENERGY | 8.31 | 39.29 | 544.44 | 20.73 | 0.582 | 1.60 / 13.41 / 0.30 | 0.0 |
| cmaes | 6.38 | 30.92 | 530.95 | 16.74 | 0.468 | 0.05 / 6.13 / 14.67 | 0.0 |
| de | 6.25 | 29.22 | 530.97 | 17.12 | 0.495 | 0.11 / 7.17 / 11.54 | 0.0 |
| ga | 6.38 | 30.42 | 530.09 | 17.18 | 0.471 | 0.17 / 8.13 / 7.81 | 0.0 |
