# [028-base] Momentum 12-1 top 20 sin filtro

**Veredicto: NO PASA: DSR 0.15 < 0.95 con N=58; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.65, 0.27]**

- Hipótesis: rama de control
- Periodo: 2014-06-02 → 2023-12-29 (9.58 años). N global = 58.
- Exposición neta media 100.0%; rotación 9.4×/año; coste 0.3%/año.

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.41 | 9.7% | 30.4% | -43.6% | 0.22 | -19.5% | 15.7% |
| completo | B&H | 0.58 | 11.6% | 20.4% | -40.7% | 0.29 | -21.2% | 11.3% |

## 2. ¿Suerte?

- DSR = **0.15** con N = 58 (umbral 0,95). PSR frente a 0: 0.90. Historia mínima para PSR 95%: 16.1 años.
- Sharpe 0.41, IC95% bootstrap [-0.16, 0.98].
- ΔSharpe frente a B&H: **-0.16**, IC95% [-0.65, 0.27], P(Δ ≤ 0) = 0.77.
- ΔMaxDD (positivo = cae menos): mediana -13.8%, IC95% [-35.7%, 2.2%].
- MaxDD bootstrap: mediana -52.8%, peor 2,5% -80.0%.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2014 | 9.3% | 7.9% |
| 2015 | -2.5% | -3.3% |
| 2016 | -10.8% | 17.8% |
| 2017 | 22.5% | 24.8% |
| 2018 | -9.9% | -8.1% |
| 2019 | 25.7% | 28.7% |
| 2020 | 80.6% | 28.4% |
| 2021 | -0.5% | 22.9% |
| 2022 | 3.6% | -17.8% |
| 2023 | -1.5% | 21.8% |

## Figuras

![](equity_dd.png)
![](annual.png)
