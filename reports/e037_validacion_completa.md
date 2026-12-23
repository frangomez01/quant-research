# [037] Tablas: validacion completa

2016-01-04 → 2026-12-21. Generado por `scripts/e037_ibs_trend_voltarget.py`; lectura en RESEARCH_LOG [037].

## Coste base: 2 pb por lado

| | CAGR | Volatilidad | Sharpe | Caída máxima | Exposición media | Operaciones |
|---|---|---|---|---|---|---|
| 1. IBS con tendencia | 8,5 % | 8,0 % | 0,78 | −11,7 % | 25 % | 497 |
| 2. Volatilidad objetivo | 11,3 % | 11,6 % | 0,78 | −15,1 % | 83 % | 144 |
| Cartera 80/20 | 10,8 % | 10,3 % | 0,83 | −13,3 % | 71 % | 641 |
| Control de la 2 (SPY a peso fijo) | 12,3 % | 14,7 % | 0,71 | −28,3 % | 83 % | 132 |
| SPY buy & hold | 14,2 % | 17,8 % | 0,71 | −33,7 % | 100 % | 1 |

## Coste doble: 4 pb por lado

| | CAGR | Volatilidad | Sharpe | Caída máxima | Exposición media | Operaciones |
|---|---|---|---|---|---|---|
| 1. IBS con tendencia | 7,6 % | 8,0 % | 0,66 | −11,9 % | 25 % | 497 |
| 2. Volatilidad objetivo | 11,2 % | 11,6 % | 0,78 | −15,1 % | 83 % | 144 |
| Cartera 80/20 | 10,6 % | 10,3 % | 0,81 | −13,3 % | 71 % | 641 |
| Control de la 2 (SPY a peso fijo) | 12,3 % | 14,7 % | 0,71 | −28,3 % | 83 % | 132 |
| SPY buy & hold | 14,2 % | 17,8 % | 0,71 | −33,7 % | 100 % | 1 |

En la 1, operación = compra y venta. En la 2 y su control, cada reajuste de peso.

## Sensibilidad de la candidata 1

| Entrada | Salida | Operaciones | Sharpe | p95 del azar | Percentil | Gana | Gana con 4 pb |
|---|---|---|---|---|---|---|---|
| 0,15 | 0,7 | 422 | 0,71 | 0,68 | 95,8 | sí | sí |
| 0,15 | 0,8 | 407 | 0,82 | 0,70 | 98,3 | sí | sí |
| 0,15 | 0,9 | 386 | 1,07 | 0,76 | 99,7 | sí | sí |
| 0,20 | 0,7 | 522 | 0,76 | 0,71 | 97,4 | sí | sí |
| 0,20 | 0,8 | 497 | 0,78 | 0,72 | 97,3 | sí | sí |
| 0,20 | 0,9 | 456 | 0,90 | 0,74 | 98,8 | sí | sí |
| 0,25 | 0,7 | 619 | 0,62 | 0,68 | 91,9 | no | no |
| 0,25 | 0,8 | 581 | 0,64 | 0,68 | 91,9 | no | no |
| 0,25 | 0,9 | 524 | 0,78 | 0,74 | 96,8 | sí | sí |

## Sensibilidad de la candidata 2

| Objetivo | Ventana | Exposición | Reajustes | Sharpe | Sharpe del control | Gana | Gana con 4 pb |
|---|---|---|---|---|---|---|---|
| 10 % | 20 | 75 % | 176 | 0,789 | 0,707 | sí | sí |
| 10 % | 40 | 74 % | 119 | 0,686 | 0,707 | no | no |
| 10 % | 60 | 73 % | 82 | 0,668 | 0,707 | no | no |
| 12 % | 20 | 83 % | 144 | 0,781 | 0,706 | sí | sí |
| 12 % | 40 | 82 % | 86 | 0,729 | 0,706 | sí | sí |
| 12 % | 60 | 81 % | 67 | 0,680 | 0,706 | no | no |
| 15 % | 20 | 88 % | 95 | 0,746 | 0,706 | sí | sí |
| 15 % | 40 | 88 % | 54 | 0,714 | 0,706 | sí | sí |
| 15 % | 60 | 88 % | 45 | 0,684 | 0,706 | no | no |

## Inferencia

| | DSR (N = 124) | ΔSharpe frente a su control [IC95 %] | ΔSharpe frente a SPY [IC95 %] |
|---|---|---|---|
| 1. IBS con tendencia | 0,48 | 0,26 [−0,31; 0,80] | 0,07 [−0,58; 0,66] |
| 2. Volatilidad objetivo | 0,49 | 0,07 [−0,15; 0,28] | 0,08 [−0,15; 0,29] |
| Cartera 80/20 | 0,55 | 0,12 [−0,13; 0,36] | 0,12 [−0,13; 0,36] |

La cartera no tiene control propio: se compara con SPY.

## Correlación de retornos

Candidata 1 con candidata 2: 0,56 diaria y 0,42 mensual. Con SPY: 0,45 la 1 y 0,90 la 2 (diaria).

## Resultado por año

| Año | 1. IBS con tendencia | 2. Volatilidad objetivo | Cartera 80/20 | Control de la 2 (SPY a peso fijo) | SPY buy & hold |
|---|---|---|---|---|---|
| 2016 | 2,6 % | 9,1 % | 7,9 % | 10,0 % | 12,0 % |
| 2017 | 9,9 % | 21,7 % | 19,3 % | 17,9 % | 21,7 % |
| 2018 | 0,8 % | −3,2 % | −2,3 % | −3,3 % | −4,6 % |
| 2019 | 10,6 % | 22,6 % | 20,2 % | 25,9 % | 31,2 % |
| 2020 | 34,8 % | 9,5 % | 14,3 % | 15,9 % | 18,3 % |
| 2021 | 21,2 % | 22,5 % | 22,3 % | 23,4 % | 28,7 % |
| 2022 | −3,5 % | −11,3 % | −9,7 % | −14,8 % | −18,2 % |
| 2023 | 8,7 % | 21,2 % | 18,7 % | 22,5 % | 26,2 % |
| 2024 | 7,0 % | 21,9 % | 18,8 % | 21,4 % | 24,9 % |
| 2025 | 3,1 % | 10,8 % | 9,3 % | 15,4 % | 17,7 % |
| 2026 | 3,3 % | 5,0 % | 4,8 % | 7,8 % | 8,5 % |

## Por tramos (sin efecto en los criterios)

| Tramo | Sharpe de la 1 | p95 del azar | Percentil | Sharpe de la 2 | Su control | SPY |
|---|---|---|---|---|---|---|
| 2016-01-04 → 2023-12-29 | 1,07 | 0,82 | 99,8 | 0,83 | 0,68 | 0,68 |
| 2024-01-02 → 2026-12-21 | 0,12 | 0,93 | 38,0 | 0,67 | 0,78 | 0,79 |

![Curvas de capital y caídas](figures/e037_validacion_completa_curvas.png)

![Control al azar](figures/e037_validacion_completa_azar.png)
