# [027cc] RSI + Bollinger — cripto

**Veredicto: NO PASA: DSR 0.01 < 0.95 con N=57; IC 95% de ΔSharpe vs benchmark incluye 0 [-1.58, 0.20]**

- Hipótesis: las caídas bruscas dentro de un rango revierten (sobrerreacción de corto plazo).
- Periodo: 2018-01-17 → 2023-12-31 (5.96 años). N global = 57.
- Exposición neta media 11.8%; rotación 4.9×/año; coste 0.8%/año.
- Con costes ×3: Sharpe -0.07 (coste 2.3%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | -0.01 | -2.2% | 27.5% | -53.8% | -0.04 | -33.2% | 17.9% |
| completo | B&H | 0.66 | 25.0% | 75.4% | -85.5% | 0.29 | -43.4% | 39.1% |
| IS | estrategia | 0.01 | -3.0% | 30.9% | -53.0% | -0.06 | -33.2% | 21.3% |
| IS | B&H | 0.58 | 16.5% | 79.5% | -85.5% | 0.19 | -43.4% | 41.5% |
| OOS | estrategia | -0.04 | -1.4% | 23.8% | -34.7% | -0.04 | -18.6% | 14.6% |
| OOS | B&H | 0.74 | 34.0% | 71.2% | -76.2% | 0.45 | -41.4% | 31.8% |

## 2. ¿Suerte?

- DSR = **0.01** con N = 57 (umbral 0,95). PSR frente a 0: 0.49. Historia mínima para PSR 95%: — años.
- Sharpe -0.01, IC95% bootstrap [-0.74, 0.76].
- ΔSharpe frente a B&H: **-0.67**, IC95% [-1.58, 0.20], P(Δ ≤ 0) = 0.93.
- ΔMaxDD (positivo = cae menos): mediana 29.7%, IC95% [0.8%, 59.8%].
- MaxDD bootstrap: mediana -52.5%, peor 2,5% -83.9%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.734.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2018 | -24.0% | -77.9% |
| 2019 | 9.1% | 42.3% |
| 2020 | 10.2% | 399.2% |
| 2021 | -0.4% | 210.3% |
| 2022 | -21.1% | -65.1% |
| 2023 | 22.0% | 122.2% |

## Notas

- Cripto: solo BTC y ETH, desde 2017-11; calendario de 7 días.

## Figuras

![](equity_dd.png)
![](annual.png)
