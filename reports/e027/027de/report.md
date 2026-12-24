# [027de] Selector de régimen (ADX + pendiente SMA50) — dow

**Veredicto: NO PASA: DSR 0.57 < 0.95 con N=57; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.70, -0.03]**

- Hipótesis: seguir la tendencia cuando la hay y comprar caídas cuando no; la regla elige el régimen.
- Periodo: 2009-04-01 → 2023-12-29 (14.73 años). N global = 57.
- Exposición neta media 35.9%; rotación 7.9×/año; coste 0.2%/año.
- Con costes ×3: Sharpe 0.58 (coste 0.7%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.65 | 4.8% | 6.2% | -11.3% | 0.43 | -3.8% | 2.8% |
| completo | B&H | 1.01 | 17.8% | 16.8% | -33.3% | 0.53 | -11.1% | 7.6% |
| IS | estrategia | 0.86 | 5.4% | 6.2% | -6.6% | 0.81 | -3.8% | 2.5% |
| IS | B&H | 1.31 | 20.8% | 15.3% | -15.1% | 1.38 | -7.0% | 5.7% |
| OOS | estrategia | 0.42 | 4.2% | 6.1% | -11.3% | 0.37 | -3.6% | 2.8% |
| OOS | B&H | 0.74 | 14.6% | 18.5% | -33.3% | 0.44 | -11.1% | 8.8% |

## 2. ¿Suerte?

- DSR = **0.57** con N = 57 (umbral 0,95). PSR frente a 0: 0.99. Historia mínima para PSR 95%: 6.6 años.
- Sharpe 0.65, IC95% bootstrap [0.23, 1.09].
- ΔSharpe frente a B&H: **-0.35**, IC95% [-0.70, -0.03], P(Δ ≤ 0) = 0.98.
- ΔMaxDD (positivo = cae menos): mediana 18.4%, IC95% [5.3%, 31.7%].
- MaxDD bootstrap: mediana -10.6%, peor 2,5% -18.5%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.898.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2009 | 12.0% | 53.0% |
| 2010 | -0.6% | 16.8% |
| 2011 | 1.3% | 9.6% |
| 2012 | 8.0% | 19.6% |
| 2013 | 11.6% | 33.5% |
| 2014 | 2.5% | 16.2% |
| 2015 | 2.5% | 4.0% |
| 2016 | 5.4% | 14.3% |
| 2017 | 13.8% | 30.4% |
| 2018 | 1.1% | 2.8% |
| 2019 | 5.9% | 29.0% |
| 2020 | -1.3% | 13.6% |
| 2021 | 5.0% | 19.5% |
| 2022 | -1.3% | -6.8% |
| 2023 | 7.0% | 18.6% |

## Notas

- Dow: 28 componentes a 2023-12 (sin DOW ni WBA), sesgo de supervivencia declarado.

## Figuras

![](equity_dd.png)
![](annual.png)
