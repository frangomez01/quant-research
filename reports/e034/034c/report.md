# [034c] Precio > SMA(n), n por walk-forward — BTC

**Veredicto: NO PASA: DSR 0.87 < 0.95 con N=71; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.25, 0.63]**

- Hipótesis: sin flujos de caja que anclen el valor, los inversores aprenden del propio precio y la información se incorpora despacio; las entradas de minoristas y las liquidaciones alargan los movimientos.
- Periodo: 2014-01-01 → 2023-12-31 (10.01 años). N global = 71.
- Exposición neta media 52.5%; rotación 31.5×/año; coste 7.9%/año.
- Con costes ×3: Sharpe 0.78 (coste 23.6%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 1.11 | 54.1% | 48.2% | -70.5% | 0.77 | -23.1% | 16.6% |
| completo | B&H | 0.91 | 50.0% | 71.5% | -83.8% | 0.60 | -39.3% | 34.7% |
| IS | estrategia | 1.75 | 112.9% | 50.1% | -48.1% | 2.34 | -12.4% | 10.3% |
| IS | B&H | 1.37 | 108.9% | 73.4% | -80.8% | 1.35 | -32.2% | 27.5% |
| OOS | estrategia | 0.65 | 24.2% | 46.9% | -70.5% | 0.34 | -23.1% | 18.2% |
| OOS | B&H | 0.59 | 20.3% | 70.2% | -81.4% | 0.25 | -39.3% | 36.1% |

## 2. ¿Suerte?

- DSR = **0.87** con N = 71 (umbral 0,95). PSR frente a 0: 1.00. Historia mínima para PSR 95%: 2.1 años.
- Sharpe 1.11, IC95% bootstrap [0.41, 1.81].
- ΔSharpe frente a B&H: **0.20**, IC95% [-0.25, 0.63], P(Δ ≤ 0) = 0.21.
- ΔMaxDD (positivo = cae menos): mediana 19.7%, IC95% [-0.9%, 40.4%].
- MaxDD bootstrap: mediana -59.8%, peor 2,5% -83.8%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.002.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2014 | -21.8% | -56.0% |
| 2015 | 46.9% | 34.0% |
| 2016 | 92.8% | 125.5% |
| 2017 | 828.1% | 1336.7% |
| 2018 | -42.8% | -73.5% |
| 2019 | 58.7% | 94.4% |
| 2020 | 288.1% | 304.9% |
| 2021 | 2.4% | 59.7% |
| 2022 | -52.9% | -64.4% |
| 2023 | 115.9% | 155.5% |

## Notas

- Datos: PriceUSD de Coin Metrics (CC BY-NC 4.0).
- OJO: aquí 'IS' (2014-2017) es lo NO visto antes en el proyecto y 'OOS' (2018-2023) lo ya visto en [027].

## Figuras

![](equity_dd.png)
![](annual.png)
