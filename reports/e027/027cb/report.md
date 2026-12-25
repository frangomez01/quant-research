# [027cb] SMA 20/50 + ADX>20 — cripto

**Veredicto: NO PASA: DSR 0.54 < 0.95 con N=57; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.35, 1.06]**

- Hipótesis: filtrar con ADX deja solo las tendencias fuertes y evita los cruces falsos en rango.
- Periodo: 2018-01-17 → 2023-12-31 (5.96 años). N global = 57.
- Exposición neta media 41.9%; rotación 11.2×/año; coste 1.5%/año.
- Con costes ×3: Sharpe 0.94 (coste 4.5%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 1.00 | 45.9% | 47.1% | -52.7% | 0.87 | -24.0% | 19.8% |
| completo | B&H | 0.66 | 25.0% | 75.4% | -85.5% | 0.29 | -43.4% | 39.1% |
| IS | estrategia | 0.94 | 40.6% | 46.7% | -52.7% | 0.77 | -20.3% | 19.2% |
| IS | B&H | 0.58 | 16.5% | 79.5% | -85.5% | 0.19 | -43.4% | 41.5% |
| OOS | estrategia | 1.06 | 51.4% | 47.7% | -42.9% | 1.20 | -24.0% | 17.0% |
| OOS | B&H | 0.74 | 34.0% | 71.2% | -76.2% | 0.45 | -41.4% | 31.8% |

## 2. ¿Suerte?

- DSR = **0.54** con N = 57 (umbral 0,95). PSR frente a 0: 0.99. Historia mínima para PSR 95%: 2.8 años.
- Sharpe 1.00, IC95% bootstrap [0.17, 1.84].
- ΔSharpe frente a B&H: **0.34**, IC95% [-0.35, 1.06], P(Δ ≤ 0) = 0.17.
- ΔMaxDD (positivo = cae menos): mediana 29.2%, IC95% [4.9%, 52.7%].
- MaxDD bootstrap: mediana -51.9%, peor 2,5% -77.6%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.030.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2018 | -14.6% | -77.9% |
| 2019 | 46.6% | 42.3% |
| 2020 | 119.1% | 399.2% |
| 2021 | 221.7% | 210.3% |
| 2022 | -32.9% | -65.1% |
| 2023 | 60.7% | 122.2% |

## Notas

- Cripto: solo BTC y ETH, desde 2017-11; calendario de 7 días.

## Figuras

![](equity_dd.png)
![](annual.png)
