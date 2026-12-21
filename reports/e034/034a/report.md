# [034a] SMA 20/50 — BTC

**Veredicto: NO PASA: DSR 0.86 < 0.95 con N=71; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.29, 0.62]**

- Hipótesis: sin flujos de caja que anclen el valor, los inversores aprenden del propio precio y la información se incorpora despacio; las entradas de minoristas y las liquidaciones alargan los movimientos.
- Periodo: 2014-01-01 → 2023-12-31 (10.01 años). N global = 71.
- Exposición neta media 54.2%; rotación 7.3×/año; coste 1.8%/año.
- Con costes ×3: Sharpe 1.02 (coste 5.5%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 1.09 | 54.9% | 50.5% | -75.2% | 0.73 | -24.9% | 21.4% |
| completo | B&H | 0.91 | 50.0% | 71.5% | -83.8% | 0.60 | -39.3% | 34.7% |
| IS | estrategia | 1.64 | 110.9% | 54.1% | -34.1% | 3.26 | -22.6% | 18.3% |
| IS | B&H | 1.37 | 108.9% | 73.4% | -80.8% | 1.35 | -32.2% | 27.5% |
| OOS | estrategia | 0.68 | 26.0% | 47.9% | -71.6% | 0.36 | -24.9% | 21.9% |
| OOS | B&H | 0.59 | 20.3% | 70.2% | -81.4% | 0.25 | -39.3% | 36.1% |

## 2. ¿Suerte?

- DSR = **0.86** con N = 71 (umbral 0,95). PSR frente a 0: 1.00. Historia mínima para PSR 95%: 2.2 años.
- Sharpe 1.09, IC95% bootstrap [0.39, 1.78].
- ΔSharpe frente a B&H: **0.18**, IC95% [-0.29, 0.62], P(Δ ≤ 0) = 0.23.
- ΔMaxDD (positivo = cae menos): mediana 18.6%, IC95% [-2.5%, 38.8%].
- MaxDD bootstrap: mediana -61.2%, peor 2,5% -84.1%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.021.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2014 | -27.4% | -56.0% |
| 2015 | 81.8% | 34.0% |
| 2016 | 121.0% | 125.5% |
| 2017 | 580.3% | 1336.7% |
| 2018 | -59.8% | -73.5% |
| 2019 | 56.6% | 94.4% |
| 2020 | 258.5% | 304.9% |
| 2021 | 109.3% | 59.7% |
| 2022 | -44.9% | -64.4% |
| 2023 | 53.9% | 155.5% |

## Notas

- Datos: PriceUSD de Coin Metrics (CC BY-NC 4.0).
- OJO: aquí 'IS' (2014-2017) es lo NO visto antes en el proyecto y 'OOS' (2018-2023) lo ya visto en [027].

## Figuras

![](equity_dd.png)
![](annual.png)
