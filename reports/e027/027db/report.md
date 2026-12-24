# [027db] SMA 20/50 + ADX>20 — dow

**Veredicto: NO PASA: DSR 0.65 < 0.95 con N=57; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.64, 0.01]**

- Hipótesis: filtrar con ADX deja solo las tendencias fuertes y evita los cruces falsos en rango.
- Periodo: 2009-04-01 → 2023-12-29 (14.73 años). N global = 57.
- Exposición neta media 38.8%; rotación 8.5×/año; coste 0.3%/año.
- Con costes ×3: Sharpe 0.63 (coste 0.8%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.71 | 5.5% | 6.6% | -12.6% | 0.43 | -3.8% | 3.0% |
| completo | B&H | 1.01 | 17.8% | 16.8% | -33.3% | 0.53 | -11.1% | 7.6% |
| IS | estrategia | 0.92 | 6.2% | 6.7% | -6.6% | 0.93 | -3.8% | 2.5% |
| IS | B&H | 1.31 | 20.8% | 15.3% | -15.1% | 1.38 | -7.0% | 5.7% |
| OOS | estrategia | 0.46 | 4.6% | 6.5% | -12.6% | 0.37 | -3.6% | 3.2% |
| OOS | B&H | 0.74 | 14.6% | 18.5% | -33.3% | 0.44 | -11.1% | 8.8% |

## 2. ¿Suerte?

- DSR = **0.65** con N = 57 (umbral 0,95). PSR frente a 0: 1.00. Historia mínima para PSR 95%: 5.7 años.
- Sharpe 0.71, IC95% bootstrap [0.26, 1.17].
- ΔSharpe frente a B&H: **-0.30**, IC95% [-0.64, 0.01], P(Δ ≤ 0) = 0.97.
- ΔMaxDD (positivo = cae menos): mediana 18.0%, IC95% [4.9%, 31.1%].
- MaxDD bootstrap: mediana -11.1%, peor 2,5% -19.4%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.820.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2009 | 16.7% | 53.0% |
| 2010 | 0.3% | 16.8% |
| 2011 | 1.3% | 9.6% |
| 2012 | 8.1% | 19.6% |
| 2013 | 11.3% | 33.5% |
| 2014 | 2.7% | 16.2% |
| 2015 | 2.2% | 4.0% |
| 2016 | 6.4% | 14.3% |
| 2017 | 14.4% | 30.4% |
| 2018 | 0.8% | 2.8% |
| 2019 | 7.1% | 29.0% |
| 2020 | -2.0% | 13.6% |
| 2021 | 5.0% | 19.5% |
| 2022 | -0.4% | -6.8% |
| 2023 | 8.5% | 18.6% |

## Notas

- Dow: 28 componentes a 2023-12 (sin DOW ni WBA), sesgo de supervivencia declarado.

## Figuras

![](equity_dd.png)
![](annual.png)
