# [037] Tablas del periodo de ajuste

1993-11-12 → 2015-12-31. Generado por `scripts/e037_ibs_trend_voltarget.py`; lectura en RESEARCH_LOG [037].

## Coste base: 2 pb por lado

| | CAGR | Volatilidad | Sharpe | Caída máxima | Exposición media | Operaciones |
|---|---|---|---|---|---|---|
| 1. IBS con tendencia | 5,4 % | 7,4 % | 0,41 | −13,7 % | 20 % | 809 |
| 2. Volatilidad objetivo | 7,4 % | 11,8 % | 0,45 | −35,9 % | 78 % | 301 |
| Cartera 80/20 | 7,1 % | 10,2 % | 0,47 | −29,9 % | 66 % | 1110 |
| Control de la 2 (SPY a peso fijo) | 7,7 % | 14,7 % | 0,40 | −45,5 % | 78 % | 265 |
| SPY buy & hold | 8,9 % | 19,1 % | 0,41 | −55,2 % | 100 % | 1 |

## Coste doble: 4 pb por lado

| | CAGR | Volatilidad | Sharpe | Caída máxima | Exposición media | Operaciones |
|---|---|---|---|---|---|---|
| 1. IBS con tendencia | 4,7 % | 7,4 % | 0,31 | −13,7 % | 20 % | 809 |
| 2. Volatilidad objetivo | 7,4 % | 11,8 % | 0,44 | −36,0 % | 78 % | 301 |
| Cartera 80/20 | 6,9 % | 10,2 % | 0,45 | −30,0 % | 66 % | 1110 |
| Control de la 2 (SPY a peso fijo) | 7,7 % | 14,7 % | 0,40 | −45,5 % | 78 % | 265 |
| SPY buy & hold | 8,9 % | 19,1 % | 0,41 | −55,2 % | 100 % | 1 |

En la 1, operación = compra y venta. En la 2 y su control, cada reajuste de peso.

## Sensibilidad de la candidata 1

| Entrada | Salida | Operaciones | Sharpe | p95 del azar | Percentil | Gana | Gana con 4 pb |
|---|---|---|---|---|---|---|---|
| 0,15 | 0,7 | 696 | 0,47 | 0,32 | 99,6 | sí | sí |
| 0,15 | 0,8 | 666 | 0,34 | 0,36 | 93,4 | no | sí |
| 0,15 | 0,9 | 611 | 0,26 | 0,38 | 80,9 | no | no |
| 0,20 | 0,7 | 858 | 0,53 | 0,33 | 100,0 | sí | sí |
| 0,20 | 0,8 | 809 | 0,41 | 0,34 | 98,1 | sí | sí |
| 0,20 | 0,9 | 737 | 0,41 | 0,35 | 97,8 | sí | sí |
| 0,25 | 0,7 | 977 | 0,50 | 0,31 | 99,8 | sí | sí |
| 0,25 | 0,8 | 919 | 0,40 | 0,32 | 98,6 | sí | sí |
| 0,25 | 0,9 | 838 | 0,47 | 0,33 | 99,3 | sí | sí |

## Sensibilidad de la candidata 2

| Objetivo | Ventana | Exposición | Reajustes | Sharpe | Sharpe del control | Gana | Gana con 4 pb |
|---|---|---|---|---|---|---|---|
| 10 % | 20 | 71 % | 386 | 0,477 | 0,403 | sí | sí |
| 10 % | 40 | 70 % | 186 | 0,481 | 0,403 | sí | sí |
| 10 % | 60 | 69 % | 132 | 0,485 | 0,402 | sí | sí |
| 12 % | 20 | 78 % | 301 | 0,448 | 0,404 | sí | sí |
| 12 % | 40 | 78 % | 142 | 0,487 | 0,404 | sí | sí |
| 12 % | 60 | 77 % | 101 | 0,478 | 0,404 | sí | sí |
| 15 % | 20 | 86 % | 241 | 0,448 | 0,406 | sí | sí |
| 15 % | 40 | 85 % | 107 | 0,457 | 0,406 | sí | sí |
| 15 % | 60 | 85 % | 87 | 0,464 | 0,405 | sí | sí |

## Inferencia (informativa en el ajuste)

| | DSR (N = 124) | ΔSharpe frente a su control [IC95 %] | ΔSharpe frente a SPY [IC95 %] |
|---|---|---|---|
| 1. IBS con tendencia | 0,25 | 0,29 [−0,02; 0,60] | −0,00 [−0,39; 0,36] |
| 2. Volatilidad objetivo | 0,31 | 0,04 [−0,11; 0,19] | 0,04 [−0,12; 0,18] |
| Cartera 80/20 | 0,35 | 0,06 [−0,10; 0,22] | 0,06 [−0,10; 0,22] |

La cartera no tiene control propio: se compara con SPY.

## Correlación de retornos

Candidata 1 con candidata 2: 0,49 diaria y 0,49 mensual. Con SPY: 0,41 la 1 y 0,91 la 2 (diaria).

## Resultado por año

| Año | 1. IBS con tendencia | 2. Volatilidad objetivo | Cartera 80/20 | Control de la 2 (SPY a peso fijo) | SPY buy & hold |
|---|---|---|---|---|---|
| 1993 | 1,5 % | 1,2 % | 1,2 % | 1,0 % | 1,2 % |
| 1994 | 2,8 % | 0,1 % | 0,7 % | 1,4 % | 0,4 % |
| 1995 | 13,2 % | 36,2 % | 31,3 % | 30,1 % | 38,0 % |
| 1996 | 8,1 % | 19,9 % | 17,5 % | 18,5 % | 22,5 % |
| 1997 | 17,9 % | 18,3 % | 18,3 % | 26,8 % | 33,5 % |
| 1998 | 8,9 % | 16,4 % | 15,0 % | 23,4 % | 28,7 % |
| 1999 | 2,9 % | 14,5 % | 12,1 % | 16,9 % | 20,4 % |
| 2000 | 4,3 % | −6,5 % | −4,4 % | −6,3 % | −9,7 % |
| 2001 | 1,5 % | −13,6 % | −10,6 % | −8,1 % | −11,8 % |
| 2002 | 1,0 % | −14,0 % | −11,1 % | −16,7 % | −21,6 % |
| 2003 | 20,9 % | 22,2 % | 21,9 % | 21,7 % | 28,2 % |
| 2004 | 2,7 % | 9,4 % | 8,0 % | 8,6 % | 10,7 % |
| 2005 | −4,8 % | 4,1 % | 2,3 % | 4,5 % | 4,8 % |
| 2006 | 7,2 % | 15,2 % | 13,6 % | 13,3 % | 15,8 % |
| 2007 | 9,6 % | 4,1 % | 5,2 % | 5,1 % | 5,1 % |
| 2008 | −1,9 % | −18,4 % | −15,3 % | −29,2 % | −36,8 % |
| 2009 | 3,7 % | 13,7 % | 11,7 % | 20,8 % | 26,4 % |
| 2010 | −4,3 % | 14,2 % | 10,3 % | 11,8 % | 15,1 % |
| 2011 | 5,8 % | −1,4 % | 0,0 % | 1,8 % | 1,9 % |
| 2012 | 4,3 % | 11,9 % | 10,3 % | 12,4 % | 16,0 % |
| 2013 | 11,5 % | 28,4 % | 24,9 % | 24,4 % | 32,3 % |
| 2014 | 1,1 % | 9,9 % | 8,2 % | 10,4 % | 13,5 % |
| 2015 | 6,3 % | −2,5 % | −0,7 % | 1,1 % | 1,2 % |

## Diagnóstico post hoc: dos mitades (sin efecto en los criterios)

| Tramo | Sharpe de la 1 | p95 del azar | Percentil | Sharpe de la 2 | Su control |
|---|---|---|---|---|---|
| 1993-11-12 → 2000-12-29 | 0,39 | 0,53 | 88,5 | 0,69 | 0,73 |
| 2001-01-02 → 2015-12-31 | 0,42 | 0,42 | 95,0 | 0,33 | 0,27 |

![Curvas de capital y caídas](figures/e037_ajuste_curvas.png)

![Control al azar](figures/e037_ajuste_azar.png)
