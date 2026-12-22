# [027da] SMA 20/50 — dow

**Veredicto: NO PASA: DSR 0.75 < 0.95 con N=57; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.50, 0.04]**

- Hipótesis: las tendencias de precio persisten semanas (infrarreacción, flujos lentos); salir en caídas evita la cola.
- Periodo: 2009-04-01 → 2023-12-29 (14.73 años). N global = 57.
- Exposición neta media 62.8%; rotación 6.9×/año; coste 0.2%/año.
- Con costes ×3: Sharpe 0.75 (coste 0.6%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.79 | 8.4% | 9.7% | -11.4% | 0.74 | -4.7% | 4.1% |
| completo | B&H | 1.01 | 17.8% | 16.8% | -33.3% | 0.53 | -11.1% | 7.6% |
| IS | estrategia | 1.00 | 10.1% | 10.0% | -11.1% | 0.91 | -4.7% | 4.1% |
| IS | B&H | 1.31 | 20.8% | 15.3% | -15.1% | 1.38 | -7.0% | 5.7% |
| OOS | estrategia | 0.54 | 6.6% | 9.3% | -11.4% | 0.58 | -4.3% | 4.0% |
| OOS | B&H | 0.74 | 14.6% | 18.5% | -33.3% | 0.44 | -11.1% | 8.8% |

## 2. ¿Suerte?

- DSR = **0.75** con N = 57 (umbral 0,95). PSR frente a 0: 1.00. Historia mínima para PSR 95%: 4.5 años.
- Sharpe 0.79, IC95% bootstrap [0.31, 1.24].
- ΔSharpe frente a B&H: **-0.22**, IC95% [-0.50, 0.04], P(Δ ≤ 0) = 0.95.
- ΔMaxDD (positivo = cae menos): mediana 12.9%, IC95% [0.8%, 25.8%].
- MaxDD bootstrap: mediana -15.6%, peor 2,5% -26.4%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.910.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2009 | 29.5% | 53.0% |
| 2010 | 5.4% | 16.8% |
| 2011 | 0.8% | 9.6% |
| 2012 | 11.3% | 19.6% |
| 2013 | 21.0% | 33.5% |
| 2014 | 2.5% | 16.2% |
| 2015 | 0.0% | 4.0% |
| 2016 | 10.6% | 14.3% |
| 2017 | 20.3% | 30.4% |
| 2018 | 2.0% | 2.8% |
| 2019 | 8.6% | 29.0% |
| 2020 | 9.5% | 13.6% |
| 2021 | 7.4% | 19.5% |
| 2022 | -7.1% | -6.8% |
| 2023 | 7.0% | 18.6% |

## Notas

- Dow: 28 componentes a 2023-12 (sin DOW ni WBA), sesgo de supervivencia declarado.

## Figuras

![](equity_dd.png)
![](annual.png)
