# [034b] Media de precio > SMA(10, 20, 50, 100, 200) — BTC

**Veredicto: NO PASA: DSR 0.94 < 0.95 con N=71; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.05, 0.66]**

- Hipótesis: sin flujos de caja que anclen el valor, los inversores aprenden del propio precio y la información se incorpora despacio; las entradas de minoristas y las liquidaciones alargan los movimientos.
- Periodo: 2014-01-01 → 2023-12-31 (10.01 años). N global = 71.
- Exposición neta media 54.5%; rotación 25.3×/año; coste 6.3%/año.
- Con costes ×3: Sharpe 0.95 (coste 19.0%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 1.23 | 60.3% | 45.7% | -59.7% | 1.01 | -20.2% | 15.3% |
| completo | B&H | 0.91 | 50.0% | 71.5% | -83.8% | 0.60 | -39.3% | 34.7% |
| IS | estrategia | 1.80 | 118.5% | 50.3% | -42.9% | 2.76 | -13.5% | 12.4% |
| IS | B&H | 1.37 | 108.9% | 73.4% | -80.8% | 1.35 | -32.2% | 27.5% |
| OOS | estrategia | 0.79 | 30.5% | 42.4% | -54.3% | 0.56 | -20.2% | 16.3% |
| OOS | B&H | 0.59 | 20.3% | 70.2% | -81.4% | 0.25 | -39.3% | 36.1% |

## 2. ¿Suerte?

- DSR = **0.94** con N = 71 (umbral 0,95). PSR frente a 0: 1.00. Historia mínima para PSR 95%: 1.7 años.
- Sharpe 1.23, IC95% bootstrap [0.53, 1.94].
- ΔSharpe frente a B&H: **0.32**, IC95% [-0.05, 0.66], P(Δ ≤ 0) = 0.04.
- ΔMaxDD (positivo = cae menos): mediana 24.3%, IC95% [7.2%, 41.9%].
- MaxDD bootstrap: mediana -55.2%, peor 2,5% -78.0%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.013.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2014 | -17.3% | -56.0% |
| 2015 | 42.0% | 34.0% |
| 2016 | 91.5% | 125.5% |
| 2017 | 915.3% | 1336.7% |
| 2018 | -42.7% | -73.5% |
| 2019 | 61.6% | 94.4% |
| 2020 | 214.2% | 304.9% |
| 2021 | 43.6% | 59.7% |
| 2022 | -37.6% | -64.4% |
| 2023 | 89.0% | 155.5% |

## Notas

- Datos: PriceUSD de Coin Metrics (CC BY-NC 4.0).
- OJO: aquí 'IS' (2014-2017) es lo NO visto antes en el proyecto y 'OOS' (2018-2023) lo ya visto en [027].

## Figuras

![](equity_dd.png)
![](annual.png)
