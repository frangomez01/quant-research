# [027] Informe comparativo de la fase 0

N global = 57. Criterio: DSR ≥ 0,95 e IC95% de ΔSharpe frente a B&H (equiponderado, mismo universo) > 0.
**Pasan: 0 de 9.**

| id | estrategia | desde | Sharpe (B&H) | ΔSharpe [IC95%] | Sharpe OOS (B&H) | MaxDD (B&H) | CAGR (B&H) | DSR | p desplaz. | Sharpe estrés ×3 | |
|---|---|---|---|---|---|---|---|---|---|---|---|
| [027da](027da/report.md) | SMA 20/50 — dow | 2009-04-01 | 0.79 (1.01) | -0.22 [-0.50, +0.04] | 0.54 (0.74) | -11% (-33%) | 8.4% (17.8%) | 0.75 | 0.91 | 0.75 | NO |
| [027db](027db/report.md) | SMA 20/50 + ADX>20 — dow | 2009-04-01 | 0.71 (1.01) | -0.30 [-0.64, +0.01] | 0.46 (0.74) | -13% (-33%) | 5.5% (17.8%) | 0.65 | 0.82 | 0.63 | NO |
| [027dc](027dc/report.md) | RSI + Bollinger — dow | 2009-04-01 | 0.25 (1.01) | -0.76 [-1.10, -0.21] | 0.16 (0.74) | -24% (-33%) | 2.4% (17.8%) | 0.09 | 0.84 | 0.22 | NO |
| [027dd](027dd/report.md) | Momentum XS 12-1 top 5 — dow | 2009-04-01 | 0.74 (1.01) | -0.26 [-0.53, -0.02] | 0.54 (0.74) | -36% (-33%) | 15.1% (17.8%) | 0.70 | 0.97 | 0.72 | NO |
| [027de](027de/report.md) | Selector de régimen (ADX + pendiente SMA50) — dow | 2009-04-01 | 0.65 (1.01) | -0.35 [-0.70, -0.03] | 0.42 (0.74) | -11% (-33%) | 4.8% (17.8%) | 0.57 | 0.90 | 0.58 | NO |
| [027ca](027ca/report.md) | SMA 20/50 — cripto | 2018-01-17 | 0.88 (0.66) | +0.23 [-0.39, +0.89] | 0.96 (0.74) | -62% (-85%) | 40.0% (25.0%) | 0.43 | 0.03 | 0.83 | NO |
| [027cb](027cb/report.md) | SMA 20/50 + ADX>20 — cripto | 2018-01-17 | 1.00 (0.66) | +0.34 [-0.35, +1.06] | 1.06 (0.74) | -53% (-85%) | 45.9% (25.0%) | 0.54 | 0.03 | 0.94 | NO |
| [027cc](027cc/report.md) | RSI + Bollinger — cripto | 2018-01-17 | -0.01 (0.66) | -0.67 [-1.58, +0.20] | -0.04 (0.74) | -54% (-85%) | -2.2% (25.0%) | 0.01 | 0.73 | -0.07 | NO |
| [027ce](027ce/report.md) | Selector de régimen (ADX + pendiente SMA50) — cripto | 2018-01-17 | 0.96 (0.66) | +0.31 [-0.40, +1.05] | 0.93 (0.74) | -42% (-85%) | 41.1% (25.0%) | 0.51 | 0.04 | 0.91 | NO |

## Afirmaciones heredadas (diagnóstico, ΔSharpe pareado)

| universo | comparación | Δ [IC95%] |
|---|---|---|
| dow | b_menos_a | -0.08 [-0.27, +0.13] |
| dow | b_menos_a_OOS | -0.07 [-0.40, +0.29] |
| dow | e_menos_a | -0.14 [-0.34, +0.11] |
| dow | e_menos_a_OOS | -0.12 [-0.44, +0.23] |
| cripto | b_menos_a | +0.12 [-0.17, +0.44] |
| cripto | b_menos_a_OOS | +0.10 [-0.14, +0.32] |
| cripto | e_menos_a | +0.08 [-0.35, +0.49] |
| cripto | e_menos_a_OOS | -0.03 [-0.49, +0.40] |
