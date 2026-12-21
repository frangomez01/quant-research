# Replicación del reel (italian_founder) — anunciado vs reproducido vs fuera de muestra

Generado por `scripts/e019_replication.py` (RESEARCH_LOG [019]). Reproducción: 2016-2023 (2024+ es holdout sellado). Fuera de muestra: desde el inicio de los datos hasta 2015. Costes ×1. Sharpe en exceso sobre T-bill.

| id | Estrategia | Anunciado WR / PF / años | Reproducido 2016-23 WR / PF / años | Previo WR / PF | Sharpe estr. (B&H) previo | Sharpe estr. (B&H) 2016-23 | Exposición | DSR N=43 | Veredicto |
|---|---|---|---|---|---|---|---|---|---|
| 019a | IBS < 0,20 (S&P 500) | 62% / 1.40 / 10/11 | 62% / 1.52 / 7/8 | 63% / 1.39 | 0.50 (0.41) | 0.65 (0.68) | 25% | 0.79 | **seguir investigando**: falla: DSR 0.79 ≥ 0,95; IC95% ΔSharpe > 0 (inf. -0.33); Sharpe > B&H 2016-23 (0.65 vs 0.68); parrilla 65% ≥ 2/3 |
| 019b | Turnaround Tuesday (Dow 30) | 58% / 1.52 / 9/11 | 60% / 1.65 / 7/8 | 54% / 1.34 | 0.45 (0.30) | 0.63 (0.63) | 17% | 0.58 | **seguir investigando**: falla: DSR 0.58 ≥ 0,95; IC95% ΔSharpe > 0 (inf. -0.30) |
| 019c | Ruptura rango 6 h (USD/JPY) | 48% / 1.19 / 9/11 | pendiente | | | | | | |
| 019d | Momentum absoluto 12 m (Nasdaq 100) | 61% / 1.64 / 8/11 | 68% / 1.98 / 5/8 | 60% / 1.83 | 0.55 (0.47) | 0.73 (0.80) | 79% | 0.92 | **seguir investigando**: falla: DSR 0.92 ≥ 0,95; IC95% ΔSharpe > 0 (inf. -0.13); Sharpe > B&H 2016-23 (0.73 vs 0.80) |

## Métricas completas (costes ×1)

### 019d Momentum absoluto 12 m (Nasdaq 100)

QQQ desde 1999-03-10 (retorno total); ^NDX (solo precio) antes. Señal: cierre de ^NDX.

| Periodo | Ops | WR | PF | Ret/op | CAGR | Sharpe | Sortino | MaxDD | Días DD | Expo | B&H CAGR | B&H Sharpe | B&H MaxDD | B&H a igual expo CAGR / MaxDD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| previo 1985-2015 | 10 | 80% | 49.64 | 58.85% | 14% | 0.55 | 0.79 | -47% | 2717 | 78% | 13% | 0.47 | -83% | 12% / -73% |
| reproduccion 2016-2023 | 4 | 75% | 62.84 | 37.25% | 15% | 0.73 | 1.01 | -29% | 493 | 84% | 19% | 0.80 | -35% | 16% / -30% |
| completo 1985-2023 | 15 | 80% | 63.09 | 60.06% | 14% | 0.59 | 0.83 | -47% | 2717 | 79% | 14% | 0.53 | -83% | 13% / -73% |

Win rate y PF por revisión mensual (cada mes invertido = una operación, como cuenta el reel): previo 60% / 1.83 (282 meses); reproduccion 68% / 1.98 (80 meses); completo 62% / 1.85 (363 meses). La tabla de arriba cuenta cada tramo continuo invertido como una operación.

- ΔSharpe vs B&H (completo): 0.06 [IC95% -0.13, 0.25]. DSR N=43: 0.92; DSR pesimista N=50: 0.91.
- Concentración (completo): 5 mejores operaciones = 19% del beneficio; mejor año (1999) = 14% del log-retorno.
- Parrilla: 86% de 7 celdas con Sharpe > B&H (periodo completo).
- Costes (completo): x1: Sharpe 0.59, PF 63.09; x2: Sharpe 0.59, PF 62.27; x3: Sharpe 0.59, PF 61.47; cfd: Sharpe 0.49, PF 42.44.
- Otros mercados (Sharpe estr. / B&H, completo): S&P 500 (SPY) 1993+: 0.52 / 0.48; Dow (DIA) 1998+: 0.36 / 0.43; DAX 1988+: 0.32 / 0.33; Euro Stoxx 50 2007+: -0.07 / 0.09.

### 019a IBS < 0,20 (S&P 500)

SPY (retorno total) desde 1993-01-29; las 15:55 se aproximan con el cierre (+2 pb por lado).

| Periodo | Ops | WR | PF | Ret/op | CAGR | Sharpe | Sortino | MaxDD | Días DD | Expo | B&H CAGR | B&H Sharpe | B&H MaxDD | B&H a igual expo CAGR / MaxDD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| previo 1993-2015 | 859 | 63% | 1.39 | 0.16% | 8% | 0.50 | 0.78 | -21% | 405 | 26% | 9% | 0.41 | -55% | 5% / -16% |
| reproduccion 2016-2023 | 275 | 62% | 1.52 | 0.22% | 8% | 0.65 | 1.07 | -18% | 534 | 23% | 13% | 0.68 | -34% | 4% / -9% |
| completo 1993-2023 | 1135 | 63% | 1.42 | 0.17% | 8% | 0.54 | 0.85 | -21% | 534 | 25% | 10% | 0.48 | -55% | 5% / -15% |

- ΔSharpe vs B&H (completo): 0.06 [IC95% -0.33, 0.42]. DSR N=43: 0.79; DSR pesimista N=63: 0.74.
- Concentración (completo): 5 mejores operaciones = 19% del beneficio; mejor año (2020) = 16% del log-retorno.
- Parrilla: 65% de 20 celdas con Sharpe > B&H (periodo completo).
- Costes (completo): x1: Sharpe 0.54, PF 1.42; x2: Sharpe 0.21, PF 1.16; x3: Sharpe -0.12, PF 0.95; cfd: Sharpe 0.48, PF 1.37.
- Otros mercados (Sharpe estr. / B&H, completo): Nasdaq 100 (QQQ) 1999+: 0.73 / 0.40; Dow (DIA) 1998+: 0.49 / 0.43; DAX 1988+: -0.46 / 0.33; Euro Stoxx 50 2007+: -0.35 / 0.09.
- Diagnóstico sin look-ahead (ejecución en la apertura siguiente): Sharpe previo 0.64, 2016-23 0.23, PF completo 1.41.

### 019b Turnaround Tuesday (Dow 30)

Futuro YM (continuo de Yahoo, sesión casi 24 h; el lunes empieza el domingo a las 18:00 ET). Retornos en exceso: Sharpe sin restar rf. El DAX no se usa: los datos de Yahoo no sirven.

| Periodo | Ops | WR | PF | Ret/op | CAGR | Sharpe | Sortino | MaxDD | Días DD | Expo | B&H CAGR | B&H Sharpe | B&H MaxDD | B&H a igual expo CAGR / MaxDD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| previo 2002-2015 | 314 | 54% | 1.34 | 0.20% | 4% | 0.45 | 0.74 | -19% | 546 | 18% | 4% | 0.30 | -54% | 1% / -12% |
| reproduccion 2016-2023 | 162 | 60% | 1.65 | 0.32% | 6% | 0.63 | 0.98 | -15% | 420 | 16% | 10% | 0.63 | -37% | 2% / -7% |
| completo 2002-2023 | 476 | 57% | 1.43 | 0.24% | 5% | 0.52 | 0.84 | -19% | 546 | 17% | 6% | 0.42 | -54% | 1% / -12% |

- ΔSharpe vs B&H (completo): 0.10 [IC95% -0.30, 0.47]. DSR N=43: 0.58; DSR pesimista N=54: 0.55.
- Concentración (completo): 5 mejores operaciones = 39% del beneficio; mejor año (2020) = 27% del log-retorno.
- Parrilla: 100% de 11 celdas con Sharpe > B&H (periodo completo).
- Costes (completo): x1: Sharpe 0.52, PF 1.43; x2: Sharpe 0.44, PF 1.35; x3: Sharpe 0.35, PF 1.27; cfd: Sharpe 0.50, PF 1.42.
- Otros mercados (Sharpe estr. / B&H, completo): S&P 500 (ES) 2000+: 0.45 / 0.36; Nasdaq 100 (NQ) 2000+: 0.28 / 0.38; Dow ETF (DIA, sesión de contado) 1998+: 0.37 / 0.43; Euro Stoxx 50 (índice de contado) 2007+: 0.06 / 0.09.
