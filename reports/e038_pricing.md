# [038] Fase 2: valoración de las cadenas de SPY

Generado por `scripts/e038_pricing.py`.

## Error y coste por método

Call a 35 días, 3 % fuera de dinero, S = 100. Error frente a la fórmula de Black-Scholes; en Montecarlo, un error estándar.

| Método | Malla o caminos | Error ($) | ms por precio |
|---|---|---|---|
| Black-Scholes | fórmula | 0,000000 | 0,006 |
| Crank-Nicolson | 50×25 | 0,001170 | 0,874 |
| Crank-Nicolson | 100×50 | 0,000317 | 1,708 |
| Crank-Nicolson | 200×100 | 0,000078 | 3,752 |
| Crank-Nicolson | 400×200 | 0,000019 | 8,203 |
| Crank-Nicolson | 800×400 | 0,000005 | 20,003 |
| Montecarlo | 10.000 | 0,024060 | 0,190 |
| Montecarlo con antitéticas | 10.000 | 0,021440 | 0,127 |
| Montecarlo | 100.000 | 0,007591 | 2,483 |
| Montecarlo con antitéticas | 100.000 | 0,006779 | 1,436 |
| Montecarlo | 1.000.000 | 0,002406 | 33,539 |
| Montecarlo con antitéticas | 1.000.000 | 0,002133 | 18,089 |

## Cobertura de la IV recalculada

Sin forward: más de 400 días o menos de 3 pares call-put. Fuera de cotas: valor temporal nulo o negativo.

| Año | Válidas | Vencen ese día | Sin forward | Con IV | Fuera de cotas | % con IV |
|---|---|---|---|---|---|---|
| 2008 | 433913 | 1730 | 64680 | 356062 | 11441 | 82,1 |
| 2009 | 494759 | 1864 | 67583 | 405134 | 20178 | 81,9 |
| 2010 | 473031 | 2017 | 54033 | 409791 | 7190 | 86,6 |
| 2011 | 524249 | 2443 | 64280 | 449664 | 7862 | 85,8 |
| 2012 | 602897 | 2865 | 74125 | 515002 | 10905 | 85,4 |
| 2013 | 641581 | 3736 | 85586 | 543986 | 8273 | 84,8 |
| 2014 | 750237 | 5163 | 119257 | 613031 | 12786 | 81,7 |
| 2015 | 871285 | 6320 | 162041 | 687942 | 14982 | 79,0 |
| 2016 | 993894 | 8531 | 180111 | 788792 | 16460 | 79,4 |
| 2017 | 1110889 | 9325 | 195050 | 881788 | 24726 | 79,4 |
| 2018 | 1372784 | 14617 | 189609 | 1153452 | 15106 | 84,0 |
| 2019 | 1577752 | 15859 | 331510 | 1211511 | 18872 | 76,8 |
| 2020 | 2203376 | 20899 | 254465 | 1895643 | 32369 | 86,0 |
| 2021 | 2383406 | 22397 | 251764 | 2067526 | 41719 | 86,7 |
| 2022 | 2030396 | 28006 | 178221 | 1804894 | 19275 | 88,9 |
| 2023 | 1700456 | 35214 | 203953 | 1442676 | 18613 | 84,8 |
| 2024 | 2150985 | 33578 | 270787 | 1819594 | 27026 | 84,6 |
| 2025 | 2180196 | 36400 | 292201 | 1817601 | 33994 | 83,4 |

## Frente a la IV del fichero

Opciones a 7-120 días y ±10 % del spot. El salto compara la IV de la call y de la put del mismo strike, en el dinero: debería ser casi 0.

| Año | Diferencia mediana (puntos) | % a más de 2 puntos | Diferencia mediana de delta | Salto call-put propio | Salto call-put del fichero |
|---|---|---|---|---|---|
| 2008 | 17,96 | 83 | 0,230 | 0,10 | 0,00 |
| 2009 | 23,02 | 92 | 0,281 | 0,09 | 0,00 |
| 2010 | 1,53 | 40 | 0,020 | 0,06 | 1,95 |
| 2011 | 1,20 | 28 | 0,014 | 0,07 | 1,95 |
| 2012 | 1,25 | 32 | 0,018 | 0,09 | 2,93 |
| 2013 | 0,93 | 27 | 0,014 | 0,06 | 0,98 |
| 2014 | 0,85 | 26 | 0,012 | 0,05 | 0,98 |
| 2015 | 0,88 | 26 | 0,012 | 0,04 | 0,98 |
| 2016 | 0,87 | 27 | 0,011 | 0,03 | 0,98 |
| 2017 | 0,64 | 21 | 0,010 | 0,07 | 0,98 |
| 2018 | 0,69 | 22 | 0,010 | 0,07 | 0,98 |
| 2019 | 0,72 | 22 | 0,010 | 0,07 | 0,98 |
| 2020 | 0,77 | 21 | 0,008 | 0,02 | 0,98 |
| 2021 | 0,58 | 18 | 0,007 | 0,02 | 0,98 |
| 2022 | 0,73 | 20 | 0,007 | 0,03 | 0,98 |
| 2023 | 0,66 | 20 | 0,008 | 0,15 | 0,98 |
| 2024 | 0,60 | 17 | 0,009 | 0,18 | 0,98 |
| 2025 | 0,63 | 16 | 0,008 | 0,11 | 0,98 |

## Frente al VIX

IV en el dinero a 30 días: correlación 0.991 en niveles y 0.965 en cambios diarios (4370 días). El VIX queda por encima todos los años porque incluye el skew.

## Error de tratar SPY como europea

- Forward por paridad, por las puts americanas (144 vencimientos a 25-45 días): percentil 95 de 4.1 pb, que mueven 0.16 puntos la IV de una call.
- IV de puts a 25-45 días y hasta 8 % fuera de dinero (1440): percentil 95 de 0.13 puntos, máximo 0.63.
- Vencimientos que caen en la fecha ex-dividendo (2321 días): el spot implícito queda por encima del resto en 0.44 dividendos de mediana. Con opciones europeas sería 0.

Prima de ejercicio anticipado de las calls de la zona (7-45 días, −3 % a +6 %):

| Lado | Antes de vencer | Filas | Mediana ($) | Percentil 95 ($) | Máximo ($) |
|---|---|---|---|---|---|
| dentro (hasta -3 %) | con dividendo | 6592 | 0,26 | 0,79 | 1,62 |
| dentro (hasta -3 %) | sin dividendo | 12832 | 0,00 | 0,00 | 0,00 |
| fuera (hasta +6 %) | con dividendo | 12096 | 0,02 | 0,31 | 0,92 |
| fuera (hasta +6 %) | sin dividendo | 22480 | 0,00 | 0,00 | 0,00 |

Error de IV del método completo con σ conocida (simulado: S = 400, dividendo de 1,5 $, 35 días):

| σ | Días hasta el dividendo | Strike frente al spot (%) | Error de IV (puntos) | Sesgo del forward (pb) | Prima de ejercicio ($) |
|---|---|---|---|---|---|
| 0,12 | 5 | +0 | +0,01 | 0,0 | 0,00 |
| 0,12 | 5 | +3 | +0,01 | 0,0 | 0,00 |
| 0,12 | 20 | +0 | +0,15 | 3,1 | 0,13 |
| 0,12 | 20 | +3 | -0,01 | 3,1 | 0,01 |
| 0,12 | 34 | +0 | +0,71 | 16,8 | 0,67 |
| 0,12 | 34 | +3 | +0,36 | 16,8 | 0,27 |
| 0,12 | 35 | +0 | +0,80 | 18,9 | 0,75 |
| 0,12 | 35 | +3 | +0,46 | 18,9 | 0,32 |
| 0,20 | 5 | +0 | +0,01 | 0,0 | 0,00 |
| 0,20 | 5 | +3 | +0,01 | 0,0 | 0,00 |
| 0,20 | 20 | +0 | +0,13 | 2,2 | 0,09 |
| 0,20 | 20 | +3 | +0,03 | 2,2 | 0,02 |
| 0,20 | 34 | +0 | +0,70 | 16,0 | 0,64 |
| 0,20 | 34 | +3 | +0,45 | 16,0 | 0,38 |
| 0,20 | 35 | +0 | +0,81 | 18,5 | 0,74 |
| 0,20 | 35 | +3 | +0,57 | 18,5 | 0,47 |
| 0,35 | 5 | +0 | +0,02 | 0,0 | 0,00 |
| 0,35 | 5 | +3 | +0,02 | 0,0 | 0,00 |
| 0,35 | 20 | +0 | +0,13 | 1,5 | 0,06 |
| 0,35 | 20 | +3 | +0,08 | 1,5 | 0,03 |
| 0,35 | 34 | +0 | +0,71 | 14,9 | 0,59 |
| 0,35 | 34 | +3 | +0,54 | 14,9 | 0,44 |
| 0,35 | 35 | +0 | +0,83 | 18,1 | 0,72 |
| 0,35 | 35 | +3 | +0,68 | 18,1 | 0,56 |
