# [036] Cartera de primas de riesgo

**Veredicto: NO PASA: DSR 0.19 < 0.95 con N=105; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.50, 0.34]**

- Hipótesis: Cuatro primas con pagadores distintos, a igual riesgo, caen menos que SPY con un Sharpe parecido.
- Periodo: 2007-04-04 → 2023-12-29 (16.73 años). N global = 105.
- Exposición neta media 121.4%; rotación 4.7×/año; coste 1.3%/año.

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.40 | 4.5% | 9.6% | -28.2% | 0.16 | -10.1% | 6.1% |
| completo | B&H | 0.50 | 9.5% | 20.2% | -55.2% | 0.17 | -16.5% | 9.9% |
| IS | estrategia | 0.77 | 7.0% | 8.5% | -21.7% | 0.32 | -10.1% | 6.1% |
| IS | B&H | 0.36 | 6.3% | 21.7% | -55.2% | 0.11 | -16.5% | 10.2% |
| OOS | estrategia | 0.08 | 1.9% | 10.6% | -28.2% | 0.07 | -9.0% | 6.0% |
| OOS | B&H | 0.68 | 13.2% | 18.4% | -33.7% | 0.39 | -12.5% | 9.5% |

## 2. ¿Suerte?

- DSR = **0.19** con N = 105 (umbral 0,95). PSR frente a 0: 0.94. Historia mínima para PSR 95%: 17.8 años.
- Sharpe 0.40, IC95% bootstrap [-0.11, 0.96].
- ΔSharpe frente a B&H: **-0.10**, IC95% [-0.50, 0.34], P(Δ ≤ 0) = 0.68.
- ΔMaxDD (positivo = cae menos): mediana 13.4%, IC95% [-2.7%, 31.9%].
- MaxDD bootstrap: mediana -28.2%, peor 2,5% -50.8%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.414.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2007 | 8.8% | 3.2% |
| 2008 | -8.9% | -36.8% |
| 2009 | 12.0% | 26.4% |
| 2010 | 9.6% | 15.1% |
| 2011 | 11.1% | 1.9% |
| 2012 | 8.1% | 16.0% |
| 2013 | 7.1% | 32.3% |
| 2014 | 13.4% | 13.5% |
| 2015 | 1.5% | 1.2% |
| 2016 | 2.2% | 12.0% |
| 2017 | 11.9% | 21.7% |
| 2018 | -8.7% | -4.6% |
| 2019 | 15.4% | 31.2% |
| 2020 | -12.1% | 18.3% |
| 2021 | 11.9% | 28.7% |
| 2022 | -3.3% | -18.2% |
| 2023 | 1.1% | 26.2% |

## Notas

- Sin parámetros ajustados: IS y OOS son solo mitades (2007-2015 y 2016-2023).
- El veredicto de este informe es el de alpha; el pre-registrado para [036] está en e036_risk_premia.json.

## Figuras

![](equity_dd.png)
![](annual.png)
