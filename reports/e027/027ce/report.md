# [027ce] Selector de régimen (ADX + pendiente SMA50) — cripto

**Veredicto: NO PASA: DSR 0.51 < 0.95 con N=57; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.40, 1.05]**

- Hipótesis: seguir la tendencia cuando la hay y comprar caídas cuando no; la regla elige el régimen.
- Periodo: 2018-01-17 → 2023-12-31 (5.96 años). N global = 57.
- Exposición neta media 35.6%; rotación 8.8×/año; coste 1.2%/año.
- Con costes ×3: Sharpe 0.91 (coste 3.5%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.96 | 41.1% | 44.0% | -42.1% | 0.98 | -19.5% | 15.6% |
| completo | B&H | 0.66 | 25.0% | 75.4% | -85.5% | 0.29 | -43.4% | 39.1% |
| IS | estrategia | 0.99 | 42.0% | 43.7% | -42.1% | 1.00 | -19.5% | 18.0% |
| IS | B&H | 0.58 | 16.5% | 79.5% | -85.5% | 0.19 | -43.4% | 41.5% |
| OOS | estrategia | 0.93 | 40.2% | 44.2% | -37.3% | 1.08 | -11.4% | 10.8% |
| OOS | B&H | 0.74 | 34.0% | 71.2% | -76.2% | 0.45 | -41.4% | 31.8% |

## 2. ¿Suerte?

- DSR = **0.51** con N = 57 (umbral 0,95). PSR frente a 0: 0.99. Historia mínima para PSR 95%: 3.0 años.
- Sharpe 0.96, IC95% bootstrap [0.13, 1.79].
- ΔSharpe frente a B&H: **0.31**, IC95% [-0.40, 1.05], P(Δ ≤ 0) = 0.21.
- ΔMaxDD (positivo = cae menos): mediana 32.5%, IC95% [9.6%, 55.7%].
- MaxDD bootstrap: mediana -48.2%, peor 2,5% -73.0%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.040.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2018 | -11.4% | -77.9% |
| 2019 | 64.0% | 42.3% |
| 2020 | 94.1% | 399.2% |
| 2021 | 153.2% | 210.3% |
| 2022 | -24.3% | -65.1% |
| 2023 | 44.0% | 122.2% |

## Notas

- Cripto: solo BTC y ETH, desde 2017-11; calendario de 7 días.

## Figuras

![](equity_dd.png)
![](annual.png)
