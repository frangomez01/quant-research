# [038] Fase 3: regla base, desarrollo (2008-01-02 a 2018-12-31)

Generado por `scripts/e038_backtest.py`. Reglas en `config/bull_call_spread.yaml` y pre-registro en el RESEARCH_LOG.

| | Regla base | A precio medio | Con tasas de bolsa | SPY con dividendos | SPY a la misma delta media | SPY a la delta de cada día |
|---|---|---|---|---|---|---|
| CAGR | 0,6 % | 1,5 % | 0,4 % | 7,3 % | 2,6 % | 2,0 % |
| Volatilidad | 4,4 % | 4,3 % | 4,4 % | 20,1 % | 5,3 % | 4,5 % |
| Sharpe | 0,05 | 0,26 | −0,01 | 0,43 | 0,43 | 0,36 |
| Sortino | 0,06 | 0,37 | −0,01 | 0,60 | 0,60 | 0,47 |
| Caída máxima | −14,3 % | −12,6 % | −14,9 % | −51,9 % | −16,6 % | −12,8 % |
| Peor mes | −2,0 % | −1,9 % | −2,0 % | −16,5 % | −4,5 % | −3,1 % |
| Operaciones | 93 | 94 | 93 | — | — | — |
| Aciertos | 60,2 % | 60,6 % | 60,2 % | — | — | — |
| Ganancia media ($) | 1.016 | 1.243 | 969 | — | — | — |
| Pérdida media ($) | −1.504 | −1.585 | −1.499 | — | — | — |
| Resultado total ($) | 1.289 | 12.189 | −1.174 | — | — | — |
| Delta media sobre el capital | 0,28 | 0,28 | 0,28 | — | — | — |

Solo liquidez: CAGR 0,47 %. «Con tasas de bolsa» añade 0,55 $ por contrato.

## Costes, en las mismas operaciones

| Concepto | $ | Media sobre el riesgo |
|---|---|---|
| Resultado bruto a precio medio | 13.365 | |
| Horquilla | −9.935 | 5,6 % |
| Comisiones y tasas | −2.141 | 1,2 % |
| Resultado neto | 1.289 | 1,2 % |

## Por año

Las operaciones se asignan al año de la señal; el retorno es el de la cuenta, con intereses.

| Año | Operaciones | Aciertos | Resultado ($) | Retorno |
|---|---|---|---|---|
| 2008 | 6 | 50 % | −5.249 | −3,9 % |
| 2009 | 5 | 80 % | 1.381 | 1,6 % |
| 2010 | 4 | 75 % | 2.609 | 2,8 % |
| 2011 | 5 | 40 % | −3.650 | −3,6 % |
| 2012 | 5 | 80 % | 2.411 | 2,6 % |
| 2013 | 12 | 83 % | 8.832 | 9,0 % |
| 2014 | 10 | 50 % | −2.018 | −1,8 % |
| 2015 | 11 | 27 % | −9.547 | −8,9 % |
| 2016 | 12 | 50 % | −786 | −0,5 % |
| 2017 | 12 | 75 % | 5.920 | 7,1 % |
| 2018 | 11 | 64 % | 1.386 | 3,4 % |

## Salidas

| Motivo | Operaciones | Resultado ($) | Media ($) |
|---|---|---|---|
| beneficio | 35 | 42.852 | 1.224 |
| fin_de_muestra | 1 | −1.994 | −1.994 |
| plazo | 55 | −35.681 | −649 |
| vencimiento | 2 | −3.888 | −1.944 |

## Fechas de entrada e incidencias

| Resultado | Veces |
|---|---|
| opera | 93 |
| sin_vencimiento | 27 |
| posicion_abierta | 11 |
| patas_iguales | 1 |
| sin_valoracion | 18 |
| falta_cotizacion_salida | 13 |
