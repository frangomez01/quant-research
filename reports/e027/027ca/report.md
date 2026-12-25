# [027ca] SMA 20/50 — cripto

**Veredicto: NO PASA: DSR 0.43 < 0.95 con N=57; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.39, 0.89]**

- Hipótesis: las tendencias de precio persisten semanas (infrarreacción, flujos lentos); salir en caídas evita la cola.
- Periodo: 2018-01-17 → 2023-12-31 (5.96 años). N global = 57.
- Exposición neta media 49.8%; rotación 9.0×/año; coste 1.3%/año.
- Con costes ×3: Sharpe 0.83 (coste 3.9%/año).

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.88 | 40.0% | 50.6% | -61.8% | 0.65 | -23.9% | 22.4% |
| completo | B&H | 0.66 | 25.0% | 75.4% | -85.5% | 0.29 | -43.4% | 39.1% |
| IS | estrategia | 0.80 | 33.6% | 50.9% | -61.8% | 0.54 | -23.3% | 22.7% |
| IS | B&H | 0.58 | 16.5% | 79.5% | -85.5% | 0.19 | -43.4% | 41.5% |
| OOS | estrategia | 0.96 | 46.5% | 50.4% | -49.2% | 0.94 | -23.9% | 17.9% |
| OOS | B&H | 0.74 | 34.0% | 71.2% | -76.2% | 0.45 | -41.4% | 31.8% |

## 2. ¿Suerte?

- DSR = **0.43** con N = 57 (umbral 0,95). PSR frente a 0: 0.98. Historia mínima para PSR 95%: 3.5 años.
- Sharpe 0.88, IC95% bootstrap [-0.01, 1.72].
- ΔSharpe frente a B&H: **0.23**, IC95% [-0.39, 0.89], P(Δ ≤ 0) = 0.25.
- ΔMaxDD (positivo = cae menos): mediana 22.5%, IC95% [-0.5%, 44.5%].
- MaxDD bootstrap: mediana -58.8%, peor 2,5% -84.3%.
- p-valor frente a sus propias posiciones desplazadas al azar: 0.031.

## 3. Años

| Año | Estrategia | B&H |
|---|---|---|
| 2018 | -38.2% | -77.9% |
| 2019 | 14.1% | 42.3% |
| 2020 | 234.2% | 399.2% |
| 2021 | 243.0% | 210.3% |
| 2022 | -37.8% | -65.1% |
| 2023 | 47.3% | 122.2% |

## Notas

- Cripto: solo BTC y ETH, desde 2017-11; calendario de 7 días.

## Figuras

![](equity_dd.png)
![](annual.png)
