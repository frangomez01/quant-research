# [035] IBS QQQ, señal 15:45 y MOC

**Veredicto: NO PASA: DSR 0.68 < 0.95 con N=72; IC 95% de ΔSharpe vs benchmark incluye 0 [-0.40, 0.41]**

Ejecutado en el PC de fran con el código de `724782c` (las barras de IBKR no se suben). Transcrito de la salida de `scripts/e035_ibs_moc.py`; al ejecutarlo se generan además `report.json` y las figuras.

- Periodo: 2005-01-04 → 2023-12-29 (18.97 años). N global = 72. Hash de las barras de 5 min: `780d7380b8fd`.
- Exposición neta media 22.9%; rotación 67.7×/año; coste 2.0%/año.
- 643 operaciones: 63.1% de aciertos, PF 1.50, media +0.24% neta; las 5 mejores aportan el 21% del beneficio.
- 13 sesiones de 4781 sin señal por la regla de calidad.

## 1. Frente a buy & hold del mismo universo

| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |
|---|---|---|---|---|---|---|---|---|
| completo | estrategia | 0.66 | 8.8% | 11.7% | -17.9% | 0.50 | -11.1% | 5.5% |
| completo | B&H | 0.65 | 14.0% | 21.7% | -53.4% | 0.26 | -15.6% | 11.0% |
| 2005-15 | estrategia | 0.58 | 6.9% | 10.2% | -17.9% | 0.39 | -11.1% | 5.9% |
| 2005-15 | B&H | 0.53 | 10.8% | 21.0% | -53.4% | 0.20 | -15.6% | 11.2% |
| 2016-23 | estrategia | 0.76 | 11.5% | 13.5% | -12.0% | 0.96 | -9.3% | 4.6% |
| 2016-23 | B&H | 0.80 | 18.6% | 22.7% | -35.1% | 0.53 | -13.6% | 10.2% |

Ningún tramo está fuera de muestra: QQQ hasta 2023 ya se vio con datos diarios en [019a]. Holdout 2024+ sin abrir.

## 2. ¿Suerte?

- DSR = **0.68** con N = 72 (umbral 0,95); 0.66 contando también los diagnósticos. PSR frente a 0: 1.00.
- Sharpe 0.66, IC95% bootstrap [0.33, 1.00].
- ΔSharpe frente a B&H: **0.01**, IC95% [-0.40, 0.41], P(Δ ≤ 0) = 0.48.
- ΔMaxDD (positivo = cae menos): mediana 23.3%, IC95% [5.8%, 44.5%].
- p-valor frente a sus propias posiciones desplazadas al azar: 0.002.
- Alfa frente a B&H: 3.6% anual, beta 0.29, t de Newey-West 1.77.

## 3. Hora de la señal (ejecución siempre al cierre, 3 pb por lado)

| Señal | Sharpe | Sharpe 2016-23 | CAGR | MaxDD | PF | Entradas que coinciden con la señal del cierre |
|---|---|---|---|---|---|---|
| 15:30 | 0.60 | 0.56 | 8.2% | -19.3% | 1.44 | 69% |
| **15:45** | **0.66** | **0.76** | **8.8%** | **-17.9%** | **1.50** | **76%** |
| 15:50 | 0.61 | 0.65 | 8.4% | -18.0% | 1.44 | 80% |
| 15:55 | 0.75 | 0.86 | 10.4% | -22.1% | 1.54 | 85% |
| Cierre (look-ahead, no operable) | 0.83 | 1.04 | 11.9% | -19.6% | 1.61 | 100% |

## 4. Costes y vecinos

| Costes por lado | 0 pb | 3 pb | 6 pb | 9 pb |
|---|---|---|---|---|
| Sharpe | 0.83 | 0.66 | 0.49 | 0.32 |
| PF | 1.66 | 1.50 | 1.35 | 1.22 |

| Sharpe, entrada \ salida | 0,4 | 0,5 | 0,6 |
|---|---|---|---|
| 0,15 | 0.53 | 0.62 | 0.59 |
| 0,20 | 0.56 | **0.66** | 0.69 |
| 0,25 | 0.65 | 0.78 | 0.78 |

## 5. Años

| Año | Estrategia | B&H | | Año | Estrategia | B&H |
|---|---|---|---|---|---|---|
| 2005 | -4.2% | 2.6% | | 2015 | -1.6% | 9.4% |
| 2006 | 5.8% | 7.1% | | 2016 | 0.7% | 7.1% |
| 2007 | 11.4% | 19.0% | | 2017 | 11.3% | 32.7% |
| 2008 | 3.6% | -41.7% | | 2018 | 0.0% | -0.1% |
| 2009 | 23.3% | 54.7% | | 2019 | 11.3% | 39.0% |
| 2010 | 14.7% | 20.1% | | 2020 | 36.3% | 48.4% |
| 2011 | 3.0% | 3.5% | | 2021 | 6.7% | 27.4% |
| 2012 | 2.3% | 18.1% | | 2022 | 4.4% | -32.6% |
| 2013 | 12.9% | 36.6% | | 2023 | 26.1% | 54.9% |
| 2014 | 7.9% | 19.2% | | | | |
