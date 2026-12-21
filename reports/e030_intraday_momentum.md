# [030] Momentum intradía en SPY

Barras de 30 min de IBKR desde 2004-01-23 14:30:00+00:00; costes base 1.5 pb por lado.

## 030a (largo/corto)

| Costes | Periodo | Sharpe (B&H) | CAGR | Vol | MaxDD | WR | PF | pb/op | Ops |
|---|---|---|---|---|---|---|---|---|---|
| x0 | pre_publicacion 2004-2013 | 0.63 (0.36) | 5.4% | 6.2% | -12% | 52% | 1.15 | 1.59 | 2437 |
| x0 | post_publicacion 2014-2023 | -0.03 (0.66) | 1.0% | 4.9% | -20% | 49% | 0.99 | -0.06 | 2462 |
| x0 | completo 2004-2023 | 0.33 (0.50) | 3.2% | 5.6% | -20% | 50% | 1.08 | 0.76 | 4899 |
| x1 | pre_publicacion 2004-2013 | -0.55 (0.36) | -2.1% | 6.2% | -29% | 47% | 0.88 | -1.41 | 2437 |
| x1 | post_publicacion 2014-2023 | -1.53 (0.66) | -6.2% | 4.9% | -49% | 40% | 0.71 | -3.06 | 2462 |
| x1 | completo 2004-2023 | -0.98 (0.50) | -4.2% | 5.6% | -63% | 44% | 0.80 | -2.24 | 4899 |
| x2 | pre_publicacion 2004-2013 | -1.74 (0.36) | -9.0% | 6.2% | -61% | 40% | 0.68 | -4.41 | 2437 |
| x2 | post_publicacion 2014-2023 | -3.02 (0.66) | -12.9% | 4.9% | -75% | 34% | 0.51 | -6.06 | 2462 |
| x2 | completo 2004-2023 | -2.29 (0.50) | -11.0% | 5.6% | -90% | 37% | 0.60 | -5.24 | 4899 |
| x3 | pre_publicacion 2004-2013 | -2.92 (0.36) | -15.5% | 6.2% | -81% | 34% | 0.52 | -7.41 | 2437 |
| x3 | post_publicacion 2014-2023 | -4.52 (0.66) | -19.1% | 5.0% | -88% | 28% | 0.38 | -9.06 | 2462 |
| x3 | completo 2004-2023 | -3.60 (0.50) | -17.3% | 5.6% | -98% | 31% | 0.45 | -8.24 | 4899 |

- ΔSharpe (x1, completo) -1.48 [-2.40, -0.72]; DSR N=51: 0.00.
- Diagnóstico, días de volatilidad alta (x1): pre_publicacion Sharpe 0.00, 0.02 pb/op, 864 ops; post_publicacion Sharpe -0.26, -1.58 pb/op, 705 ops; completo Sharpe -0.11, -0.70 pb/op, 1569 ops.
- Criterios: DSR ≥ 0,95 NO; IC95% ΔSharpe > 0 NO; Sharpe > B&H pre-publicación NO; Sharpe > B&H post-publicación NO; retorno medio > 0 con costes ×2 NO. **NO PASA**.

## 030b (solo largos)

| Costes | Periodo | Sharpe (B&H) | CAGR | Vol | MaxDD | WR | PF | pb/op | Ops |
|---|---|---|---|---|---|---|---|---|---|
| x0 | pre_publicacion 2004-2013 | 0.38 (0.36) | 3.1% | 4.4% | -9% | 53% | 1.12 | 1.27 | 1285 |
| x0 | post_publicacion 2014-2023 | -0.27 (0.66) | 0.4% | 3.2% | -17% | 48% | 0.92 | -0.65 | 1321 |
| x0 | completo 2004-2023 | 0.10 (0.50) | 1.7% | 3.8% | -17% | 50% | 1.03 | 0.30 | 2606 |
| x1 | pre_publicacion 2004-2013 | -0.51 (0.36) | -0.8% | 4.4% | -12% | 48% | 0.85 | -1.73 | 1285 |
| x1 | post_publicacion 2014-2023 | -1.50 (0.66) | -3.6% | 3.2% | -33% | 39% | 0.64 | -3.65 | 1321 |
| x1 | completo 2004-2023 | -0.92 (0.50) | -2.2% | 3.8% | -40% | 43% | 0.75 | -2.70 | 2606 |
| x2 | pre_publicacion 2004-2013 | -1.40 (0.36) | -4.6% | 4.4% | -38% | 41% | 0.64 | -4.73 | 1285 |
| x2 | post_publicacion 2014-2023 | -2.71 (0.66) | -7.3% | 3.2% | -53% | 34% | 0.45 | -6.65 | 1321 |
| x2 | completo 2004-2023 | -1.94 (0.50) | -6.0% | 3.9% | -71% | 37% | 0.55 | -5.70 | 2606 |
| x3 | pre_publicacion 2004-2013 | -2.27 (0.36) | -8.2% | 4.4% | -57% | 34% | 0.49 | -7.73 | 1285 |
| x3 | post_publicacion 2014-2023 | -3.88 (0.66) | -10.9% | 3.3% | -69% | 27% | 0.32 | -9.65 | 1321 |
| x3 | completo 2004-2023 | -2.93 (0.50) | -9.6% | 3.9% | -87% | 30% | 0.41 | -8.70 | 2606 |

- ΔSharpe (x1, completo) -1.42 [-2.29, -0.69]; DSR N=51: 0.00.
- Diagnóstico, días de volatilidad alta (x1): pre_publicacion Sharpe -0.04, -0.35 pb/op, 466 ops; post_publicacion Sharpe -0.28, -1.98 pb/op, 384 ops; completo Sharpe -0.14, -1.09 pb/op, 850 ops.
- Criterios: DSR ≥ 0,95 NO; IC95% ΔSharpe > 0 NO; Sharpe > B&H pre-publicación NO; Sharpe > B&H post-publicación NO; retorno medio > 0 con costes ×2 NO. **NO PASA**.

Regresión r13 ~ r1: pre_publicacion corr +0.136, R² 0.019 (n=2457); post_publicacion corr +0.054, R² 0.003 (n=2471); completo corr +0.099, R² 0.010 (n=4928).