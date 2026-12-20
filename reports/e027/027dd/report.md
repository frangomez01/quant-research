# [027dd] Momentum XS 12-1 top 5 — dow

**Veredicto: NO PASA: DSR 0.70 < 0.95 con N=57; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.53, -0.02]**

- Hipótesis: momentum entre acciones (Jegadeesh-Titman): los ganadores de 12-1 meses siguen ganando.
- Periodo: 2009-04-01 → 2023-12-29 (14.73 años). N global = 57.
- Exposición neta media 100.0%; rotación 7.0×/año; coste 0.2%/año.
- Con costes ×3: Sharpe 0.72 (coste 0.6%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.74 | 15.1% | 20.7% | -36.3% | 0.42 | -13.0% | 8.3% |
| completo | B&H | 1.01 | 17.8% | 16.8% | -33.3% | 0.53 | -11.1% | 7.6% |
| IS | estrategia | 0.96 | 18.0% | 19.1% | -23.5% | 0.76 | -8.6% | 7.2% |
| IS | B&H | 1.31 | 20.8% | 15.3% | -15.1% | 1.38 | -7.0% | 5.7% |
| OOS | estrategia | 0.54 | 12.0% | 22.3% | -36.3% | 0.33 | -13.0% | 9.1% |
| OOS | B&H | 0.74 | 14.6% | 18.5% | -33.3% | 0.44 | -11.1% | 8.8% |

## 2. ¿Suerte?

- DSR = **0.70** con N = 57 (umbral 0,95). PSR frente a 0: 1.00. Historia mínima para PSR 95%: 5.0 años.
- Sharpe 0.74, IC95% bootstrap [0.30, 1.19].
- ΔSharpe frente a B&H: **-0.26**, IC95% [-0.53, -0.02], P(Δ ≤ 0) = 0.98.
- ΔMaxDD (positivo = cae menos): mediana -5.1%, IC95% [-18.3%, 1.5%].
- MaxDD bootstrap: mediana -35.8%, peor 2,5% -56.1%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.967.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2009 | 31.3% | 53.0% |
| 2010 | 39.7% | 16.8% |
| 2011 | 7.1% | 9.6% |
| 2012 | 27.5% | 19.6% |
| 2013 | 25.5% | 33.5% |
| 2014 | 8.4% | 16.2% |
| 2015 | 7.1% | 4.0% |
| 2016 | -1.3% | 14.3% |
| 2017 | 36.6% | 30.4% |
| 2018 | -6.3% | 2.8% |
| 2019 | 20.1% | 29.0% |
| 2020 | 10.2% | 13.6% |
| 2021 | 11.1% | 19.5% |
| 2022 | 5.5% | -6.8% |
| 2023 | 10.9% | 18.6% |

## Notas

- Dow: 28 componentes a 2023-12 (sin DOW ni WBA), sesgo de supervivencia declarado.

## Figuras

![](equity_dd.png)
![](annual.png)
