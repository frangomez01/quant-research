# [040] Put credit spread en SPY: desarrollo (2008-01-02 a 2018-12-31)

Generado por `scripts/e040_put_credit_spread.py`. Reglas en `config/put_credit_spread.yaml`; criterio en el RESEARCH_LOG.

**NO PASA: cumple 1 de 5 condiciones.**

| Condición | Regla | Umbral | |
|---|---|---|---|
| Sharpe mayor que SPY con su delta media | 0,30 | 0,43 | **no** |
| Retorno anual sobre SPY con su delta diaria > 0 | −0,0 % | 0,0 % | **no** |
| Media del 5 % de peores meses, no peor que SPY a igual volatilidad | −0,8 % | −0,5 % | **no** |
| Sharpe del último tercio > 0 | 0,13 | 0,00 | sí |
| Sharpe con desplome, mayor que el de SPY con el mismo desplome | 0,14 | 0,33 | **no** |

IC95 % del exceso anual sobre la delta diaria: [−0,2 %; 0,1 %]. DSR con 126 pruebas: 0,06. Último tercio desde 2015-05-05. Desplome del 20 % impuesto el 2013-06-20: la regla pierde 1,9 % y la referencia 0,6 %.

| | Regla | A precio medio | SPY, su delta media | SPY, su delta diaria | SPY |
|---|---|---|---|---|---|
| CAGR | 0,8 % | 0,9 % | 0,7 % | 0,8 % | 7,3 % |
| Volatilidad | 1,1 % | 1,1 % | 0,6 % | 1,0 % | 20,1 % |
| Sharpe | 0,30 | 0,43 | 0,43 | 0,37 | 0,43 |
| Sortino | 0,39 | 0,55 | 0,59 | 0,50 | 0,60 |
| Caída máxima | −2,6 % | −2,5 % | −1,5 % | −2,3 % | −51,9 % |
| Peor mes | −1,8 % | −1,7 % | −0,4 % | −1,7 % | −16,5 % |
| Operaciones | 128 | 128 | — | — | — |
| Aciertos | 81,2 % | 82,8 % | — | — | — |
| Ganancia media ($) | 1.176 | 1.238 | — | — | — |
| Pérdida media ($) | −3.533 | −3.635 | — | — | — |
| Resultado total ($) | 37.489 | 51.218 | — | — | — |

Delta media sobre el capital: 0,030. Solo liquidez: CAGR 0,47 %.

## Costes, en las mismas operaciones

| Concepto | $ | Media sobre el riesgo |
|---|---|---|
| Resultado bruto a precio medio | 56.089 | |
| Horquilla | −13.292 | 0,52 % |
| Comisiones y tasas | −5.308 | 0,21 % |
| Resultado neto | 37.489 | 1,47 % (error estándar 1,33 %) |

## Por año

| Año | Operaciones | Aciertos | Resultado ($) | Retorno | SPY, su delta diaria |
|---|---|---|---|---|---|
| 2008 | 12 | 50 % | −19.858 | −0,6 % | −0,2 % |
| 2009 | 11 | 91 % | 15.052 | 1,7 % | 1,3 % |
| 2010 | 12 | 83 % | 7.811 | 0,9 % | 0,8 % |
| 2011 | 12 | 83 % | −2.949 | −0,2 % | −0,4 % |
| 2012 | 12 | 83 % | 9.661 | 1,0 % | 0,7 % |
| 2013 | 12 | 92 % | 14.736 | 1,6 % | 1,6 % |
| 2014 | 11 | 73 % | 3.289 | 0,3 % | 0,7 % |
| 2015 | 12 | 83 % | 2.182 | 0,4 % | 0,4 % |
| 2016 | 12 | 92 % | 11.954 | 1,2 % | 1,0 % |
| 2017 | 11 | 91 % | 7.355 | 1,7 % | 1,5 % |
| 2018 | 11 | 73 % | −11.742 | 1,0 % | 1,8 % |

## Incidencias

| Resultado | Veces |
|---|---|
| opera | 128 |
| posicion_abierta | 3 |
| salida: plazo | 124 |
| salida: ejercicio_put | 4 |
| sin_valoracion | 7 |
