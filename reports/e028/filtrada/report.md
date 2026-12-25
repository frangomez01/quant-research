# [028] Momentum 12-1 top 20 filtrado por 13F

**Veredicto: NO PASA: DSR 0.40 < 0.95 con N=58; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.38, 0.49]**

- Hipótesis: ver RESEARCH_LOG [028]
- Periodo: 2014-06-02 → 2023-12-29 (9.58 años). N global = 58.
- Exposición neta media 100.0%; rotación 10.3×/año; coste 0.3%/año.
- Con costes ×3: Sharpe 0.65 (coste 0.9%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.67 | 19.8% | 33.2% | -44.8% | 0.44 | -32.8% | 16.2% |
| completo | B&H | 0.58 | 11.6% | 20.4% | -40.7% | 0.29 | -21.2% | 11.3% |

## 2. ¿Suerte?

- DSR = **0.40** con N = 58 (umbral 0,95). PSR frente a 0: 0.98. Historia mínima para PSR 95%: 5.8 años.
- Sharpe 0.67, IC95% bootstrap [0.14, 1.18].
- ΔSharpe frente a B&H: **0.09**, IC95% [-0.38, 0.49], P(Δ ≤ 0) = 0.36.
- ΔMaxDD (positivo = cae menos): mediana -7.8%, IC95% [-27.7%, 7.1%].
- MaxDD bootstrap: mediana -47.2%, peor 2,5% -71.4%.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2014 | 9.3% | 7.9% |
| 2015 | 4.5% | -3.3% |
| 2016 | 1.0% | 17.8% |
| 2017 | 23.4% | 24.8% |
| 2018 | 5.2% | -8.1% |
| 2019 | 28.3% | 28.7% |
| 2020 | 66.9% | 28.4% |
| 2021 | 54.6% | 22.9% |
| 2022 | 5.7% | -17.8% |
| 2023 | 8.0% | 21.8% |

## Notas

- Benchmark: equiponderado del universo 13F punto en el tiempo.

## Figuras

![](equity_dd.png)
![](annual.png)
