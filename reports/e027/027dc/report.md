# [027dc] RSI + Bollinger — dow

**Veredicto: NO PASA: DSR 0.09 < 0.95 con N=57; IC 95% de ΔSharpe vs benchmark incluye 0 [-1.10, -0.21]**

- Hipótesis: las caídas bruscas dentro de un rango revierten (sobrerreacción de corto plazo).
- Periodo: 2009-04-01 → 2023-12-29 (14.73 años). N global = 57.
- Exposición neta media 7.3%; rotación 2.7×/año; coste 0.1%/año.
- Con costes ×3: Sharpe 0.22 (coste 0.2%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.25 | 2.4% | 6.9% | -24.0% | 0.10 | -8.6% | 1.8% |
| completo | B&H | 1.01 | 17.8% | 16.8% | -33.3% | 0.53 | -11.1% | 7.6% |
| IS | estrategia | 0.48 | 1.9% | 3.9% | -6.0% | 0.32 | -1.1% | 0.7% |
| IS | B&H | 1.31 | 20.8% | 15.3% | -15.1% | 1.38 | -7.0% | 5.7% |
| OOS | estrategia | 0.16 | 2.9% | 9.0% | -24.0% | 0.12 | -8.6% | 2.6% |
| OOS | B&H | 0.74 | 14.6% | 18.5% | -33.3% | 0.44 | -11.1% | 8.8% |

## 2. ¿Suerte?

- DSR = **0.09** con N = 57 (umbral 0,95). PSR frente a 0: 0.83. Historia mínima para PSR 95%: 44.8 años.
- Sharpe 0.25, IC95% bootstrap [-0.06, 0.87].
- ΔSharpe frente a B&H: **-0.76**, IC95% [-1.10, -0.21], P(Δ ≤ 0) = 1.00.
- ΔMaxDD (positivo = cae menos): mediana 10.9%, IC95% [2.2%, 22.7%].
- MaxDD bootstrap: mediana -21.1%, peor 2,5% -34.8%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.836.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2009 | 0.2% | 53.0% |
| 2010 | 0.9% | 16.8% |
| 2011 | 0.2% | 9.6% |
| 2012 | 2.6% | 19.6% |
| 2013 | 2.1% | 33.5% |
| 2014 | 4.1% | 16.2% |
| 2015 | 4.4% | 4.0% |
| 2016 | 0.7% | 14.3% |
| 2017 | 1.1% | 30.4% |
| 2018 | 6.9% | 2.8% |
| 2019 | 5.4% | 29.0% |
| 2020 | -7.2% | 13.6% |
| 2021 | 2.6% | 19.5% |
| 2022 | 5.9% | -6.8% |
| 2023 | 5.9% | 18.6% |

## Notas

- Dow: 28 componentes a 2023-12 (sin DOW ni WBA), sesgo de supervivencia declarado.

## Figuras

![](equity_dd.png)
![](annual.png)
